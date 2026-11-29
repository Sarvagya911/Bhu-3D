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


class RegistryFixture(TestCase):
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


class RegistryWorkflowTests(RegistryFixture):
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
        self.assertEqual(application.review_snapshot['evidence']['conflicts'], [])
        self.assertNotIn('review_snapshot', application.passport)
        self.assertEqual(application.unit.z_min_msl, self.building.ground_elevation_msl - 6)
        self.assertContains(self.client.get(valid), 'Registration history')
        self.client.logout()
        passport = reverse('property_passport', args=[application.reference])
        public = self.client.get(passport)
        self.assertContains(public, 'Record integrity verified')
        self.assertContains(public, 'Registered 3D volume')
        self.assertEqual(public.context['preview']['sections'][0]['bottom'], application.passport['lower'])
        self.assertNotContains(self.client.get(passport), 'surveyor')

        conflict = self.submit('B', rectangle(77.0002, 28.0002, 0.0002, 0.0002))
        self.assertContains(self.client.get(conflict), 'Overlap volume</dt><dd>')
        self.client.force_login(self.reviewer)
        self.assertContains(self.client.post(conflict, {'action': 'approve'}), 'Resolve overlaps')
        self.assertEqual(self.client.post(conflict, {'action': 'reject', 'note': 'Overlapping volume'}).status_code, 302)
        rejected = RegistrationApplication.objects.get(unit_number='B')
        self.assertEqual(rejected.state, RegistrationApplication.State.REJECTED)
        self.assertIsNone(rejected.unit)
        recorded = rejected.review_snapshot['evidence']
        self.assertEqual(recorded['conflicts'][0]['unit'], application.unit.ulpin_3d)
        moved = rectangle(77.0007, 28.0007, .0001, .0001)
        application.unit.unit_footprint_geojson = json.dumps(moved)
        application.unit.save(update_fields=['unit_footprint_geojson'])
        from .registration import inspect
        self.assertFalse(inspect(rejected)['conflicts'])
        page = self.client.get(conflict)
        self.assertContains(page, 'Spatial findings recorded at review')
        self.assertEqual(page.context['evidence'], recorded)
        self.assertContains(self.client.post(conflict, {'action': 'reject', 'note': 'Second review'}),
                            'already been reviewed')
        rejected.refresh_from_db()
        self.assertEqual(rejected.review_snapshot['evidence'], recorded)
        self.assertEqual(self.client.get(reverse('property_passport', args=[rejected.reference])).status_code, 404)

    def test_supporting_documents_are_private_and_reviewable_once(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        from .test_floorplans import sample_pdf

        footprint = rectangle(77.0001, 28.0001, .0002, .0002)
        detail = self.submit('Evidence', footprint)
        application = RegistrationApplication.objects.get(unit_number='Evidence')
        url = reverse('registry_documents', args=[application.reference])
        filename = 'synthetic-survey.pdf'
        payload = sample_pdf().read()

        def upload(data):
            return self.client.post(url, {'action': 'upload',
                                          'document': SimpleUploadedFile(filename, data)})

        self.assertContains(upload(b'invalid'), 'Choose a PDF', status_code=400)
        self.assertEqual(upload(payload).status_code, 302)
        document = application.documents.get()
        download = reverse('registry_document_download', args=[application.reference, document.reference])
        response = self.client.get(download)
        self.assertEqual(b''.join(response.streaming_content), payload)
        self.assertIn('attachment', response.headers['Content-Disposition'])
        self.assertIn('no-store', response.headers['Cache-Control'])
        decision = {'action': 'REJECTED', 'document': document.reference, 'note': 'Missing survey date'}
        self.assertEqual(self.client.post(url, decision).status_code, 403)

        self.client.force_login(self.other)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.get(download).status_code, 403)
        self.client.force_login(self.reviewer)
        self.assertContains(self.client.post(url, {**decision, 'note': ''}), 'rejection reason', status_code=400)
        self.assertEqual(self.client.post(url, decision).status_code, 302)
        self.assertContains(self.client.post(url, {**decision, 'action': 'ACCEPTED'}),
                            'already been reviewed', status_code=400)
        document.refresh_from_db()
        self.assertEqual(document.reviewed_by, self.reviewer)
        self.assertEqual(document.state, 'REJECTED')
        self.assertEqual(self.client.post(detail, {'action': 'approve'}).status_code, 302)
        self.client.force_login(self.surveyor)
        self.assertContains(upload(payload), 'application is pending', status_code=400)
        self.client.logout()
        passport = self.client.get(reverse('property_passport', args=[application.reference]))
        self.assertNotContains(passport, filename)
        self.assertEqual(self.client.get(download).status_code, 302)

    def test_registry_analytics_scopes_monthly_counts_and_review_time(self):
        import csv
        from datetime import timedelta
        from io import StringIO

        from django.utils import timezone

        url = reverse('registry_analytics')
        self.assertEqual(self.client.get(url).status_code, 302)
        footprint = rectangle(77.0001, 28.0001, .0002, .0002)
        first = self.submit('First', footprint)
        self.submit('Second', footprint)
        second = RegistrationApplication.objects.get(unit_number='Second')
        second.submitted_by = self.other
        second.save(update_fields=['submitted_by'])
        self.client.force_login(self.reviewer)
        self.assertEqual(self.client.post(first, {'action': 'approve'}).status_code, 302)
        submitted = timezone.now() - timedelta(days=45)
        RegistrationApplication.objects.filter(unit_number='First').update(
            submitted_at=submitted, reviewed_at=submitted + timedelta(hours=24),
        )
        rows = self.client.get(url).context['rows']
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1]['average_hours'], 24)
        self.assertEqual(rows[0]['status'], 'Pending review')

        self.client.force_login(self.surveyor)
        self.assertEqual(self.client.get(url).context['rows'], rows[1:])
        csv_url = reverse('registry_analytics_csv')
        result = self.client.get(csv_url)
        self.assertIn('attachment', result.headers['Content-Disposition'])
        exported = list(csv.DictReader(StringIO(result.content.decode())))
        self.assertEqual(exported, [{
            'month': rows[1]['month'], 'status': 'Approved', 'count': '1', 'average_hours': '24.0',
        }])
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(url).context['rows'], rows[:1])

    def test_csv_export_uses_public_footprints_and_escapes_spreadsheet_formulas(self):
        import csv
        from io import StringIO

        from shapely import from_wkt

        self.building.name = '  =1+2'
        self.building.save(update_fields=['name'])
        path = self.submit('CSV fixture', rectangle(77.0001, 28.0001, .0002, .0002))
        self.client.force_login(self.reviewer)
        self.assertEqual(self.client.post(path, {'action': 'approve'}).status_code, 302)
        self.client.logout()
        url = reverse('export_parcel_csv', args=[self.building.parcel_id])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers['Content-Type'], 'text/csv; charset=utf-8')
        self.assertEqual(response.headers['X-Skipped-Geometries'], '0')
        rows = list(csv.DictReader(StringIO(response.content.decode())))
        self.assertEqual([row['kind'] for row in rows], ['parcel', 'building', 'unit'])
        self.assertEqual(rows[1]['name'], "'  =1+2")
        self.assertEqual(rows[2]['horizontal_crs'], 'EPSG:4326')
        self.assertTrue(from_wkt(rows[2]['footprint_wkt']).is_valid)
        self.assertNotContains(response, 'surveyor')

    def test_kml_export_preserves_multipart_and_holes(self):
        from xml.etree import ElementTree as ET

        def closed(x, y, width, height):
            ring = rectangle(x, y, width, height)
            return [*ring, ring[0]]

        parcel = self.building.parcel
        parcel.boundary_geojson = json.dumps({'type': 'MultiPolygon', 'coordinates': [
            [closed(77, 28, .0005, .0005), closed(77.0001, 28.0001, .0001, .0001)],
            [closed(77.0006, 28, .0003, .0003)],
        ]})
        parcel.save(update_fields=['boundary_geojson'])
        response = self.client.get(reverse('export_parcel_kml', args=[parcel.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers['Content-Type'], 'application/vnd.google-earth.kml+xml')
        root = ET.fromstring(response.content)
        ns = {'k': 'http://www.opengis.net/kml/2.2'}
        parcel_feature = root.find(f'.//k:Placemark[@id="parcel-{parcel.pk}"]', ns)
        self.assertEqual(len(parcel_feature.findall('.//k:MultiGeometry/k:Polygon', ns)), 2)
        self.assertIsNotNone(parcel_feature.find('.//k:innerBoundaryIs/k:LinearRing', ns))

    def test_rejection_retains_geometry_validation_failure(self):
        path = self.submit('Invalid at review', rectangle(77.0001, 28.0001, .0002, .0002))
        application = RegistrationApplication.objects.get(unit_number='Invalid at review')
        application.footprint = rectangle(77.0011, 28.0001, .0002, .0002)
        application.save(update_fields=['footprint'])
        self.client.force_login(self.reviewer)
        self.assertContains(self.client.post(path, {'action': 'approve'}), 'beyond the parcel boundary')
        application.refresh_from_db()
        self.assertIsNone(application.review_snapshot)
        self.assertEqual(self.client.post(path, {'action': 'reject', 'note': 'Boundary changed'}).status_code, 302)
        application.refresh_from_db()
        self.assertIn('beyond the parcel boundary', application.review_snapshot['error'])
        self.assertContains(self.client.get(path), 'Geometry could not be inspected at review')

    def test_concave_parcel_setback_is_checked_in_preview_and_at_approval(self):
        parcel = self.building.parcel
        parcel.boundary_geojson = json.dumps([
            [77, 28], [77.001, 28], [77.001, 28.0004],
            [77.0004, 28.0004], [77.0004, 28.001], [77, 28.001],
        ])
        parcel.save(update_fields=['boundary_geojson'])
        near_notch = rectangle(77.00030, 28.00053, .00007, .0001)
        near_path = self.submit('Near notch', near_notch)
        parcel.registry_setback_m = 10
        parcel.save(update_fields=['registry_setback_m'])
        payload = {
            'preview': '1', 'building': self.building.pk, 'unit_number': 'Draft', 'floor_number': 1,
            'unit_type': 'COMMERCIAL_OFFICE', 'footprint': json.dumps(near_notch), 'lower': 0, 'upper': 3,
        }
        result = self.client.post(reverse('registry'), payload)
        self.assertEqual(result.status_code, 400)
        self.assertIn('configured 10 m parcel setback', result.json()['error'])
        self.client.force_login(self.reviewer)
        self.assertContains(self.client.post(near_path, {'action': 'approve'}), 'configured 10 m parcel setback')
        self.assertIsNone(RegistrationApplication.objects.get(unit_number='Near notch').review_snapshot)

        inside_path = self.submit('Inside', rectangle(77.00015, 28.00055, .00006, .0001))
        self.client.force_login(self.reviewer)
        self.assertEqual(self.client.post(inside_path, {'action': 'approve'}).status_code, 302)
        self.assertContains(self.client.get(inside_path), 'Parcel setback checked')
        parcel.registry_setback_m = 100
        parcel.save(update_fields=['registry_setback_m'])
        result = self.client.post(reverse('registry'), payload)
        self.assertEqual(result.status_code, 400)
        self.assertIn('leaves no buildable envelope', result.json()['error'])
        self.assertContains(self.client.get(inside_path), 'Parcel setback checked · 10')

    def test_public_pdf_uses_verified_snapshot_and_canonical_verification_link(self):
        import pypdfium2 as pdfium

        path = self.submit('Suite & Annex', rectangle(77.0001, 28.0001, .0002, .0002))
        self.client.force_login(self.reviewer)
        self.assertEqual(self.client.post(path, {'action': 'approve'}).status_code, 302)
        passport = RegistrationApplication.objects.get(unit_number='Suite & Annex')
        self.client.logout()
        url = reverse('passport_pdf', args=[passport.reference])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers['Content-Type'], 'application/pdf')
        self.assertIn('attachment', response.headers['Content-Disposition'])
        with pdfium.PdfDocument(response.content) as pdf:
            self.assertEqual(len(pdf), 1)
            text = pdf[0].get_textpage().get_text_range()
        self.assertIn('Suite & Annex', text)
        self.assertIn(reverse('property_passport', args=[passport.reference]), text)
        self.assertNotIn('surveyor', text)
        passport.passport_digest = 'tampered'
        passport.save(update_fields=['passport_digest'])
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_passport_detects_changed_snapshot(self):
        path = self.submit('A', rectangle(77.0001, 28.0001, 0.0002, 0.0002))
        self.client.force_login(self.reviewer)
        self.client.post(path, {'action': 'approve'})
        application = RegistrationApplication.objects.get(unit_number='A')
        application.passport['area'] = 1
        application.save(update_fields=['passport'])
        response = self.client.get(reverse('property_passport', args=[application.reference]))
        self.assertContains(response, 'failed its integrity check')
        self.assertNotContains(response, 'passport-geometry')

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

    def test_passport_revocation_preserves_audit_and_invalidates_qr_target(self):
        path = self.submit('A', rectangle(77.0001, 28.0001, 0.0002, 0.0002))
        self.client.force_login(self.reviewer)
        self.assertEqual(self.client.post(path, {'action': 'approve'}).status_code, 302)
        self.assertContains(self.client.post(path, {'action': 'revoke'}), 'Provide a reason')
        self.client.force_login(self.surveyor)
        self.assertEqual(self.client.post(path, {'action': 'revoke', 'note': 'Correction'}).status_code, 403)
        self.client.force_login(self.reviewer)
        self.assertEqual(self.client.post(path, {'action': 'revoke', 'note': 'Correction'}).status_code, 302)
        self.assertContains(self.client.post(path, {'action': 'revoke', 'note': 'Changed'}), 'Only an approved')
        application = RegistrationApplication.objects.get(unit_number='A')
        self.assertEqual(application.passport_revoked_by, self.reviewer)
        self.assertEqual(application.passport_revocation_reason, 'Correction')
        self.assertContains(self.client.get(path), 'Correction')
        self.client.logout()
        public = self.client.get(reverse('property_passport', args=[application.reference]))
        self.assertContains(public, 'This passport was revoked')
        self.assertNotContains(public, 'passport-geometry')
        self.assertNotContains(public, 'Record integrity verified')
        self.assertNotContains(public, 'Correction')
        self.assertIn('no-store', public['Cache-Control'])

    def test_batch_schedule_uses_real_checksums_and_allows_zero_basements(self):
        from .ulpin_engine import parse_3d_ulpin

        url = reverse('api_batch_schedule')
        params = {'parcel': self.building.parcel_id, 'floors': 2, 'basements': 0, 'units': 12, 'height': 3.2}
        self.assertEqual(self.client.get(url, params).status_code, 302)
        self.client.force_login(self.surveyor)
        response = self.client.get(url, params)
        self.assertEqual(response.status_code, 200)
        identifiers = [row[0] for row in response.json()['rows']]
        self.assertEqual(len(set(identifiers)), 24)
        self.assertTrue(all(parse_3d_ulpin(identifier)['valid'] for identifier in identifiers))
        tall = self.client.get(url, {**params, 'height': 51}).json()['rows']
        self.assertEqual(parse_3d_ulpin(tall[-1][0])['z_max_approx_m'], 102)
        basement = self.client.get(url, {**params, 'basements': 1}).json()['rows'][0]
        self.assertEqual(parse_3d_ulpin(basement[0])['z_min_approx_m'], -3.2)

    def test_geojson_download_includes_public_geometry_and_closes_rings(self):
        path = self.submit('A', list(reversed(rectangle(77.0001, 28.0001, 0.0002, 0.0002))))
        self.client.force_login(self.reviewer)
        self.assertEqual(self.client.post(path, {'action': 'approve'}).status_code, 302)
        self.client.logout()
        response = self.client.get(reverse('export_parcel_geojson', args=[self.building.parcel_id]))
        self.assertEqual(response['Content-Type'], 'application/geo+json')
        data = json.loads(response.content)
        self.assertEqual(data['skipped_geometries'], 0)
        self.assertEqual([item['properties']['kind'] for item in data['features']], ['parcel', 'building', 'unit'])
        ring = data['features'][-1]['geometry']['coordinates'][0]
        self.assertEqual(ring[0], ring[-1])
        self.assertGreater(ring[1][0], ring[0][0])
        self.assertNotContains(response, 'surveyor')

    def test_generator_preview_cannot_register_units_without_review(self):
        self.client.force_login(self.surveyor)
        response = self.client.post(reverse('ulpin_generator'), {
            'generate_single': '1', 'save_to_db': 'yes', 'parcel_id': self.building.parcel_id,
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(self.building.units.exists())
        response = self.client.post(reverse('api_generate_ulpin_3d'), [], content_type='application/json')
        self.assertEqual(response.status_code, 400)

    def test_approved_amendment_preserves_history_and_supersedes_passport(self):
        path = self.submit('A', rectangle(77.0001, 28.0001, 0.0002, 0.0002))
        self.client.force_login(self.reviewer)
        self.assertEqual(self.client.post(path, {'action': 'approve'}).status_code, 302)
        original = RegistrationApplication.objects.get(unit_number='A')
        amend_url = reverse('registry') + f'?amend={original.reference}'
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(amend_url).status_code, 403)
        self.client.force_login(self.surveyor)
        self.assertContains(self.client.get(amend_url), 'Amend A')
        response = self.client.post(amend_url, {
            'unit_number': 'A', 'floor_number': -1, 'unit_type': 'BASEMENT_PARKING',
            'footprint': json.dumps(rectangle(77.0001, 28.0001, 0.0003, 0.0002)), 'lower': -6, 'upper': -1,
        })
        self.assertEqual(response.status_code, 302)
        amendment_path = response.url
        self.assertContains(self.client.get(amendment_path), 'No overlap found')
        self.client.force_login(self.reviewer)
        self.assertEqual(self.client.post(amendment_path, {'action': 'approve'}).status_code, 302)
        amendment = original.amendments.get()
        self.assertEqual(amendment.unit_id, original.unit_id)
        self.assertEqual(amendment.passport['version'], 2)
        self.assertNotEqual(amendment.passport['footprint'], original.passport['footprint'])
        self.assertContains(self.client.get(amendment_path), 'Version 1')
        self.assertContains(self.client.get(amendment_path), 'Version 2')
        timeline = reverse('property_timeline', args=[amendment.reference])
        history = self.client.get(timeline)
        versions = history.context['versions']
        self.assertEqual(len(versions), 2)
        self.assertEqual(versions[0]['geometry']['bottom'], original.passport['lower'])
        self.assertNotEqual(versions[0]['geometry']['sections'], versions[1]['geometry']['sections'])
        self.assertEqual([event['label'] for event in history.context['events']].count('Approved'), 2)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(timeline).status_code, 404)
        self.client.logout()
        self.assertEqual(self.client.get(timeline).status_code, 302)
        self.assertContains(self.client.get(reverse('property_passport', args=[original.reference])), 'superseded')
        self.assertContains(self.client.get(reverse('property_passport', args=[amendment.reference])), 'Record integrity verified')

    def test_admin_records_ownership_history_without_public_disclosure(self):
        from django.contrib.admin import AdminSite
        from django.test import RequestFactory

        from .admin import PropertyOwnershipAdmin
        from .models import PropertyOwnership

        path = self.submit('A', rectangle(77.0001, 28.0001, 0.0002, 0.0002))
        self.client.force_login(self.reviewer)
        self.assertEqual(self.client.post(path, {'action': 'approve'}).status_code, 302)
        application = RegistrationApplication.objects.get(unit_number='A')
        admin = PropertyOwnershipAdmin(PropertyOwnership, AdminSite())
        request = RequestFactory().post('/admin/')
        request.user = self.reviewer
        owner = PropertyOwnership(unit=application.unit, owner_name='Synthetic owner', owner_type='JOINT',
                                  contact_email='synthetic@example.invalid', identity_masked='Demo only')
        admin.save_model(request, owner, None, False)
        owner.ownership_share_pct = 50
        admin.save_model(request, owner, None, True)
        joint = PropertyOwnership(unit=application.unit, owner_name='Second synthetic owner', owner_type='JOINT',
                                  ownership_share_pct=50)
        admin.save_model(request, joint, None, False)
        from .registration import inspect
        self.assertEqual(inspect(application)['conflicts'], [])
        admin.delete_model(request, owner)
        events = list(application.unit.ownership_events.values_list('action', flat=True))
        self.assertEqual(events, ['Removed', 'Added', 'Updated', 'Added'])
        self.assertContains(self.client.get(path), 'Ownership history')
        self.client.force_login(self.surveyor)
        self.assertNotContains(self.client.get(path), 'Synthetic owner')
        self.client.logout()
        public = self.client.get(reverse('property_passport', args=[application.reference]))
        self.assertNotContains(public, 'Synthetic owner')
        self.assertNotContains(public, 'synthetic@example.invalid')

    def test_polygon_holes_and_multipart_registration_round_trip(self):
        outer = rectangle(77.0001, 28.0001, 0.0004, 0.0004)
        hole = rectangle(77.0002, 28.0002, 0.0001, 0.0001)
        separate = rectangle(77.00065, 28.00065, 0.0001, 0.0001)
        geometry = {'type': 'MultiPolygon', 'coordinates': [
            [outer + outer[:1], hole + hole[:1]], [separate + separate[:1]],
        ]}
        first = self.submit('Multipart', geometry)
        self.client.force_login(self.reviewer)
        self.assertEqual(self.client.post(first, {'action': 'approve'}).status_code, 302)
        inside_hole = rectangle(77.00022, 28.00022, 0.00003, 0.00003)
        second = self.submit('Courtyard', inside_hole)
        self.assertContains(self.client.get(second), 'No overlap found')
        self.client.force_login(self.reviewer)
        self.assertEqual(self.client.post(second, {'action': 'approve'}).status_code, 302)
        third = self.submit('Overlap', rectangle(77.00012, 28.00012, 0.00004, 0.00004))
        self.assertContains(self.client.get(third), 'Overlap volume</dt><dd>')
        export = self.client.get(reverse('export_parcel_geojson', args=[self.building.parcel_id]))
        item = next(feature for feature in json.loads(export.content)['features']
                    if feature['geometry']['type'] == 'MultiPolygon')
        self.assertEqual([len(part) for part in item['geometry']['coordinates']], [2, 1])

    def test_concave_registration(self):
        footprint = [[77.0001, 28.0001], [77.0005, 28.0001], [77.0005, 28.0002],
                     [77.0002, 28.0002], [77.0002, 28.0005], [77.0001, 28.0005]]
        path = self.submit('L-shaped', footprint)
        self.client.force_login(self.reviewer)
        self.assertEqual(self.client.post(path, {'action': 'approve'}).status_code, 302)

    def test_composite_registration_passport_and_3d_export(self):
        from .test_volumes import composite

        lower = rectangle(77.0001, 28.0001, 0.0004, 0.0004)
        upper = rectangle(77.0001, 28.0001, 0.0002, 0.0002)
        shape = composite((-6, -3, lower), (-3, -1, upper))
        path = self.submit('Stepped', shape)
        self.client.force_login(self.reviewer)
        self.assertEqual(self.client.post(path, {'action': 'approve'}).status_code, 302)
        application = RegistrationApplication.objects.get(unit_number='Stepped')
        self.assertGreater(application.unit.volume_cubic_meters, 0)
        self.assertLess(application.unit.volume_cubic_meters, application.unit.built_up_area_sqm * 5)
        self.assertEqual(application.passport['footprint'], json.loads(json.dumps(shape)))
        public = self.client.get(reverse('property_passport', args=[application.reference]))
        sections = public.context['preview']['sections']
        self.assertEqual(len(sections), 2)
        self.assertEqual(sections[0]['bottom'], application.passport['lower'])
        self.assertEqual(sections[-1]['top'], application.passport['upper'])
        result = self.client.get(reverse('api_parcel_3d_data', args=[self.building.parcel_id]))
        unit = result.json()['buildings'][0]['units'][0]
        self.assertEqual([(part['bottom'], part['top']) for part in unit['sections_xy']], [(-6, -3), (-3, -1)])
        result = self.client.get(reverse('export_parcel_geojson', args=[self.building.parcel_id]))
        self.assertContains(result, 'volume_components')

    def test_3d_vertex_move_validates_without_saving(self):
        from .geometry import metric_transform

        self.client.force_login(self.surveyor)
        parcel = self.building.parcel
        project = metric_transform(parcel.centroid_lng, parcel.centroid_lat)
        ring = rectangle(77.0001, 28.0001, 0.0002, 0.0002)
        payload = {
            'preview': '1', 'building': self.building.pk, 'unit_number': 'Draft', 'floor_number': 1,
            'unit_type': 'COMMERCIAL_OFFICE', 'footprint': json.dumps(ring), 'lower': 0, 'upper': 3,
        }
        url = reverse('registry')
        response = self.client.post(url, payload)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()['vertex_editor']['points']), 4)
        east, north = project.transform(77.00012, 28.00012)
        response = self.client.post(url, {**payload, 'move_vertex': '0', 'east': east, 'north': north})
        self.assertEqual(response.status_code, 200)
        self.assertAlmostEqual(response.json()['edited_footprint'][0][0], 77.00012)
        self.assertAlmostEqual(response.json()['edited_footprint'][0][1], 28.00012)
        response = self.client.post(url, {**payload, 'move_vertex': '500', 'east': east, 'north': north})
        self.assertEqual(response.status_code, 400)
        self.assertFalse(RegistrationApplication.objects.exists())


    def test_3d_ring_insertion_and_deletion_validate_entire_ring(self):
        self.client.force_login(self.surveyor)
        ring = rectangle(77.0001, 28.0001, 0.0002, 0.0002)
        payload = {
            'preview': '1', 'building': self.building.pk, 'unit_number': 'Draft', 'floor_number': 1,
            'unit_type': 'COMMERCIAL_OFFICE', 'footprint': json.dumps(ring), 'lower': 0, 'upper': 3,
        }
        url = reverse('registry')
        inserted = self.client.post(url, {**payload, 'move_vertex': '0', 'vertex_operation': 'insert'})
        self.assertEqual(inserted.status_code, 200)
        expanded = inserted.json()['edited_footprint']
        self.assertEqual(len(expanded), 5)
        deleted = self.client.post(url, {
            **payload, 'footprint': json.dumps(expanded), 'move_vertex': '1', 'vertex_operation': 'delete',
        })
        self.assertEqual(deleted.json()['edited_footprint'], [list(point) for point in ring])
        rejected = self.client.post(url, {
            **payload, 'footprint': json.dumps(ring[:3]), 'move_vertex': '0', 'vertex_operation': 'delete',
        })
        self.assertEqual(rejected.status_code, 400)
        self.assertFalse(RegistrationApplication.objects.exists())


    def test_ring_translation_uses_metric_offsets_and_checks_containment(self):
        from .geometry import metric_transform

        self.client.force_login(self.surveyor)
        ring = rectangle(77.0001, 28.0001, 0.0002, 0.0002)
        payload = {
            'building': self.building.pk, 'unit_number': 'Draft', 'floor_number': 1,
            'unit_type': 'COMMERCIAL_OFFICE', 'footprint': json.dumps(ring), 'lower': 0, 'upper': 3,
            'vertex_operation': 'translate', 'east': 2, 'north': -1,
        }
        url = reverse('registry')
        result = self.client.post(url, payload)
        self.assertEqual(result.status_code, 200)
        parcel = self.building.parcel
        transform = metric_transform(parcel.centroid_lng, parcel.centroid_lat)
        for old, new in zip(ring, result.json()['edited_footprint']):
            x, y = transform.transform(*old)
            new_x, new_y = transform.transform(*new)
            self.assertAlmostEqual(new_x - x, 2, places=6)
            self.assertAlmostEqual(new_y - y, -1, places=6)
        rejected = self.client.post(url, {**payload, 'east': 300})
        self.assertEqual(rejected.status_code, 400)
        self.assertIn('boundary', rejected.json()['error'])
        self.assertFalse(RegistrationApplication.objects.exists())


    def test_closing_edge_moves_two_vertices_and_rejects_self_intersection(self):
        from .geometry import metric_transform

        self.client.force_login(self.surveyor)
        ring = rectangle(77.0001, 28.0001, .0002, .0002)
        payload = {
            'building': self.building.pk, 'unit_number': 'Draft', 'floor_number': 1,
            'unit_type': 'COMMERCIAL_OFFICE', 'footprint': json.dumps(ring), 'lower': 0, 'upper': 3,
            'vertex_operation': 'move_edge', 'move_vertex': 3, 'east': 2, 'north': -1,
        }
        url = reverse('registry')
        result = self.client.post(url, payload)
        self.assertEqual(result.status_code, 200)
        shifted = result.json()['edited_footprint']
        self.assertEqual(shifted[1:3], [list(point) for point in ring[1:3]])
        parcel = self.building.parcel
        transform = metric_transform(parcel.centroid_lng, parcel.centroid_lat)
        for index in (0, 3):
            x, y = transform.transform(*ring[index])
            new_x, new_y = transform.transform(*shifted[index])
            self.assertAlmostEqual(new_x - x, 2, places=6)
            self.assertAlmostEqual(new_y - y, -1, places=6)
        trapezoid = [ring[0], (77.00025, ring[1][1]), (77.00035, ring[2][1]), ring[3]]
        invalid = self.client.post(url, {**payload, 'footprint': json.dumps(trapezoid), 'east': 20, 'north': 0})
        self.assertEqual(invalid.status_code, 400)
        self.assertFalse(RegistrationApplication.objects.exists())


class RestructuringTests(RegistryFixture):
    def setUp(self):
        self.footprint = rectangle(77.0001, 28.0001, 0.0002, 0.0002)
        path = self.submit('Original', self.footprint)
        self.client.force_login(self.reviewer)
        self.assertEqual(self.client.post(path, {'action': 'approve'}).status_code, 302)
        self.source = RegistrationApplication.objects.get(unit_number='Original')

    def result(self, name, lower, upper):
        return dict(unit_number=name, floor_number=-1, unit_type='BASEMENT_PARKING',
                    footprint=self.footprint, lower=lower, upper=upper)

    def propose(self, kind, sources, replacements):
        self.client.force_login(self.surveyor)
        return self.client.post(reverse('restructurings'), {
            'kind': kind, 'sources': [source.pk for source in sources],
            'proposal': json.dumps(replacements), 'reason': 'Survey correction',
        })

    def test_subdivide_then_merge_preserves_passports_and_internal_identities(self):
        before = self.source.passport.copy()
        response = self.propose('SUBDIVIDE', [self.source], [self.result('Low', -6, -3), self.result('High', -3, -1)])
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.post(response.url, {'action': 'approve'}).status_code, 403)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(response.url).status_code, 403)
        self.client.force_login(self.reviewer)
        self.assertEqual(self.client.post(response.url, {'action': 'approve'}).status_code, 302)
        self.assertContains(self.client.post(response.url, {'action': 'approve'}), 'already been reviewed')
        self.source.refresh_from_db()
        self.assertEqual(self.source.passport, before)
        self.assertIsNotNone(self.source.unit.superseded_by_id)
        source_passport = reverse('property_passport', args=[self.source.reference])
        self.assertContains(self.client.get(source_passport), 'superseded by a property restructuring')
        replacements = list(RegistrationApplication.objects.filter(restructuring=self.source.unit.superseded_by))
        self.assertEqual(len({self.source.unit_id, *(item.unit_id for item in replacements)}), 3)
        for result in replacements:
            self.assertContains(self.client.get(reverse('property_passport', args=[result.reference])), 'Source passports')
        response = self.propose('MERGE', replacements, [self.result('Joined', -6, -1)])
        self.assertEqual(response.status_code, 302)
        self.client.force_login(self.reviewer)
        self.assertEqual(self.client.post(response.url, {'action': 'approve'}).status_code, 302)
        joined = RegistrationApplication.objects.get(unit_number='Joined')
        self.assertEqual(joined.restructuring.source_versions.count(), 2)
        self.assertEqual(self.building.units.filter(superseded_by__isnull=True).count(), 1)

    def test_rejects_gaps_and_overlaps_and_rolls_back_failed_approval(self):
        for lower, expected in [(-2, 'conserve'), (-4, 'overlap')]:
            response = self.propose('SUBDIVIDE', [self.source], [self.result('Low', -6, -3),
                                                                self.result('High', lower, -1)])
            self.assertContains(response, expected)
        response = self.propose('SUBDIVIDE', [self.source], [self.result('Low', -6, -3), self.result('Taken', -3, -1)])
        self.assertEqual(response.status_code, 302)
        path = self.submit('Taken', rectangle(77.0005, 28.0005, 0.0001, 0.0001))
        self.client.force_login(self.reviewer)
        self.assertEqual(self.client.post(path, {'action': 'approve'}).status_code, 302)
        self.assertContains(self.client.post(response.url, {'action': 'approve'}), 'already contains')
        self.assertFalse(RegistrationApplication.objects.filter(unit_number='Low').exists())
        self.assertTrue(self.building.units.filter(pk=self.source.unit_id, superseded_by__isnull=True).exists())

    def test_stale_proposal_cannot_retire_the_same_source_twice(self):
        proposal = [self.result('Low', -6, -3), self.result('High', -3, -1)]
        first = self.propose('SUBDIVIDE', [self.source], proposal)
        second = self.propose('SUBDIVIDE', [self.source], proposal)
        self.assertEqual(first.status_code, 302)
        self.assertEqual(second.status_code, 302)
        self.client.force_login(self.reviewer)
        self.assertEqual(self.client.post(first.url, {'action': 'approve'}).status_code, 302)
        self.assertContains(self.client.post(second.url, {'action': 'approve'}), 'current approved property')
        self.assertEqual(self.building.units.count(), 3)

    def test_recorded_ownership_blocks_restructuring(self):
        self.source.unit.ownerships.create(owner_name='Synthetic rights holder', identity_masked='TEST')
        response = self.propose('SUBDIVIDE', [self.source], [self.result('Low', -6, -3), self.result('High', -3, -1)])
        self.assertContains(response, 'require a separate rights review')

    def test_horizontal_split_preserves_geometry_and_excludes_retired_volume(self):
        west = self.result('West', -6, -1)
        east = self.result('East', -6, -1)
        west['footprint'] = rectangle(77.0001, 28.0001, .0001, .0002)
        east['footprint'] = rectangle(77.0002, 28.0001, .0001, .0002)
        response = self.propose('SUBDIVIDE', [self.source], [west, east])
        self.assertEqual(response.status_code, 302)
        self.client.force_login(self.reviewer)
        self.assertEqual(self.client.post(response.url, {'action': 'approve'}).status_code, 302)
        units = self.client.get(reverse('api_parcel_3d_data', args=[self.building.parcel_id])).json()
        self.assertNotIn(self.source.passport['identifier'], json.dumps(units))
        verification = self.client.get(reverse('api_verify_ulpin', args=[self.source.passport['identifier']])).json()
        self.assertTrue(verification['is_superseded'])
        self.assertFalse(verification['is_registered_in_cadastre'])


class CrossParcelConflictTests(RegistryFixture):
    def test_cross_parcel_overlap_blocks_approval_at_same_msl_only(self):
        from .models import VerticalPropertyUnit

        footprint = rectangle(77.0002, 28.0002, 0.0001, 0.0001)
        adjacent_parcel = LandParcel.objects.create(
            ulpin_2d='07DL0149021843', khasra_survey_no='NEIGHBOR', zone=self.building.parcel.zone,
            address='Legacy overlapping boundary', total_area_sqm=10000,
            centroid_lng=77.0007, centroid_lat=28.0007,
            boundary_geojson=json.dumps(rectangle(77.0002, 28.0002, .001, .001)),
        )
        building = BuildingStructure.objects.create(
            parcel=adjacent_parcel, name='Neighbor', footprint_geojson=adjacent_parcel.boundary_geojson,
            ground_elevation_msl=self.building.ground_elevation_msl - 6,
        )
        unit = VerticalPropertyUnit.objects.create(
            building=building, unit_number='Neighbor', z_min_meters=0, z_max_meters=5,
            carpet_area_sqm=100, built_up_area_sqm=100, volume_cubic_meters=200,
            unit_footprint_geojson=json.dumps(footprint),
        )
        path = self.submit('Applicant', footprint)
        page = self.client.get(path)
        self.assertContains(page, 'Cross-parcel')
        conflict, = page.context['evidence']['conflicts']
        self.assertTrue(conflict['cross_parcel'])
        self.assertEqual(conflict['kind'], 'Duplicate volume')
        self.assertEqual(conflict['severity'], 'Blocking')
        self.assertEqual(conflict['unit'], unit.ulpin_3d)
        self.assertAlmostEqual(conflict['volume'], conflict['other_volume'])
        self.client.force_login(self.reviewer)
        self.assertContains(self.client.post(path, {'action': 'approve'}), 'Resolve overlaps')
        unit.z_min_msl = self.building.ground_elevation_msl - 4
        unit.z_max_msl = unit.z_min_msl + 2
        unit.save(update_fields=['z_min_msl', 'z_max_msl'])
        self.assertContains(self.client.get(path), 'Exclusive volume overlap')
        unit.z_min_msl = self.building.ground_elevation_msl - 1
        unit.z_max_msl = unit.z_min_msl + 2
        unit.save(update_fields=['z_min_msl', 'z_max_msl'])
        self.assertEqual(self.client.post(path, {'action': 'approve'}).status_code, 302)


class SpatialInterestTests(RegistryFixture):
    def test_shared_interests_revoke_with_history_and_exclusive_overlap_is_blocked(self):
        footprint = rectangle(77.0001, 28.0001, 0.0002, 0.0002)
        detail = self.submit('Host', footprint)
        self.client.force_login(self.reviewer)
        self.assertEqual(self.client.post(detail, {'action': 'approve'}).status_code, 302)
        host = RegistrationApplication.objects.get(unit_number='Host')
        path = reverse('spatial_interests', args=[host.reference])
        values = {'action': 'record', 'kind': 'EASEMENT', 'instrument_reference': 'TEST-1',
                  'footprint': json.dumps(footprint), 'lower': -5, 'upper': -2}
        self.client.force_login(self.surveyor)
        self.assertEqual(self.client.get(path).status_code, 403)
        self.assertEqual(self.client.post(path, values).status_code, 403)
        self.client.force_login(self.reviewer)
        self.assertContains(self.client.post(path, {**values, 'lower': -7}), 'within the approved')
        self.assertEqual(self.client.post(path, values).status_code, 302)
        self.assertEqual(self.client.post(path, {**values, 'kind': 'ACCESS', 'instrument_reference': 'TEST-2'}).status_code, 302)
        exclusive = {**values, 'kind': 'PARKING', 'exclusive': 'on', 'instrument_reference': 'TEST-3'}
        self.assertContains(self.client.post(path, exclusive), 'incompatible interest')
        self.assertEqual(host.spatial_interests.count(), 2)
        for interest in host.spatial_interests.all():
            self.assertEqual(self.client.post(path, {
                'action': 'revoke', 'reference': interest.reference, 'reason': 'Synthetic retirement',
            }).status_code, 302)
        self.assertEqual(self.client.post(path, exclusive).status_code, 302)
        self.assertContains(self.client.get(path), 'Synthetic retirement')
        self.assertEqual(host.spatial_interests.count(), 3)
        passport = reverse('property_passport', args=[host.reference])
        self.client.logout()
        self.assertNotContains(self.client.get(passport), 'TEST-3')


    def test_cross_host_interests_compare_registered_elevation_and_preserve_shared_use(self):
        from .models import VerticalPropertyUnit

        footprint = rectangle(77.0001, 28.0001, .0002, .0002)
        detail = self.submit('Host', footprint)
        self.client.force_login(self.reviewer)
        self.assertEqual(self.client.post(detail, {'action': 'approve'}).status_code, 302)
        host = RegistrationApplication.objects.get(unit_number='Host')
        base = host.passport['lower'] - host.lower
        parcel = LandParcel.objects.create(
            ulpin_2d='07DL0149021843', khasra_survey_no='LEGACY', zone=self.building.parcel.zone,
            address='Imported overlapping parcel', centroid_lng=77.0006, centroid_lat=28.0006,
            total_area_sqm=10000, boundary_geojson=self.building.footprint_geojson,
        )
        other_building = BuildingStructure.objects.create(
            parcel=parcel, name='Imported host', footprint_geojson=self.building.footprint_geojson,
            ground_elevation_msl=base + 20,
        )
        unit = VerticalPropertyUnit.objects.create(
            building=other_building, unit_number='Imported', z_min_meters=-8, z_max_meters=-3,
            carpet_area_sqm=100, built_up_area_sqm=100, volume_cubic_meters=500,
            unit_footprint_geojson=json.dumps(footprint),
        )
        legacy = RegistrationApplication.objects.create(
            building=other_building, unit=unit, unit_number='Imported', floor_number=-2,
            unit_type='BASEMENT_PARKING', footprint=footprint, lower=-8, upper=-3,
            submitted_by=self.surveyor, state=RegistrationApplication.State.APPROVED,
            passport={'lower': base - 6},
        )
        values = {'action': 'record', 'kind': 'EASEMENT', 'instrument_reference': 'PRIVATE-LEGACY',
                  'footprint': json.dumps(footprint), 'lower': -7, 'upper': -4}
        legacy_path = reverse('spatial_interests', args=[legacy.reference])
        self.assertEqual(self.client.post(legacy_path, values).status_code, 302)
        path = reverse('spatial_interests', args=[host.reference])
        shared = {**values, 'lower': -5, 'upper': -3, 'instrument_reference': 'SHARED'}
        self.assertEqual(self.client.post(path, shared).status_code, 302)
        exclusive = {**shared, 'exclusive': 'on', 'kind': 'PARKING', 'instrument_reference': 'EXCLUSIVE'}
        self.assertEqual(self.client.post(path, {**exclusive, 'lower': -2, 'upper': -1}).status_code, 302)
        local_shared = host.spatial_interests.get(instrument_reference='SHARED')
        self.assertEqual(self.client.post(path, {
            'action': 'revoke', 'reference': local_shared.reference, 'reason': 'Repeat cross-host check',
        }).status_code, 302)
        blocked = self.client.post(path, {**exclusive, 'instrument_reference': 'CROSS-HOST'})
        self.assertContains(blocked, 'incompatible interest on another approved property')
        self.assertNotContains(blocked, 'PRIVATE-LEGACY')
        recorded = legacy.spatial_interests.get()
        self.assertEqual(self.client.post(legacy_path, {
            'action': 'revoke', 'reference': recorded.reference, 'reason': 'Instrument withdrawn',
        }).status_code, 302)
        self.assertEqual(self.client.post(path, {**exclusive, 'instrument_reference': 'CROSS-HOST'}).status_code, 302)


class PresentationSeedTests(RegistryFixture):
    def test_demo_seed_and_dashboard_figures_use_persisted_records(self):
        from io import StringIO

        from django.core.management import call_command

        for _ in range(2):
            call_command('seed_spatial_demo', reviewer=self.reviewer.username, stdout=StringIO())
        parcels = LandParcel.objects.filter(ulpin_2d__startswith='07DEMO')
        self.assertEqual(parcels.count(), 4)
        self.assertEqual(BuildingStructure.objects.filter(parcel__in=parcels).count(), 4)
        self.assertTrue(BuildingStructure.objects.filter(parcel__in=parcels, total_floors_above_ground=8).exists())
        dashboard = self.client.get(reverse('dashboard'))
        self.assertEqual(dashboard.context['approved_count'], 9)
        self.assertEqual(dashboard.context['verified_count'], 9)
        self.assertEqual(dashboard.context['pending_count'], 8)
        self.assertEqual(dashboard.context['conflicts_count'], 2)
        self.assertEqual(dashboard.context['residential_count'], 2)
        self.assertEqual(dashboard.context['commercial_count'], 3)
