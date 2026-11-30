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


def sample_pdf():
    with Image.open(sample_plan()) as plan:
        blank = Image.new('RGB', plan.size, 'white')
        buffer = BytesIO()
        blank.save(buffer, 'PDF', save_all=True, append_images=[plan.convert('RGB')])
    return SimpleUploadedFile('two-pages.pdf', buffer.getvalue(), content_type='application/pdf')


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

    def test_pdf_page_selection_and_raster_preview(self):
        self.client.force_login(self.staff)
        first = self.client.post(self.url, {'image': sample_pdf()})
        self.assertContains(first, 'PDF page 1 of 2')
        self.assertEqual(first.context['extraction']['candidates'], [])
        second = self.client.post(self.url, {'image': sample_pdf(), 'page': 2})
        self.assertContains(second, 'PDF page 2 of 2')
        self.assertEqual(len(second.context['extraction']['candidates']), 2)
        self.assertLessEqual(max(second.context['extraction']['width'], second.context['extraction']['height']), 1400)
        self.assertTrue(second.context['extraction']['preview'].startswith('data:image/png;base64,'))
        invalid = self.client.post(self.url, {'image': sample_pdf(), 'page': 3})
        self.assertContains(invalid, 'Choose a PDF page between 1 and 2')
        self.assertNotIn('floorplan_upload', self.client.session)

    def test_corrupt_pdf_is_rejected(self):
        self.client.force_login(self.staff)
        response = self.client.post(self.url, {
            'image': SimpleUploadedFile('invalid.pdf', b'%PDF-1.7 broken', content_type='application/pdf'),
        })
        self.assertContains(response, 'The PDF could not be rendered')

    def test_unsupported_upload_is_rejected(self):
        self.client.force_login(self.staff)
        result = self.client.post(self.url, {
            'image': SimpleUploadedFile('pretend.png', b'<svg></svg>', content_type='image/png'),
        })
        self.assertContains(result, 'could not be decoded')
        self.assertNotIn('floorplan_upload', self.client.session)

    def test_stacks_reviewed_levels_into_composite_registry_draft(self):
        self.client.force_login(self.staff)
        for lower, upper, candidate in [(0, 3, 0), (3, 6, 1)]:
            upload = self.client.post(self.url, {'image': sample_pdf(), 'page': 2})
            boundary = upload.context['extraction']['candidates'][candidate]['points']
            payload = {'stage': 'place', 'destination': 'stack', 'boundary': json.dumps(boundary),
                       'building': self.building.pk, 'upload_token': upload.context['upload_token'],
                       'pixel_a': '[20,20]', 'pixel_b': '[320,20]',
                       'longitude_a': 77.0002, 'latitude_a': 28.0007,
                       'longitude_b': 77.0003, 'latitude_b': 28.0007, 'confirmed': 'on',
                       'lower': lower, 'upper': upper}
            if lower:
                self.assertContains(self.client.post(self.url, {**payload, 'lower': 2}), 'non-overlapping')
            else:
                self.assertContains(self.client.post(self.url, {**payload, 'lower': ''}), 'Enter lower and upper')
            self.assertRedirects(self.client.post(self.url, payload), self.url)
        self.assertFalse(RegistrationApplication.objects.exists())
        response = self.client.post(self.url, {'stage': 'open-stack'})
        initial = self.client.get(response.url).context['form'].initial
        self.assertEqual((initial['lower'], initial['upper']), (0, 6))
        components = initial['footprint']['components']
        self.assertEqual(len(components), 2)
        self.assertNotEqual(components[0]['footprint'], components[1]['footprint'])
        saved = self.client.post(response.url, {
            'building': self.building.pk, 'unit_number': 'Stacked suite', 'floor_number': 1,
            'unit_type': 'COMMERCIAL_OFFICE', 'footprint': json.dumps(initial['footprint']), 'lower': 0, 'upper': 6,
        })
        self.assertEqual(saved.status_code, 302)
        self.assertNotIn('floorplan_stack', self.client.session)
        self.assertEqual(self.client.post(saved.url, {'action': 'approve'}).status_code, 302)
        self.assertEqual(RegistrationApplication.objects.get().passport['footprint'], initial['footprint'])

    def test_replace_and_remove_levels_invalidate_older_registry_prefills(self):
        self.client.force_login(self.staff)
        original = [
            {'lower': 0, 'upper': 3, 'footprint': [[77, 28], [77.0001, 28], [77.0001, 28.0001]]},
            {'lower': 3, 'upper': 6, 'footprint': [[77, 28], [77.0002, 28], [77.0002, 28.0002]]},
        ]
        session = self.client.session
        session['floorplan_stack'] = {'building': self.building.pk, 'building_name': self.building.name,
                                      'version': 'first', 'components': original}
        session.save()
        old_draft = self.client.post(self.url, {'stage': 'open-stack'}).url
        upload = self.client.post(self.url, {'image': sample_pdf(), 'page': 2})
        self.assertContains(upload, 'Replace 0 to 3 m')
        payload = {
            'stage': 'place', 'destination': 'stack', 'replace_level': '0', 'stack_version': 'first',
            'building': self.building.pk, 'upload_token': upload.context['upload_token'],
            'boundary': json.dumps(upload.context['extraction']['candidates'][0]['points']),
            'pixel_a': '[20,20]', 'pixel_b': '[320,20]',
            'longitude_a': 77.0002, 'latitude_a': 28.0007,
            'longitude_b': 77.0003, 'latitude_b': 28.0007, 'confirmed': 'on',
            'lower': 0, 'upper': 3,
        }
        self.assertContains(self.client.post(self.url, {**payload, 'upper': 4}), 'non-overlapping')
        self.assertEqual(self.client.session['floorplan_stack']['components'], original)
        self.assertRedirects(self.client.post(self.url, payload), self.url)
        stack = self.client.session['floorplan_stack']
        self.assertNotEqual(stack['components'][0]['footprint'], original[0]['footprint'])
        self.assertEqual(stack['components'][1], original[1])
        self.assertEqual(self.client.get(old_draft).status_code, 409)
        self.assertEqual(self.client.post(old_draft, {'preview': '1'}).status_code, 409)

        new_draft = self.client.post(self.url, {'stage': 'open-stack'}).url
        remove = {'stage': 'remove-level', 'level': '1'}
        stale = self.client.post(self.url, {**remove, 'stack_version': 'first'})
        self.assertContains(stale, 'stack changed')
        self.assertRedirects(self.client.post(self.url, {**remove, 'stack_version': stack['version']}), self.url)
        self.assertEqual(self.client.get(new_draft).status_code, 409)
        draft = self.client.post(self.url, {'stage': 'open-stack'}).url
        initial = self.client.get(draft).context['form'].initial
        self.assertEqual((initial['lower'], initial['upper']), (0, 3))
        self.assertEqual(initial['footprint']['components'], stack['components'][:1])
