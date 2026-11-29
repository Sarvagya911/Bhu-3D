"""Convert a bounded IFC4 polygonal space to a registry footprint."""

from math import isfinite
from re import fullmatch

from django.core.exceptions import ValidationError
from pyproj import CRS, Transformer
from pyproj.exceptions import ProjError
from shapely import union_all
from shapely.geometry import Polygon

from .geometry import geographic_geometry

MAX_IFC_BYTES = 2_000_000


def read_ifc_space(path, space_guid=None):
    return read_ifc_spaces(path, [space_guid] if space_guid else [None])[0]


def read_ifc_spaces(path, space_guids):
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
    if len(conversions) != 1:
        raise ValidationError('Supply one explicit map conversion.')
    selected = []
    for guid in space_guids:
        matching = [space for space in spaces if space.GlobalId == guid] if guid else spaces
        if len(matching) != 1:
            if guid:
                raise ValidationError('The supplied GlobalId must identify exactly one IfcSpace.')
            raise ValidationError('Supply one IfcSpace or select one using --space-guid.')
        selected.append(matching[0])
    return [_convert_space(model, space, conversions[0], ifcopenshell.geom, auto_xyz2enh)
            for space in selected]


def _convert_space(model, space, conversion, geometry, auto_xyz2enh):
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
    profile = solid.SweptArea if solid.is_a('IfcExtrudedAreaSolid') else None
    supported = {'IfcRectangleProfileDef', 'IfcArbitraryClosedProfileDef', 'IfcArbitraryProfileDefWithVoids'}
    if not profile or profile.is_a() not in supported:
        raise ValidationError('Choose one rectangular or straight-sided closed profile extrusion.')
    holes = []
    if profile.is_a('IfcArbitraryClosedProfileDef'):
        holes = profile.InnerCurves if profile.is_a('IfcArbitraryProfileDefWithVoids') else []
        if len(holes) > 30:
            raise ValidationError('The IFC profile supports up to 30 interior rings.')
        rings = []
        for curve in [profile.OuterCurve, *holes]:
            if not curve or not curve.is_a('IfcPolyline') or not 4 <= len(curve.Points) <= 129:
                raise ValidationError('Each profile ring requires a closed polyline with up to 128 vertices.')
            points = [point.Coordinates for point in curve.Points]
            if points[0] != points[-1] or not all(
                len(point) == 2 and all(isfinite(value) for value in point) for point in points
            ):
                raise ValidationError('The profile must use closed, finite 2D polylines.')
            rings.append(points)
        if not Polygon(rings[0], rings[1:]).is_valid:
            raise ValidationError('The IFC profile boundary has invalid topology.')

    try:
        crs = CRS.from_epsg(int(epsg[1]))
        if not crs.is_projected or any(axis.unit_conversion_factor != 1 for axis in crs.axis_info[:2]):
            raise ValidationError('Choose a projected EPSG CRS with metre axes.')
        to_wgs84 = Transformer.from_crs(crs, 'EPSG:4326', always_xy=True)
        settings = geometry.settings()
        settings.set('use-world-coords', True)
        settings.set('convert-back-units', True)
        mesh = geometry.create_shape(settings, space)
        coordinates = mesh.geometry.verts
        mapped = [auto_xyz2enh(model, *coordinates[i:i + 3]) for i in range(0, len(coordinates), 3)]
    except (ProjError, ValueError, RuntimeError, TypeError) as error:
        raise ValidationError('The IFC space or map conversion could not be evaluated.') from error
    if not mapped or not all(isfinite(value) for vertex in mapped for value in vertex):
        raise ValidationError('The mapped IFC space contains invalid coordinates.')
    vertices = [tuple(round(value, 6) for value in vertex) for vertex in mapped]
    elevations = sorted({vertex[2] for vertex in vertices})
    if len(elevations) != 2:
        raise ValidationError('The mapped space must be a vertical extrusion with two horizontal ends.')
    faces = mesh.geometry.faces
    caps = [[], []]
    for index in range(0, len(faces), 3):
        triangle = [vertices[vertex] for vertex in faces[index:index + 3]]
        for side, elevation in enumerate(elevations):
            if all(vertex[2] == elevation for vertex in triangle):
                caps[side].append(Polygon([vertex[:2] for vertex in triangle]))
    bottom, top = map(union_all, caps)
    if (bottom.geom_type != 'Polygon' or bottom.is_empty or not bottom.is_valid
            or len(bottom.interiors) != len(holes) or not top.equals(bottom)):
        raise ValidationError('The mapped space must be a vertical extrusion with matching polygonal ends.')
    try:
        rings = [[list(to_wgs84.transform(x, y, errcheck=True)) for x, y in ring.coords]
                 for ring in [bottom.exterior, *bottom.interiors]]
        footprint = {'type': 'Polygon', 'coordinates': rings} if holes else rings[0]
        geographic_geometry(footprint)
    except ProjError as error:
        raise ValidationError('The IFC footprint could not be transformed to WGS84.') from error
    return footprint, elevations[0], elevations[1]
