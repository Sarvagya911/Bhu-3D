import json
from io import BytesIO

from PIL import Image, ImageDraw
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from shapely.geometry import Polygon, box

from .floorplans import extract
from .models import BuildingStructure, CadastralZone, LandParcel, RegistrationApplication


def sample_plan():
    image = Image.new('L', (400, 300), 255)
    walls = ImageDraw.Draw(image)
    walls.rectangle((20, 20, 320, 220), outline=0, width=5)
    walls.line((170, 20, 170, 220), fill=0, width=5)
    walls.line((220, 220, 220, 275), fill=0, width=5)
    buffer = BytesIO()
    image.save(buffer, 'PNG')
    return SimpleUploadedFile('plan.png', buffer.getvalue(), content_type='image/png')


class FloorplanExtractionTests(SimpleTestCase):
    def test_closed_rooms_match_independently_labelled_boxes(self):
        result = extract(sample_plan())
        self.assertEqual((result['width'], result['height']), (400, 300))
        self.assertEqual(len(result['candidates']), 2)
        expected = [box(25, 25, 167, 215), box(173, 25, 315, 215)]
        for target in expected:
            iou = max(target.intersection(Polygon(candidate['points'])).area /
                      target.union(Polygon(candidate['points'])).area for candidate in result['candidates'])
            self.assertGreaterEqual(iou, .95)


class FloorplanWorkflowTests(TestCase):
    def setUp(self):
        self.url = reverse('floorplan')
        self.staff = get_user_model().objects.create_superuser(username='plan-reviewer')
        zone = CadastralZone.objects.create(state_code='07')
        bounds = [[77, 28], [77.001, 28], [77.001, 28.001], [77, 28.001]]
        parcel = LandParcel.objects.create(
            zone=zone, ulpin_2d='07FLOORPLAN001', khasra_survey_no='01', address='Synthetic plan',
            boundary_geojson=json.dumps(bounds), centroid_lng=77.0005, centroid_lat=28.0005,
            total_area_sqm=10000,
        )
        self.building = BuildingStructure.objects.create(
            parcel=parcel, name='Synthetic plan building', footprint_geojson=json.dumps(bounds),
            ground_elevation_msl=215, total_height_m=12,
        )

    def test_staff_places_confirmed_boundary_and_submits_for_review(self):
        self.assertEqual(self.client.get(self.url).status_code, 302)
        self.client.force_login(self.staff)
        response = self.client.post(self.url, {'image': sample_plan()})
        self.assertContains(response, 'plan-candidate-data')
        boundary = response.context['extraction']['candidates'][0]['points']
        payload = {'stage': 'place', 'boundary': json.dumps(boundary), 'building': self.building.pk,
                   'upload_token': response.context['upload_token'], 'pixel_a': '[20,20]', 'pixel_b': '[320,20]',
                   'longitude_a': 77.0002, 'latitude_a': 28.0007,
                   'longitude_b': 77.0006, 'latitude_b': 28.0007}
        self.assertEqual(self.client.post(self.url, payload).status_code, 200)
        self.assertFalse(RegistrationApplication.objects.exists())
        response = self.client.post(self.url, {**payload, 'confirmed': 'on'})
        self.assertEqual(response.status_code, 302)
        path = response.url
        draft = self.client.get(path).context['form'].initial
        self.assertEqual(draft['building'], self.building.pk)
        self.assertFalse(RegistrationApplication.objects.exists())
        result = self.client.post(path, {
            'building': self.building.pk, 'unit_number': 'Floor-plan suite', 'floor_number': 1,
            'unit_type': 'COMMERCIAL_OFFICE', 'footprint': json.dumps(draft['footprint']), 'lower': 0, 'upper': 3,
        })
        self.assertEqual(result.status_code, 302)
        application = RegistrationApplication.objects.get()
        self.assertEqual(application.state, RegistrationApplication.State.PENDING)
        self.assertEqual(self.client.post(result.url, {'action': 'approve'}).status_code, 302)
        application.refresh_from_db()
        self.assertEqual(application.state, RegistrationApplication.State.APPROVED)
        self.assertGreater(application.unit.volume_cubic_meters, 0)

    def test_unsupported_upload_is_rejected(self):
        self.client.force_login(self.staff)
        result = self.client.post(self.url, {
            'image': SimpleUploadedFile('pretend.png', b'<svg></svg>', content_type='image/png'),
        })
        self.assertContains(result, 'could not be decoded')
        self.assertNotIn('floorplan_upload', self.client.session)
