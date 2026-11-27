# Bhu3D architecture

Django serves page templates, authenticated workflows and JSON endpoints from
the cadastre app. Local development uses SQLite. The separate PostgreSQL/PostGIS
pilot is documented in the README and requires runtime verification.

## Spatial data and presentation

The workspace displays geographic parcels and buildings using MapLibre.
The Three.js explorer renders stored building and property geometries. A registry
draft uses the same backend geometry validation as a submitted application.
Its isolated volume preview is generated from the draft and the current overlap
evidence. Three.js camera modes and clipping change the presentation only.

Stored footprints use longitude and latitude in WGS84. Geometry validation and
volume calculations project the property to local metric coordinates. Each
volume component is a polygonal footprint with a lower and upper elevation.
The volume engine partitions at elevation boundaries and evaluates polygon
unions and intersections per interval. This supports stepped volumes, holes and
overlapping components without counting the same volume twice. Curved and
sloped surfaces are outside the extrusion model.

## Registry and editing

An applicant submits a new registration or proposes an amendment to an existing
approved application. The reviewer workflow controls approval and passport
issuance. Registry previews are request-scoped. Moving a 3D handle projects the
pointer onto the selected component's elevation, sends local east and north
coordinates to Django, and updates the form only after Django validates the
converted geographic footprint. Undo and redo operate on the draft. Submission
and review are separate workflow steps.

See [PROGRESS.md](PROGRESS.md) for verification and
[MASTER_ROADMAP.md](MASTER_ROADMAP.md) for remaining work.

## Property restructuring

A proposal references approved source application versions and preserves its
replacement payload, submitter, reason, reviewer, decision and review note.
Approval serializes against other registry decisions for the same parcel. It
rechecks source eligibility, retires the source units, approves the replacement
applications through the registry service, and commits the changes together.
Source passport snapshots and internal unit IDs remain available. Each
replacement gets a new internal ID, identifier and passport.

Conservation is checked per elevation interval in a shared metric projection.
The service integrates the symmetric difference of the source union and the
replacement union. It separately integrates replacement overlap. Each limit is
0.001 m³, which also accommodates small projected-edge discrepancies. The
tool supports a single building and excludes sources with recorded ownership,
undivided land shares, encumbrances or title restrictions until a rights
transfer workflow exists.

## Conflict scope and spatial interests

Registry conflict review compares active property units in a parcel-local
horizontal CRS and uses stored MSL elevations where available. Other parcels
are considered within the supported local latitude window. An external
footprint must intersect the proposal horizontally before metric intersection
is attempted. This scan does not establish national coverage or use a spatial
index. The registry, restructuring and workspace mutations share the existing
cadastral write lock so different parcels cannot concurrently approve an
overlap through those workflows. Direct database and legacy import writes
remain outside that lock.

Spatial interests attach to an approved registration version and a referenced
instrument. Every interest volume must fit inside its host volume. Two shared
interests may occupy the same space. An exclusive interest conflicts with any
other active interest on the same host when their volumes intersect. Active
interests block amendments and restructuring until resolved. Recorded geometry,
actor and revocation history are retained. This policy models prototype
occupancy rules and does not adjudicate the validity of the instrument.
