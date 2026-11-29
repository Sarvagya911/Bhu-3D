# Bhu3D master roadmap

Each row applies to every named requirement. Tested and Browser verified require evidence in PROGRESS.md. Implemented means code exists with verification still outstanding. In progress includes partial implementations. Blocked entries name the dependency. This roadmap records the complete development directive, including features beyond the current local prototype.

## Execution and delivery

| Status | Requirements |
| --- | --- |
| Tested | Preserve branch history, existing behavior and regression suite. Establish the baseline and record continuation state. |
| In progress | Execute phases in order where dependencies permit, verify each phase, update roadmap and progress, record actual limitations and make local commits. |
| In progress | Final feature inventory, architecture, test and browser evidence, benchmarks, security audit, deployment instructions, blockers, limitations, Git history and readiness assessment. |
| Implemented | Work locally without purchases, pushes, force pushes or destructive operations. Obtain approval for irreversible changes. Keep SQLite development practical on Apple Silicon with 8 GB RAM. |

## Product modules

| Module | Status | Requirements |
| --- | --- | --- |
| Earth | Browser verified | Geographic maps, street basemap, 2D and pitched 3D geographic modes, coordinate and parcel identifier lookup, parcel drawing and vertex editing, history, footprints, measurement, layers, coordinate inspection, no-basemap fallback. |
| Earth | Tested | GeoJSON import/export and appropriate supported CRS transformations. |
| Earth | In progress | Spatial filters, property identifier and address coverage, legends. |
| Earth | Blocked | Satellite imagery in production requires a licensed provider. Terrain requires a suitable elevation provider. |
| Earth | Not started | Camera bookmarks, heatmaps and city-scale visualization. |
| Studio | Browser verified | Ring vertex editing, building-vertex and approximate grid snapping, numeric coordinates and elevations, undo and redo, approved amendments, composite preview, stepped and multi-floor properties, underground properties, perspective presets, clipping, explosion, wireframe, transparency and contextual inspector. |
| Studio | Tested | Concave polygons, holes, multipolygons, composite geometries, persistent records, authorization and validation. |
| Studio | In progress | Editable floors and layouts, elevation adjustment, continuous validation. |
| Studio | Browser verified | Orthographic view, side preset, saved-property hierarchy and isolation. |
| Studio | Browser verified | Direct 3D pointer dragging on simple draft rings, with exact coordinate undo and redo and refreshed validation. |
| Studio | Implemented | Accessible 3D vertex handles and arrow-key nudging. |
| Studio | Implemented | Fullscreen and camera shortcuts. |
| Studio | Browser verified | Insert a midpoint using a 3D edge marker, delete a focused vertex, move a selected edge, translate a simple ring in the local metric frame, and undo and redo with a refreshed WebGL preview. |
| Studio | Not started | Gizmos, edge snapping, numeric dimensions, geometry translation, building and property duplication, shared spaces, orientation cube and annotations. |
| Registry | Tested | Stable internal unit identity, human-readable proposed identifiers, parent/building links, checksums, uniqueness, duplicate prevention, serialized registration, signed basement elevations, multi-floor records, classifications, registration and amendment, historical identifiers and verification. |
| Registry | In progress | Ownership audit, lifecycle management and provenance. |
| Registry | Tested | Scoped spatial interest records and private instrument references on approved properties. |
| Registry | Tested | Private supporting PDF uploads with per-application access controls. |
| Registry | Not started | Configurable rights restrictions and spatial accuracy metadata. |
| Lifecycle | Tested | Property boundary amendments, immutable passport history, predecessor/successor amendments, ownership events, transactional approval and current approval serialization. |
| Lifecycle | Browser verified | Same-building subdivision and merger proposals, independent approval, source and successor passport navigation and persistence on reload. |
| Lifecycle | Tested | Extruded volume conservation, gap and overlap rejection, rollback, stale proposals, preservation of unit identities and historical identifiers, and protection of recorded rights. |
| Lifecycle | Not started | Rights transfer and building-level restructuring, graphical subdivision. |
| Lifecycle | Blocked | Simultaneous approval integration tests on PostGIS require a running PostGIS instance. |
| Rights | Browser verified | Restricted recording, shared easement and access coexistence, incompatible exclusive overlap rejection, and retained revocation history. |
| Rights | Tested | Host volume containment, recorded common-area, access, easement, utility, parking and restriction categories, private instrument references and authorization. |
| Rights | Browser verified | Cross-host conflict checks for recorded interests when either claims exclusive occupancy, with shared/shared coexistence and private instrument references. |
| Rights | Not started | Configurable restrictions, rights transfer and interests spanning multiple host properties. Review and document ISO 19152 principles and legal limitations. |
| Shield | Tested | Exclusive intersections, parcel overlap validation, building boundaries, invalid topology, bad elevation intervals, containment, supported volume computation, touching boundaries and height restrictions. |
| Shield | Browser verified | Property identifiers, interactive overlap volume/geometry, reviewer comments and approval/rejection resolution. |
| Shield | Browser verified | Nearby cross-parcel exclusive overlap detection in a common CRS and MSL frame, comparison overlay, and approval blocking. |
| Shield | Browser verified | Previous-approved comparison and synchronized side-by-side views for registered and historical volumes, with the existing intersection overlay. |
| Shield | Tested | Duplicate-volume and partial-overlap classification, blocking severity and exclusive-volume rule context. |
| Shield | Browser verified | Completed reviews retain the original spatial findings and comparison geometry. |
| Shield | Browser verified | Configured parcel setbacks in draft preview and final registration approval. |
| Shield | Not started | Cross-parcel indexed coverage, floor area ratio, detection of unauthorized construction, indexed candidate filtering. |
| Vision | Browser verified | PNG/JPEG, preprocessing, closed wall and room boundary detection, surveyed alignment, scale/rotation calibration, editable candidates and mandatory human correction. |
| Vision | Tested | PDF page selection, file validation and independently labelled synthetic room IoU. |
| Vision | In progress | Noise reduction, irregular-room coverage, quality indicators and evaluation precision/recall. |
| Vision | Browser verified | Independent surveyed calibration of two reviewed PDF boundaries, stacking by elevation and opening a prefilled composite registry draft. |
| Vision | Tested | Composite stack submission, approval and passport geometry. |
| Vision | Browser verified | Individual level replacement and removal, stack clearing and stale draft invalidation. |
| Vision | Not started | OCR, interior void extraction, door handling, automatic multi-floor reconstruction, and DXF and broader IFC/CAD/BIM support and fixture validation. |
| Verify | Browser verified | Public pages, QR, integrity checks, versioning, revocation, supersession, historical verification, privacy, snapshots, location reference, elevations and area/volume. |
| Verify | Browser verified | Snapshot-based 3D preview for intact active passports. |
| Verify | Browser verified | Dedicated active-passport PDF download with verification QR, record facts and digest. |
| Verify | In progress | Print layout verification. |
| Verify | Browser verified | Source and replacement passport lineage. |
| Timeline | Browser verified | Historical parcel/building editing and amendment/supersession workflows. |
| Timeline | Tested | Historical volumes in passport snapshots, registration events and ownership change history. |
| Timeline | Browser verified | Permission-scoped property events, historical version selection and aligned 3D overlays. |
| Timeline | In progress | Complete history across descendant units and date-based navigation. |
| AI | Not started | Permission-aware natural-language search and queries, disputed locale listing, exclusive overlaps, unverified commercial properties, height violations, version comparison, rejection explanation, missing documents, ownership summaries, map/studio results, document extraction, inconsistencies, recommendations, uncertainty, deterministic fallback, configurable providers and injection defenses. |
| Analytics | In progress | Persisted counts, classifications, verification and status. |
| Analytics | Browser verified | Monthly submission counts by current status, mean review time, and permission-scoped CSV export. |
| Analytics | Not started | Broader trends, conflict distribution/severity, heatmaps, utilization, density, vertical development, historical growth, additional processing-time metrics, volume statistics, spatial analysis and additional report exports. |
| Administration | Tested | Backend officer scope, permissions, object-level registry access, review, approval/rejection and ownership audit events. |
| Administration | In progress | Government officer, surveyor, registrar, owner and public roles, user management, conflict resolution and activity history. |
| Administration | Browser verified | Supporting document decisions and private attachment download. |
| Administration | Not started | Notifications, configurable approval requirements and spatial rules. |
| Connect | Tested | GeoJSON import/export for supported records. |
| Connect | Tested | KML export of parcel, building and active-unit footprints. |
| Connect | Browser verified | KML Polygon and MultiGeometry footprint intake into the parcel editor. |
| Connect | Browser verified | Optional IFC4 rectangular and straight-sided profile intake, including interior holes, with explicit georeferencing, space selection by GlobalId and batch draft preparation with overlap reporting. |
| Connect | Browser verified | Parcel CSV export and footprint intake with explicit EPSG:4326 WKT and parcel selection. |
| Connect | Tested | Surveyed DXF conversion for one closed straight-sided lightweight polyline. |
| Connect | Not started | General IFC/BIM, broader DXF support, CityGML, survey and registry datasets, OGC interfaces. Investigate LiDAR, LAS/LAZ, drones, photogrammetry, 3D Tiles, reconstruction and imagery change detection. |
| Digital Twin | Browser verified | Multiple parcels, examples of residential/commercial/mixed-use development, underground and composite property geometry, selected property inspector and status styling. |
| Digital Twin | Not started | Urban-scale hierarchies, citywide status layers and history, spatial filtering, level of detail and large-scene optimization. |

## Design, delivery, security and evidence

| Track | Status | Requirements |
| --- | --- | --- |
| Design | In progress | Original branding, landing page, cohesive shell, workspace tooling, inspector, layer manager, theme, responsive layouts, typography, spacing, icons, transitions, loading, empty states, error recovery, tables, validation feedback and accessibility. |
| Design | Browser verified | Shared responsive navigation, officer tools, dashboard masthead and primary links. |
| Design | Browser verified | Responsive registry layout and local React application panel with search, status filters and empty states. |
| Design | Not started | Command palette, complete keyboard coverage, resizable panels, collapsible navigation, floating toolbar, reusable design system and production assets. |
| Architecture | Tested | Django/MapLibre/Three.js structure, SQLite, database migrations, environment configuration, integrity constraints and transactional approvals. |
| Architecture | Blocked | Actual PostGIS integration, spatial indexes, migration performance and concurrency rehearsal require a live PostGIS instance. Compose pilot exists. |
| Architecture | In progress | Modular architecture, typed interfaces, REST docs, SQLite-to-PostGIS transfer and rollback. |
| Architecture | Tested | Application liveness and database readiness probes, SQLite backup and recovery rehearsal. |
| Architecture | Implemented | GitHub Actions checks for SQLite, a PostgreSQL/PostGIS service and the React bundle. Hosted execution pending. |
| Architecture | Not started | Workers, geometry caching, structured logging, production assets, PostgreSQL backup/recovery procedures, automated deployment and verified production deployment. |
| Security | Tested | Authentication, CSRF, existing staff and object-level checks, file/type/size validation, public record redaction and verification privacy. |
| Security | In progress | Session/secret configuration, backend validation, injection review, authorization audit, audit integrity and production settings. |
| Security | Not started | Rate limiting, dependency scans, backup protection, full access-control security audit and AI prompt-injection testing. |
| Testing | Tested | Existing suite, unit/integration/API/SQLite/authorization tests and geometry fixtures for convex/concave, holes, multipolygons, composite/overlapping components, adjacent/vertical separation, underground and invalid input. |
| Testing | Browser verified | Selected geographic, registry, Three.js, passport and floor-plan workflows with recorded evidence in PROGRESS.md. |
| Testing | Not started | Comprehensive browser suite, accessibility, concurrency, expanded numerical precision cases. |
| Testing | Tested | Subdivision, merger, volume conservation, cross-parcel and spatial interest regressions. |
| Benchmarks | Tested | SQLite synthetic scan timing at 1,000/10,000/100,000 units and independently labelled examples. |
| Benchmarks | Not started | Diverse labelled sets including no-conflict, dense, simultaneous, irregular, composite, shared and concurrent cases. Report precision, recall, FP/FN, median/P95, memory, query and renderer latency, and independently labelled floor-plan accuracy. |
| Demo | Tested | Repeatable synthetic parcels, towers, underground, concave geometries, registration, amendments, pending and conflicts. |
| Demo | In progress | Representative commercial, residential and mixed-use examples with composited properties and revoked/superseded passports. |
| Demo | Not started | Shared, subdivided and merged fixtures and complete guided demonstration mode. |
| Docs | Implemented | README, PROGRESS, AUDIT, IMPLEMENTATION_PLAN, ARCHITECTURE and this roadmap. |
| Docs | Not started | DATABASE_SCHEMA, API, GEOMETRY_ENGINE, IDENTIFIER_SPECIFICATION, SECURITY, TESTING, BENCHMARKS, DEPLOYMENT, USER_GUIDE and CHANGELOG as dedicated references. |

## Phase checkpoints

1. Baseline, audit and roadmap.
2. Interactive modelling and studio.
3. Subdivision, merge and lineage.
4. Legal rights and cross-parcel conflicts.
5. Conflict investigation.
6. Multi-floor processing and BIM.
7. PostGIS and database deployment.
8. Interface and design system.
9. Geospatial copilot and documents.
10. Temporal mapping, analytics and administration.
11. Interoperability and digital twin.
12. Security, performance and deployment.
13. Regression and readiness audit.

The definition of done covers the complete path from workspace and parcel location/drawing through floor-plan correction, building and composite modelling, rights, identification, conflict review, passport issuance, amendments/subdivision/merge, historical inspection, copilot, analytics, interoperable export and verified production deployment. Completion requires real persistent data, documented limitations and evidence for each workflow.

Studio pointer dragging, undo and redo, subdivision and merger, scoped legal interests, and nearby cross-parcel conflict review have recorded browser evidence. The current continuation checkpoint is recorded in PROGRESS.md.
