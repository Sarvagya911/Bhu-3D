"""Polygon topology in GEOS and parcel-local WGS84 metric projections."""

from functools import lru_cache
from math import isfinite

from django.core.exceptions import ValidationError
from pyproj import CRS, Transformer
from shapely import is_valid_reason, orient_polygons
from shapely.geometry import MultiPolygon, Polygon
from shapely.ops import transform

AREA_TOLERANCE = 0.0001
HEIGHT_TOLERANCE = 0.001


def geographic_geometry(value):
    """Parse legacy rings and two-dimensional GeoJSON surface geometries."""
    if isinstance(value, list):
        parts = [[value]]
    elif isinstance(value, dict) and value.get('type') == 'Polygon':
        parts = [value.get('coordinates')]
    elif isinstance(value, dict) and value.get('type') == 'MultiPolygon':
        parts = value.get('coordinates')
    else:
        raise ValidationError('Supply a coordinate ring or a GeoJSON Polygon or MultiPolygon.')
    if not isinstance(parts, list) or not 1 <= len(parts) <= 32:
        raise ValidationError('Supply between 1 and 32 polygon components.')
    polygons = []
    vertex_count = 0
    for rings in parts:
        if not isinstance(rings, list) or not 1 <= len(rings) <= 32:
            raise ValidationError('Each polygon needs an exterior ring and can contain up to 31 holes.')
        for ring in rings:
            if not isinstance(ring, list) or not 3 <= len(ring) <= 4097:
                raise ValidationError('Each ring needs at least three vertices.')
            vertex_count += len(ring)
            if vertex_count > 4096 or not all(
                isinstance(p, (list, tuple)) and len(p) == 2
                and all(type(v) in (int, float) for v in p)
                and -180 <= p[0] <= 180 and -85 <= p[1] <= 85 for p in ring
            ):
                raise ValidationError('Use valid WGS84 coordinates and at most 4,096 vertices.')
            open_ring = ring[:-1] if ring[0] == ring[-1] else ring
            if len(open_ring) < 3 or len({tuple(p) for p in open_ring}) != len(open_ring):
                raise ValidationError('A ring must have at least three distinct vertices with no repeated points.')
        polygons.append(Polygon(rings[0], rings[1:]))
    geometry = polygons[0] if len(polygons) == 1 else MultiPolygon(polygons)
    west, _, east, _ = geometry.bounds
    if east - west > 180:
        raise ValidationError('Antimeridian-crossing footprints are unsupported.')
    if not geometry.is_valid:
        raise ValidationError(f'Invalid footprint topology: {is_valid_reason(geometry)}.')
    return orient_polygons(geometry)


@lru_cache(maxsize=128)
def metric_transform(longitude, latitude):
    local = CRS.from_proj4(f'+proj=aeqd +lat_0={latitude} +lon_0={longitude} +ellps=WGS84 +units=m +type=crs')
    return Transformer.from_crs('EPSG:4326', local, always_xy=True)


def project_geometry(value, longitude, latitude, *, extent=2000):
    if not (-180 <= longitude <= 180 and -85 <= latitude <= 85):
        raise ValidationError('The parcel centroid is outside the supported WGS84 range.')
    geometry = transform(metric_transform(longitude, latitude).transform, geographic_geometry(value))
    if not all(isfinite(coord) and abs(coord) <= extent for coord in geometry.bounds):
        raise ValidationError('The footprint must be within the supported local projection extent.')
    if not geometry.is_valid or geometry.area <= AREA_TOLERANCE:
        raise ValidationError('The projected footprint must have valid topology and positive area.')
    return geometry


def polygon_parts(geometry):
    """Return Three.js-compatible arrays of polygons, each with an exterior and holes."""
    if geometry.geom_type == 'Polygon' and not geometry.is_empty:
        return [[list(geometry.exterior.coords), *(list(ring.coords) for ring in geometry.interiors)]]
    if geometry.geom_type in {'MultiPolygon', 'GeometryCollection'}:
        return [polygon for part in geometry.geoms for polygon in polygon_parts(part)]
    return []


def geojson_geometry(value):
    geometry = geographic_geometry(value)

    def start_ring(ring):
        points = ring[:-1]
        start = min(range(len(points)), key=points.__getitem__)
        ordered = points[start:] + points[:start]
        return ordered + ordered[:1]

    parts = [[start_ring(ring) for ring in part] for part in polygon_parts(geometry)]
    return {'type': geometry.geom_type, 'coordinates': parts[0] if geometry.geom_type == 'Polygon' else parts}


def project_ring(ring, longitude, latitude):
    return list(project_geometry(ring, longitude, latitude).exterior.coords)[:-1]


def overlap(footprint, lower, upper, other, other_lower, other_upper):
    bottom, top = max(lower, other_lower), min(upper, other_upper)
    if top - bottom <= HEIGHT_TOLERANCE:
        return None
    if isinstance(footprint, (list, tuple)):
        footprint = Polygon(footprint)
    if isinstance(other, (list, tuple)):
        other = Polygon(other)
    if not footprint.intersects(other):
        return None
    geometry = footprint.intersection(other)
    if geometry.area <= AREA_TOLERANCE:
        return None
    polygons = polygon_parts(geometry)
    return {'footprint': polygons[0][0], 'polygons': polygons, 'bottom': bottom, 'top': top,
            'area': geometry.area, 'volume': geometry.area * (top - bottom)}


def validate_bounds(lower, upper):
    if not all(isfinite(value) for value in (lower, upper)) or upper - lower <= HEIGHT_TOLERANCE:
        raise ValidationError('The upper elevation must exceed the lower elevation by over 1 mm.')
