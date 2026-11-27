import json
from statistics import median
from time import perf_counter
from uuid import uuid4

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from cadastre.models import BuildingStructure, CadastralZone, LandParcel, RegistrationApplication, VerticalPropertyUnit
from cadastre.registration import inspect


def rectangle(lng, lat, width, depth):
    return [[lng, lat], [lng + width, lat], [lng + width, lat + depth], [lng, lat + depth]]


class Command(BaseCommand):
    help = 'Measure registry conflict scans against synthetic unit records.'

    def add_arguments(self, parser):
        parser.add_argument('--units', type=int, choices=[1000, 10000, 100000], default=1000)
        parser.add_argument('--scans', type=int, choices=range(1, 21), default=10)

    def handle(self, *args, **options):
        with transaction.atomic():
            self.measure(options['units'], options['scans'])
            transaction.set_rollback(True)

    def measure(self, size, scans):
        label = 'BENCH-' + uuid4().hex[:10].upper()
        boundary = json.dumps(rectangle(77, 28, 0.004, 0.004))
        zone = CadastralZone.objects.create(village_or_ward=label)
        parcel = LandParcel.objects.create(
            zone=zone, ulpin_2d=label, khasra_survey_no=label, address='Synthetic benchmark parcel',
            centroid_lng=77.002, centroid_lat=28.002, boundary_geojson=boundary, total_area_sqm=170_000,
        )
        building = BuildingStructure.objects.create(
            parcel=parcel, name='Synthetic benchmark building', footprint_geojson=boundary,
        )
        units = []
        for index in range(size):
            level, cell = divmod(index, 1000)
            row, column = divmod(cell, 40)
            footprint = rectangle(77.0001 + column * 0.00009, 28.0001 + row * 0.00009, 0.00006, 0.00006)
            units.append(VerticalPropertyUnit(
                building=building, ulpin_3d=f'{label}-{index}', unit_number=f'Bench {index}',
                z_min_meters=level * 3, z_max_meters=(level + 1) * 3, carpet_area_sqm=35, built_up_area_sqm=35,
                volume_cubic_meters=105, unit_footprint_geojson=json.dumps(footprint),
            ))
            if len(units) == 1000:
                VerticalPropertyUnit.objects.bulk_create(units)
                units.clear()
        if units:
            VerticalPropertyUnit.objects.bulk_create(units)
        proposal = RegistrationApplication(
            building=building, footprint=rectangle(77.00013, 28.00013, 0.00004, 0.00004),
            lower=1, upper=2,
        )
        timings = []
        for _ in range(scans):
            started = perf_counter()
            evidence = inspect(proposal)
            timings.append((perf_counter() - started) * 1000)
            expected = {f'{label}-0'}
            actual = {conflict['unit'] for conflict in evidence['conflicts']}
            if actual != expected or evidence['missing']:
                raise CommandError('Expected exactly one intersecting unit and complete coverage.')
        self.stdout.write(
            f'{size:,} synthetic units, {scans} scans, median {median(timings):.2f} ms, '
            f'max {max(timings):.2f} ms, precision 1.0, recall 1.0, FP 0, FN 0 '
            '(one independently labelled overlap per scan)'
        )
