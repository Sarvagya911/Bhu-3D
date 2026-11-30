import json
from io import StringIO
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from pyproj import CRS, Transformer
from pyproj.exceptions import ProjError

from cadastre.geometry import geojson_geometry


class Command(BaseCommand):
    help = 'Convert a surveyed DXF footprint into GeoJSON for the parcel editor.'

    def add_arguments(self, parser):
        parser.add_argument('source', type=Path)
        parser.add_argument('--epsg', type=int, required=True, help='Surveyed projected CRS EPSG code.')
        parser.add_argument('--layer', help='Select the footprint layer if the file has multiple outlines.')

    def handle(self, *args, source, epsg, layer, **options):
        try:
            import ezdxf
            from ezdxf.units import M
        except ImportError as error:
            raise CommandError('Install requirements-dxf.txt before importing DXF.') from error

        try:
            with source.open('rb') as stream:
                data = stream.read(2_000_001)
            if len(data) > 2_000_000:
                raise CommandError('Choose a text DXF file of at most 2 MB.')
            document = ezdxf.read(StringIO(data.decode('utf-8-sig')))
        except (OSError, UnicodeError, ezdxf.DXFError, ValueError) as error:
            raise CommandError('The text DXF file could not be read.') from error
        if document.units != M:
            raise CommandError('The DXF drawing must declare metre units.')
        outlines = [entity for entity in document.modelspace().query('LWPOLYLINE')
                    if entity.closed and (not layer or entity.dxf.layer.casefold() == layer.casefold())]
        if len(outlines) != 1:
            raise CommandError('Select a layer containing exactly one closed lightweight polyline.')
        outline = outlines[0]
        if outline.dxf.extrusion != (0, 0, 1) or outline.has_arc:
            raise CommandError('The footprint must be horizontal and straight-sided.')
        if not 3 <= len(outline) <= 4096:
            raise CommandError('The footprint must have between 3 and 4,096 vertices.')
        try:
            crs = CRS.from_epsg(epsg)
            if not crs.is_projected or any(axis.unit_conversion_factor != 1 for axis in crs.axis_info[:2]):
                raise CommandError('Choose a projected EPSG CRS with metre axes.')
            transform = Transformer.from_crs(crs, 'EPSG:4326', always_xy=True)
            ring = [list(transform.transform(x, y, errcheck=True)) for x, y in outline.get_points('xy')]
            geometry = geojson_geometry(ring)
        except ProjError as error:
            raise CommandError('The DXF footprint could not be transformed to WGS84.') from error
        except ValidationError as error:
            raise CommandError(' '.join(error.messages)) from error
        self.stdout.write(json.dumps(geometry, indent=2))
