'use strict';

const byId = id => document.getElementById(id);
const config = byId('workspace-config').dataset;
const notice = byId('map-notice');
const workspaceQuery = new URLSearchParams(location.search);
const collection = features => ({type: 'FeatureCollection', features});
const satellite = JSON.parse(byId('satellite-config').textContent);
let map, selected, selectionRequest, editorMode, activeBuilding;
let revisions = [];
let streetLayers = [], streetSources = [];
let parcels = [], vertices = [], markers = [], past = [], future = [], measured = [];
let measuring = false, mapReady = false;

function make(tag, value, parent) {
    const item = document.createElement(tag);
    item.textContent = value;
    parent.append(item);
    return item;
}

function link(parent, label, url) {
    const item = make('a', label, parent);
    item.href = url;
    return item;
}

function status(value) {
    notice.textContent = value;
    notice.hidden = !value;
}

async function request(url, options) {
    const response = await fetch(url, options);
    const json = await response.json().catch(() => null);
    if (!response.ok || !json) throw new Error(json?.error || 'The workspace request failed.');
    return json;
}

function source(id, features) {
    map?.getSource(id)?.setData(collection(features));
}

function footprintPoints(value) {
    if (Array.isArray(value)) return value;
    if (value?.type === 'Polygon') return value.coordinates.flat();
    if (value?.type === 'MultiPolygon') return value.coordinates.flat(2);
    return [];
}

function polygon(vertices) {
    if (!Array.isArray(vertices)) return vertices ? [{type:'Feature', properties:{}, geometry:vertices}] : [];
    if (vertices.length < 2) return [];
    const coordinates = [...vertices, vertices[0]];
    const geometry = vertices.length < 3 ? {type: 'LineString', coordinates: vertices} : {type: 'Polygon', coordinates: [coordinates]};
    return [{type: 'Feature', properties: {}, geometry}];
}

function measurements(points, close) {
    if (points.length < 2) return {perimeter: 0, area: 0};
    const center = [0, 1].map(i => points.reduce((sum, vertex) => sum + vertex[i], 0) / points.length);
    const radians = Math.PI / 180;
    const latitude = center[1] * radians;
    const eccentricity = 0.00669437999014;
    const denominator = Math.sqrt(1 - eccentricity * Math.sin(latitude) ** 2);
    const xScale = 6378137 / denominator * Math.cos(latitude) * radians;
    const yScale = 6378137 * (1 - eccentricity) / denominator ** 3 * radians;
    const local = points.map(([lng, lat]) => [(lng - center[0]) * xScale, (lat - center[1]) * yScale]);
    let length = 0, area = 0;
    for (let index = 0; index < local.length - (close ? 0 : 1); index++) {
        const [x, y] = local[index];
        const [nextX, nextY] = local[(index + 1) % local.length];
        length += Math.hypot(nextX - x, nextY - y);
        area += x * nextY - y * nextX;
    }
    return {perimeter: length, area: close ? Math.abs(area) / 2 : 0};
}

function labelMeasurements(points, close) {
    const {perimeter, area} = measurements(points, close);
    const output = byId('measure-output');
    output.hidden = !points.length;
    output.textContent = close && points.length > 2 ? `${area.toFixed(2)} m² · ${perimeter.toFixed(2)} m perimeter` : `${perimeter.toFixed(2)} m`;
}

function showResults(results) {
    const list = byId('results');
    list.replaceChildren();
    results.slice(0, 50).forEach(parcel => {
        const button = make('button', parcel.name, make('li', '', list));
        button.type = 'button';
        button.dataset.parcelUrl = parcel.url;
        button.addEventListener('click', () => selectParcel(parcel, true));
    });
    if (!results.length) make('li', 'No matching parcels', list);
    updateParcelSelection();
}

let inspectedFeature;

function showInspector(feature) {
    inspectedFeature = feature;
    if (map?.getLayer('unit-focus')) {
        map.setFilter('unit-focus', ['all', ['==', ['get', 'kind'], 'unit'],
            ['==', ['get', 'id'], feature?.properties?.kind === 'unit' ? feature.properties.id : -1]]);
    }
    const panel = byId('inspection');
    panel.replaceChildren();
    if (!selected) {
        make('p', 'Select a parcel on the map or from the results.', panel);
        return;
    }
    const item = feature?.properties;
    byId('elevation').textContent = item?.lower_msl == null ? 'Elevation —' :
        `Elevation ${item.lower_msl}–${item.upper_msl} m MSL`;
    make('h3', item?.name || selected.name, panel);
    const details = make('dl', '', panel);
    const number = value => Number(value).toLocaleString(undefined, {maximumFractionDigits: 2});
    const rows = item?.kind === 'unit' ? [
        ['Property', item.reference], ['Status', item.status], ['Floor', item.floor],
        ['Elevation', item.lower_msl == null ? 'Unavailable' : `${item.lower_msl} to ${item.upper_msl} m MSL`],
    ] : [['Parcel', selected.reference], ['Area', `${number(selected.area)} m²`]];
    for (const [key, value] of rows) {
        make('dt', key, details);
        make('dd', value, details);
    }
    if (item?.composite) make('p', 'Open the property studio to see elevation-specific sections.', panel);
    const studioUrl = new URL(selected.studio, location.origin);
    if (item?.kind === 'unit') studioUrl.searchParams.set('unit_id', item.id);
    if (byId('basemap').value === 'none') studioUrl.searchParams.set('basemap', 'none');
    link(panel, 'Open in 3D Studio ↗', studioUrl.href).classList.add('studio-link');
    link(panel, 'Download GeoJSON', selected.export);
    link(panel, 'Download CSV', selected.export_csv);
    if (item) {
        const back = make('button', 'Parcel overview', panel);
        back.addEventListener('click', () => showInspector());
    }
    const children = selected.features.filter(entry => item?.kind === 'building'
        ? entry.properties.kind === 'unit' && entry.properties.building === item.id
        : !item && entry.properties.kind === 'building');
    if (children.length) {
        const list = make('ul', '', panel);
        list.className = 'properties';
        children.forEach(entry => {
            const button = make('button', entry.properties.name, make('li', '', list));
            button.addEventListener('click', () => showInspector(entry));
        });
    }
    const buildingId = item?.kind === 'building' ? item.id : item?.building;
    if (buildingId) link(panel, 'Open unit registry', selected.registry + '?building=' + buildingId);
    if (config.buildingEditable === 'true' && mapReady) {
        const create = make('button', 'Generate building', panel);
        create.addEventListener('click', () => startEditor('building-new'));
        if (buildingId) {
            const edit = make('button', 'Edit building', panel);
            edit.addEventListener('click', () => startEditor('building-edit', Number(buildingId)));
        }
    }
    const history = buildingId ? selected.building_history[buildingId] : selected.history;
    showHistory(history || [], Boolean(buildingId));
}

function showHistory(history, building) {
    revisions = history;
    byId('history').querySelector('h2').textContent = building ? 'Building history' : 'Boundary history';
    const control = byId('revision');
    control.replaceChildren();
    make('option', 'Current boundary', control).value = '';
    for (const item of [...history].reverse()) {
        make('option', `Version ${item.version} · ${new Date(item.date).toLocaleDateString()}`, control).value = item.version;
    }
    byId('history').hidden = !history.length;
    byId('revision-info').textContent = '';
    source('history', []);
}

function updateParcelSelection() {
    for (const button of byId('results').querySelectorAll('[data-parcel-url]')) {
        if (button.dataset.parcelUrl === selected?.url) button.setAttribute('aria-current', 'true');
        else button.removeAttribute('aria-current');
    }
}

function markParcelOnMap() {
    if (map?.getLayer('parcel-focus')) {
        map.setFilter('parcel-focus', ['==', ['get', 'parcel'], selected?.id ?? -1]);
    }
}

function showSelected(entry, entryData) {
    selected = {...entryData, url: entry.url};
    updateParcelSelection();
    markParcelOnMap();
    showInspector();
    source('details', selected.features);
    if (byId('edit')) byId('edit').disabled = !mapReady;
}

async function selectParcel(entry, move, unitId) {
    if (editorMode) return status('Save or cancel your boundary before switching parcels.');
    selectionRequest?.abort();
    const controller = new AbortController();
    selectionRequest = controller;
    try {
        const entryData = await request(entry.url, {signal: controller.signal});
        if (controller.signal.aborted) return;
        showSelected(entry, entryData);
        const unit = unitId && entryData.features.find(feature =>
            feature.properties.kind === 'unit' && String(feature.properties.id) === unitId);
        if (unit) showInspector(unit);
        if (move && map) {
            const ring = footprintPoints(entryData.ring);
            if (ring.length > 2 && ring.every(point => point.length === 2 && point.every(Number.isFinite))) {
                const bounds = new maplibregl.LngLatBounds(ring[0], ring[0]);
                ring.forEach(point => bounds.extend(point));
                map.fitBounds(bounds, {padding: 80, maxZoom: 19});
            } else map.flyTo({center: entry.centroid, zoom: 16});
        }
    } catch (error) {
        if (error.name !== 'AbortError') status(error.message);
    }
}

async function refreshList() {
    parcels = (await request(config.list)).parcels;
    source('parcels', parcels.map(parcel => parcel.feature).filter(Boolean));
    showResults(parcels);
}

function setTheme(theme) {
    document.documentElement.dataset.theme = theme;
    byId('theme').textContent = theme === 'dark' ? 'Light theme' : 'Dark theme';
    byId('theme').setAttribute('aria-pressed', String(theme === 'light'));
    if (!map?.getLayer('background')) return;
    const light = theme === 'light';
    map.setPaintProperty('background', 'background-color', light ? '#e8efec' : '#162521');
    map.setPaintProperty('parcel', 'fill-outline-color', light ? '#126b61' : '#6acbb9');
    map.setPaintProperty('building', 'line-color', light ? '#225789' : '#9ac7ff');
}

async function setupMap() {
    if (!window.maplibregl) return status('Map library unavailable. Parcel search, records, and downloads remain available.');
    let street = {};
    const plainMap = workspaceQuery.get('basemap') === 'none';
    if (plainMap) {
        byId('basemap').value = 'none';
        byId('basemap').querySelector('[value=street]').disabled = true;
        status('No basemap mode. Saved geometry remains available.');
    } else {
        try {
            street = await request('https://tiles.openfreemap.org/styles/liberty', {signal: AbortSignal.timeout(4500)});
            if (!street.sources || !Array.isArray(street.layers)) throw new Error('Invalid basemap style');
        } catch {
            street = {};
            byId('basemap').value = 'none';
            byId('basemap').querySelector('[value=street]').disabled = true;
            status('Street basemap unavailable. Saved geometry remains available.');
        }
    }
    streetSources = Object.keys(street.sources || {});
    const baseLayers = (street.layers || []).map(layer => ({...layer, id: 'street-' + layer.id}));
    streetLayers = baseLayers.map(layer => layer.id);
    const sources = {...street.sources};
    if (satellite.tiles && satellite.attribution) {
        sources.satellite = {type: 'raster', tiles: [satellite.tiles], tileSize: 256, attribution: satellite.attribution};
        make('option', 'Satellite', byId('basemap')).value = 'satellite';
    }
    for (const name of ['parcels', 'details', 'draft', 'history', 'measurement']) sources[name] = {type: 'geojson', data: collection([])};
    const layers = [
        {id: 'background', type: 'background', paint: {'background-color': '#223038'}},
        ...baseLayers,
    ];
    if (sources.satellite) layers.push({id: 'satellite', type: 'raster', source: 'satellite', layout: {visibility: 'none'}});
    const kind = value => ['==', ['get', 'kind'], value];
    const unitColor = ['match', ['get', 'status'], 'DISPUTED', '#ed7768', 'MORTGAGED', '#efbe67', 'GOVERNMENT', '#819eef', '#39cfa5'];
    const extrude = (name, color, opacity) => ({
        id: name + '-3d', type: 'fill-extrusion', source: 'details', filter: name === 'unit' ? ['all', kind(name), ['!=', ['get', 'composite'], true]] : kind(name), layout: {visibility: 'none'},
        paint: {'fill-extrusion-color': color, 'fill-extrusion-opacity': opacity,
            'fill-extrusion-base': ['max', 0, ['get','base']], 'fill-extrusion-height': ['max', 0, ['get','top']]},
    });
    layers.push(
        {id: 'parcel', type: 'fill', source: 'parcels', paint: {'fill-color': '#167f8e', 'fill-opacity': .27, 'fill-outline-color': '#105968'}},
        {id: 'parcel-focus', type: 'line', source: 'parcels', filter: ['==', ['get', 'parcel'], -1], paint: {'line-color': '#deac4f', 'line-width': 3}},
        {id: 'building', type: 'line', source: 'details', filter: kind('building'), paint: {'line-color': '#1b547c', 'line-width': 2}},
        {id: 'unit', type: 'fill', source: 'details', filter: kind('unit'), paint: {'fill-color': unitColor, 'fill-opacity': .52}},
        {id: 'unit-focus', type: 'line', source: 'details', filter: ['==', ['get', 'id'], -1], paint: {'line-color': '#ffe19d', 'line-width': 3}},
        extrude('building', '#557d99', .28), extrude('unit', unitColor, .77),
        {id: 'history', type: 'line', source: 'history', paint: {'line-color': '#fab861', 'line-width': 3, 'line-dasharray': [2, 2]}},
        {id: 'draft', type: 'line', source: 'draft', paint: {'line-color': '#2559ee', 'line-width': 3}},
        {id: 'measurement', type: 'line', source: 'measurement', paint: {'line-color': '#b52851', 'line-width': 3}},
    );
    try {
        map = new maplibregl.Map({container: 'map', style: {...street, version: 8, sources, layers}, center: [77.2, 28.6], zoom: 9, maxPitch: 65});
        map.addControl(new maplibregl.NavigationControl(), 'top-right');
        map.addControl(new maplibregl.ScaleControl(), 'bottom-left');
    } catch {
        map = null;
        return status('WebGL is unavailable. Use parcel results to open records and exports.');
    }
    map.on('error', event => {
        const provider = streetSources.includes(event.sourceId) ? 'street' : event.sourceId;
        const raster = ['street', 'satellite'].includes(provider);
        if (raster && byId('basemap').value === provider) {
            byId('basemap').value = 'none';
            applyBasemap();
            status('Basemap unavailable. Saved geometry remains visible.');
        } else if (!raster) status('Some map data could not load.');
    });
    map.on('load', () => {
        mapReady = true;
        setTheme(document.documentElement.dataset.theme);
        markParcelOnMap();
        source('parcels', parcels.map(parcel => parcel.feature).filter(Boolean));
        if (selected) { source('details', selected.features); showInspector(inspectedFeature); }
        for (const id of ['mode', 'measure', 'draw']) if (byId(id)) byId(id).disabled = false;
        if (selected && byId('edit')) byId('edit').disabled = false;
        if (byId('basemap').value !== 'none') status('');
        if (!selected && parcels.length) map.jumpTo({center: parcels[0].centroid, zoom: 14});
    });
    map.on('mousemove', ({lngLat}) => {
        byId('coordinates').textContent = `Latitude ${lngLat.lat.toFixed(6)} · Longitude ${lngLat.lng.toFixed(6)}`;
    });
    map.on('click', event => {
        if (editorMode) {
            if (byId('advanced-footprint').value.trim()) return status('Edit the GeoJSON field to change this multipart footprint.');
            if (vertices.length < 128) {
                const point = [event.lngLat.wrap().lng, event.lngLat.lat];
                const appending = editorMode === 'new' || editorMode === 'building-new' || vertices.length < 3;
                if (appending) changeVertices([...vertices, point]);
                else {
                    const pixel = event.point;
                    let closest = 0, bestDistance = Infinity;
                    for (let i = 0; i < vertices.length; i++) {
                        const a = map.project(vertices[i]), b = map.project(vertices[(i + 1) % vertices.length]);
                        const dx = b.x - a.x, dy = b.y - a.y;
                        const t = Math.max(0, Math.min(1, ((pixel.x - a.x) * dx + (pixel.y - a.y) * dy) / (dx ** 2 + dy ** 2)));
                        const distance = Math.hypot(a.x + t * dx - pixel.x, a.y + t * dy - pixel.y);
                        if (distance < bestDistance) { bestDistance = distance; closest = i; }
                    }
                    changeVertices([...vertices.slice(0, closest + 1), point, ...vertices.slice(closest + 1)]);
                }
            }
            return;
        }
        if (measuring) {
            measured.push([event.lngLat.wrap().lng, event.lngLat.lat]);
            source('measurement', measured.length > 1 ? [{type: 'Feature', properties: {}, geometry: {type: 'LineString', coordinates: measured}}] : []);
            labelMeasurements(measured, false);
            return;
        }
        const layers = ['unit-3d', 'unit', 'building-3d', 'building', 'parcel'].filter(layer => map.getLayer(layer));
        const hit = map.queryRenderedFeatures(event.point, {layers})[0];
        if (!hit) return;
        if (hit.properties.kind === 'parcel') {
            const record = parcels.find(entry => entry.id === hit.properties.parcel);
            if (record) selectParcel(record, false);
        } else {
            showInspector(hit);
        }
    });
}

function applyBasemap() {
    const choice = byId('basemap').value;
    const studioLink = document.querySelector('.studio-link');
    if (studioLink) {
        const url = new URL(studioLink.href);
        if (choice === 'none') url.searchParams.set('basemap', 'none');
        else url.searchParams.delete('basemap');
        studioLink.href = url.href;
    }
    for (const layer of streetLayers) {
        if (map?.getLayer(layer)) map.setLayoutProperty(layer, 'visibility', choice === 'street' ? 'visible' : 'none');
    }
    if (map?.getLayer('satellite')) map.setLayoutProperty('satellite', 'visibility', choice === 'satellite' ? 'visible' : 'none');
}

function applyLayers() {
    const pitched = byId('mode').getAttribute('aria-pressed') === 'true';
    document.querySelectorAll('[data-layer]').forEach(input => {
        const name = input.dataset.layer;
        if (map?.getLayer(name)) map.setLayoutProperty(name, 'visibility', input.checked && (name === 'parcel' || !pitched) ? 'visible' : 'none');
        if (map?.getLayer(name + '-focus')) map.setLayoutProperty(name + '-focus', 'visibility', input.checked ? 'visible' : 'none');
        if (map?.getLayer(name + '-3d')) map.setLayoutProperty(name + '-3d', 'visibility', input.checked && pitched ? 'visible' : 'none');
    });
}

function renderVertices() {
    const advanced = byId('advanced-footprint').value.trim();
    if (advanced) {
        try { source('draft', polygon(JSON.parse(advanced))); }
        catch { source('draft', []); }
    } else source('draft', polygon(vertices));
    markers.forEach(marker => marker.remove());
    markers = [];
    byId('vertices').replaceChildren();
    vertices.forEach((point, index) => {
        const row = make('div', '', byId('vertices'));
        row.className = 'vertex-row';
        point.forEach((coordinate, axis) => {
            const input = make('input', '', row);
            const label = axis === 0 ? 'Longitude' : 'Latitude';
            input.type = 'number';
            input.step = 'any';
            input.min = axis === 0 ? '-180' : '-85';
            input.max = axis === 0 ? '180' : '85';
            input.value = coordinate;
            input.setAttribute('aria-label', `${label} of vertex ${index + 1}`);

        });
        const button = make('button', `Remove ${index + 1}`, row);
        button.type = 'button';
        button.addEventListener('click', () => changeVertices(vertices.filter((_, idx) => idx !== index)));
        const handle = document.createElement('button');
        handle.type = 'button';
        handle.className = 'vertex';
        handle.textContent = index + 1;
        handle.setAttribute('aria-label', `Vertex ${index + 1}`);
        handle.addEventListener('click', event => event.stopPropagation());
        const marker = new maplibregl.Marker({element: handle, draggable: true}).setLngLat(point).addTo(map);
        marker.on('dragend', () => {
            const location = marker.getLngLat().wrap();
            changeVertices(vertices.map((vertex, idx) => idx === index ? [location.lng, location.lat] : vertex));
        });
        markers.push(marker);
    });
    byId('undo').disabled = !past.length;
    byId('redo').disabled = !future.length;
    labelMeasurements(vertices, true);
}

function applyCoordinateInputs() {
    const rows = [...byId('vertices').querySelectorAll('.vertex-row')];
    const inputs = rows.map(row => [...row.querySelectorAll('input')]);
    if (inputs.some(row => row.some(field => !field.checkValidity() || !Number.isFinite(field.valueAsNumber)))) {
        byId('edit-error').textContent = 'Enter valid latitude and longitude for every vertex.';
        return false;
    }
    const next = inputs.map(row => row.map(field => field.valueAsNumber));
    if (next.some((point, index) => point.some((value, axis) => value !== vertices[index][axis]))) changeVertices(next);
    return true;
}

function changeVertices(next) {
    past.push(vertices);
    future = [];
    vertices = next;
    renderVertices();
}

function startEditor(mode, buildingId) {
    if (editorMode) return status('Finish the current edit first.');
    editorMode = mode;
    measuring = false;
    byId('measure').setAttribute('aria-pressed', 'false');
    source('measurement', []);
    past = [];
    future = [];
    const buildingMode = mode.startsWith('building');
    const feature = buildingId && selected.features.find(item => item.properties.kind === 'building' && item.properties.id === buildingId);
    const revision = buildingId && selected.building_history[buildingId]?.at(-1);
    activeBuilding = buildingId ? {id: buildingId, version: revision?.version || 0} : null;
    const current = feature ? feature.geometry : mode === 'edit' ? selected.ring : [];
    const complex = !Array.isArray(current) && (current.type !== 'Polygon' || current.coordinates.length > 1);
    byId('advanced-footprint').value = complex ? JSON.stringify(current) : '';
    vertices = complex ? [] : (Array.isArray(current) ? current : current.coordinates[0]).slice();
    if (vertices.length && JSON.stringify(vertices[0]) === JSON.stringify(vertices.at(-1))) vertices.pop();
    if (buildingMode) {
        byId('building-name').value = feature?.properties.name || '';
        byId('building-ground').value = revision?.ground ?? feature?.properties.ground ?? 0;
        byId('floor-heights').value = revision?.floor_heights?.join(', ') ?? feature?.properties.floor_heights ?? '3.2, 3.2, 3.2';
        byId('basement-heights').value = revision?.basement_heights?.join(', ') ?? '';
    }
    byId('editor').hidden = false;
    byId('draw').disabled = true;
    byId('edit').disabled = true;
    byId('new-fields').hidden = mode !== 'new';
    if (byId('building-fields')) byId('building-fields').hidden = !buildingMode;
    byId('editor-title').textContent = {edit: 'Edit parcel boundary', new: 'New parcel',
        'building-new': 'Generate building', 'building-edit': 'Edit building'}[mode];
    byId('edit-error').textContent = '';
    map.getCanvas().style.cursor = 'crosshair';
    renderVertices();
}

function stopEditor() {
    if (!editorMode) return;
    editorMode = null;
    byId('editor').hidden = true;
    byId('draw').disabled = false;
    byId('edit').disabled = !selected;
    byId('undo').disabled = true;
    byId('redo').disabled = true;
    byId('measure-output').hidden = true;
    map.getCanvas().style.cursor = '';
    markers.forEach(marker => marker.remove());
    markers = [];
    source('draft', []);
}

byId('search-form').addEventListener('submit', event => {
    event.preventDefault();
    const raw = byId('search').value.trim();
    const coordinates = raw.match(/^(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)$/);
    if (coordinates) {
        const [, lat, lng] = coordinates.map(Number);
        if (Math.abs(lat) > 85 || Math.abs(lng) > 180) return status('Enter latitude between −85 and 85 and longitude between −180 and 180.');
        if (!map) return status('Coordinate navigation requires the map viewport.');
        map.stop();
        map.jumpTo({center: [lng, lat], zoom: 17});
        byId('coordinates').textContent = `Latitude ${lat.toFixed(6)} · Longitude ${lng.toFixed(6)}`;
        return;
    }
    const filtered = parcels.filter(parcel => [parcel.name, parcel.reference, parcel.survey].some(value => value.toLowerCase().includes(raw.toLowerCase())));
    showResults(filtered);
    if (raw && filtered.length) selectParcel(filtered[0], true);
});

byId('revision').addEventListener('change', event => {
    const item = revisions.find(version => String(version.version) === event.target.value);
    source('history', item ? polygon(item.ring) : []);
    byId('revision-info').textContent = item ? `Version ${item.version} · ${item.area.toFixed(2)} m². Dashed outline shows the saved boundary.` : '';
});
byId('navigation-toggle').addEventListener('click', event => {
    const hidden = document.querySelector('.layout').classList.toggle('nav-hidden');
    event.currentTarget.setAttribute('aria-expanded', String(!hidden));
    map?.resize();
});
byId('theme').addEventListener('click', () => {
    const theme = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
    window.bhuAppearance.save(theme);
    setTheme(theme);
});
setTheme(document.documentElement.dataset.theme);

byId('mode').addEventListener('click', event => {
    const pitched = event.currentTarget.getAttribute('aria-pressed') !== 'true';
    event.currentTarget.setAttribute('aria-pressed', String(pitched));
    event.currentTarget.textContent = pitched ? '2D' : '3D';
    applyLayers();
    map.easeTo({pitch: pitched ? 58 : 0, bearing: pitched ? -25 : 0});
});
byId('measure').addEventListener('click', event => {
    if (editorMode) return status('Finish editing before measuring a different geometry.');
    measuring = !measuring;
    measured = [];
    event.currentTarget.setAttribute('aria-pressed', String(measuring));
    source('measurement', []);
    byId('measure-output').hidden = true;
    if (measuring) status('Click map locations to measure a path.');
});
byId('basemap').addEventListener('change', () => { applyBasemap(); status(''); });
document.querySelectorAll('[data-layer]').forEach(input => input.addEventListener('change', applyLayers));

if (byId('editor')) {
    byId('draw').addEventListener('click', () => startEditor('new'));
    byId('edit').addEventListener('click', () => startEditor('edit'));
    byId('cancel-edit').addEventListener('click', stopEditor);
    byId('undo').addEventListener('click', () => { future.push(vertices); vertices = past.pop(); renderVertices(); });
    byId('redo').addEventListener('click', () => { past.push(vertices); vertices = future.pop(); renderVertices(); });
    byId('apply-vertices').addEventListener('click', applyCoordinateInputs);
    byId('advanced-footprint').addEventListener('change', renderVertices);
    byId('use-parcel')?.addEventListener('click', () => {
        if (!Array.isArray(selected.ring)) {
            byId('advanced-footprint').value = JSON.stringify(selected.ring);
            changeVertices([]);
            return;
        }
        byId('advanced-footprint').value = '';
        const ring = selected.ring.slice();
        if (JSON.stringify(ring[0]) === JSON.stringify(ring.at(-1))) ring.pop();
        changeVertices(ring);
    });
    byId('import').addEventListener('change', async event => {
        const file = event.target.files[0];
        if (!file) return;
        try {
            if (file.size > 100_000) throw new Error('Choose a footprint file below 100 KB.');
            let json;
            if (/\.csv$/i.test(file.name)) {
                const url = new URL(config.importCsv, location.href);
                const identifier = byId('csv-parcel-identifier').value.trim();
                if (identifier) url.searchParams.set('identifier', identifier);
                const response = await fetch(url, {
                    method: 'POST',
                    headers: {'Content-Type': 'text/csv', 'X-CSRFToken': document.querySelector('[name=csrfmiddlewaretoken]').value},
                    body: file,
                });
                const result = await response.json();
                if (!response.ok) throw new Error(result.error);
                json = result.geometry;
            } else {
                const input = await file.text();
                json = /\.kml$/i.test(file.name) ? parseKmlFootprint(input) : JSON.parse(input);
            }
            const geometry = json.type === 'Feature' ? json.geometry : json;
            const ring = footprintPoints(geometry);
            if (!ring.length || ring.length > 4096 || !ring.every(point => Array.isArray(point) &&
                point.length === 2 && point.every(Number.isFinite) && Math.abs(point[0]) <= 180 && Math.abs(point[1]) <= 85)) {
                throw new Error('Import a valid WGS84 Polygon or MultiPolygon.');
            }
            if (geometry.type === 'Polygon' && geometry.coordinates.length === 1 && ring.length <= 129) {
                byId('advanced-footprint').value = '';
                const open = JSON.stringify(ring[0]) === JSON.stringify(ring.at(-1)) ? ring.slice(0, -1) : ring;
                changeVertices(open);
            } else {
                byId('advanced-footprint').value = JSON.stringify(geometry);
                changeVertices([]);
            }
            const bounds = new maplibregl.LngLatBounds(ring[0], ring[0]);
            ring.forEach(point => bounds.extend(point));
            map.fitBounds(bounds, {padding: 65, maxZoom: 19});
            byId('edit-error').textContent = '';
        } catch (error) {
            byId('edit-error').textContent = error.message;
        } finally {
            event.target.value = '';
        }
    });
    byId('editor').addEventListener('submit', async event => {
        event.preventDefault();
        if (!applyCoordinateInputs()) return;
        const editing = editorMode === 'edit';
        const button = event.submitter;
        button.disabled = true;
        byId('edit-error').textContent = '';
        try {
            const buildingMode = editorMode.startsWith('building');
            const advanced = byId('advanced-footprint').value.trim();
            const ring = advanced ? JSON.parse(advanced) : vertices;
            const heights = id => byId(id).value.trim() ? byId(id).value.split(',').map(value => value.trim() ? Number(value) : null) : [];
            const payload = buildingMode ? {
                ring, building: activeBuilding?.id, version: activeBuilding?.version,
                name: byId('building-name').value, ground: byId('building-ground').value.trim() ? Number(byId('building-ground').value) : null,
                floor_heights: heights('floor-heights'), basement_heights: heights('basement-heights'),
            } : {ring, version: selected?.version, name: byId('parcel-name').value,
                survey: byId('parcel-survey').value, zone: Number(byId('parcel-zone').value)};
            const result = await request(buildingMode ? selected.building_url : editing ? selected.url : config.create, {
                method: 'POST', headers: {'Content-Type': 'application/json', 'X-CSRFToken': document.querySelector('[name=csrfmiddlewaretoken]').value},
                body: JSON.stringify(payload),
            });
            stopEditor();
            await refreshList();
            const entry = parcels.find(parcel => parcel.id === result.id);
            if (entry) showSelected(entry, result);
            status(buildingMode ? 'Building geometry saved.' : 'Parcel boundary saved.');
        } catch (error) {
            byId('edit-error').textContent = error.message;
        } finally {
            button.disabled = false;
        }
    });
}

window.addEventListener('keydown', event => {
    if (event.key === '/' && !['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement.tagName)) {
        event.preventDefault();
        byId('search').focus();
    } else if (event.key === 'Escape') {
        stopEditor();
        if (measuring) byId('measure').click();
    }
});
setupMap();
refreshList().then(() => {
    const parcel = parcels.find(entry => String(entry.id) === workspaceQuery.get('parcel_id'));
    if (parcel) return selectParcel(parcel, true, workspaceQuery.get('unit_id'));
}).catch(error => status(error.message));
