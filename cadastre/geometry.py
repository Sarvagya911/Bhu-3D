"""Parcel-local geometry for convex WGS84 footprints and vertical prisms."""

from math import cos, dist, isfinite, radians

from django.core.exceptions import ValidationError


METRES_PER_DEGREE = 111_195.08
EDGE_TOLERANCE = 1e-7
AREA_TOLERANCE = 0.0001
HEIGHT_TOLERANCE = 0.001


def cross(a, b, point):
    return (b[0] - a[0]) * (point[1] - a[1]) - (b[1] - a[1]) * (point[0] - a[0])


def edges(polygon):
    return zip(polygon, polygon[1:] + polygon[:1])


def area(polygon):
    return abs(sum(a[0] * b[1] - a[1] * b[0] for a, b in edges(polygon))) / 2


def project_ring(ring, longitude, latitude):
    if not (-180 <= longitude <= 180 and -90 < latitude < 90):
        raise ValidationError('The parcel centroid is outside the supported WGS84 range.')
    if not isinstance(ring, list) or not 3 <= len(ring) <= 129:
        raise ValidationError('Supply a footprint with 3 to 128 vertices.')
    points = []
    x_scale = METRES_PER_DEGREE * cos(radians(latitude))
    for vertex in ring:
        if not isinstance(vertex, (list, tuple)) or len(vertex) != 2:
            raise ValidationError('Each vertex must contain longitude and latitude.')
        lng, lat = vertex
        if not all(type(coord) in (int, float) for coord in vertex):
            raise ValidationError('Coordinates must be numbers.')
        if not (-180 <= lng <= 180 and -90 <= lat <= 90):
            raise ValidationError('Coordinates are outside WGS84 bounds.')
        point = ((lng - longitude) * x_scale, (lat - latitude) * METRES_PER_DEGREE)
        if dist(point, (0, 0)) > 2_000:
            raise ValidationError('Footprints must be within two kilometres of the parcel centroid.')
        points.append(point)
    if points[0] == points[-1]:
        points.pop()
    if len(points) > 128:
        raise ValidationError('Supply a footprint with 3 to 128 vertices.')
    if len(points) < 3 or len(set(points)) != len(points) or area(points) <= AREA_TOLERANCE:
        raise ValidationError('The footprint must have distinct vertices and positive area.')
    if cross(points[-1], points[0], points[1]) < 0:
        points.reverse()
    # A simple counterclockwise convex ring places every other vertex to the left of each edge.
    if any(cross(a, b, p) <= EDGE_TOLERANCE for a, b in edges(points)
           for p in points if p != a and p != b):
        raise ValidationError('Use a convex footprint with ordered vertices and no collinear edges.')
    return points


def intersection(subject, boundary):
    """Clip a convex ring against each directed edge of a convex boundary."""
    for a, b in edges(boundary):
        if not subject:
            break
        clipped = []
        for start, end in edges(subject):
            start_side = cross(a, b, start)
            end_side = cross(a, b, end)
            if (start_side >= 0) != (end_side >= 0):
                fraction = start_side / (start_side - end_side)
                clipped.append(tuple(x + fraction * (y - x) for x, y in zip(start, end)))
            if end_side >= 0:
                clipped.append(end)
        subject = clipped
    return subject


def overlap(footprint, lower, upper, other, other_lower, other_upper):
    bottom, top = max(lower, other_lower), min(upper, other_upper)
    if top - bottom <= HEIGHT_TOLERANCE:
        return None
    ring = intersection(footprint, other)
    intersection_area = area(ring)
    if intersection_area <= AREA_TOLERANCE:
        return None
    return {
        'footprint': ring, 'bottom': bottom, 'top': top,
        'area': intersection_area, 'volume': intersection_area * (top - bottom),
    }


def validate_bounds(lower, upper):
    if not all(isfinite(value) for value in (lower, upper)) or upper - lower <= HEIGHT_TOLERANCE:
        raise ValidationError('The upper elevation must exceed the lower elevation by over 1 mm.')
