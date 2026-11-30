# Bhu3D implementation plan

Django owns templates, authentication, forms, persistence and the application API. Keep Three.js for local modelling. Use SQLite for lightweight development and introduce PostGIS when spatial indexing and concurrent production registration are needed. Preserve existing routes and identifiers through additive migrations.

| Phase | Delivery | Acceptance |
| --- | --- | --- |
| Baseline | Audit and verify startup, migrations and tests. | Django checks and the existing suite pass. Verify dashboard and WebGL in a browser where socket binding is available. |
| Foundation | Configuration, defensive input handling, privacy and workflow permissions. | Staff and public boundaries have regression tests. Invalid or interrupted registration leaves a consistent database. |
| Parcel and studio | Editable geographic parcels and buildings with persisted unit footprints and elevation bounds. | An operator can draw, save, reopen and inspect the same geometry. Areas are measured in an appropriate projected CRS. |
| Registry and conflicts | Register a proposed identifier against immutable internal IDs. Compute exact intersections for validated extruded footprints. | Adjacent or vertically separated units pass. Genuine exclusive overlaps produce a quantified volume and a 3D overlay. Store reviewer decisions. |
| Passport and history | Approve a registration, issue a versioned passport, and verify it by QR. | QR verification exposes approved public fields. Superseded versions are traceable. Issuance and changes persist in the history. |
| Extensions | Analytics, production spatial indexes, imports, and reviewed automation. | Metrics come from persisted data. Benchmark at least 1,000 units and measure before reporting results. |

Use a projected metric CRS and a shared vertical datum for each conflict comparison. Compare horizontal polygon intersection area and positive vertical interval overlap. Preserve legacy units with missing geometry and label them as unauditable until surveyed. Treat generated identifiers and passports as proposed records.

## Geographic workspace and data versioning

MapLibre GL JS renders the OpenFreeMap street style and our Django-supplied GeoJSON overlays in the same viewport. The no-basemap mode preserves parcel, building and unit overlays when tiles are unavailable. Satellite is opt-in through the licensed XYZ provider settings in `.env.example`. Three.js remains the unit inspection and registered-conflict viewer, including for negative elevations that the map extrusion layer cannot represent.

The workspace stores WGS84 coordinate rings and computes parcel area and perimeter in a local tangent approximation using WGS84 ellipsoid radii. Django validates the simple convex footprint, nearby parcel overlaps and containment of existing buildings or measured units. Parcel and building edits use optimistic version checks and append geometry snapshots. Unit amendments use the existing approval transaction and maintain their stable database unit identity. Approved amendments issue new proposed identifiers and mark the former passport as superseded. Ownership changes recorded in Django admin append protected audit events.

### PostGIS evaluation

Keep SQLite as the default and retain the analytic fixture suite. Pilot PostgreSQL on a separate database with PostGIS, the GeoDjango native libraries and a psycopg adapter. Backfill indexed SRID 4326 polygon fields using a staging migration, flagging invalid and missing legacy geometry without changing passport snapshots. Use a spatial index to narrow candidates before exact intersections in an appropriate local metric CRS. Store relative and datum elevations separately and retain the interval intersection and tolerance rules for the vertical dimension. Compare both backends against the same fixtures and benchmark distribution before any cutover. Evaluate transaction contention, query plans and rollback with a local copy before making spatial fields authoritative.

- [GeoDjango installation requirements](https://docs.djangoproject.com/en/dev/ref/contrib/gis/install/)
- [PostGIS setup](https://docs.djangoproject.com/en/dev/ref/contrib/gis/install/postgis/)
- [OpenFreeMap integration](https://openfreemap.org/quick_start/)


## GEOS geometry implementation

The registry and workspace accept both existing ring arrays and GeoJSON Polygon or MultiPolygon objects. No data migration rewrites approved passports. Geometry is parsed and oriented by Shapely, checked for topology in WGS84 and after projection, and transformed through pyproj into a common local azimuthal equidistant CRS. GEOS calculates intersections and differences, while the registry compares the existing vertical intervals in the building datum. The Three.js renderers receive each exterior and each hole, preserving disconnected overlap parts. The model supports a constant polygonal footprint along its height. Arbitrary solids and different cross-sections within one registered volume remain future work.

The PostgreSQL pilot adds environment selection and a loopback-only Compose service using the official PostGIS image. It does not yet put geometry columns or indexes in the database. The Apple Silicon test environment lacked Docker and a running PostGIS instance, so no live migration or cross-database performance claim is made. [PostGIS container documentation](https://github.com/postgis/docker-postgis)

## Raster floor-plan intake

Pillow validates and re-encodes uploaded PNG and JPEG content. OpenCV thresholds the grayscale raster, closes small wall gaps, labels enclosed connected regions and simplifies their exterior contours. Staff can select or redraw a candidate. Two surveyed control points fit a similarity transform in a local metric CRS. GEOS validates the placed footprint and checks building containment. The placed ring prefills the existing registry form, where standard checks and approval still apply. Session state holds the reviewed WGS84 ring and bounded upload metadata. The original image is not persisted by the application.


PDF intake uses PDFium to rasterize the selected page before the same OpenCV extraction. The upload limit is 5 MB and only one page from a document of at most 50 pages is rendered at a time. The rendered preview defines the pixel coordinate space for placement. PDF rendering within each process is serialized and all native document, page and bitmap handles are closed before returning the preview.

## Composite registry volumes

A registered footprint can use the existing ring or GeoJSON forms, or a `CompositeVolume` document with up to 16 components. Each component contains a supported polygonal footprint and lower and upper elevations relative to the building plinth. The application envelope must match the extreme elevations. Components may be disjoint or overlap.

The registry transforms every footprint into the same parcel-local metric CRS. At every unique elevation endpoint, it partitions the vertical axis into bands. Within each band GEOS unions the active polygons. Multiplying union area by band height and summing the bands yields volume without counting component overlaps twice. For two properties, the engine intersects the union surfaces of all overlapping bands using their shared MSL elevations. The existing geometric tolerances still filter negligible intersections. The passport area is the horizontal union across all bands. GeoJSON exports this horizontal projection alongside the component data.

This model supports vertical, piecewise-constant cross-sections. Sloping or curved solids and legally authorized overlaps between separate properties remain outside the workflow. Legacy footprints, identifiers, and passport snapshots keep their original formats.
