from django.core.exceptions import ValidationError
from django.test import SimpleTestCase
from shapely.geometry import box

from .volumes import build_volume, intersect_volumes, volume_of


def composite(*components):
    return {'type': 'CompositeVolume', 'components': [
        {'lower': low, 'upper': high, 'footprint': surface} for low, high, surface in components
    ]}


class CompositeVolumeTests(SimpleTestCase):
    def test_union_and_intersection_without_double_counting(self):
        left = box(0, 0, 4, 4)
        right = box(2, 0, 6, 4)
        sections = build_volume(composite((-2, 2, left), (0, 4, right)), -2, 4, lambda value: value)
        self.assertEqual([band.surface.area for band in sections], [16, 24, 16])
        self.assertEqual(volume_of(sections), 112)
        probe = build_volume(box(3, 0, 5, 4), -1, 3, lambda value: value)
        clash = intersect_volumes(sections, probe)
        self.assertEqual(clash['volume'], 28)
        self.assertEqual([(band['bottom'], band['top']) for band in clash['sections']], [(-1, 0), (0, 2), (2, 3)])

    def test_void_and_vertical_contact_are_not_conflicts(self):
        courtyard = box(0, 0, 10, 10).difference(box(3, 3, 7, 7))
        raised = build_volume(composite((0, 3, courtyard), (3, 6, box(0, 0, 2, 2))),
                              0, 6, lambda value: value)
        for surface, low, high in [(box(4, 4, 6, 6), 0, 6), (box(7, 7, 9, 9), 3, 6)]:
            self.assertIsNone(intersect_volumes(raised, build_volume(surface, low, high, lambda value: value)))

    def test_invalid_envelope_is_rejected(self):
        with self.assertRaises(ValidationError):
            build_volume(composite((1, 3, box(0, 0, 2, 2))), 0, 3, lambda value: value)
