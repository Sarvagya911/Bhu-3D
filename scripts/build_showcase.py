"""Export the visual overview as a database-free Vercel static site."""

from pathlib import Path
import re
import shutil

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'showcase'
STATIC = ROOT / 'cadastre' / 'static'
dashboard = (ROOT / 'templates' / 'dashboard.html').read_text()
overview = dashboard.split('<div class="dashboard-wrap space-y-8">', 1)[1]
overview = overview.split('<section aria-labelledby="dashboard-data-title">', 1)[0]

def static_path(match):
    return 'static/' + match.group(1)

overview = re.sub(r"{% static '([^']+)' %}", static_path, overview)
overview = re.sub(r"{% url '[^']+' %}", '#showcase', overview)
overview = re.sub(r'\s*{% if user\.is_staff %}.*?{% else %}(.*?){% endif %}', r'\1', overview, flags=re.S)
overview = overview.replace('Launch 3D Explorer', 'Explore the 3D concept').replace('Open map workspace', 'Explore parcel mapping').replace('Verify property', 'Explore verification')
assert '{%' not in overview and '{{' not in overview

head = '''<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="Bhu3D visual showcase for vertical property mapping.">
<title>Bhu3D | Visual Showcase</title>
<script src="static/vendor/tailwind.js"></script>
<script>tailwind.config={theme:{extend:{colors:{'cadastre-gold':'#d97706'}}}};</script>
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css">
<link rel="stylesheet" href="static/cadastre/shell.css">
<link rel="stylesheet" href="static/cadastre/dashboard.css">
<link rel="stylesheet" href="static/cadastre/earth-glyphs.css">
<link rel="stylesheet" href="static/cadastre/topography-theme.css">
<link rel="stylesheet" href="static/cadastre/matte-glass.css">
<script defer src="static/cadastre/earth-glyphs.js"></script>
<script defer src="static/cadastre/landing-preview.js" data-three="static/vendor/three.min.js" data-texture="static/cadastre/earth-surface.webp"></script>
</head><body class="app-body" data-page="dashboard"><div id="site-topography" aria-hidden="true"></div>
<a class="app-skip" href="#main-content">Skip to content</a>
<header class="app-header"><div class="app-header-inner"><a class="app-brand" href="#main-content" aria-label="Bhu3D home"><span class="app-brand-mark"><i class="fa-solid fa-layer-group"></i></span><span>Bhu<span class="app-brand-accent">3D</span></span></a><nav class="app-nav" aria-label="Main navigation"><a href="#main-content" aria-current="page">Overview</a><a href="#showcase">About the project</a></nav><div class="app-actions"><a class="app-tool" href="https://github.com/blazeblitx/BHU-3d">View source on GitHub ↗</a></div></div></header>
<main id="main-content" class="flex-1"><div class="dashboard-wrap space-y-8">'''
tail = '''<section id="showcase" class="record-panel" style="padding:1.5rem;margin-bottom:2rem"><h2>Visual showcase</h2><p>This page previews Bhu3D's interface and animation. The interactive mapping, registry and verification workflows run in the Django application.</p><a href="https://github.com/blazeblitx/BHU-3d">Explore the source code ↗</a></section></div></main><footer class="app-footer"><div><p><strong>Bhu3D</strong> <span>Vertical property mapping</span></p></div></footer></body></html>'''

OUT.mkdir(exist_ok=True)
(OUT / 'index.html').write_text(head + overview + tail)
for name in ('vendor/tailwind.js', 'vendor/three.min.js', 'cadastre/shell.css',
             'cadastre/dashboard.css', 'cadastre/earth-glyphs.css',
             'cadastre/earth-glyphs.js', 'cadastre/topography-theme.css',
             'cadastre/matte-glass.css', 'cadastre/landing-preview.js',
             'cadastre/earth-surface.webp'):
    target = OUT / 'static' / name
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(STATIC / name, target)
print('Built showcase/index.html')
