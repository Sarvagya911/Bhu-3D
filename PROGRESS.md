# Bhu3D implementation progress

- The Django foundation and repository audit are committed on the development branch.
- The parcel builder accepts convex WGS84 parcel and building boundaries and computes parcel area when a boundary is provided. Legacy auto-generation remains available for demo records.
- Staff can draw unit footprints, submit them to the registry, and inspect calculated polygon intersections and overlapping elevations. The review page shows conflict volumes in Three.js. Approval recomputes conflicts within a transaction. Reviewers can reject a conflict with a recorded reason and the surveyor can submit corrected geometry.
- Approved units retain the submitted geometry and appear as prisms in the explorer. Public passports show a dated snapshot, verification QR, and an integrity check. Staff controls protect applications, while public search, explorer data and legacy certificate pages redact owner names and personal identifiers.
- The first milestone still needs live browser verification. The current terminal cannot bind a local server socket. The registry supports convex extrusions and a parcel-local approximate projection. It does not cover general 3D solids, concave footprints, cross-parcel conflicts, or survey-grade datum transformations.
- Full 2D geographic basemaps, edited parcel versions, subdivision and merging, configurable setbacks, revocation and supersession, PostGIS, a 1,000-unit benchmark, advanced analytics, AI and interoperability integrations remain pending.
