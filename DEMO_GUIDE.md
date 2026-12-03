# Bhu3D presentation guide

**3D ULPIN Generation and Vertical Property Mapping System**

## Objective

One land parcel can contain independent property volumes above and below
ground. Bhu3D models those volumes in 3D, catches incompatible overlaps and
lets a reviewer register a valid property with a verifiable project passport.
The vertical identifier is a proposed Bhu3D extension for this college project.

The stack uses Django, SQLite, Shapely, pyproj, MapLibre, Three.js and a small
React registry panel.

## Start on your Mac

Use Python 3.14 and run once from the repository root.

```bash
python3.14 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
mkdir -p .demo
export DJANGO_DB_PATH="$PWD/.demo/presentation.sqlite3"
python manage.py migrate
python manage.py createsuperuser --username demo-reviewer --email demo@example.invalid
python manage.py seed_spatial_demo --reviewer demo-reviewer
python manage.py runserver 127.0.0.1:8000
```

The local `admin` account is already a superuser in the demonstration database.
After signing in as admin, open **Officer tools → Manage staff accounts** or
`/staff/accounts/` to create staff sign-ins. Staff receive all cadastre workflow
permissions, including review, but cannot create or remove other accounts.
Removal deactivates an account when its identity must be retained on audit records.

Choose a local password when prompted. Use the username `demo-reviewer` with
that password. To demonstrate an independent restructuring decision, create
another local reviewer with `python manage.py createsuperuser --username demo-second --email second@example.invalid`.
Create the accounts once. You can rerun the seed command before rehearsal.
Set the same `DJANGO_DB_PATH` again whenever you open a new terminal.

Open [the overview](http://127.0.0.1:8000/) in Chrome. The renderer and QR
libraries are served locally. Live streets need network access to
OpenFreeMap. If tiles fail the editor retains the geometry. To bypass the
street provider from the start, open [the workspace without a basemap](http://127.0.0.1:8000/workspace/?basemap=none).
Icons and web fonts may use the network.

For phone QR verification, use a trusted common Wi-Fi network. Run
`DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,<MAC_LAN_IP> python manage.py runserver 0.0.0.0:8000`
after replacing `<MAC_LAN_IP>` with the actual address. Open the passport
on the Mac using `http://MAC_LAN_IP:8000` so the QR points to that address.
Campus Wi-Fi may block device-to-device traffic. In that case open the
verification link on the Mac. Use only the synthetic database on a LAN.

## Presentation sequence

1. **Overview.** Show the four synthetic Delhi parcels and the database-backed
   registration, property mix and passport figures.
2. **Map.** Sign in and search `07DEMO00000003` for the residential tower.
   Alternatively search coordinates `28.6375, 77.2195`. Switch layers and open
   the 3D Explorer from the inspector.
3. **Draw and build.** In a rehearsal area away from the seeded parcels, draw
   or import a parcel, save it, then edit its boundary. Choose **Generate
   building**, enter a plinth elevation, a list of storey heights such as
   `3.1,3.2,3.3`, and one basement depth such as `3`. Save a footprint
   contained by the parcel.
4. **Map a unit.** Open the unit registry for the building. Add a unit footprint
   inside it, unit reference and lower and upper elevations. Choose **Check
   conflicts**. Submit the draft and approve it to create a registered identifier.
5. **Conflict demonstration.** From the seeded registry open a **Demo collision**.
   Select the conflicting record in the evidence view and compare it in 3D.
   Approval is blocked. For a valid quick registration, use **Demo pending top
   floor** on a freshly seeded dataset.
6. **Passport.** Open the approved record's passport. Show the parent parcel,
   unit, elevation, area, volume, issuance date, QR and PDF. Open the QR's
   verification link, then reload the record. The proposed identifier also works
   in the public identifier lookup.
7. **Floor plan.** Open **Import a floor plan** and upload
   `demo/synthetic-floor-plan.pdf`, page 2. Select the first candidate and
   **Synthetic · Riverside residences tower**. Use raster controls
   `[20,20]` and `[320,20]`, mapped to `77.2192, 28.6377` and
   `77.2193, 28.6377` respectively, in longitude/latitude order.
   Confirm the surveyed placement, then open the prefilled registry draft.
8. **History.** Open **Property timeline** from an approved **Demo suite** and
   compare its two versions. Use a disposable rehearsal property for subdivision
   and merger. Split its vertical interval into two adjacent intervals with the
   same footprint, have the second reviewer approve, then merge both replacements
   back under a new unit name. Show the superseded passport and successor links.

## Functional readiness checklist

- [x] SQLite migrations on a new database, four synthetic parcels, repeat seed without duplicates.
- [x] Database-driven dashboard counts and basic charts.
- [x] Geographic search, parcel create/edit, three-storey building with basement and 3D unit display.
- [x] Registration, conflict geometry and blocked approval, valid approval and proposed identifier verification.
- [x] QR rendering, verification link, property details and PDF download.
- [x] Floor-plan PDF candidate extraction, calibration and registry prefill.
- [x] Amendment, independent subdivision and merger approvals, and passport lineage.
- [x] Reload and database persistence across server processes.
- [x] Full available regression suite. The PostGIS-only test is outside the local demo.
- [x] Core libraries served locally and the map usable without the street basemap.

## Limitations and future scope

The data is synthetic. Passports describe Bhu3D project records and confer no
legal rights. Search covers loaded registry records and coordinates. 3D
geometry uses vertical polygon extrusions. Floor-plan conversion requires
human review and surveyed control points. Production deployment, PostGIS
optimization, AI, satellite imagery, LiDAR, drones, photogrammetry, city-scale
twins, advanced BIM, enterprise administration and advanced legal and temporal
workflows are future scope.
