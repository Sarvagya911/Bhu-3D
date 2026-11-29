import json
from importlib.util import find_spec
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import skipUnless

from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import CommandError
from pyproj import Transformer
from shapely.geometry import Polygon

from .ifc import read_ifc_space
from .models import BuildingStructure, RegistrationApplication
from .test_registration import RegistryFixture


def make_ifc(path, *, mapped=True, datum='MSL', tilt=False, extra_space=False, void=False):
    import ifcopenshell

    model = ifcopenshell.file(schema='IFC4')
    point = model.create_entity('IfcCartesianPoint', (0.0, 0.0, 0.0))
    origin = model.create_entity('IfcAxis2Placement3D', point)
    context = model.create_entity('IfcGeometricRepresentationContext', None, 'Model', 3, 1e-6, origin)
    metre = model.create_entity('IfcSIUnit', UnitType='LENGTHUNIT', Name='METRE')
    units = model.create_entity('IfcUnitAssignment', (metre,))
    model.create_entity('IfcProject', GlobalId=ifcopenshell.guid.new(),
                        RepresentationContexts=(context,), UnitsInContext=units)
    if mapped:
        crs = model.create_entity('IfcProjectedCRS', Name='EPSG:32643', VerticalDatum=datum, MapUnit=metre)
        model.create_entity('IfcMapConversion', context, crs, 700000., 3100000., 210., 0., 1., 1.)
    direction = model.create_entity('IfcDirection', (0.1 if tilt else 0., 0., 1.))
    profile = model.create_entity('IfcRectangleProfileDef', 'AREA', None, None, 10., 6.)
    if void:
        def polyline(coords):
            return model.create_entity('IfcPolyline', [
                model.create_entity('IfcCartesianPoint', (float(x), float(y))) for x, y in coords
            ])
        outer = polyline([(-5, -3), (5, -3), (5, 3), (-5, 3), (-5, -3)])
        inner = polyline([(-1, -1), (-1, 1), (1, 1), (1, -1), (-1, -1)])
        profile = model.create_entity('IfcArbitraryProfileDefWithVoids', 'AREA', None, outer, [inner])
    solid = model.create_entity('IfcExtrudedAreaSolid', profile, origin, direction, 3.)
    representation = model.create_entity('IfcShapeRepresentation', context, 'Body', 'SweptSolid', (solid,))
    shape = model.create_entity('IfcProductDefinitionShape', None, None, (representation,))
    model.create_entity('IfcSpace', GlobalId=ifcopenshell.guid.new(), Representation=shape)
    second_guid = None
    if extra_space:
        points = [model.create_entity('IfcCartesianPoint', (float(x), float(y)))
                  for x, y in [(0, 0), (8, 0), (8, 3), (3, 3), (3, 8), (0, 8), (0, 0)]]
        curve = model.create_entity('IfcPolyline', points)
        concave = model.create_entity('IfcArbitraryClosedProfileDef', 'AREA', None, curve)
        prism = model.create_entity('IfcExtrudedAreaSolid', concave, origin, direction, 4.)
        body = model.create_entity('IfcShapeRepresentation', context, 'Body', 'SweptSolid', (prism,))
        extra = model.create_entity('IfcProductDefinitionShape', None, None, (body,))
        second_guid = ifcopenshell.guid.new()
        model.create_entity('IfcSpace', GlobalId=second_guid, Representation=extra)
    model.write(str(path))
    return second_guid


@skipUnless(find_spec('ifcopenshell'), 'Optional IFC toolchain is unavailable.')
class IfcIntakeTests(RegistryFixture):
    def test_rotated_map_conversion_produces_expected_registry_draft(self):
        to_wgs84 = Transformer.from_crs(32643, 4326, always_xy=True)
        boundary = [to_wgs84.transform(x, y) for x, y in (
            (699980, 3099980), (700020, 3099980), (700020, 3100020), (699980, 3100020),
        )]
        parcel = self.building.parcel
        parcel.boundary_geojson = json.dumps(boundary)
        parcel.centroid_lng, parcel.centroid_lat = to_wgs84.transform(700000, 3100000)
        parcel.save()
        BuildingStructure.objects.filter(pk=self.building.pk).update(
            footprint_geojson=json.dumps(boundary), ground_elevation_msl=205,
        )
        with TemporaryDirectory() as directory:
            source = Path(directory) / 'space.ifc'
            make_ifc(source)
            output = StringIO()
            call_command('import_ifc_space', str(source), building=self.building.pk,
                         confirm_datum=True, stdout=output)
            with self.assertRaisesMessage(CommandError, 'same vertical datum'):
                call_command('import_ifc_space', str(source), building=self.building.pk, stdout=StringIO())
            batch_source = Path(directory) / 'batch.ifc'
            second = make_ifc(batch_source, extra_space=True)
            import ifcopenshell
            first = next(item.GlobalId for item in ifcopenshell.open(str(batch_source)).by_type('IfcSpace')
                         if item.GlobalId != second)
            batch_output = StringIO()
            call_command('import_ifc_space', str(batch_source), building=self.building.pk,
                         confirm_datum=True, space_guid=[first, second], stdout=batch_output)
            batch = json.loads(batch_output.getvalue())
            self.assertEqual(batch['type'], 'Bhu3DIfcDraftBatch')
            self.assertEqual([draft['space_guid'] for draft in batch['drafts']], [first, second])
            self.assertEqual([draft['batch_overlaps'] for draft in batch['drafts']], [[second], [first]])
            with self.assertRaisesMessage(CommandError, 'distinct'):
                call_command('import_ifc_space', str(batch_source), building=self.building.pk,
                             confirm_datum=True, space_guid=[first, first], stdout=StringIO())
        result = json.loads(output.getvalue())
        self.assertEqual((result['lower'], result['upper']), (5, 8))
        to_map = Transformer.from_crs(4326, 32643, always_xy=True)
        corners = {tuple(round(value, 4) for value in to_map.transform(*point))
                   for point in result['footprint']}
        self.assertEqual(corners, {
            (699997, 3099995), (700003, 3099995), (700003, 3100005), (699997, 3100005),
        })
        self.assertEqual(result['overlaps'], 0)
        self.assertFalse(RegistrationApplication.objects.exists())

    def test_rejects_missing_georeferencing_unknown_datum_and_slanted_extrusion(self):
        cases = (
            ({'mapped': False}, 'explicit map conversion'),
            ({'datum': 'Unknown'}, 'mean sea level'),
            ({'tilt': True}, 'vertical extrusion'),
        )
        with TemporaryDirectory() as directory:
            source = Path(directory) / 'space.ifc'
            for options, message in cases:
                with self.subTest(options=options):
                    make_ifc(source, **options)
                    with self.assertRaisesMessage(ValidationError, message):
                        read_ifc_space(source)


    def test_selects_concave_space_from_multi_space_file(self):
        with TemporaryDirectory() as directory:
            source = Path(directory) / 'spaces.ifc'
            guid = make_ifc(source, extra_space=True)
            with self.assertRaisesMessage(ValidationError, '--space-guid'):
                read_ifc_space(source)
            with self.assertRaisesMessage(ValidationError, 'exactly one IfcSpace'):
                read_ifc_space(source, 'unknown')
            footprint, lower, upper = read_ifc_space(source, guid)
        to_map = Transformer.from_crs(4326, 32643, always_xy=True)
        geometry = Polygon([to_map.transform(*point) for point in footprint])
        self.assertAlmostEqual(geometry.area, 39, places=5)
        self.assertGreater(geometry.convex_hull.area, geometry.area)
        self.assertEqual((lower, upper), (210, 214))


    def test_import_preserves_void_and_excludes_it_from_volume(self):
        from .geometry import project_geometry
        from .volumes import build_volume, volume_of

        with TemporaryDirectory() as directory:
            source = Path(directory) / 'void.ifc'
            make_ifc(source, void=True)
            footprint, lower, upper = read_ifc_space(source)
        self.assertEqual((lower, upper), (210, 213))
        self.assertEqual(footprint['type'], 'Polygon')
        outer, inner = footprint['coordinates']
        to_map = Transformer.from_crs(4326, 32643, always_xy=True)
        polygon = Polygon([to_map.transform(*point) for point in outer],
                          [[to_map.transform(*point) for point in inner]])
        self.assertAlmostEqual(polygon.area, 56, places=5)
        origin = Transformer.from_crs(32643, 4326, always_xy=True).transform(700000, 3100000)
        volume = build_volume(footprint, lower, upper, lambda value: project_geometry(value, *origin))
        self.assertAlmostEqual(volume_of(volume), 168, delta=.1)
