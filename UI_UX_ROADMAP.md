# Bhu3D presentation design

The functional baseline is `74890a6`. The presentation scope remains defined in
[MASTER_ROADMAP.md](MASTER_ROADMAP.md).

## Baseline and direction

Chrome showed a dashboard-led entry with competing statistics and mixed
terminology. The map used a separate header and stored its own theme preference.
The registry already had a useful React search island. Keep the map and 3D
renderers in their native containers and use React where it improves an
interactive list. The presentation uses a forest and mint palette with
high-contrast text and explicit labels for measured values and record status.

## First implementation pass

- Reworked the homepage hierarchy, cadastral illustration and live data summary.
- Added a shared appearance preference and a keyboard-accessible navigation
  dialog. Staff destinations are derived from visible links.
- Applied the palette to the map and registry and improved narrow-screen studio
  controls. The registry list shows counts by status and supports clearing filters.
- Updated review, import, lifecycle, public verification and sign-in headings.
  The passport groups the registered facts and keeps its original QR and PDF links.
- Shared surfaces and typography live in shell.css. Dashboard, workspace and
  registry styles own their page-specific layouts.

## Continuation

Chrome verified the seeded overlap overlay and both linked comparison canvases,
and opened a passport with eight facts, a rendered QR and the PDF link. The
overview fit within the 500 CSS-pixel viewport reported by Chrome after a
narrow resize. The floor-plan screen exposed its file input.

The next check is the authenticated registry and conflict review at a true
390 CSS-pixel viewport in both themes. Continue with floor-plan candidate
placement, lifecycle and restructuring layouts. Then rerun the full
[presentation sequence](DEMO_GUIDE.md) and capture visual comparisons.
External Font Awesome and the Tailwind runtime remain in use.

## Follow-up implementation

Conflict review now prominently displays overlap area and volume next to the
geometry and groups the record navigation links. Floor-plan upload, candidate
review and placement use matching panels. Browser checks confirmed public
search on the seeded dataset and registry status filtering after staff sign-in.

## Commercial presentation refinement

The opening page now offers an on-demand interactive building section using
the bundled Three.js preview renderer, with a lightweight static illustration
for first paint and fallback. The page connects geographic parcels, vertical
geometry and registration records and explains the proposed identifier.
The GIS workbench marks the selected parcel, groups layer controls and wraps
search on small screens. The Studio marks the selected unit in its tree and
stops drawing frames while its tab is hidden. The passport groups verification,
QR, print and PDF actions. Restructuring, registry analytics, supporting
documents, spatial interests and legacy tool headings use the same record
hierarchy.

A Chrome responsive sweep loaded 19 application routes in both themes at
375, 390, 768, 1280, 1440 and 1920 CSS pixels using resizable frames. It found
horizontal overflow in the timeline and Studio at the two narrowest widths.
The follow-up CSS caps canvas width and wraps mobile controls. This sweep
measured layout and successful responses. The full interactive rehearsal
remains a separate check.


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

### Matte glass pass — 30 November 2026

Shared matte tokens and a reusable React wrapper now support consistent dark
and light translucent content surfaces. Applied across staff forms, registry,
analytics, lifecycle, verification and overview cards without blurring map,
3D, QR or PDF content. Chrome mobile floor-plan inspection and the full Django
suite passed. Populated registration detail/timeline screenshots remain to be
rechecked when a seeded local database is available.
