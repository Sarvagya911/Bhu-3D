# Bhu3D repository audit

The baseline Django 6.1 checkout passed all 11 existing tests. Database migrations were already applied to the bundled SQLite database. An in-process dashboard request returned HTTP 200. The execution environment denied binding a local socket, so browser and WebGL behavior remain unverified.

| Area | Current behavior | Gap |
| --- | --- | --- |
| Registry | Django models link parcels, buildings, units, ownership and disputes. The identifier engine supports generation, parsing and checksum validation. | Add immutable internal IDs, versioned legal geometry and a transaction-safe registration workflow. The batch generator currently synthesizes placeholder checksums in JavaScript. |
| Explorer and builder | Three.js renders the registry's data. Staff can generate a parcel, building and units from a form. | The builder synthesizes a fixed parcel footprint and the model permits missing unit footprints. Rendering needs to use persisted unit boundaries for conflict evidence. |
| Spatial audit | Django calculates building height and FAR violations and displays existing logs. | The view groups units by floor without testing intersections. Exact overlap needs horizontal geometry and a common elevation datum. FAR needs parcel-wide accounting for multi-building parcels. |
| Verification | Public search, identifier decoding and a printable certificate exist. | Public ownership information needs redaction. Passport language, integrity, versioning and revocation need validation before public deployment. |
| Authentication | Django sessions and a staff gate protect officer views. | Add explicit registrar and surveyor permissions plus parcel-scoped access. Review dynamic HTML rendering, payload validation and public response fields. |
| Deployment | Templates and bundled SQLite support a compact local setup. | Pin tested dependencies, introduce CI, and validate production settings. Shapely was unavailable in the baseline environment. |

This branch removes the stale static directory setting, moves the signing key and allowed hosts to environment configuration, restores CSRF protection on the generator API and makes the existing parcel builder's writes atomic.
