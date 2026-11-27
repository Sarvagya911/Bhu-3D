import json

from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_safe

from .geometry import geojson_geometry
from .models import LandParcel
from .volumes import horizontal_footprint, is_composite


@require_safe
def export_parcel(request, parcel_id):
    parcel = get_object_or_404(LandParcel.objects.prefetch_related('buildings__units'), pk=parcel_id)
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

    response = JsonResponse(
        {'type': 'FeatureCollection', 'features': features, 'skipped_geometries': skipped},
        content_type='application/geo+json',
    )
    response['Content-Disposition'] = f'attachment; filename="parcel-{parcel.pk}.geojson"'
    return response
