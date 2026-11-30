import csv
import json
from xml.etree import ElementTree as ET

from django.core.exceptions import ValidationError
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404
from shapely.geometry import shape
from django.views.decorators.http import require_safe

from .geometry import geojson_geometry
from .models import LandParcel
from .volumes import horizontal_footprint, is_composite


def parcel_features(parcel):
    features = []
    skipped = 0

    def append(kind, key, coordinates, properties, elevation=None):
        nonlocal skipped
        try:
            geometry = (horizontal_footprint(coordinates, *elevation) if elevation else geojson_geometry(coordinates))
        except ValidationError:
            skipped += 1
            return
        features.append({
            'type': 'Feature', 'id': f'{kind}-{key}',
            'geometry': geometry,
            'properties': {'kind': kind, **properties},
        })

    append('parcel', parcel.pk, parcel.boundary_coords, {'identifier': parcel.ulpin_2d})
    for building in parcel.buildings.all():
        append('building', building.pk, building.footprint_coords, {'name': building.name})
        for unit in building.units.all():
            if unit.superseded_by_id:
                continue
            try:
                ring = json.loads(unit.unit_footprint_geojson or 'null')
            except ValueError:
                ring = None
            append('unit', unit.pk, ring, {
                'identifier': unit.ulpin_3d,
                'lower_msl_m': unit.z_min_msl,
                'upper_msl_m': unit.z_max_msl,
                **({'volume_components': ring['components']} if is_composite(ring) else {}),
            }, elevation=(unit.z_min_meters, unit.z_max_meters) if is_composite(ring) else None)

    return {'type': 'FeatureCollection', 'features': features, 'skipped_geometries': skipped}


@require_safe
def export_parcel(request, parcel_id):
    parcel = get_object_or_404(LandParcel.objects.prefetch_related('buildings__units'), pk=parcel_id)
    response = JsonResponse(parcel_features(parcel), content_type='application/geo+json')
    response['Content-Disposition'] = f'attachment; filename="parcel-{parcel.pk}.geojson"'
    return response


@require_safe
def export_parcel_kml(request, parcel_id):
    parcel = get_object_or_404(LandParcel.objects.prefetch_related('buildings__units'), pk=parcel_id)
    collection = parcel_features(parcel)
    root = ET.Element('kml', xmlns='http://www.opengis.net/kml/2.2')
    document = ET.SubElement(root, 'Document')
    ET.SubElement(document, 'name').text = parcel.ulpin_2d
    ET.SubElement(document, 'description').text = (
        f'Horizontal footprints. Skipped geometries: {collection["skipped_geometries"]}.'
    )
    for feature in collection['features']:
        properties = feature['properties']
        placemark = ET.SubElement(document, 'Placemark', id=feature['id'])
        ET.SubElement(placemark, 'name').text = properties.get('identifier') or properties.get('name')
        metadata = ET.SubElement(placemark, 'ExtendedData')
        for name in ('kind', 'lower_msl_m', 'upper_msl_m'):
            if properties.get(name) is not None:
                ET.SubElement(ET.SubElement(metadata, 'Data', name=name), 'value').text = str(properties[name])
        geometry = feature['geometry']
        parts = [geometry['coordinates']]
        parent = placemark
        if geometry['type'] == 'MultiPolygon':
            parts = geometry['coordinates']
            parent = ET.SubElement(placemark, 'MultiGeometry')
        for rings in parts:
            polygon = ET.SubElement(parent, 'Polygon')
            for index, ring in enumerate(rings):
                boundary = ET.SubElement(polygon, 'innerBoundaryIs' if index else 'outerBoundaryIs')
                linear_ring = ET.SubElement(boundary, 'LinearRing')
                ET.SubElement(linear_ring, 'coordinates').text = ' '.join(
                    f'{east},{north}' for east, north in ring
                )
    response = HttpResponse(ET.tostring(root, encoding='utf-8', xml_declaration=True),
                            content_type='application/vnd.google-earth.kml+xml')
    response['Content-Disposition'] = f'attachment; filename="parcel-{parcel.pk}.kml"'
    return response


@require_safe
def export_parcel_csv(request, parcel_id):
    parcel = get_object_or_404(LandParcel.objects.prefetch_related('buildings__units'), pk=parcel_id)
    collection = parcel_features(parcel)
    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = f'attachment; filename="parcel-{parcel.pk}.csv"'
    response['X-Skipped-Geometries'] = str(collection['skipped_geometries'])
    writer = csv.writer(response)
    writer.writerow(('kind', 'feature_id', 'identifier', 'name', 'lower_msl_m', 'upper_msl_m',
                     'horizontal_crs', 'footprint_wkt'))

    def spreadsheet_text(value):
        if value.lstrip().startswith(('=', '+', '-', '@')) or value.startswith(('\t', '\r', '\n')):
            return "'" + value
        return value

    for feature in collection['features']:
        properties = feature['properties']
        writer.writerow((
            properties['kind'], feature['id'], spreadsheet_text(properties.get('identifier', '')),
            spreadsheet_text(properties.get('name', '')), properties.get('lower_msl_m'),
            properties.get('upper_msl_m'), 'EPSG:4326', shape(feature['geometry']).wkt,
        ))
    return response
