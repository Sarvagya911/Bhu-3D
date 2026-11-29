import json
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from cadastre.ifc import read_ifc_space
from cadastre.models import BuildingStructure, RegistrationApplication
from cadastre.registration import inspect


class Command(BaseCommand):
    help = 'Validate a georeferenced IFC4 space and print editable registry draft data.'

    def add_arguments(self, parser):
        parser.add_argument('source', type=Path)
        parser.add_argument('--space-guid', help='GlobalId of the space to import from a multi-space file.')
        parser.add_argument('--building', type=int, required=True)
        parser.add_argument('--confirm-datum', action='store_true',
                            help='Confirm that the IFC and registry building use the same MSL datum.')

    def handle(self, *args, source, building, confirm_datum, space_guid, **options):
        if not confirm_datum:
            raise CommandError('Confirm the IFC and registry use the same vertical datum with --confirm-datum.')
        try:
            host = BuildingStructure.objects.select_related('parcel').get(pk=building)
            footprint, bottom, top = read_ifc_space(source, space_guid)
            draft = {
                'footprint': footprint,
                'lower': round(bottom - host.ground_elevation_msl, 6),
                'upper': round(top - host.ground_elevation_msl, 6),
            }
            findings = inspect(RegistrationApplication(building=host, **draft))
        except BuildingStructure.DoesNotExist as error:
            raise CommandError('The selected building does not exist.') from error
        except ValidationError as error:
            raise CommandError(' '.join(error.messages)) from error
        self.stdout.write(json.dumps({
            'building': host.pk, **draft,
            'area_m2': round(findings['area'], 3),
            'volume_m3': round(findings['volume'], 3),
            'overlaps': len(findings['conflicts']),
            'uncheckable_units': findings['missing'],
        }, indent=2))
