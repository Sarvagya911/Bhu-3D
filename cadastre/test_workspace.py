from django.contrib.auth import get_user_model
from django.test import Client, SimpleTestCase, TestCase
from django.urls import reverse

from .models import CadastralZone, LandParcel


def rectangle(lng, lat, width=0.001, height=0.001):
    return [[lng, lat], [lng + width, lat], [lng + width, lat + height], [lng, lat + height]]


class WorkspaceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.editor = get_user_model().objects.create_superuser(username='workspace-editor')
        cls.zone = CadastralZone.objects.create()

    def post(self, url, payload):
        return self.client.post(url, payload, content_type='application/json')

    def create_parcel(self, boundary=None, survey='S-1'):
        return self.post(reverse('workspace_new_parcel'), {
            'zone': self.zone.pk, 'name': 'Workspace parcel', 'survey': survey,
            'ring': boundary or rectangle(77, 28),
        })

    def test_csv_intake_round_trip_and_multiple_parcel_selection(self):
        import csv
        from io import StringIO

        url = reverse('workspace_import_csv')
        self.assertEqual(self.client.post(url, b'', content_type='text/csv').status_code, 403)
        self.client.force_login(self.editor)
        self.assertEqual(self.create_parcel().status_code, 201)
        parcel = LandParcel.objects.get()
        exported = self.client.get(reverse('export_parcel_csv', args=[parcel.pk]))
        response = self.client.post(url, exported.content, content_type='text/csv')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['geometry']['type'], 'Polygon')

        buffer = StringIO()
        writer = csv.writer(buffer)
        writer.writerow(('kind', 'identifier', 'horizontal_crs', 'footprint_wkt'))
        wkt = 'POLYGON ((77 28, 77.002 28, 77.002 28.002, 77 28.002, 77 28), (77.0005 28.0005, 77.001 28.0005, 77.001 28.001, 77.0005 28.0005))'
        writer.writerow(('parcel', 'FIRST', 'EPSG:4326', wkt))
        writer.writerow(('parcel', 'SECOND', 'EPSG:32643', wkt))
        payload = buffer.getvalue()
        self.assertEqual(self.client.post(url, payload, content_type='text/csv').status_code, 400)
        selected = self.client.post(url + '?identifier=FIRST', payload, content_type='text/csv')
        self.assertEqual(len(selected.json()['geometry']['coordinates']), 2)
        self.assertContains(self.client.post(url + '?identifier=SECOND', payload, content_type='text/csv'),
                            'must declare EPSG:4326', status_code=400)
        self.assertEqual(self.client.post(url, 'x' * 100001, content_type='text/csv').status_code, 413)
        self.assertEqual(LandParcel.objects.count(), 1)

    def test_parcel_revisions_overlap_and_invalid_geometry(self):
        payload = {'zone': self.zone.pk, 'name': 'Workspace parcel', 'survey': 'S-1', 'ring': rectangle(77, 28)}
        url = reverse('workspace_new_parcel')
        self.assertEqual(self.post(url, payload).status_code, 403)
        protected = Client(enforce_csrf_checks=True)
        protected.force_login(self.editor)
        self.assertEqual(protected.post(url, payload, content_type='application/json').status_code, 403)
        self.client.force_login(self.editor)
        result = self.create_parcel()
        self.assertEqual(result.status_code, 201)
        first = result.json()
        self.assertEqual(first['version'], 1)
        self.assertAlmostEqual(first['area'], 10897, delta=100)
        self.assertAlmostEqual(first['history'][0]['perimeter'], 418, delta=10)
        self.assertEqual(self.create_parcel(rectangle(77.0005, 28), 'S-2').status_code, 400)
        self.assertEqual(self.create_parcel(rectangle(77.001, 28), 'S-2').status_code, 201)
        editing = reverse('workspace_parcel', args=[first['id']])
        crossed = [payload['ring'][i] for i in [0, 2, 1, 3]]
        self.assertEqual(self.post(editing, {'ring': crossed, 'version': 1}).status_code, 400)
        edited = self.post(editing, {'ring': rectangle(77, 28, 0.0008), 'version': 1})
        self.assertEqual(edited.status_code, 200)
        self.assertEqual(self.post(editing, {'ring': payload['ring'], 'version': 1}).status_code, 400)
        self.client.logout()
        current = self.client.get(editing).json()
        self.assertEqual(current['version'], 2)
        self.assertEqual(current['history'][0]['ring'], first['ring'])
        self.assertLess(current['area'], first['area'])
        self.assertContains(self.client.get(reverse('workspace')), 'Geographic viewport')

    def test_multiple_buildings_with_storey_schedules_and_history(self):
        self.client.force_login(self.editor)
        parcel = self.create_parcel().json()
        url = parcel['building_url']
        payload = {'name': 'Tower A', 'ring': rectangle(77.0001, 28.0001, 0.0003, 0.0004),
                   'ground': 215, 'floor_heights': [3.2, 4.1], 'basement_heights': [2.8]}
        response = self.post(url, payload)
        self.assertEqual(response.status_code, 200)
        first = response.json()
        building = first['features'][0]['properties']['id']
        self.assertAlmostEqual(first['features'][0]['properties']['top'], 7.3)
        self.assertEqual(self.post(url, {**payload, 'name': 'Overlap'}).status_code, 400)
        other = {**payload, 'name': 'Tower B', 'ring': rectangle(77.0006, 28.0001, 0.0003, 0.0004)}
        self.assertEqual(self.post(url, other).status_code, 200)
        edit = self.post(url, {**payload, 'building': building, 'version': 1, 'floor_heights': [3.2, 4.5]})
        self.assertEqual(edit.status_code, 200)
        history = edit.json()['building_history'][str(building)]
        self.assertEqual([version['floor_heights'] for version in history], [[3.2, 4.1], [3.2, 4.5]])
        parcel_url = reverse('workspace_parcel', args=[parcel['id']])
        self.assertEqual(self.post(parcel_url, {'ring': payload['ring'], 'version': 1}).status_code, 400)
        self.assertEqual(LandParcel.objects.get(pk=parcel['id']).buildings.count(), 2)


class SpatialValidationLabelsTests(SimpleTestCase):
    def test_analytic_prism_cases(self):
        from .geometry import overlap

        square = rectangle(0, 0, 4, 4)
        triangle = [[1, 1], [3, 1], [1, 3]]
        # Volumes below are derived from rectangle or triangle area times shared height.
        cases = [
            ('adjacent', square, 0, 4, rectangle(4, 0, 2, 4), 0, 4, 0),
            ('vertical boundary', square, 0, 4, square, 4, 8, 0),
            ('vertical separation', square, 0, 4, square, 5, 7, 0),
            ('basement', square, -5, -2, rectangle(2, 0, 4, 4), -4, -1, 16),
            ('containment', square, 0, 4, triangle, 1, 2, 2),
            ('irregular clip', square, 0, 4, [[3, 1], [5, 1], [3, 3]], 0, 1, 1.5),
            ('submillimetre vertical noise', square, 0, 4, square, 3.9995, 6, 0),
            ('positive thin interval', square, 0, 4, square, 3.998, 6, 0.032),
            ('second simultaneous overlap', square, 0, 4, rectangle(0, 0, 1, 3), 2, 8, 6),
        ]
        for name, left, bottom, top, right, low, high, expected in cases:
            with self.subTest(case=name):
                hit = overlap(left, bottom, top, right, low, high)
                self.assertAlmostEqual(hit['volume'] if hit else 0, expected, places=7)

    def test_invalid_hole_and_overlapping_multipolygon_are_rejected(self):
        from django.core.exceptions import ValidationError

        from .geometry import geographic_geometry

        outer = rectangle(77, 28)
        outside = rectangle(77.002, 28)
        intersecting = rectangle(77.0005, 28)
        for geometry in [
            {'type': 'Polygon', 'coordinates': [outer, outside]},
            {'type': 'MultiPolygon', 'coordinates': [[outer], [intersecting]]},
        ]:
            with self.subTest(geometry=geometry), self.assertRaises(ValidationError):
                geographic_geometry(geometry)
