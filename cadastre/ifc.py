"""Convert a bounded IFC4 rectangular space to a registry footprint."""

from math import isfinite
from re import fullmatch

from django.core.exceptions import ValidationError
from pyproj import CRS, Transformer
from pyproj.exceptions import ProjError
from shapely.geometry import MultiPoint

from .geometry import geographic_geometry

MAX_IFC_BYTES = 2_000_000


def read_ifc_space(path):
    try:
        import ifcopenshell
        import ifcopenshell.geom
        from ifcopenshell.util.geolocation import auto_xyz2enh
    except ImportError as error:
        raise ValidationError('Install requirements-ifc.txt before importing IFC.') from error

    try:
        with path.open('rb') as stream:
            data = stream.read(MAX_IFC_BYTES + 1)
        if len(data) > MAX_IFC_BYTES:
            raise ValidationError('Choose an IFC STEP file of at most 2 MB.')
        model = ifcopenshell.file.from_string(data.decode('utf-8-sig'))
    except (OSError, ValueError, RuntimeError) as error:
        raise ValidationError('The IFC STEP file could not be read.') from error

    if model.schema != 'IFC4':
        raise ValidationError('This importer supports IFC4.')
    spaces = model.by_type('IfcSpace')
    conversions = model.by_type('IfcMapConversion')
    if len(spaces) != 1 or len(conversions) != 1:
        raise ValidationError('Supply one IfcSpace and one explicit map conversion.')
    space, conversion = spaces[0], conversions[0]
    target = conversion.TargetCRS
    if not target or not target.is_a('IfcProjectedCRS'):
        raise ValidationError('The map conversion must target a projected CRS.')
    if (target.VerticalDatum or '').strip().lower() not in {'mean sea level', 'msl'}:
        raise ValidationError('The IFC vertical datum must explicitly state mean sea level.')
    unit = target.MapUnit
    if not unit or not unit.is_a('IfcSIUnit') or unit.Name != 'METRE' or unit.Prefix:
        raise ValidationError('The projected CRS must explicitly use metres.')
    epsg = fullmatch(r'EPSG:([0-9]{4,6})', (target.Name or '').strip())
    if not epsg:
        raise ValidationError('Specify the projected map CRS as an EPSG code.')

    representations = space.Representation.Representations if space.Representation else []
    bodies = [item for item in representations if item.RepresentationIdentifier == 'Body']
    if len(bodies) != 1 or len(bodies[0].Items) != 1:
        raise ValidationError('The space must have one Body representation with one solid.')
    body = bodies[0]
    context = body.ContextOfItems
    if context and context.is_a('IfcGeometricRepresentationSubContext'):
        context = context.ParentContext
    if context != conversion.SourceCRS:
        raise ValidationError('The space Body must use the georeferenced model context.')
    solid = body.Items[0]
    if not solid.is_a('IfcExtrudedAreaSolid') or not solid.SweptArea or not solid.SweptArea.is_a('IfcRectangleProfileDef'):
        raise ValidationError('This importer supports one rectangular extruded space.')

    try:
        crs = CRS.from_epsg(int(epsg[1]))
        if not crs.is_projected or any(axis.unit_conversion_factor != 1 for axis in crs.axis_info[:2]):
            raise ValidationError('Choose a projected EPSG CRS with metre axes.')
        to_wgs84 = Transformer.from_crs(crs, 'EPSG:4326', always_xy=True)
        settings = ifcopenshell.geom.settings()
        settings.set('use-world-coords', True)
        settings.set('convert-back-units', True)
        mesh = ifcopenshell.geom.create_shape(settings, space)
        coordinates = mesh.geometry.verts
        mapped = [auto_xyz2enh(model, *coordinates[i:i + 3]) for i in range(0, len(coordinates), 3)]
    except (ProjError, ValueError, RuntimeError, TypeError) as error:
        raise ValidationError('The IFC space or map conversion could not be evaluated.') from error
    if not mapped or not all(isfinite(value) for vertex in mapped for value in vertex):
        raise ValidationError('The mapped IFC space contains invalid coordinates.')
    levels = {}
    for x, y, z in mapped:
        levels.setdefault(round(z, 6), set()).add((round(x, 6), round(y, 6)))
    elevations = sorted(levels)
    if len(elevations) != 2 or len(levels[elevations[0]]) != 4 or levels[elevations[0]] != levels[elevations[1]]:
        raise ValidationError('The mapped space must be a vertical extrusion with matching rectangular ends.')
    outline = MultiPoint(list(levels[elevations[0]])).convex_hull
    if outline.geom_type != 'Polygon' or len(outline.exterior.coords) != 5:
        raise ValidationError('The mapped space must have four exterior corners.')
    try:
        footprint = [list(to_wgs84.transform(x, y, errcheck=True)) for x, y in outline.exterior.coords]
        geographic_geometry(footprint)
    except ProjError as error:
        raise ValidationError('The IFC footprint could not be transformed to WGS84.') from error
    return footprint, elevations[0], elevations[1]
