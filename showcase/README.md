# Bhu3D visual showcase

This folder is a static preview of the overview animation. It does not use Django, a database, or the registry APIs.

To refresh it after changing the main overview, run `python3 scripts/build_showcase.py` from the repository root. Preview locally with `python3 -m http.server 8099 --directory showcase`.

To deploy in the same GitHub repository, create a separate Vercel project and set its Root Directory to `showcase`, Framework Preset to `Other`, and leave the Build Command empty. The project will serve `index.html` and the bundled assets from this folder.
