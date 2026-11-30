import json
from importlib.util import find_spec
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import skipUnless

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase
from pyproj import Transformer


@skipUnless(find_spec('ezdxf'), 'Optional DXF toolchain is unavailable.')
class DxfIntakeTests(SimpleTestCase):
    def test_surveyed_footprint_selection_and_reprojection(self):
        import ezdxf
        from ezdxf.units import M

        corners = [(700000, 3100000), (700010, 3100000), (700010, 3100010), (700000, 3100010)]
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'survey.dxf'
            drawing = ezdxf.new(units=M)
            model = drawing.modelspace()
            model.add_lwpolyline(corners, close=True, dxfattribs={'layer': 'parcel'})
            model.add_lwpolyline([(x, y, 0.5) for x, y in corners], format='xyb',
                                 close=True, dxfattribs={'layer': 'curved'})
            drawing.saveas(path)
            with self.assertRaisesMessage(CommandError, 'exactly one'):
                call_command('import_dxf_footprint', str(path), epsg=32643)
            with self.assertRaisesMessage(CommandError, 'straight-sided'):
                call_command('import_dxf_footprint', str(path), epsg=32643, layer='curved')
            with self.assertRaisesMessage(CommandError, 'projected EPSG'):
                call_command('import_dxf_footprint', str(path), epsg=4326, layer='parcel')
            output = StringIO()
            call_command('import_dxf_footprint', str(path), epsg=32643, layer='parcel', stdout=output)
            geometry = json.loads(output.getvalue())
        to_map = Transformer.from_crs(4326, 32643, always_xy=True)
        self.assertEqual(geometry['type'], 'Polygon')
        ring = geometry['coordinates'][0]
        self.assertEqual({tuple(round(n, 4) for n in to_map.transform(*point)) for point in ring},
                         set(corners))
        self.assertEqual(ring[0], ring[-1])
