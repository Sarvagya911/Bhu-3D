# Bhu3D implementation progress

Entries are chronological. For current status, use the [roadmap](MASTER_ROADMAP.md) and the continuation checkpoint at the end of this file.

- The Django foundation and repository audit are committed on the development branch.
- The parcel builder accepts convex WGS84 parcel and building boundaries and computes parcel area when a boundary is provided. Legacy auto-generation remains available for demo records.
- Staff can draw unit footprints, submit them to the registry, and inspect calculated polygon intersections and overlapping elevations. The review page shows conflict volumes in Three.js. Approval recomputes conflicts within a transaction. Reviewers can reject a conflict with a recorded reason and the surveyor can submit corrected geometry.
- Approved units retain the submitted geometry and appear as prisms in the explorer. Public passports show a dated snapshot, verification QR, and an integrity check. Staff controls protect applications, while public search, explorer data and legacy certificate pages redact owner names and personal identifiers.
- Reviewers can revoke a passport with a required reason. The public verification URL reports revocation, while the original snapshot and reviewer audit fields remain stored.
- The identifier generator provides previews, with measured registration handled in the registry. Batch schedules use the Django checksum engine. New registry and batch references round-trip signed elevations in centimetres while the parser continues to read legacy identifiers.
- Parcel GeoJSON exports include validated public parcel, building and unit rings. Unit elevation intervals are exported as properties and unusable legacy geometry is counted in the response.
- The registry benchmark scanned 1,000 synthetic units, correctly finding one overlap on each of 10 runs. On this Mac and SQLite database the median was 37.63 ms and the maximum was 48.59 ms. Run `python3 manage.py benchmark_registry` to reproduce the scan. The benchmark rolls back its fixture data.
- At the baseline milestone the terminal could not bind a local server socket. See the spatial workspace results below for subsequent browser checks. The registry supports convex extrusions and a parcel-local approximate projection. It does not cover general 3D solids, concave footprints, cross-parcel conflicts, or survey-grade datum transformations.
- Full 2D geographic basemaps, edited parcel versions, subdivision and merging, configurable setbacks, passport supersession, PostGIS, broader performance testing, advanced analytics, AI and interoperability integrations remain pending.

## Spatial workspace milestone

- The local development server now binds to loopback. In-app Chromium browser checks covered dashboard, public verification, officer login, MapLibre streets and pitched map, registry and Three.js studio. Standalone Playwright could not launch the installed Chrome. Browser automation used the in-app browser's Playwright locators.
- Browser-verified on an isolated SQLite backup: navigate by coordinates, draw and save a parcel, edit a boundary from 611.84 m² to 699.57 m² and reload it, generate a building, select an approved unit from the map inspector, approve a unit and render its QR passport, block an intersecting approval with a rendered conflict overlay, approve an amendment, reload its version history, and confirm the old passport is superseded. The final workflow reported no browser console errors. Existing pages still emit the Tailwind CDN development warning.
- The first street tile provider returned blocked images in the browser. OpenFreeMap replaced it and rendered with attribution. The no-basemap mode retains registry overlays. Satellite imagery is supported through configuration and was not tested without a licensed provider.
- The editor supports adding, dragging and removing vertices, undo and redo, GeoJSON Polygon import, boundary history overlays and local WGS84 ellipsoid measurements. Django checks parcel overlap, building and unit containment, and stale revisions. Multiple buildings support individual above-ground and basement storey heights. Geometry can be edited while retaining earlier revisions.
- The studio supports an opacity slider, horizontal clipping, existing floor isolation and exploded views. Registry conflict checks are available before submission, and approved geometry and altitude bounds survive reload. Staff with ownership permission have separate access to audited ownership changes captured by Django admin.
- Registry scan benchmarks on SQLite with one independently labelled hit each time recorded 42.54 ms median over five runs at 1,000 units, 281.54 ms over five at 10,000, and 2,608.18 ms over three at 100,000. The maximums were 55.14, 283.59 and 3,314.35 ms respectively. Each dataset produced precision and recall of 1.0, zero false positives and zero false negatives. These are synthetic results, and most units in the larger runs are vertically separated. Separate analytic fixtures cover basement, containment, triangular clipping, touching boundaries and tolerance cases.
- Remaining limitations include convex footprints without holes, approximate local measurements, no automatic geocoding beyond registered addresses and coordinates, and no underground extrusion in the basemap. The detailed Three.js studio renders the stored above-ground and basement storey outlines. Analytic fixtures exercise co-ownership on a single unit. Independent overlapping easements and arbitrary solids remain outside the current conflict model. The SQLite/PostGIS transition is documented but has not been run. Legacy parcel/builder and direct database writes do not enter workspace geometry history. Satellite imagery needs a configured provider.

The final Django suite passed 26 tests, including all 21 tests from commit `869530a`. Django checks reported no issues and migration generation found no pending schema changes.

## Advanced geometry milestone

- GEOS and pyproj now validate and project legacy rings, concave polygons, interior holes and multipolygons. The registry checks containment and intersection in a shared metric CRS. Map and studio preserve parts and holes. Complex footprints can be edited as GeoJSON, and WGS84 single-ring footprints retain vertex editing.
- Shapely 2.2.0 and pyproj 3.8.0 were used for local validation. All 29 Django tests passed, including the original 26. New cases cover L-shaped approval, disjoint multipart registration, a footprint inside a hole, competing ownership overlap, export round-trip and invalid topology.
- Browser checks on a disposable SQLite backup opened the seeded concave unit in the studio and displayed a conflict review with a WebGL canvas and 2,371.05 m³ intersection. No browser console errors were reported in those checks. The seed was verified to be repeatable without a second insert.
- SQLite scans with the new engine recorded medians of 85.83 ms, 306.46 ms and 2,877.34 ms for 1,000, 10,000 and 100,000 units respectively. Maxima were 124.63 ms, 314.65 ms and 2,981.99 ms. These scans exercised one known overlap per fixture and are latency checks, with the more varied correctness cases covered separately by tests.
- A PostgreSQL/PostGIS pilot configuration and transfer rehearsal are documented. Docker, psql and a running PostGIS service were unavailable locally. Spatial indexes, integration tests and a database comparison remain pending.
- Floor-plan extraction, subdivision and merger operations, varying unit cross-sections by floor, advanced studio editing, cross-parcel unit checks, separately overlapping legal rights and broader performance fixtures remain pending.

## Floor-plan intake

- Staff can upload PNG/JPEG drawings, review OpenCV room candidates or trace a custom outline, georeference it with two surveyed points, and prefill the registry. The original image is not persisted. Placement does not create an application until the staff member submits the registry form.
- All 32 Django tests passed. On one independently labelled synthetic drawing, extraction found both closed rooms and no extra candidate. Both detected boundaries met the test threshold of 0.95 intersection-over-union. The workflow test covers upload, placement confirmation, registry submission and approval.
- Browser QA uploaded a synthetic drawing and verified two candidates and the selected boundary overlay on a scratch SQLite database. Calibration through approval was covered by Django tests.
- PDF import, open-door closure, interior void extraction and validation against real architectural drawings remain pending.

## PDF intake and composite properties

- The floor-plan tool accepts PNG, JPEG and PDF. Choose one PDF page before upload. A two-page synthetic test verifies blank-page behavior, candidate extraction from the selected drawing, invalid page handling and rejection of a corrupt file. PDF tests were automated.
- Staff can model different footprints at up to 16 elevation components, preview the composite volume and observed overlaps, submit for approval and inspect the saved result in Three.js. GEOS unions components within each band so overlapping components are counted once. New passports preserve component geometry, and the 2D export supplies projected footprints alongside the component definitions.
- Browser QA on a scratch SQLite copy created a stepped property with two different footprints, verified the 762.90 m³ draft preview, approved the application, verified the passport integrity and opened the saved unit in the 3D explorer. No console errors were reported in those checks.
- All 38 Django tests passed, including the original 32. Exact synthetic cases cover 112 m³ union volume, 28 m³ composite overlap, interior voids, adjacent height boundaries, an invalid envelope, passport payload and 3D/GeoJSON export.
- Editing remains a section-by-section footprint workflow with interactive 3D preview. Direct 3D vertex manipulation, snapping, subdivision and merging, shared legal rights, multi-floor plan management and broader extraction benchmarks remain pending. The local PostGIS pilot is still unverified.

## Registry footprint editing

- Registry ring drawing now supports draggable handles, building-vertex snapping, an optional approximate local 1 m grid, and undo/redo for drawing and component controls. Hold Alt to bypass snapping. Polygon and multipolygon GeoJSON remain editable in the footprint field.
- Browser QA verified vertex creation, dragging, building-corner snapping, undo and redo. All 38 Django tests passed. Direct manipulation of the 3D mesh and the remaining lifecycle and floor-plan items are still pending.

## Advanced studio update

- Added perspective and orthographic explorer cameras, a side preset, object
  hierarchy, unit isolation, fullscreen and keyboard controls. Authorized users
  can follow the selected unit to its approved registry record.
- Registry drafts expose 3D vertex handles for an editable simple ring or selected
  composite component. The backend converts metric handle positions to geographic
  coordinates and validates the proposed geometry before the draft changes.
  Holes and multipolygons retain their existing registry input workflow.
- The live browser rendered the draft volume and its handles and verified the
  orthographic side view, hierarchy selection and isolation. The pointer test
  did not confirm a completed drag. The Django regression test verifies a valid
  vertex move, rejection of an invalid index and zero saved applications from preview.
- The Django suite covers 39 tests. JavaScript syntax and Git whitespace checks
  passed. No new performance measurements were made. PostGIS remains unverified
  because Docker and PostgreSQL tooling were unavailable.

## Authorized subdivision and merger

- Added same-building subdivision and merger proposals with independent
  review, geometry conservation, audit history and transactional approval.
  Replacement volumes use the registry's existing JSON geometry formats.
- Issued new identifiers and passports for replacement units while retaining
  source unit IDs and passport snapshots. Archived identifiers remain findable
  and are labelled superseded. Operational spatial views omit retired volumes.
- Verified a synthetic subdivision and subsequent merger in the in-app browser
  using separate surveyor and reviewer accounts and an isolated SQLite database.
  Confirmed source and successor passport links, integrity verification and
  persistence after reload. No browser console errors were recorded.
- All 44 Django tests passed in 6.639 seconds. Added tests for horizontal and
  vertical subdivision, merger, authorization, gaps, overlaps, rollback,
  stale proposals, and protection of recorded ownership. Actual concurrent
  execution and PostGIS remain unverified. No new performance measurements.

## Direct 3D editing verification

- 3D draft handles are projected focusable controls with larger hit targets and
  keyboard nudging. Undo and redo refresh the visible validation and preview.
- Live browser QA used the isolated SQLite fixture. A pointer drag moved a
  vertex, Undo restored the original coordinate JSON exactly, and Redo restored
  the moved coordinate JSON exactly. The refreshed preview reported 1,061.78 m³.
  The browser reported no console errors. The draft was not submitted.

## Cross-parcel conflict review and spatial interests

- Nearby cross-parcel volumes now use a shared projection and recorded MSL for
  exclusive conflict checks. The reviewer can isolate an individual conflict
  and compare the full registered volume and actual intersection. Amendments
  can overlay their previous approved boundary.
- Browser QA on isolated SQLite rendered the selected external conflict at
  1,308.04 m³ and confirmed approval was blocked. Browser QA also recorded
  overlapping shared interests, blocked an overlapping exclusive grant and
  verified the retained revocation history. No console errors were reported.
- The 46-test Django suite passed. Tests cover cross-parcel same-datum overlap
  and vertical separation, incompatible interests, containment, permission
  checks and public passport redaction. Live PostGIS remains unavailable.
- Three SQLite scans at each of 1,000, 10,000 and 100,000 synthetic units gave
  median 111.53, 402.57 and 3,398.20 ms. Maxima were 129.00, 406.64 and
  3,512.00 ms. Each scan had one labelled overlap, found every time, with no
  false positives. Most larger-fixture units were vertically separated.


## Reviewed level stacking and conflict classification

- Reconciled the local history against the roadmap. Commit `d6d0c1c` records
  direct pointer dragging and exact undo/redo. Commit `9618c46` records
  independent review, browser-verified split and merger workflows, and passport
  lineage. Commit `f79988f` records scoped interests and nearby cross-parcel
  review. Those workflows were retained.
- Reviewed PNG, JPEG and PDF boundaries can be calibrated independently to the
  same building and staged in ordered, non-overlapping elevation ranges. A
  composite registry draft uses the resulting level geometry and elevation
  envelope. Clearing the stack clears its saved prefill. Normal registry review
  and approval still apply.
- Live Chrome QA used a disposable SQLite database and a synthetic two-page PDF.
  Page 2 returned two candidates. The browser stacked reviewed 0–3 m and 3–6 m
  levels and reopened both components with a 0–6 m registry envelope. Django
  tests cover overlap rejection, approval and retention in the passport.
- Conflict review now distinguishes duplicate registered volumes from partial
  overlaps using the common-frame intersection and both source volumes. Both
  are blocking and display the applicable exclusive-volume rule. The existing
  cross-parcel test now checks both labels and vertical separation.
- All 47 Django tests passed. Django checks and migration drift checks passed.
  No live PostGIS server, Docker or PostgreSQL command-line tools were available
  in this checkout's environment.

## 3D edge insertion and vertex deletion

- Simple rings and simple-ring composite sections now expose midpoint edge
  markers and support Delete on a focused vertex. Server-side checks reject
  invalid rings. Accepted operations update only the draft and share its undo
  and redo history.
- Live Chrome QA displayed the WebGL canvas, inserted one vertex, deleted it,
  and verified exact serialized geometry after undo and redo. Automated tests
  reject deletion from a triangle and confirm preview edits do not save records.
- All 48 Django tests passed. GeoJSON polygons with holes and multipolygons
  continue to use the coordinate input for topology edits.

## Numeric draft translation

- The registry translates a selected simple ring in the same metric CRS used
  for inspection. The full proposed volume must still satisfy boundary and
  elevation constraints. An invalid shift leaves the draft intact.
- Live Chrome QA shifted a draft 2 m east and 1 m south, verified exact undo
  and redo, and rejected a 300 m shift outside the boundary. All 49 Django
  tests passed, including projected offset and containment assertions.

## React registry panel

- The registry has a responsive layout and a locally built React list for
  the latest 100 authorized records, with unit/building search, status filters,
  and clearer empty states. Existing Django form and Three.js draft controls
  remain in the registry.
- Chrome QA verified search, combined filters, the no-match state, and links
  to application details with two synthetic records. The full 49-test Django
  suite passed.

## Shared navigation and dashboard redesign

- Added a compact shared navigation system, officer tools menu, keyboard
  focus styling and a skip link. The dashboard now leads with the map and
  3D explorer, with a layered parcel illustration and existing live metrics.
  The map workspace shares the dark palette and retains its light theme.
- Chrome QA verified the overview at desktop and narrow widths, the officer
  menu, and the route to the registry with its React panel and 3D editor.
  All 49 Django tests passed.

## Numeric edge movement

- A verified simple ring exposes edge selection in the registry, including
  the closing edge. One offset moves both endpoints in the local metric CRS.
  Server validation rejects self-intersection before the edit reaches the
  draft history.
- Chrome QA moved the closing edge, confirmed that the other two vertices
  stayed fixed, and verified exact undo and redo with the WebGL canvas.
  Updated the dashboard regression to cover the new title and primary links.

## Cross-host spatial interests

- Existing occupancy rules now apply across approved hosts. Comparison uses a
  common metric projection and MSL elevation, with the approved passport
  elevation as the plinth reference when present. Revoked interests are
  excluded. Cross-host error messages omit the other instrument reference.
- Chrome QA recorded a shared interest and confirmed an exclusive conflict was
  blocked without disclosing the neighboring instrument. All 51 Django tests
  passed, including a vertically separated grant and a successful retry after
  revocation. Candidate filtering uses an application-level scan.

## Linked 3D conflict comparison

- A selected registered or previously approved volume can be shown in a
  second WebGL pane. Both panes share the same translation origin, initial
  framing, and orbit controls. Registered overlap remains visible in both
  panes. The overlay remains available and is the default.
- Chrome QA rendered the default and selected overlays, switched to two
  WebGL views, confirmed a zoom gesture changed both camera positions
  identically, and returned to the overlay. An amendment also rendered the
  previous approved volume alongside the proposal. The 51-test Django
  suite passed and the JavaScript syntax check passed.

## Historical spatial review evidence

- Completed registration approvals and rejections save the spatial evidence
  computed under the review transaction. If invalid geometry prevents
  inspection, a rejection retains that validation finding. Existing reviews
  without a snapshot label any recomputed geometry as current.
- Chrome opened a synthetic rejected review after the conflicting registered
  unit moved and rendered both historical comparison panes with the original
  545.02 m³ overlap. All 52 Django tests passed, including duplicate-review
  protection, validation failures, and passport separation.

## Configured registry setbacks

- Staff with parcel administration access can set a minimum horizontal
  setback in metres. Registry drafts and transactional approval use the same
  inward-buffered parcel envelope in the local metric projection. A blank
  value or zero applies no setback. The configured distance applies to the
  horizontal footprint at every elevation.
- Chrome confirmed that a draft near a concave parcel notch displayed the
  10 m setback error and the reviewer could not approve it. All 53 Django
  tests passed, including a valid inset, an empty buildable envelope, and
  retention of the reviewed setback after the configured distance changes.

## Individual floor-plan corrections

- An officer can replace or remove an individual reviewed level. Failed
  validation retains the existing level, and accepted changes invalidate
  earlier registry prefills. The 54-test Django suite passed.
- Chrome verification remains pending. The shared Chrome profile could not
  be reopened after the disconnect, and isolated headless Chrome exited
  during startup on the Mac.

## Production health checks and CI

- Added uncached, read-only application liveness and database readiness
  endpoints. A database error returns HTTP 503 from readiness while
  liveness remains available. All 56 Django tests passed.
- Added GitHub Actions checks for Django regressions, migration drift and
  React bundle drift. Hosted execution remains pending since this work
  stays on the local branch. Docker and psql were unavailable for a live
  PostGIS run.

## SQLite backup and recovery

- A management command takes a read-only, integrity-checked SQLite backup
  and publishes it without replacing an existing file. Verified a committed
  WAL-backed fixture and reopened a separate backup of the synthetic
  floor-plan database through Django. All 57 Django tests passed.
- Chrome became reachable again. Automatic approval review blocked the
  synthetic browser steps that clear the floor-plan stack and remove a level.
  Django tests cover these operations. The full browser check remains pending.

## Chrome verification of floor-plan corrections

- On the disposable synthetic database, Chrome uploaded and placed two PDF
  levels, replaced the first, removed the second, and cleared the stack.
  Each correction rebuilt the expected registry prefill and returned HTTP
  409 for the earlier draft URL. Clearing left no reviewed levels.

## Passport volume preview and KML export

- The active, integrity-verified public passport now renders the stored
  geometry as an interactive 3D view, including composite elevation
  sections. The print stylesheet keeps the QR and registration facts
  together and omits the interactive canvas. Chrome rendered the WebGL
  view and QR. Automated tests cover composite sections and exclusion
  of revoked and tampered records.
- Parcel KML exports include public horizontal footprints and elevation
  metadata. Multipolygons and interior rings are retained and retired
  units are excluded through the common export logic. Verified the
  download and parsed three synthetic placemarks over HTTP. All 58 Django
  tests passed.
- Live PostGIS remains unavailable locally. IFC import still requires the
  verified georeferencing fixture described below.

## Passport PDF and KML footprint intake

- Active, integrity-verified public passports offer a PDF containing the
  registered facts, verification address, QR and integrity digest. The same
  activity rules apply to the PDF as to the HTML record.
- The parcel editor accepts KML 2.2 polygon footprints, including multipart
  geometry and holes. A Bhu3D export's single labelled parcel is selected
  when building and unit placemarks are also present. Elevation coordinates
  are excluded from footprint import and normal parcel validation applies
  on save.
- Chrome loaded an exported parcel into the editor, checked multipart and
  hole decoding, rejected an ambiguous KML file, and received an attached
  PDF. All 59 Django tests passed, including extraction of PDF text and
  denial of tampered records.

## Georeferenced IFC4 space intake

- Installed and verified the optional IfcOpenShell toolchain. A local command
  converts a single IFC4 rectangular space with an explicit metre-based EPSG
  map conversion and confirmed mean sea level datum. The command uses the
  normal registry geometry checks and emits editable draft JSON.
- A synthetic fixture verified a 90-degree map rotation, four surveyed-frame
  corners, and a range of 5–8 m above the registry plinth. Tests reject absent
  map conversion, unknown datum and tilted extrusion. All 61 tests passed.
- Chrome loaded the generated JSON and rendered the 179.97 m³ draft in 3D.
  No registration was submitted during browser QA. No external survey file
  has been used for verification.

## Concave IFC profiles and multi-space selection

- Straight-sided closed polylines now retain their concave corners. The
  importer reconstructs both caps from the mesh and checks that they match.
  Multi-space files require an explicit GlobalId to select one space.
- Chrome rendered a six-corner synthetic draft at 155.97 m³. Django tests
  verify the known concave area, mapped elevations and invalid selections.

## IFC interior voids

- Straight-sided profiles with interior rings now retain their voids in
  registry drafts. The importer validates the ring topology and checks
  both reconstructed caps before exporting the footprint.
- All 63 Django tests passed. The synthetic fixture measured 56 m² in its
  map CRS after subtracting the 4 m² opening. Chrome loaded two rings and
  rendered the draft at 167.97 m³ in the registry.

## IFC batch drafts and parcel CSV exports

- Repeat `--space-guid` to prepare up to 16 validated drafts for one
  building. The command parses the IFC file once and reports overlaps
  between selected spaces. Officers can load and review each draft in the
  registry. Normal registration remains an individual decision.
- Parcel CSV exports reuse public footprint filtering and include WKT,
  elevation metadata and a count of skipped geometries. Spreadsheet formula
  markers in text fields are escaped.
- Chrome verified selecting a space from a two-space batch, the overlap
  note, and the CSV attachment. All 64 Django tests passed.

## CSV parcel footprint intake

- The parcel editor loads a single CSV parcel row or one explicitly selected
  by identifier. The server validates 2D EPSG:4326 WKT and returns an editable
  draft without saving a parcel. Polygon holes and multipolygons are supported.
- Chrome loaded a parcel export back into the editor with all four vertices.
  All 65 Django tests passed, including a polygon with a hole, ambiguous row
  selection, unsupported CRS, access control and the upload size limit.

## DXF footprint conversion and hosted PostGIS checks

- Added an optional DXF converter that selects one closed lightweight
  polyline by layer and uses the stated projected EPSG CRS to produce
  editor-ready WGS84 GeoJSON. A synthetic test verifies the expected corners
  and rejects curved or ambiguous outlines.
- Added a hosted PostGIS regression job and a concurrency test which checks
  that exactly one of two simultaneous overlapping approvals commits. The
  local suite passed 66 tests and skipped this PostGIS-only test. No hosted
  run or local database service was available for verification.

## Registry analytics

- The registry now reports monthly application counts by current status
  and mean review time over a twelve-month window. The screen and CSV
  apply the same application visibility rules as the registry.
- Chrome verified approved and rejected records and the CSV attachment.
  The Django suite passed 67 tests and skipped the PostGIS-only test.
  Automated assertions cover date grouping, review duration, access scope,
  and CSV parity.

## Registry supporting documents

- Applicants can attach up to eight PDFs while a registration is pending.
  Downloads are scoped to the submitting officer and authorized reviewers,
  and document statuses and review notes are retained privately. Document
  decisions are independent of the registration decision.
- The Django suite passed 68 tests and skipped the PostGIS-only test.
  Chrome verified a rejected document and review note plus the private
  PDF attachment. The upload and review changes were tested in Django.

## Property timeline and historical geometry

- Registration details link to a scoped timeline with submission, review,
  passport revocation, and eligible ownership, spatial-interest and
  restructuring events. Historical passport volumes share a parcel-local
  coordinate frame for comparison. The version picker compares intact
  snapshots belonging to the same registered unit.
- Chrome rendered the blue and amber overlay for a synthetic
  property with two approved versions. The Django suite passed 68 tests
  and skipped the live PostGIS test.

## College presentation scope freeze and functional wrap-up

- Started from `9285d08`, the current local descendant of the requested
  `0fcd73c` baseline. Retained analytics, documents and timeline functionality.
- Added four repeatable synthetic parcels, including an eight-storey
  residential tower, commercial sites, basements, irregular multi-floor
  properties, clear pending applications and visible overlap examples.
  Two consecutive seed runs on migrated SQLite added four, then zero parcels.
- Added live dashboard metrics for active approvals, pending registrations,
  verified passports, conflict findings, and residential/commercial mix.
  Removed misleading official-issuer and fabricated signature wording from
  legacy views and removed the admin link from presentation navigation.
- Served core map, WebGL and QR assets locally. Added a map startup mode
  without a street provider. The street basemap and decorative web fonts
  and icons still use external services.
- Chrome rehearsed identifier and coordinate search, GeoJSON parcel import,
  boundary revision through the editor, and three-storey building generation
  with a basement. It rendered saved units in the 3D explorer, registered
  a valid two-floor unit, blocked an overlapping approval, and rendered
  the 2,730.83 m³ intersection in overlay and split views.
- Chrome rendered the QR and opened its public verification URL, checked
  the registered identifier checksum and downloaded the PDF. It uploaded
  a two-page drawing, extracted two candidates from page 2, calibrated a
  reviewed room and opened its registry draft.
- A browser rehearsal amended an approved unit, then split and merged it
  using two reviewer accounts. Chrome opened the merged passport from a
  fresh Django process using the same SQLite file and read the saved
  parcel revision and replacement unit.
- The final regression suite ran 70 tests. 69 passed and the live PostGIS-only
  test was skipped. Django configuration and migration-drift checks passed.
- Physical phone QR scanning and printing were outside this rehearsal.
  Verification used the same on-screen QR URL and the dedicated PDF route.

Functional scope is frozen. Premium UI/UX is the next milestone.

## Presentation UI refresh

- Started the design milestone from `74890a6`. See
  [UI_UX_ROADMAP.md](UI_UX_ROADMAP.md) for implemented changes and continuation.
- The first pass updated overview, navigation, persistent appearance, map, studio,
  registry and selected public and staff templates. It adds no schema or API changes.
- Django regression suite reported 69 passed and one PostGIS-only skip. The
  production React bundle built successfully.
- Chrome on the synthetic rehearsal database confirmed command search and focus,
  live overview metrics, map and studio WebGL canvases, cross-page light theme
  persistence, public parcel lookup, and the authenticated React status filter.
- Conflict findings now label area and volume separately. Updated two existing
  display assertions for the new label. The complete Django suite still reports
  69 passed and one PostGIS-only skip.

## Interactive presentation and responsive refinement

- Added a lazy local Three.js landing model, with a static fallback and
  explicit rotate instructions.
- Refined parcel and scene selection, passport verification, lifecycle
  workflows and supporting record layouts.
- Chrome rendered the landing model and exercised a two-theme layout sweep
  across 19 application routes at the six requested widths. The sweep found
  narrow Studio and timeline overflow, addressed by viewport and control
  sizing changes.

## Canvas-first workspaces

Moved the Studio's scene controls into a separate dock and kept property
details in the contextual inspector. On narrow screens the dock sits below
the model. Tightened the map panels. Browser checks on the rehearsal dataset
confirmed no-basemap parcel inspection and the Studio scene hierarchy.

## Map and Studio visual clarity

Added a compact map key, clearer parcel and building styling, and a gold
outline for the selected parcel or unit. The Studio has a brighter ground
grid and floor outlines, with an amber highlight for the active unit.
Map and Studio links carry the parcel and available unit selection, including
the no-basemap preference when returning to the map. The regression suite
reported 69 passed and one PostGIS-only skip.

## Animated landing model and Studio hierarchy

The landing hero now starts a locally rendered building animation, with an
amber floor highlight, a basement and an exploded floor stack. It supports
pausing, respects reduced motion and suspends animation offscreen. The Studio
adds a building and unit filter to the model hierarchy. Existing model and
property inspector controls remain available. Django reported 69 passing
tests and one PostGIS-only skip.

## Rotating Earth on the homepage

The homepage introduces Bhu3D with a rotating globe, atmospheric lighting and
a pause control. Rotation respects reduced-motion preferences and stops when
the globe is offscreen or the tab is hidden. A static illustration is
available when WebGL is unavailable. The globe uses a locally bundled
2048 × 1024 WebP surface rasterized from the Natural Earth 1:110m land layer.
The Studio continues to show actual parcel and property geometry.

The homepage now layers the supplied React Bits NeonGlyphs component behind
Earth. A cool palette and reduced rendering resolution keep the glyphs
secondary to the globe. The rotation control pauses both layers.

The homepage uses the supplied React Bits DitherVeil component on a world map
below the rotating Earth. It loads as the panel enters the viewport and offers
a full-color view through a keyboard-accessible button.


### 30 November 2026 — React Bits Topography theme

Integrated the actual Topography JavaScript/CSS source from the React Bits
registry (license retained in frontend/REACT_BITS_LICENSE.md). The shadcn CLI
was blocked by its registry proxy; the same registry files were installed
directly. No extra runtime dependencies were required.

Both shared page shells mount a fixed blue contour landscape beneath content
with the requested props, pointer lift, click pulses, reduced-motion support,
hidden-tab pausing and DPR capped at 1. Charcoal panels, cool white text and
blue accents replace the green branding. Light mode synchronizes the shader
and palette. The earlier world-map background is overridden; CursorGrid is
removed from sources, templates and bundles. Data/status colors retain their
meaning. The 3D Studio ground and fog also use the charcoal palette.

Validation: React production build and Django system check passed. Browser
observed animated contours on the homepage and the charcoal registry form;
light-mode inspection exposed hero text contrast issues, corrected in the
shared theme. Full functional regression was not rerun for this visual change.

### 30 November 2026 — Matte glass content surfaces

Added shared 14px matte backdrop tokens for dark and light themes and a reusable
React `MatteGlass` wrapper. The Django shell applies translucent content panels
to the registry, analytics, builder, generator, audit, floor-plan importer,
restructuring, lifecycle history, verification, login, and overview metrics.
Form controls use a darker inset tint and clear focus borders. Map, Three.js,
QR, and PDF passport surfaces remain unblurred. The existing animated
Topography remains the backdrop.

Browser inspection covered the visible staff pages and public verification in
the in-app browser, plus Chrome at 390px mobile emulation on the floor-plan page.
Chrome reported 390px document width with no horizontal overflow and computed
`blur(14px)` / 0.62 opacity on the dark content panel. Dark and light screenshots
were inspected. Chrome floor-plan console showed no JavaScript errors; an existing local
Tailwind runtime emitted its production-use warning. The current local database has no
registration applications, so detail and timeline populated states were not
visually exercised in this pass. Django regression suite: 72 tests, one skip.
