import json

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from .geometry import overlap, project_ring
from .models import BuildingStructure, CadastralZone, LandParcel, RegistrationApplication


def rectangle(x, y, width, depth):
    return [(x, y), (x + width, y), (x + width, y + depth), (x, y + depth)]


class GeometryTests(SimpleTestCase):
    def test_volume_requires_horizontal_and_vertical_intersection(self):
        ring = rectangle(0, 0, 4, 4)
        adjacent = rectangle(4, 0, 2, 4)
        overlapping = rectangle(2, 0, 4, 4)
        self.assertIsNone(overlap(ring, -3, 0, adjacent, -3, 0))
        self.assertIsNone(overlap(ring, -3, 0, overlapping, 0, 3))
        self.assertEqual(overlap(ring, -3, 0, overlapping, -2, 2)['volume'], 16)

    def test_overlapping_bounding_boxes_are_not_proof_of_intersection(self):
        lower = [(0, 0), (2, 0), (0, 2)]
        upper = [(1.5, 1.5), (3, 1.5), (1.5, 3)]
        self.assertIsNone(overlap(lower, 0, 3, upper, 0, 3))

    def test_invalid_ring(self):
        with self.assertRaises(ValidationError):
            project_ring([(0, 0), (0.001, 0.001), (0.001, 0), (0, 0.001)], 0, 0)


class RegistryWorkflowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model()
        cls.surveyor = users.objects.create_user(username='surveyor', is_staff=True)
        cls.other = users.objects.create_user(username='other', is_staff=True)
        cls.reviewer = users.objects.create_superuser(username='reviewer')
        boundary = json.dumps(rectangle(77, 28, 0.001, 0.001))
        parcel = LandParcel.objects.create(
            ulpin_2d='07DL0149021842', khasra_survey_no='TEST', zone=CadastralZone.objects.create(),
            address='Synthetic test parcel', total_area_sqm=10_000,
            centroid_lng=77.0005, centroid_lat=28.0005, boundary_geojson=boundary,
        )
        cls.building = BuildingStructure.objects.create(
            parcel=parcel, name='Synthetic test building', footprint_geojson=boundary,
        )

    def submit(self, number, footprint):
        self.client.force_login(self.surveyor)
        response = self.client.post(reverse('registry'), {
            'building': self.building.pk, 'unit_number': number, 'floor_number': -1,
            'unit_type': 'BASEMENT_PARKING', 'footprint': json.dumps(footprint),
            'lower': -6, 'upper': -1,
        })
        self.assertEqual(response.status_code, 302)
        return response.url

    def test_submit_approve_verify_and_reject_overlap(self):
        valid = self.submit('A', rectangle(77.0001, 28.0001, 0.0002, 0.0002))
        self.assertContains(self.client.get(valid), 'No overlap found')
        self.assertEqual(self.client.post(valid, {'action': 'approve'}).status_code, 403)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(valid).status_code, 403)

        self.client.force_login(self.reviewer)
        self.assertEqual(self.client.post(valid, {'action': 'approve'}).status_code, 302)
        application = RegistrationApplication.objects.get(unit_number='A')
        self.assertEqual(application.state, RegistrationApplication.State.APPROVED)
        self.assertIsNotNone(application.unit.unit_footprint_geojson)
        self.assertEqual(application.unit.z_min_msl, self.building.ground_elevation_msl - 6)
        self.assertContains(self.client.get(valid), 'Registration history')
        self.client.logout()
        passport = reverse('property_passport', args=[application.reference])
        self.assertContains(self.client.get(passport), 'Record integrity verified')
        self.assertNotContains(self.client.get(passport), 'surveyor')

        conflict = self.submit('B', rectangle(77.0002, 28.0002, 0.0002, 0.0002))
        self.assertContains(self.client.get(conflict), 'm³ in volume')
        self.client.force_login(self.reviewer)
        self.assertContains(self.client.post(conflict, {'action': 'approve'}), 'Resolve overlaps')
        self.assertEqual(self.client.post(conflict, {'action': 'reject', 'note': 'Overlapping volume'}).status_code, 302)
        rejected = RegistrationApplication.objects.get(unit_number='B')
        self.assertEqual(rejected.state, RegistrationApplication.State.REJECTED)
        self.assertIsNone(rejected.unit)
        self.assertEqual(self.client.get(reverse('property_passport', args=[rejected.reference])).status_code, 404)

    def test_passport_detects_changed_snapshot(self):
        path = self.submit('A', rectangle(77.0001, 28.0001, 0.0002, 0.0002))
        self.client.force_login(self.reviewer)
        self.client.post(path, {'action': 'approve'})
        application = RegistrationApplication.objects.get(unit_number='A')
        application.passport['area'] = 1
        application.save(update_fields=['passport'])
        response = self.client.get(reverse('property_passport', args=[application.reference]))
        self.assertContains(response, 'failed its integrity check')

    def test_builder_saves_surveyed_boundary_and_starts_empty_registry(self):
        self.client.force_login(self.surveyor)
        boundary = rectangle(77.0001, 28.0001, 0.0002, 0.0002)
        response = self.client.post(reverse('parcel_builder'), {
            'zone_id': self.building.parcel.zone_id, 'khasra_survey_no': 'TEST-BUILDER',
            'address': 'Synthetic surveyed parcel', 'lat': 28.0002, 'lng': 77.0002,
            'building_name': 'Surveyed building', 'units_per_floor': 0,
            'parcel_boundary': json.dumps(boundary), 'ground_elevation_msl': 0,
        })
        self.assertRedirects(response, reverse('registry'))
        building = BuildingStructure.objects.get(name='Surveyed building')
        self.assertEqual(building.footprint_coords, [list(vertex) for vertex in boundary])
        self.assertEqual(building.ground_elevation_msl, 0)
        self.assertFalse(building.units.exists())
