"""Finite unions of vertical polygon extrusions in a common metric CRS."""

from dataclasses import dataclass

from django.core.exceptions import ValidationError
from shapely import union_all

from .geometry import AREA_TOLERANCE, HEIGHT_TOLERANCE, geographic_geometry, polygon_parts, validate_bounds

MAX_COMPONENTS = 16


def is_composite(footprint):
    return isinstance(footprint, dict) and footprint.get('type') == 'CompositeVolume'


def component_inputs(footprint, lower, upper):
    validate_bounds(lower, upper)
    if not is_composite(footprint):
        return [(lower, upper, footprint)]
    components = footprint.get('components')
    if not isinstance(components, list) or not 1 <= len(components) <= MAX_COMPONENTS:
        raise ValidationError('Supply 1 to 16 volume components.')
    result = []
    for component in components:
        if not isinstance(component, dict):
            raise ValidationError('Supply a footprint, lower elevation and upper elevation for each component.')
        bottom, top = component.get('lower'), component.get('upper')
        if not all(type(value) in (int, float) and lower <= value <= upper for value in (bottom, top)):
            raise ValidationError('Component elevations must lie inside the property elevation range.')
        validate_bounds(bottom, top)
        result.append((bottom, top, component.get('footprint')))
    if min(item[0] for item in result) != lower or max(item[1] for item in result) != upper:
        raise ValidationError('The property limits must match the lowest and highest component elevations.')
    return result


@dataclass(frozen=True)
class Band:
    bottom: float
    top: float
    surface: object

    def as_dict(self):
        return {'bottom': self.bottom, 'top': self.top, 'polygons': polygon_parts(self.surface)}


def build_volume(footprint, lower, upper, project, origin=0):
    components = [(bottom + origin, top + origin, project(surface))
                  for bottom, top, surface in component_inputs(footprint, lower, upper)]
    if len(components) == 1:
        return [Band(*components[0])]
    elevations = sorted({value for bottom, top, _ in components for value in (bottom, top)})
    bands = []
    for bottom, top in zip(elevations, elevations[1:]):
        active = [surface for low, high, surface in components if low <= bottom and top <= high]
        if active:
            bands.append(Band(bottom, top, union_all(active)))
    return bands


def horizontal_footprint(footprint, lower, upper):
    return union_all([geographic_geometry(surface) for _, _, surface
                      in component_inputs(footprint, lower, upper)]).__geo_interface__


def volume_of(bands):
    return sum(band.surface.area * (band.top - band.bottom) for band in bands)


def intersect_volumes(first, second):
    intersections = []
    for left in first:
        for right in second:
            bottom, top = max(left.bottom, right.bottom), min(left.top, right.top)
            if top <= bottom or not left.surface.intersects(right.surface):
                continue
            surface = left.surface.intersection(right.surface)
            if surface.area > AREA_TOLERANCE:
                intersections.append(Band(bottom, top, surface))
    if sum(part.top - part.bottom for part in intersections) <= HEIGHT_TOLERANCE:
        return None
    return {
        'area': union_all([part.surface for part in intersections]).area,
        'volume': volume_of(intersections),
        'sections': [part.as_dict() for part in intersections],
    }
