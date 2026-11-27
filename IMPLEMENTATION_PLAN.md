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
