import json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest import skipUnless

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import connection, connections
from django.test import TransactionTestCase

from .models import BuildingStructure, CadastralZone, LandParcel, RegistrationApplication
from .registration import review


@skipUnless(connection.vendor == 'postgresql', 'Requires a live PostgreSQL service.')
class PostgreSQLApprovalTests(TransactionTestCase):
    def test_simultaneous_overlapping_approvals_commit_only_one_registration(self):
        with connection.cursor() as cursor:
            cursor.execute('CREATE EXTENSION IF NOT EXISTS postgis')
            cursor.execute('SELECT PostGIS_Version()')
            self.assertTrue(cursor.fetchone()[0])

        boundary = [[77, 28], [77.001, 28], [77.001, 28.001], [77, 28.001]]
        parcel = LandParcel.objects.create(
            ulpin_2d='07DL0149021842', khasra_survey_no='PG-CONCURRENT', address='Synthetic fixture',
            zone=CadastralZone.objects.create(), centroid_lng=77.0005, centroid_lat=28.0005,
            total_area_sqm=10_000, boundary_geojson=json.dumps(boundary),
        )
        building = BuildingStructure.objects.create(
            parcel=parcel, name='Concurrent approval fixture', footprint_geojson=json.dumps(boundary),
        )
        actor = get_user_model().objects.create_superuser(username='postgres-reviewer')
        footprint = [[77.0001, 28.0001], [77.0003, 28.0001], [77.0003, 28.0003], [77.0001, 28.0003]]
        references = [
            RegistrationApplication.objects.create(
                building=building, submitted_by=actor, unit_number=number, floor_number=1,
                unit_type='COMMERCIAL_OFFICE', footprint=footprint, lower=0, upper=3,
            ).pk for number in ('A', 'B')
        ]
        start = Barrier(2, timeout=10)

        def approve(pk):
            try:
                candidate = RegistrationApplication.objects.get(pk=pk)
                start.wait()
                try:
                    review(candidate, actor, True, '')
                except ValidationError as error:
                    return error.messages[0]
                return 'approved'
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(approve, references))
        self.assertEqual(results.count('approved'), 1)
        self.assertTrue(any('Resolve overlaps' in result for result in results))
        self.assertEqual(building.units.count(), 1)
        self.assertEqual(RegistrationApplication.objects.filter(state='APPROVED').count(), 1)
        self.assertEqual(RegistrationApplication.objects.filter(state='PENDING').count(), 1)
