import json

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from cadastre.models import BuildingStructure, BuildingRevision, CadastralZone, LandParcel, RegistrationApplication
from cadastre.registration import review
from cadastre.workspace import measured_ring


def rectangle(x, y, width, height):
    return [[x, y], [x + width, y], [x + width, y + height], [x, y + height]]


class Command(BaseCommand):
    help = 'Add a labelled synthetic geometry demonstration without changing existing parcels.'

    def add_arguments(self, parser):
        parser.add_argument('--reviewer', required=True, help='Existing authorized reviewer username')

    @transaction.atomic
    def handle(self, *args, reviewer, **kwargs):
        user = get_user_model().objects.filter(username=reviewer, is_staff=True, is_active=True).first()
        if user is None or not user.has_perm('cadastre.change_registrationapplication'):
            raise CommandError('Supply an existing staff account with registry review permission.')
        if LandParcel.objects.filter(ulpin_2d='07DEMO00000001').exists():
            self.stdout.write('Synthetic geometry demonstration is already installed.')
            return

        zone = CadastralZone.objects.create(village_or_ward='Synthetic spatial demonstration')
        for index, (x, name) in enumerate(((77.215, 'Mixed-use campus'), (77.217, 'Commercial campus')), 1):
            y = 28.637
            boundary = rectangle(x, y, 0.001, 0.001)
            _, center, _, area, _ = measured_ring(boundary)
            parcel = LandParcel.objects.create(
                zone=zone, ulpin_2d=f'07DEMO{index:08d}', khasra_survey_no=f'DEMO-{index}',
                address=f'Synthetic · {name}', centroid_lng=center[0], centroid_lat=center[1],
                boundary_geojson=json.dumps(boundary), total_area_sqm=area,
            )
            courtyard = {'type': 'Polygon', 'coordinates': [
                rectangle(x + .0001, y + .0001, .0007, .0007),
                rectangle(x + .0004, y + .0004, .00015, .00015),
            ]}
            building = BuildingStructure.objects.create(
                parcel=parcel, name=f'Synthetic · {name} tower', footprint_geojson=json.dumps(courtyard),
                structure_type='MIXED_TOWER' if index == 1 else 'COMMERCIAL_COMPLEX',
                ground_elevation_msl=215, total_height_m=12.4, total_floors_above_ground=4,
                basement_levels=1, occupancy_certificate_status='PENDING', sanction_order_no='',
            )
            BuildingRevision.objects.create(
                building=building, version=1, author=user,
                snapshot={'ring': courtyard, 'ground': 215, 'height': 12.4, 'floors': 4, 'basements': 1,
                          'floor_heights': [3.1] * 4, 'basement_heights': [3.5]},
            )
            footprint = [[x + a, y + b] for a, b in [
                (.0002, .0002), (.0007, .0002), (.0007, .00032),
                (.00033, .00032), (.00033, .0007), (.0002, .0007),
            ]]
            def application(name, kind, ring, floor, lower, upper, **kwargs):
                return RegistrationApplication.objects.create(
                    building=building, submitted_by=user, unit_number=name, unit_type=kind,
                    footprint=ring, floor_number=floor, lower=lower, upper=upper, **kwargs,
                )
            suite = application('Demo suite', 'COMMERCIAL_OFFICE', footprint, 1, 0, 6.2)
            review(suite, user, True, 'Synthetic initial registration')
            amendment = application('Demo suite', 'COMMERCIAL_OFFICE', footprint, 1, 0, 5.8, previous=suite)
            review(amendment, user, True, 'Synthetic amended elevation')
            basement = application('Demo parking', 'BASEMENT_PARKING', footprint, -1, -3.5, 0)
            review(basement, user, True, 'Synthetic basement registration')
            application('Demo collision', 'COMMERCIAL_OFFICE', footprint, 1, 2, 4)
        self.stdout.write(self.style.SUCCESS('Created two synthetic parcels with registered, amended and conflicting units.'))
