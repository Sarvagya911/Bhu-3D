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
