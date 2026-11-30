import hashlib
import json
from math import isclose, isfinite

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone

from .geometry import AREA_TOLERANCE, geographic_geometry, polygon_parts, project_geometry
from shapely import union_all
from shapely.geometry import shape

from .volumes import build_volume, horizontal_footprint, intersect_volumes, is_composite, volume_of
from .models import LandParcel, RegistrationApplication, VerticalPropertyUnit
from .ulpin_engine import determine_strata_code, generate_3d_ulpin
from .workspace import reserve_parcel_writes


def inspect(application):
    building = application.building
    parcel = building.parcel

    def project(ring):
        return project_geometry(ring, parcel.centroid_lng, parcel.centroid_lat)

    def project_neighbour(footprint):
        return project_geometry(footprint, parcel.centroid_lng, parcel.centroid_lat, extent=6000)

    origin = building.ground_elevation_msl
    proposed = build_volume(application.footprint, application.lower, application.upper, project, origin)
    ring = union_all([band.surface for band in proposed])
    footprint_area = ring.area
    parcel_boundary = project(parcel.boundary_coords)
    if ring.difference(parcel_boundary).area > AREA_TOLERANCE:
        raise ValidationError('The unit extends beyond the parcel boundary.')
    if ring.difference(project(building.footprint_coords)).area > AREA_TOLERANCE:
        raise ValidationError('The unit extends beyond the building boundary.')
    setback = parcel.registry_setback_m
    if setback is not None:
        if not isfinite(setback) or setback < 0:
            raise ValidationError('The configured parcel setback must be a finite nonnegative distance.')
        if setback > 0:
            envelope = parcel_boundary.buffer(-setback, quad_segs=16)
            if envelope.is_empty or envelope.area <= AREA_TOLERANCE:
                raise ValidationError(f'The {setback:g} m parcel setback leaves no buildable envelope.')
            if ring.difference(envelope).area > AREA_TOLERANCE:
                raise ValidationError(f'The unit extends into the configured {setback:g} m parcel setback.')
    schedule = building.geometry_revisions.last()
    if schedule and schedule.snapshot.get('basement_heights') is not None:
        if application.lower < -sum(schedule.snapshot['basement_heights']):
            raise ValidationError('The unit extends below the recorded basement schedule.')
    if application.upper > min(building.total_height_m, parcel.sanctioned_max_height_m):
        raise ValidationError('The unit exceeds the recorded height limit.')
    lower = building.ground_elevation_msl + application.lower
    upper = building.ground_elevation_msl + application.upper
    search = shape(horizontal_footprint(application.footprint, application.lower, application.upper))
    units = VerticalPropertyUnit.objects.filter(
        Q(building__parcel=parcel) | Q(building__parcel__centroid_lat__range=(
            parcel.centroid_lat - 0.04, parcel.centroid_lat + 0.04,
        )),
        Q(z_min_msl__lt=upper) | Q(z_min_msl__isnull=True),
        Q(z_max_msl__gt=lower) | Q(z_max_msl__isnull=True),
        superseded_by__isnull=True,
    ).exclude(pk=application.unit_id or (application.previous.unit_id if application.previous_id else None)
              ).select_related('building__parcel').order_by()
    proposed_volume = volume_of(proposed)
    conflicts = []
    missing = 0
    nearby_buildings = {}
    for unit in units.iterator(chunk_size=1000):
        other_origin = unit.building.ground_elevation_msl
        bottom = unit.z_min_msl if unit.z_min_msl is not None else other_origin + unit.z_min_meters
        top = unit.z_max_msl if unit.z_max_msl is not None else other_origin + unit.z_max_meters
        if top <= lower or bottom >= upper:
            continue
        external = unit.building.parcel_id != parcel.pk
        try:
            footprint = json.loads(unit.unit_footprint_geojson or 'null')
            if external:
                outline = shape(horizontal_footprint(footprint, unit.z_min_meters, unit.z_max_meters))
                if not search.intersects(outline):
                    continue
            projection = project_neighbour if external else project
            if is_composite(footprint):
                other = build_volume(footprint, unit.z_min_meters, unit.z_max_meters, projection,
                                     bottom - unit.z_min_meters)
            else:
                other = build_volume(footprint, bottom, top, projection)
        except (ValueError, ValidationError):
            if external and unit.building_id not in nearby_buildings:
                try:
                    outline = geographic_geometry(unit.building.footprint_coords)
                except ValidationError:
                    try:
                        outline = geographic_geometry(unit.building.parcel.boundary_coords)
                    except ValidationError:
                        outline = None
                nearby_buildings[unit.building_id] = outline is None or search.intersects(outline)
            if not external or nearby_buildings[unit.building_id]:
                missing += 1
            continue
        conflict = intersect_volumes(proposed, other)
        if conflict:
            registered_volume = volume_of(other)
            duplicate = (
                isclose(conflict['volume'], proposed_volume, rel_tol=1e-9)
                and isclose(conflict['volume'], registered_volume, rel_tol=1e-9)
            )
            conflict.update(kind='Duplicate volume' if duplicate else 'Exclusive volume overlap',
                            rule='Exclusive registered volumes must be disjoint.',
                            severity='Blocking', unit=unit.ulpin_3d, parcel=unit.building.parcel.ulpin_2d,
                            cross_parcel=external, other_sections=[band.as_dict() for band in other],
                            other_volume=registered_volume)
            conflicts.append(conflict)
    previous_sections = []
    if application.previous_id:
        previous = application.previous
        old_origin = previous.passport.get('lower', origin + previous.lower) - previous.lower
        previous_sections = [band.as_dict() for band in build_volume(
            previous.footprint, previous.lower, previous.upper, project, old_origin,
        )]
    polygons = polygon_parts(ring)
    return {'ring': polygons[0][0], 'polygons': polygons, 'bottom': lower, 'top': upper, 'area': footprint_area,
            'sections': [band.as_dict() for band in proposed], 'volume': proposed_volume, 'setback': setback,
            'conflicts': conflicts, 'missing': missing, 'previous_sections': previous_sections}


def digest(snapshot):
    return hashlib.sha256(json.dumps(snapshot, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


@transaction.atomic
def review(application, user, approve, note):
    # Registry and workspace writes share a lock because overlaps can cross parcel boundaries.
    reserve_parcel_writes()
    LandParcel.objects.filter(pk=application.building.parcel_id).update(
        total_area_sqm=F('total_area_sqm')
    )
    application.refresh_from_db()
    if application.state != RegistrationApplication.State.PENDING:
        raise ValidationError('This application has already been reviewed.')
    application.reviewed_by = user
    application.reviewed_at = timezone.now()
    application.review_note = note
    try:
        evidence = inspect(application)
    except ValidationError as error:
        if approve:
            raise
        application.review_snapshot = {'error': error.messages[0]}
    else:
        application.review_snapshot = {'evidence': evidence}
    if approve:
        if evidence['conflicts'] or evidence['missing']:
            raise ValidationError('Resolve overlaps and missing legacy footprints before approval.')
        building = application.building
        previous = application.previous
        if previous and (previous.unit.superseded_by_id or previous.amendments.filter(
            state=RegistrationApplication.State.APPROVED
        ).exists()):
            raise ValidationError('A newer property version was already approved. Start from the latest version.')
        if previous and previous.spatial_interests.filter(revoked_at__isnull=True).exists():
            raise ValidationError('Resolve active spatial interests before changing the registered property.')
        if building.units.filter(superseded_by__isnull=True, unit_number__iexact=application.unit_number).exclude(
            pk=previous.unit_id if previous else None
        ).exists():
            raise ValidationError('This building already contains a unit with that number.')
        identifier = generate_3d_ulpin(
            building.parcel.ulpin_2d, application.floor_number, 'R' + application.reference.hex[:5],
            application.lower, application.upper, application.unit_type, signed_elevation=True,
        )
        if VerticalPropertyUnit.objects.filter(ulpin_3d=identifier).exists():
            raise ValidationError('The generated identifier is already in use. Submit a new application.')
        fields = dict(
            building=building, ulpin_3d=identifier, unit_number=application.unit_number,
            floor_number=application.floor_number, floor_name=f'Floor {application.floor_number}',
            strata_type=determine_strata_code(application.floor_number, application.unit_type),
            unit_type=application.unit_type, z_min_meters=application.lower, z_max_meters=application.upper,
            z_min_msl=evidence['bottom'], z_max_msl=evidence['top'],
            carpet_area_sqm=evidence['area'], built_up_area_sqm=evidence['area'],
            volume_cubic_meters=evidence['volume'],
            unit_footprint_geojson=json.dumps(application.footprint),
        )
        if previous:
            unit = previous.unit
            for field, value in fields.items():
                setattr(unit, field, value)
            unit.save()
        else:
            unit = VerticalPropertyUnit.objects.create(**fields)
        application.unit = unit
        application.state = RegistrationApplication.State.APPROVED
        application.passport = {
            'reference': str(application.reference), 'identifier': identifier, 'version': previous.passport.get('version', 1) + 1 if previous else 1,
            'building': building.name, 'parcel': building.parcel.ulpin_2d, 'unit': unit.unit_number,
            'classification': unit.get_unit_type_display(), 'footprint': application.footprint,
            'horizontal_crs': 'EPSG:4326', 'vertical_datum': 'Recorded mean sea level',
            'lower': unit.z_min_msl, 'upper': unit.z_max_msl,
            'area': round(evidence['area'], 3), 'volume': round(unit.volume_cubic_meters, 3),
            'submitted_at': application.submitted_at.isoformat(),
            'approved_at': application.reviewed_at.isoformat(),
        }
        application.passport_digest = digest(application.passport)
    else:
        application.state = RegistrationApplication.State.REJECTED
    application.save()


@transaction.atomic
def revoke_passport(application, user, reason):
    reserve_parcel_writes()
    LandParcel.objects.filter(pk=application.building.parcel_id).update(total_area_sqm=F('total_area_sqm'))
    updated = RegistrationApplication.objects.filter(
        pk=application.pk, state=RegistrationApplication.State.APPROVED, passport_revoked_at__isnull=True,
        unit__superseded_by__isnull=True,
    ).update(
        passport_revoked_at=timezone.now(), passport_revoked_by=user, passport_revocation_reason=reason,
    )
    if not updated:
        raise ValidationError('Only an approved, active passport can be revoked.')
