import json
from itertools import combinations
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from cadastre.geometry import project_geometry
from cadastre.ifc import read_ifc_spaces
from cadastre.models import BuildingStructure, RegistrationApplication
from cadastre.registration import inspect
from cadastre.volumes import build_volume, intersect_volumes


class Command(BaseCommand):
    help = 'Validate a georeferenced IFC4 space and print editable registry draft data.'

    def add_arguments(self, parser):
        parser.add_argument('source', type=Path)
        parser.add_argument('--space-guid', action='append', help='Space GlobalId. Repeat to prepare a batch.')
        parser.add_argument('--building', type=int, required=True)
        parser.add_argument('--confirm-datum', action='store_true',
                            help='Confirm that the IFC and registry building use the same MSL datum.')

    def handle(self, *args, source, building, confirm_datum, space_guid, **options):
        if not confirm_datum:
            raise CommandError('Confirm the IFC and registry use the same vertical datum with --confirm-datum.')
        guids = space_guid or [None]
        if len(guids) > 16 or len(set(guids)) != len(guids):
            raise CommandError('Select up to 16 distinct IFC space GlobalIds.')
        drafts = []
        try:
            host = BuildingStructure.objects.select_related('parcel').get(pk=building)
            for guid, (footprint, bottom, top) in zip(guids, read_ifc_spaces(source, guids), strict=True):
                draft = {
                    'footprint': footprint,
                    'lower': round(bottom - host.ground_elevation_msl, 6),
                    'upper': round(top - host.ground_elevation_msl, 6),
                }
                findings = inspect(RegistrationApplication(building=host, **draft))
                drafts.append({
                    'building': host.pk, **draft,
                    'area_m2': round(findings['area'], 3), 'volume_m3': round(findings['volume'], 3),
                    'overlaps': len(findings['conflicts']), 'uncheckable_units': findings['missing'],
                })
            if len(drafts) == 1:
                result = drafts[0]
            else:
                parcel = host.parcel

                def project(footprint):
                    return project_geometry(footprint, parcel.centroid_lng, parcel.centroid_lat)

                bands = []
                for guid, draft in zip(guids, drafts, strict=True):
                    draft.update(space_guid=guid, batch_overlaps=[])
                    bands.append(build_volume(draft['footprint'], draft['lower'], draft['upper'], project))
                for left, right in combinations(range(len(drafts)), 2):
                    if intersect_volumes(bands[left], bands[right]):
                        drafts[left]['batch_overlaps'].append(guids[right])
                        drafts[right]['batch_overlaps'].append(guids[left])
                result = {'type': 'Bhu3DIfcDraftBatch', 'drafts': drafts}
        except BuildingStructure.DoesNotExist as error:
            raise CommandError('The selected building does not exist.') from error
        except ValidationError as error:
            raise CommandError(' '.join(error.messages)) from error
        self.stdout.write(json.dumps(result, indent=2))
