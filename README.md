# भू-3D | Bhu-3D Cadastre
## 3D ULPIN Generation & Vertical Property Mapping System
**Project:** Independent cadastral prototype inspired by India’s land-record modernization work.
**Problem Statement (Serial No. 11):** *3D ULPIN Generation and vertical Property Mapping System*  
**Model references:** ISO 19152 Land Administration Domain Model and India’s DILRMP. Bhu3D vertical identifiers and passports are proposed project records.

**College presentation:** Use the [demo guide](DEMO_GUIDE.md) to set up a separate
SQLite database, seed four synthetic parcels, and run through the core workflows.
The functional scope is frozen in [MASTER_ROADMAP.md](MASTER_ROADMAP.md).
The [presentation design roadmap](UI_UX_ROADMAP.md) tracks the interface refresh.

---

## 🏛️ Executive Summary

Under the Digital India Land Records Modernization Programme (DILRMP), the Government of India introduced the **Unique Land Parcel Identification Number (ULPIN)**, or **Bhu-Aadhaar**, as a 14-digit alphanumeric identification for 2D land surface parcels.

However, modern urban and peri-urban centers have high-density vertical developments:
- **Subterranean Strata (-Z):** Underground Metro rail tunnels, multi-tier basements, automated parking bays, and underground retail concourses.
- **Surface Plinth (Z=0):** Ground level retail showrooms and public plazas.
- **Superstructure (+Z):** Multi-story residential condominiums, high-rise apartments, and commercial office towers.
- **Air Rights / Aerial Strata (Top):** Rooftop solar power generation grids, helipads, and telecommunication infrastructure.

Traditional 2D land records club multiple vertical owners under a single ground parcel or completely lack volumetric legal definition. **Bhu-3D** solves this national challenge by extending Bhu-Aadhaar into a full **3D ULPIN Generation and Vertical Property Mapping System**.

---

## 📐 3D ULPIN Standard Specification Format

Each volumetric unit receives a cryptographically deterministic 3D ULPIN:

```
<BASE_14_DIGIT_ULPIN>-<STRATA_REALM>-<FLOOR_CODE>-<UNIT_ID>-<Z_BOUNDS>-<CHECKSUM>
```

### Breakdown Example: `06GG0184920184-V3-F05-U502-Z1518-8A`

| Component | Code | Meaning |
| :--- | :--- | :--- |
| **1. 2D Base ULPIN** | `06GG0184920184` | 14-Digit Land Parcel Cadastre (State 06: Haryana, Gurugram centroid) |
| **2. Strata Realm** | `V3` | Superstructure Strata (+Z: Upper Floors) |
| **3. Floor Code** | `F05` | 5th Floor (`B01`=Basement 1, `G00`=Ground, `F01`..`F99`=Upper) |
| **4. Unit Identifier** | `U502` | Volumetric Sub-Parcel ID (Flat 502) |
| **5. Z-Bounds Code** | `Z1518` | Vertical extent: $Z_{min}=15.0m$ to $Z_{max}=18.3m$ above ground datum |
| **6. Checksum** | `8A` | 2-character polynomial verification parity (Luhn-Mod-36 / CRC) |

### Strata Realms Defined:
- `V1`: **Subterranean Strata (-Z):** Basements, Metro stations, subterranean parking.
- `V2`: **Ground Plane Strata (Plinth level):** Ground floor retail, lobby, open plaza.
- `V3`: **Superstructure Strata (+Z):** High-rise residential flats, corporate office suites.
- `V4`: **Air Rights / Rooftop Strata:** Rooftop solar installations, helipads, antennas.

---

## 🚀 Key System Features

1. **Interactive 3D Cadastre WebGL Explorer (Three.js)**:
   - Full 3D rendering of parcels, building footprints, and extruded volumetric units.
   - **Exploded View Slider**: Separates vertical floors along the Z-axis in real time to visually inspect interior units.
   - **Floor-by-Floor Slicing**: Inspect individual floor plans in 3D isolation.
   - **Strata Domain Filters**: Toggle Subterranean (-Z), Ground (0), Superstructure (+Z), and Air Rights.
   - **Color Modes**: By Strata Realm, By Unit Type, By Legal Status (Clear / Mortgaged / Disputed), or By Tax Compliance.
   - **Raycaster Inspection**: Click any 3D unit to pull up immediate cadastral metadata, volumetric dimensions, Undivided Share of Land (UDS %), and owner deeds.

2. **3D ULPIN Generation Engine & Batch Synthesizer**:
   - Single Unit Generator with real-time coordinate math and parity check.
   - Batch Synthesizer: 1-click generation of entire high-rise schedules with CSV export.

3. **Digital 3D Bhu-Aadhaar Certificate (e-RoR / Record of Rights)**:
   - Official Ministry of Rural Development e-RoR certificate layout.
   - Dynamic QR Code encoding official verification URL.
   - 3D Isometric schematic wireframe rendered on HTML5 canvas.
   - Complete legal chain of title, Undivided Share of Land (UDS %), and encumbrance certificate.
   - Print-ready and exportable to PDF.

4. **Automated Spatial Audit & Volumetric Conflict Detection**:
   - Master Plan building height violation audit (detects unauthorized vertical floor extensions).
   - Floor Area Ratio (FAR) compliance verification.
   - Volumetric overlap collision detection in $(X, Y, Z)$ coordinate space.

5. **Citizen & Registrar Property Verification Portal**:
   - Public search by 3D ULPIN, 2D ULPIN, Owner Name, Khasra Number, or Street Address.

---

## 🛠️ Quick Start Instructions

### 1. Requirements
- Python 3.14 was used for local validation.
- Install dependencies in a virtual environment.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

### 2. Replicate the demo database and migrate

Keep the bundled demo database pristine by using an ignored local copy. Do not overwrite an existing local database.

```bash
test -e db.local.sqlite3 || cp db.sqlite3 db.local.sqlite3
export DJANGO_DB_PATH="$PWD/db.local.sqlite3"
python3 manage.py migrate
```

Use the same shell for the server so it opens the migrated copy.

### 3. Launch the Server
```bash
python manage.py runserver 8000
```
Open **[http://127.0.0.1:8000](http://127.0.0.1:8000)** in your browser!

### 4. Admin Credentials
- **URL:** [http://127.0.0.1:8000/admin/](http://127.0.0.1:8000/admin/)
- **Username:** `admin`
- **Password:** `adminpassword123`

---

## Property registry demo

1. Sign in as a staff user. Create a parcel and building in **Strata Builder** with zero generated units. Use a convex surveyed WGS84 boundary, or leave the boundaries blank to use the sample rectangle.
2. In **Registry**, select that building, draw a convex unit, and enter its lower and upper elevations relative to the plinth. Click vertices around the perimeter in order.
3. Review and approve the submitted unit using a staff account with the Django `cadastre.change_registrationapplication` permission. A superuser also has this permission.
4. Submit another unit whose footprint intersects the first at the same elevation. Review the measured overlap and its red 3D overlay. Reject it with a reason, then submit corrected geometry for approval.
5. Open the approved property's passport, verify through its QR link, or use the browser's print dialog to save it as a PDF. A reviewer can revoke the passport with a reason. The same verification URL will show its revoked status.
6. Download parcel GeoJSON from the registration review page to use the saved footprints in a GIS viewer. Unit features include the recorded elevation bounds.

The registry models constant-section polygon extrusions. It accepts WGS84 rings and GeoJSON Polygon or MultiPolygon footprints with holes. GEOS validates and intersects the footprints in a parcel-local WGS84 azimuthal equidistant projection. The overlap check uses the recorded mean-sea-level elevations. Legacy units without usable footprints block approval when their elevation ranges overlap. The passport is a prototype record, with a SHA-256 integrity check against the stored snapshot. Its QR needs a server address reachable by the scanning device.

## 🧪 Automated Test Suite

Run the comprehensive unit and integration test suite:
```bash
python manage.py test
```
The suite covers identifier generation, checksum validation, geometry and conflict detection, review permissions, GeoJSON export, and the passport lifecycle.

To measure a conflict scan on 1,000 synthetic units, run `python3 manage.py benchmark_registry` against a migrated local database.

---

## 📁 Project Architecture

```
Bhu-3D/
│
├── manage.py                          # Django management CLI
├── db.sqlite3                         # SQLite database
├── README.md                          # Comprehensive documentation
│
├── bhu3d_core/                        # Project configuration
│   ├── settings.py                    # Django settings & installed apps
│   ├── urls.py                        # Root URL routing
│   └── wsgi.py
│
├── cadastre/                          # Core Cadastre & 3D ULPIN Application
│   ├── admin.py                       # Django Admin configuration
│   ├── models.py                      # ISO 19152 LADM 3D Cadastre models
│   ├── ulpin_engine.py                # 3D ULPIN mathematical generation engine
│   ├── views.py                       # Web views & REST API endpoints
│   ├── urls.py                        # Application URL routes
│   ├── tests.py                       # Automated test suite (10 tests)
│   └── management/commands/
│       └── seed_cadastre.py           # Realistic multi-strata demo seed script
│
├── templates/                         # User Interface Templates
│   ├── base.html                      # Government of India theme & navigation
│   ├── dashboard.html                 # Executive statistics & live syntax decoder
│   ├── explorer_3d.html               # Flagship Three.js WebGL 3D Cadastre Explorer
│   ├── ulpin_generator.html           # Interactive & Batch 3D ULPIN Generator
│   ├── bhu_aadhaar_card.html          # Digital 3D Bhu-Aadhaar Certificate (e-RoR)
│   ├── spatial_audit.html             # Automated Height & Volumetric Conflict Audit
│   ├── public_search.html             # Citizen Property Verification Search
│   └── parcel_builder.html            # 3D Strata & Multi-Story Parcel Builder
│
└── static/                            # Static asset directory
```

---

## 🇮🇳 Alignment with Government of India Initiatives

- **Ministry of Rural Development:** Fulfilling Problem Statement Serial No. 11 for modernizing land administration beyond 2D boundaries.
- **Department of Land Resources (DoLR):** Extending DILRMP Bhu-Aadhaar to vertical apartment units, condominiums, and subterranean assets.
- **Ease of Doing Business & Transparent Real Estate:** Eliminating fraudulent double-mortgaging of apartments through unambiguous volumetric 3D ULPIN title records.

## Spatial workspace

Open `/workspace/` or select **Workspace** in the navigation. Find an existing parcel by reference or address, or enter coordinates as latitude, longitude. Use the 3D button to pitch the map and show above-ground building and unit extrusions. The property studio retains basement and section inspection. The inspector lists buildings and measured units and links to parcel GeoJSON, the studio and registry.

Staff with the Django change-parcel permission can draw and revise boundaries. Staff who also have change-building permission can generate buildings and edit their footprints and storey schedules. Use the history selector to compare saved outlines. Amend an approved unit from its registration detail page to submit a new version. Its earlier passport remains accessible and shows that it has been superseded.

Set both `BHU3D_SATELLITE_TILES` and `BHU3D_SATELLITE_ATTRIBUTION` to enable a licensed XYZ satellite basemap. OpenFreeMap is the default street layer and the no-basemap option keeps your saved geometry visible independently of tile availability.


## Synthetic geometry demonstration

On a disposable development database, run `python manage.py seed_spatial_demo --reviewer <staff-username>` using an existing authorized reviewer. The command adds up to four labelled parcels with residential and commercial buildings, approved L-shaped suites, basements, amended property versions, and pending conflicts. Running it again after a successful seed adds no duplicate parcels.

In **Workspace**, search for **Synthetic**, open a tower and select a suite to inspect its 3D shape. In **Registry**, open **Demo collision** to see the measured intersection volume. Open the approved suite versions to compare the amendment and superseded passport.

## PostgreSQL and PostGIS pilot

SQLite remains the default. Docker Compose can provision a separate PostGIS database. The image is amd64 and uses emulation on Apple Silicon if the Docker runtime supports it. Configure a private `BHU3D_PG_PASSWORD` and install `requirements-postgres.txt`. Start `docker compose up -d --wait`, then run migrations and tests with `BHU3D_DB_BACKEND=postgres`. The test account needs permission to create a temporary database.

To rehearse a transfer, stop writers, make a SQLite backup, and export with `manage.py dumpdata --natural-foreign --exclude contenttypes --exclude auth.permission --exclude sessions` from that backup to a protected file outside the repository. After migrating an empty PostgreSQL target, load the fixture with `manage.py loaddata`. Check record counts, published passport hashes and the registry suite. To roll back the rehearsal, point the application at the original SQLite database. To roll back after any production writes, reconcile those writes before switching databases. Keep the original backup until the comparison is complete.

This pilot connects through Django's PostgreSQL backend. Geometry remains JSON and GEOS performs validation and calculation in the application. The indexed PostGIS query path and live database verification are pending.

## Import a floor plan

Staff can open **Registry → Import a floor plan** and upload a PNG, JPEG or PDF up to 5 MB. Images can contain up to 8 million pixels. For PDFs of up to 50 pages, enter the page number before uploading. Choose an enclosed-space candidate or trace a replacement outline. Match two image points to surveyed WGS84 coordinates to set scale, rotation and placement. After confirming the boundary, continue to the registry, supply the unit and elevation information, and submit it for normal approval.

The extractor works best with high-contrast closed wall lines. It proposes exterior boundaries of enclosed spaces. Open doorways, interior voids and noisy scans can require manual tracing. The candidate fill percentage describes image geometry. It provides no survey confidence score. CAD import is pending. PDF control points use the rendered preview’s pixel coordinates.

## Elevation components

In the registry, draw or enter the first footprint and its elevations. Use **Add elevation component** to add a different footprint above or below it. Select each component to draw its outline or change its elevations. **Check conflicts** displays the calculated volume and an orbitable preview of the draft and any intersections before submission. The approved model is available in the 3D explorer, with horizontal and vertical section controls.


### Registry frontend

Django serves the built React application panel with the registry page.
The panel searches and filters the latest 100 applications available to the
signed-in officer. To rebuild after editing the source, run `npm --prefix
frontend ci` and `npm --prefix frontend run build` from the repository
root. Commit the rebuilt static bundle alongside source changes. Starting
Django with the checked-in bundle requires no Node.js runtime.


## Health checks and CI

- GET `/health/live/` checks that Django can serve a request.
- GET `/health/ready/` also runs a lightweight query against the default
  database. It returns HTTP 503 if that query fails. Apply migrations
  separately before directing traffic to the application.
- GitHub Actions checks Django configuration, migrations and regressions
  and verifies that the checked-in React bundle matches its source build.


## SQLite backup and recovery

Run `python manage.py backup_sqlite /path/to/source.sqlite3 /path/to/new-backup.sqlite3`.
The command opens the source read-only, takes a consistent SQLite backup
and verifies it before publishing the new file. The destination directory
must exist and the destination file must be new. Keep backups private and
restrict access to the directory.

To rehearse recovery, preserve the original backup and use this same command
to create a separate recovery copy. Run `manage.py check` and inspect known
records with `DJANGO_DB_PATH` pointing at that copy. Apply any required
migrations to the copy before rechecking it. To switch an application to a
verified recovery copy, stop writers and explicitly change `DJANGO_DB_PATH`.


## IFC space intake

Install the optional toolchain with `python -m pip install -r requirements-ifc.txt`.
Run `python manage.py import_ifc_space model.ifc --building 1 --confirm-datum > draft.json`
with the selected registry building ID. Confirm that the model and building
use the same mean sea level reference before using the flag. The command
checks the parcel and building envelopes and reports observed overlaps
without saving a registration. Select the same building in the registry,
load the JSON under **Load an IFC draft**, and review the 3D preview before
submission.

The importer supports an IFC4 IfcSpace with one vertical rectangular or
straight-sided closed-profile extrusion and one explicit IfcMapConversion.
For a file containing multiple spaces, add `--space-guid <GlobalId>` to
select the space to import. Repeat the option with up to 16 distinct IDs
to generate one batch JSON. The registry loads one selected draft at a
time for review and flags overlaps between selected IFC spaces. The map CRS must have an EPSG
code and metre axes, and the vertical datum must explicitly identify mean
sea level. Use locally trusted STEP files up to 2 MB. The browser loads the
generated draft JSON. Straight-sided interior holes are preserved. Curved profiles, arbitrary
solids, automatic batch registration and automatic datum conversion remain outside
this workflow.


### Parcel CSV exports

Download CSV from the parcel inspector or registration review. The export
contains the public parcel, building and active-unit footprints as EPSG:4326
WKT, with available mean sea level bounds as separate columns. The
`X-Skipped-Geometries` header counts records omitted because their
footprints were unusable.

To load a parcel footprint back into the editor, choose the CSV using the
footprint file input. For files with multiple parcel rows, enter the desired
identifier before choosing the file. Intake accepts 2D WKT with an explicit
EPSG:4326 declaration. Review and save the draft through the usual workflow.


### Surveyed DXF footprints

Install the optional dependencies with `python -m pip install -r requirements-dxf.txt`.
Convert a trusted text DXF with
`python manage.py import_dxf_footprint parcel.dxf --epsg 32643 --layer parcel > parcel.geojson`.
Use the EPSG code supplied with the survey. The drawing must declare metre
units and contain exactly one closed, straight-sided lightweight polyline
on the selected layer. Open the output with the parcel editor's footprint
input and review it before saving.

The PostGIS CI job runs migrations and the Django suite against a disposable
PostgreSQL/PostGIS service. The concurrency test requires permission to
create the PostGIS extension in the test database. The application continues
to process spatial geometry in GEOS while indexed PostGIS queries are pending.


### Registry supporting documents

The submitter can attach up to eight PDFs of at most 2 MB while the application
is pending. Supporting documents are stored in the database, so database
backups also contain uploaded files. The submitter and officers with registry
review permissions can download them. Reviewers can accept or reject a
document once. Rejection requires a note. Document decisions are independent
of the application decision. The intake checks PDF file markers and size.
# Vercel deployment

Set these project environment variables in Vercel for Production and Preview:
`DJANGO_SECRET_KEY` (a stable, private random value), `BHU3D_DB_BACKEND=postgres`,
`BHU3D_PG_DATABASE`, `BHU3D_PG_USER`, `BHU3D_PG_PASSWORD`, and `BHU3D_PG_HOST`.
Set `BHU3D_PG_PORT` if your provider does not use 5432. The database must be
persistent PostgreSQL with TLS and the schema migrated before serving requests.
Use the deployment build command `python manage.py collectstatic --noinput` and
run `python manage.py migrate --noinput` against the same database during setup.
Do not run migrations on each serverless request. Vercel supplies `VERCEL` and
`VERCEL_URL` automatically; the production alias `bhu-3d.vercel.app` is included.
For additional custom domains set `DJANGO_ALLOWED_HOSTS` and
`DJANGO_CSRF_TRUSTED_ORIGINS` as comma-separated hostnames and HTTPS origins.
Local development continues to use SQLite without any cloud service.
Production uses HTTPS redirects, secure cookies, and a one-day HSTS policy.
Email delivery is not part of the current workflow; if enabled later, configure
`DJANGO_EMAIL_HOST`, `DJANGO_EMAIL_PORT`, `DJANGO_EMAIL_USER`,
`DJANGO_EMAIL_PASSWORD`, and `DJANGO_EMAIL_USE_TLS` for a real SMTP provider.

