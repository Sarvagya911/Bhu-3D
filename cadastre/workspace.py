import csv
import json
from io import StringIO

from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, OperationalError, transaction
from django.db.models import F
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_POST, require_safe
from shapely import from_wkt, to_geojson
from shapely.errors import GEOSException

from .geometry import AREA_TOLERANCE, geographic_geometry, geojson_geometry, project_geometry
from .models import BuildingRevision, BuildingStructure, CadastralZone, LandParcel, ParcelRevision
from .volumes import component_inputs, horizontal_footprint, is_composite
from .ulpin_engine import generate_2d_base_ulpin


def can_edit(user):
    return user.is_active and user.is_staff and user.has_perm('cadastre.change_landparcel')


def snapshot(parcel):
    return {'ring': parcel.boundary_coords, 'area': parcel.total_area_sqm,
            'centroid': [parcel.centroid_lng, parcel.centroid_lat]}


def feature(kind, key, ring, **properties):
    try:
        geometry = geojson_geometry(ring)
    except ValidationError:
        return None
    return {'type': 'Feature', 'id': f'{kind}-{key}', 'geometry': geometry,
            'properties': {'kind': kind, 'id': key, **properties}}


@require_safe
def page(request):
    return render(request, 'workspace.html', {
        'editable': can_edit(request.user),
        'building_editable': can_edit(request.user) and request.user.has_perm('cadastre.change_buildingstructure'),
        'zones': CadastralZone.objects.all() if can_edit(request.user) else [],
        'satellite': settings.BHU3D_SATELLITE,
    })


@require_safe
def data(request):
    parcels = list(LandParcel.objects.select_related('zone').order_by('id')[:1000])
    return JsonResponse({'parcels': [{
        'id': parcel.pk, 'name': parcel.address, 'reference': parcel.ulpin_2d, 'survey': parcel.khasra_survey_no,
        'centroid': [parcel.centroid_lng, parcel.centroid_lat],
        'feature': feature('parcel', parcel.pk, parcel.boundary_coords, name=parcel.address, parcel=parcel.pk),
        'url': reverse('workspace_parcel', args=[parcel.pk]),
    } for parcel in parcels]})


def parcel_data(parcel):
    features = []
    buildings = list(parcel.buildings.prefetch_related('units', 'geometry_revisions'))
    building_history = {}
    ground = min((building.ground_elevation_msl for building in buildings), default=0)
    for building in buildings:
        offset = building.ground_elevation_msl - ground
        building_history[building.pk] = [
            {'version': revision.version, 'date': revision.recorded_at.isoformat(), **revision.snapshot}
            for revision in building.geometry_revisions.all()
        ]
        features.append(feature('building', building.pk, building.footprint_coords, name=building.name,
                                parcel=parcel.pk, base=offset, top=offset + building.total_height_m,
                                ground=building.ground_elevation_msl,
                                floor_heights=', '.join([str(building.total_height_m / building.total_floors_above_ground)] * building.total_floors_above_ground) if building.total_floors_above_ground else ''))
        for unit in building.units.all():
            if unit.superseded_by_id:
                continue
            try:
                ring = json.loads(unit.unit_footprint_geojson or 'null')
            except ValueError:
                continue
            composite = is_composite(ring)
            try:
                geometry = horizontal_footprint(ring, unit.z_min_meters, unit.z_max_meters) if composite else None
            except ValidationError:
                continue
            entry = feature('unit', unit.pk, ring if not composite else unit.building.footprint_coords, name=unit.unit_number, parcel=parcel.pk,
                                    status=unit.status, floor=unit.floor_number, building=building.pk, base=offset + unit.z_min_meters,
                                    top=offset + unit.z_max_meters, reference=unit.ulpin_3d,
                                    lower_msl=unit.z_min_msl, upper_msl=unit.z_max_msl, composite=composite)
            if entry and composite:
                entry['geometry'] = geometry
            features.append(entry)
    history = [{'version': item.version, 'date': item.recorded_at.isoformat(), **item.snapshot}
               for item in parcel.revisions.all()]
    return {'id': parcel.pk, 'name': parcel.address, 'reference': parcel.ulpin_2d, **snapshot(parcel),
            'version': history[-1]['version'] if history else 0,
            'features': [item for item in features if item], 'history': history,
            'studio': reverse('explorer_3d') + f'?parcel_id={parcel.pk}',
            'export': reverse('export_parcel_geojson', args=[parcel.pk]),
            'export_csv': reverse('export_parcel_csv', args=[parcel.pk]),
            'building_url': reverse('workspace_building', args=[parcel.pk]),
            'building_history': building_history,
            'registry': reverse('registry')}


def measured_ring(ring):
    geographic = geographic_geometry(ring)
    center = [geographic.centroid.x, geographic.centroid.y]
    points = (ring[:-1] if ring[0] == ring[-1] else ring) if isinstance(ring, list) else geojson_geometry(ring)
    metric = project_geometry(points, *center)
    return points, center, metric, metric.area, metric.length


def check_containment(ring, candidate, center, message):
    try:
        points = project_geometry(ring, *center)
    except ValidationError as error:
        raise ValidationError(message) from error
    if points.difference(candidate).area > AREA_TOLERANCE:
        raise ValidationError(message)


def reserve_parcel_writes():
    # A write before validation serializes map mutations on SQLite and locks the same row on PostgreSQL.
    anchor = CadastralZone.objects.order_by('pk').values_list('pk', flat=True).first()
    if anchor is None:
        raise ValidationError('Create a cadastral zone before saving parcels.')
    CadastralZone.objects.filter(pk=anchor).update(state_name=F('state_name'))


@transaction.atomic
def save_geometry(payload, user, parcel_id):
    reserve_parcel_writes()
    if parcel_id:
        LandParcel.objects.filter(pk=parcel_id).update(total_area_sqm=F('total_area_sqm'))
    parcel = get_object_or_404(LandParcel, pk=parcel_id) if parcel_id else None
    previous = parcel.revisions.last() if parcel else None
    version = previous.version if previous else 0
    if parcel and payload.get('version') != version:
        raise ValidationError('This parcel changed. Reload it before editing.')
    points, center, metric, square_metres, perimeter = measured_ring(payload.get('ring'))
    if parcel and version and points == parcel.boundary_coords:
        return parcel
    for other in LandParcel.objects.filter(
        centroid_lat__range=(center[1] - 0.04, center[1] + 0.04),
    ).exclude(pk=parcel_id):
        try:
            other_ring = project_geometry(other.boundary_coords, *center, extent=9000)
        except ValidationError:
            continue
        if metric.intersection(other_ring).area > AREA_TOLERANCE:
            raise ValidationError(f'The boundary overlaps parcel {other.ulpin_2d}.')
    if parcel:
        for building in parcel.buildings.prefetch_related('units'):
            check_containment(building.footprint_coords, metric, center, 'The boundary must contain every stored building.')
            for unit in building.units.all():
                if unit.superseded_by_id:
                    continue
                if unit.unit_footprint_geojson:
                    try:
                        ring = json.loads(unit.unit_footprint_geojson)
                    except ValueError as error:
                        raise ValidationError('Resolve invalid stored unit geometry before changing this boundary.') from error
                    for _, _, footprint in component_inputs(ring, unit.z_min_meters, unit.z_max_meters):
                        check_containment(footprint, metric, center, 'The boundary must contain every measured unit.')
        if version == 0:
            ParcelRevision.objects.create(parcel=parcel, version=1, snapshot=snapshot(parcel))
            version = 1
    else:
        zone = get_object_or_404(CadastralZone, pk=payload.get('zone'))
        name = payload.get('name')
        survey = payload.get('survey')
        if not isinstance(name, str) or not 0 < len(name.strip()) <= 255 or not isinstance(survey, str) or not 0 < len(survey.strip()) <= 64:
            raise ValidationError('Enter a parcel address and survey reference.')
        parcel = LandParcel(zone=zone, address=name.strip(), khasra_survey_no=survey.strip(),
                            ulpin_2d=generate_2d_base_ulpin(zone.state_code, center[1], center[0], survey.strip()))
    parcel.boundary_geojson = json.dumps(points)
    parcel.centroid_lng, parcel.centroid_lat = center
    parcel.total_area_sqm = square_metres
    parcel.save()
    ParcelRevision.objects.create(parcel=parcel, version=version + 1, author=user,
                                  snapshot={**snapshot(parcel), 'perimeter': perimeter})
    return parcel


@require_POST
def import_parcel_csv(request):
    if not can_edit(request.user):
        raise PermissionDenied
    data = request.read(100_001)
    if len(data) > 100_000:
        return JsonResponse({'error': 'Choose a CSV file of at most 100 KB.'}, status=413)
    identifier = request.GET.get('identifier', '').strip()
    try:
        reader = csv.DictReader(StringIO(data.decode('utf-8-sig'), newline=''), strict=True)
        headers = reader.fieldnames or []
        expected = {'kind', 'identifier', 'horizontal_crs', 'footprint_wkt'}
        if not expected.issubset(headers) or len(set(headers)) != len(headers):
            raise ValidationError('CSV requires kind, identifier, horizontal_crs and footprint_wkt columns.')
        rows = [row for row in reader if row['kind'] == 'parcel'
                and (not identifier or row['identifier'] == identifier)]
        if len(rows) != 1:
            raise ValidationError('Choose one parcel row by its identifier or import a single-parcel CSV.')
        row = rows[0]
        if row['horizontal_crs'] != 'EPSG:4326':
            raise ValidationError('The selected parcel must declare EPSG:4326 longitude and latitude.')
        footprint = from_wkt(row['footprint_wkt'])
        if (footprint is None or footprint.geom_type not in {'Polygon', 'MultiPolygon'}
                or footprint.has_z or footprint.has_m):
            raise ValidationError('The parcel WKT must contain a 2D Polygon or MultiPolygon.')
        geometry = geojson_geometry(json.loads(to_geojson(footprint)))
    except ValidationError as error:
        return JsonResponse({'error': error.messages[0]}, status=400)
    except (UnicodeError, csv.Error, GEOSException, TypeError, ValueError):
        return JsonResponse({'error': 'The CSV or its footprint WKT could not be read.'}, status=400)
    return JsonResponse({'geometry': geometry})


@require_http_methods(['GET', 'POST'])
def parcel_endpoint(request, parcel_id=None):
    if request.method == 'GET':
        return JsonResponse(parcel_data(get_object_or_404(LandParcel, pk=parcel_id)))
    if not can_edit(request.user):
        raise PermissionDenied
    try:
        payload = json.loads(request.body)
        if not isinstance(payload, dict):
            raise ValueError
        if not parcel_id and type(payload.get('zone')) is not int:
            raise ValidationError('Choose a cadastral zone.')
        parcel = save_geometry(payload, request.user, parcel_id)
    except ValidationError as error:
        return JsonResponse({'error': error.messages[0]}, status=400)
    except (ValueError, TypeError):
        return JsonResponse({'error': 'Invalid parcel payload.'}, status=400)
    except IntegrityError:
        return JsonResponse({'error': 'A parcel with that reference already exists.'}, status=409)
    except OperationalError as error:
        if 'locked' not in str(error).lower():
            raise
        return JsonResponse({'error': 'Another geometry update is in progress. Please retry.'}, status=409)
    return JsonResponse(parcel_data(parcel), status=200 if parcel_id else 201)


def building_snapshot(building, floor_heights=None, basement_heights=None):
    return {
        'ring': building.footprint_coords, 'height': building.total_height_m,
        'ground': building.ground_elevation_msl, 'floors': building.total_floors_above_ground,
        'basements': building.basement_levels,
        'floor_heights': floor_heights, 'basement_heights': basement_heights,
    }


def storeys(payload, key, minimum, maximum):
    values = payload.get(key)
    if not isinstance(values, list) or not minimum <= len(values) <= maximum or not all(
        type(value) in (int, float) and 0.5 <= value <= 30 for value in values
    ):
        raise ValidationError('Supply valid storey heights between 0.5 and 30 metres.')
    return values


@transaction.atomic
def save_building(parcel_id, payload, user):
    reserve_parcel_writes()
    parcel = get_object_or_404(LandParcel, pk=parcel_id)
    LandParcel.objects.filter(pk=parcel_id).update(total_area_sqm=F('total_area_sqm'))
    identifier = payload.get('building')
    building = get_object_or_404(BuildingStructure, pk=identifier, parcel=parcel) if identifier is not None else None
    previous = building.geometry_revisions.last() if building else None
    version = previous.version if previous else 0
    if building and payload.get('version') != version:
        raise ValidationError('This building changed. Reload it before editing.')
    name = payload.get('name')
    ground = payload.get('ground')
    if not isinstance(name, str) or not 0 < len(name.strip()) <= 128 or type(ground) not in (int, float) or not -1000 <= ground <= 9000:
        raise ValidationError('Enter a building name and valid plinth elevation.')
    floors = storeys(payload, 'floor_heights', 1, 99)
    basements = storeys(payload, 'basement_heights', 0, 20)
    height = sum(floors)
    if height > parcel.sanctioned_max_height_m:
        raise ValidationError('The floor schedule exceeds the parcel height limit.')
    points, _, _, _, _ = measured_ring(payload.get('ring'))
    center = (parcel.centroid_lng, parcel.centroid_lat)
    metric = project_geometry(points, *center)
    boundary = project_geometry(parcel.boundary_coords, *center)
    check_containment(points, boundary, center, 'The building must fit inside the parcel.')
    for other in parcel.buildings.exclude(pk=identifier):
        obstacle = project_geometry(other.footprint_coords, *center)
        if metric.intersection(obstacle).area > AREA_TOLERANCE:
            raise ValidationError('The footprint intersects another building in this parcel.')
    if building:
        for unit in building.units.all():
            if unit.superseded_by_id:
                continue
            if ground != building.ground_elevation_msl or unit.z_min_meters < -sum(basements) or unit.z_max_meters > height:
                raise ValidationError('The change would move or exclude an existing property unit.')
            try:
                ring = json.loads(unit.unit_footprint_geojson or 'null')
            except ValueError:
                ring = None
            for _, _, footprint in component_inputs(ring, unit.z_min_meters, unit.z_max_meters):
                check_containment(footprint, metric, center, 'Every existing unit needs a valid footprint inside the edited building.')
        if not previous:
            BuildingRevision.objects.create(building=building, version=1, snapshot=building_snapshot(building))
            version = 1
    else:
        building = BuildingStructure(parcel=parcel, occupancy_certificate_status='PENDING', sanction_order_no='')
    building.name = name.strip()
    building.footprint_geojson = json.dumps(points)
    building.ground_elevation_msl = ground
    building.total_floors_above_ground = len(floors)
    building.basement_levels = len(basements)
    building.total_height_m = height
    building.save()
    BuildingRevision.objects.create(building=building, version=version + 1, author=user,
                                    snapshot=building_snapshot(building, floors, basements))
    return parcel


@require_http_methods(['POST'])
def building_endpoint(request, parcel_id):
    if not can_edit(request.user) or not request.user.has_perm('cadastre.change_buildingstructure'):
        raise PermissionDenied
    try:
        payload = json.loads(request.body)
        if not isinstance(payload, dict) or (payload.get('building') is not None and type(payload['building']) is not int):
            raise ValueError
        parcel = save_building(parcel_id, payload, request.user)
    except ValidationError as error:
        return JsonResponse({'error': error.messages[0]}, status=400)
    except (TypeError, ValueError):
        return JsonResponse({'error': 'Invalid building payload.'}, status=400)
    except OperationalError as error:
        if 'locked' not in str(error).lower():
            raise
        return JsonResponse({'error': 'Another geometry update is in progress. Please retry.'}, status=409)
    return JsonResponse(parcel_data(parcel))
