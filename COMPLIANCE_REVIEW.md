# Bhu3D demonstration compliance review — 30 November 2026

This is an implementation inventory, not a legal opinion. Scope: local college demonstration, not a public property registry or commerce service.

## Findings and changes

- Public privacy, terms, cookie, and refund pages are linked from every page. The terms distinguish proposed Bhu3D identifiers from official ULPINs and avoid treating a passport as legal title.
- Django uses session and CSRF cookies for staff workflows; the site stores theme choice in localStorage. No advertising pixel, marketing cookie, application analytics script, payment provider, testimonials, or fake reviews were found in the application templates. Registry analytics uses local database records, not visitor tracking. No optional cookie banner is shown for this essential-only setup.
- Optional map tiles connect to OpenFreeMap/OSM; the shared icon stylesheet connects to cdnjs. Their request and IP exposure is disclosed. No-basemap mode is available. External service policies and retention are beyond this application.
- Registry submission and PDF upload forms show authorization/privacy acknowledgments; sign-in explains essential cookies. A client-side required checkbox is a prompt, **not** an audit-quality record of consent. Before processing real personal information, add server-side purpose-specific consent evidence or establish and document another applicable legal basis.
- The only committed raster image found in app static assets is `earth-surface.webp`; the dashboard has meaningful alt text. Attribution says Natural Earth, but the exact file's creation chain and licence evidence have not been verified. Keep provenance documentation with the original source and derivative recipe or replace it with a provably licensed asset before public release. Font Awesome and other bundled library licences should be retained and checked before redistribution.
- The shared shell has a skip link, accessible navigation labels, and visible focus on legal links. Registry building and unit-type dropdowns have a React visual layer with keyboard controls while preserving Django's native select value. This is not a complete WCAG 2.2 audit; run automated and manual screen-reader, keyboard, contrast, zoom, and mobile tests across the whole product before claiming conformance.

## Release blockers for real-world use

1. Provide the actual operator legal name, address, privacy/grievance contact, retention periods, deletion/request process, and jurisdiction. Do not publish placeholder or fabricated business details.
2. Review handling of uploaded real identity/property documents, public passport fields, account access, external processors, and breach response with Indian counsel. Restrict demo to synthetic data until approved.
3. Resolve image and dataset provenance, external icon delivery, and third-party tile provider terms. Host icons locally if external requests are unwanted.
4. If adding analytics or nonessential cookies, assess consent/notice requirements and block those tools until the required choice. A refund policy must be rewritten if payments are introduced.

## Legal references to verify at launch

India's Digital Personal Data Protection Act 2023 and the 13 November 2025 commencement notification phase in core processing provisions after eighteen months; the DPDP Rules 2025 have phased commencement. The Information Technology (Reasonable Security Practices and Procedures and Sensitive Personal Data or Information) Rules 2011 may still matter during transition. Recheck current commencement and applicable scope with counsel before public processing. WCAG 2.2 AA is the accessibility evaluation target, not a certified result.
