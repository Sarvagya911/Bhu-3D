import json

from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_safe

from .geometry import project_ring
from .models import LandParcel


@require_safe
def export_parcel(request, parcel_id):
    parcel = get_object_or_404(LandParcel.objects.prefetch_related('buildings__units'), pk=parcel_id)
    features = []
    skipped = 0

    def append(kind, key, coordinates, properties):
        nonlocal skipped
        try:
            project_ring(coordinates, parcel.centroid_lng, parcel.centroid_lat)
        except ValidationError:
            skipped += 1
            return
        ring = coordinates[:-1] if coordinates[0] == coordinates[-1] else coordinates[:]
        # GeoJSON exterior rings run counterclockwise and are explicitly closed.
        lng, lat = ring[0]
        local_ring = [(x - lng, y - lat) for x, y in ring]
        if sum(a[0] * b[1] - a[1] * b[0] for a, b in zip(local_ring, local_ring[1:] + local_ring[:1])) < 0:
            ring.reverse()
        features.append({
            'type': 'Feature', 'id': f'{kind}-{key}',
            'geometry': {'type': 'Polygon', 'coordinates': [ring + ring[:1]]},
            'properties': {'kind': kind, **properties},
        })

    append('parcel', parcel.pk, parcel.boundary_coords, {'identifier': parcel.ulpin_2d})
    for building in parcel.buildings.all():
        append('building', building.pk, building.footprint_coords, {'name': building.name})
        for unit in building.units.all():
            try:
                ring = json.loads(unit.unit_footprint_geojson or 'null')
            except ValueError:
                ring = None
            append('unit', unit.pk, ring, {
                'identifier': unit.ulpin_3d,
                'lower_msl_m': unit.z_min_msl,
                'upper_msl_m': unit.z_max_msl,
            })

    response = JsonResponse(
        {'type': 'FeatureCollection', 'features': features, 'skipped_geometries': skipped},
        content_type='application/geo+json',
    )
    response['Content-Disposition'] = f'attachment; filename="parcel-{parcel.pk}.geojson"'
    return response
