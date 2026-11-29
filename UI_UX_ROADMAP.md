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

Start with authenticated Chrome checks at mobile and desktop widths. Exercise
the registry filters, then open a seeded pending overlap and compare the two
conflict renderings in both themes. Extend the theme to any remaining utility
classes and renderer-adjacent legends that fail contrast checks. Continue with
the floor-plan review, passport, timeline and restructuring layout passes,
then rerun the full [presentation sequence](DEMO_GUIDE.md) and capture visual
comparisons. External Font Awesome and the Tailwind runtime remain in use.

## Follow-up implementation

Conflict review now prominently displays overlap area and volume next to the
geometry and groups the record navigation links. Floor-plan upload, candidate
review and placement use matching panels. Browser checks confirmed public
search on the seeded dataset and registry status filtering after staff sign-in.
