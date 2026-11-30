'use strict';

(() => {
    const buildings = JSON.parse(document.getElementById('building-footprints').textContent);
    const select = document.getElementById('id_building');
    const input = document.getElementById('id_footprint');
    const editor = document.getElementById('footprint-editor');
    const buildingOutline = document.getElementById('building-outline');
    const unitOutline = document.getElementById('unit-outline');
    const componentSelect = document.getElementById('volume-component');
    const componentLower = document.getElementById('component-lower');
    const componentUpper = document.getElementById('component-upper');
    const message = document.getElementById('component-message');
    const lower = document.getElementById('id_lower');
    const upper = document.getElementById('id_upper');
    let frame;
    let componentIndex = 0;
    let drag;
    const handles = document.getElementById('footprint-handles');
    const undo = document.getElementById('undo-vertex');
    const redo = document.getElementById('redo-vertex');
    const past = [], future = [];
    const snapshot = () => ({input: input.value, lower: lower.value, upper: upper.value, componentIndex});

    function applyEdit(next, direction) {
        const state = next.pop();
        if (!state) return;
        direction.push(snapshot());
        input.value = state.input;
        lower.value = state.lower;
        upper.value = state.upper;
        componentIndex = state.componentIndex;
        const refreshPreview = !viewport.hidden;
        input.dispatchEvent(new Event('input', {bubbles: true}));
        if (refreshPreview) checkVolume();
    }

    function recordEdit() {
        past.push(snapshot());
        if (past.length > 100) past.shift();
        future.length = 0;
    }

    function ringsOf(value) {
        if (Array.isArray(value)) return [value];
        if (!Array.isArray(value?.coordinates)) return [];
        if (value.type === 'Polygon') return value.coordinates;
        if (value.type === 'MultiPolygon') return value.coordinates.flat();
        return [];
    }

    function activeFootprint() {
        const value = readInput();
        return components(value)?.[componentIndex]?.footprint ?? value;
    }

    function toScreen([lng, lat]) {
        return [180 + (lng - frame.lng) * frame.xScale, 120 - (lat - frame.lat) * frame.yScale];
    }

    function drawHandles(ring) {
        handles.replaceChildren();
        if (!frame || !ring.length) return;
        ring.forEach((coordinate, index) => {
            const [x, y] = toScreen(coordinate);
            const point = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
            point.setAttribute('cx', x);
            point.setAttribute('cy', y);
            point.setAttribute('r', '5');
            point.setAttribute('fill', '#7dd3fc');
            point.setAttribute('stroke', '#0f172a');
            point.setAttribute('stroke-width', '2');
            point.style.cursor = 'grab';
            point.dataset.vertex = index;
            handles.append(point);
        });
    }

    function coordinateAt(event) {
        const point = new DOMPoint(event.clientX, event.clientY).matrixTransform(editor.getScreenCTM().inverse());
        if (document.getElementById('snap-building').checked && !event.altKey) {
            let closest, best = 8;
            for (const candidate of ringsOf(buildings[select.value]).flat()) {
                if (!Array.isArray(candidate) || !candidate.every(Number.isFinite)) continue;
                const [x, y] = toScreen(candidate);
                const distance = Math.hypot(x - point.x, y - point.y);
                if (distance < best) { closest = candidate; best = distance; }
            }
            if (closest) return closest;
        }
        let dx = (point.x - 180) / frame.xScale;
        let dy = (120 - point.y) / frame.yScale;
        if (document.getElementById('snap-grid').checked && !event.altKey) {
            const longitudeMetres = 111320 * Math.cos(frame.lat * Math.PI / 180);
            dx = Math.round(dx * longitudeMetres) / longitudeMetres;
            dy = Math.round(dy * 110574) / 110574;
        }
        return [Number((frame.lng + dx).toFixed(9)), Number((frame.lat + dy).toFixed(9))];
    }

    function readInput() {
        try { return JSON.parse(input.value); }
        catch { return null; }
    }

    function components(value) {
        return value?.type === 'CompositeVolume' && Array.isArray(value.components) &&
            value.components.length > 0 && value.components.every(section => section && typeof section === 'object')
            ? value.components : null;
    }

    function writeComponents(sections) {
        input.value = JSON.stringify({type: 'CompositeVolume', components: sections});
        if (sections.every(section => Number.isFinite(section.lower) && Number.isFinite(section.upper))) {
            lower.value = Math.min(...sections.map(section => section.lower));
            upper.value = Math.max(...sections.map(section => section.upper));
        }
        input.dispatchEvent(new Event('input', {bubbles: true}));
    }

    function readVertices() {
        try {
            const value = readInput();
            const ring = components(value)?.[componentIndex]?.footprint ?? value;
            if (Array.isArray(ring) && ring.every(point =>
                Array.isArray(point) && point.length === 2 && point.every(Number.isFinite)
            )) {
                const last = ring.at(-1);
                return ring.length > 1 && last[0] === ring[0][0] && last[1] === ring[0][1]
                    ? ring.slice(0, -1) : ring;
            }
        } catch {
            // A partially typed JSON ring can be completed in the text field.
        }
        return [];
    }

    function draw(value, polygon) {
        const rings = ringsOf(value);
        const path = frame && Array.isArray(rings) ? rings.filter(ring => Array.isArray(ring) &&
            ring.length && ring.every(point => Array.isArray(point) && point.length === 2 && point.every(Number.isFinite))
        ).map(ring => 'M' + ring.map(([lng, lat]) =>
            [180 + (lng - frame.lng) * frame.xScale, 120 - (lat - frame.lat) * frame.yScale].join(',')
        ).join(' L') + ' Z').join(' ') : '';
        polygon.setAttribute('d', path);
    }

    function loadBuilding() {
        const value = buildings[select.value];
        const ring = ringsOf(value).flat();
        frame = null;
        if (ring.length >= 3 && ring.every(point =>
            Array.isArray(point) && point.length === 2 && point.every(Number.isFinite)
        )) {
            const east = ring.map(point => point[0]);
            const north = ring.map(point => point[1]);
            const west = Math.min(...east);
            const south = Math.min(...north);
            const width = Math.max(...east) - west;
            const height = Math.max(...north) - south;
            const cosine = Math.cos(south * Math.PI / 180);
            const scale = Math.min(320 / (width * cosine), 200 / height);
            if (width > 0 && height > 0) {
                frame = {lng: west + width / 2, lat: south + height / 2, xScale: scale * cosine, yScale: scale};
            }
        }
        draw(value, buildingOutline);
        drawInput();
    }

    function drawInput() {
        const value = readInput();
        const sections = components(value);
        undo.disabled = !past.length;
        redo.disabled = !future.length;
        document.getElementById('component-controls').hidden = !sections;
        document.getElementById('remove-component').hidden = !sections || sections.length === 1;
        if (!sections) {
            draw(value, unitOutline);
            drawHandles(readVertices());
            return;
        }
        componentIndex = Math.min(componentIndex, sections.length - 1);
        componentSelect.replaceChildren(...sections.map((item, index) => new Option(
            `Component ${index + 1} · ${item.lower ?? '—'} to ${item.upper ?? '—'} m`, index
        )));
        componentSelect.value = componentIndex;
        const active = sections[componentIndex];
        componentLower.value = active.lower ?? '';
        componentUpper.value = active.upper ?? '';
        draw(active.footprint, unitOutline);
        drawHandles(readVertices());
    }

    componentSelect.addEventListener('change', () => {
        componentIndex = Number(componentSelect.value);
        drawInput();
    });
    [componentLower, componentUpper].forEach(field => field.addEventListener('change', () => {
        const sections = components(readInput());
        if (!sections) return;
        recordEdit();
        sections[componentIndex][field === componentLower ? 'lower' : 'upper'] =
            Number.isFinite(field.valueAsNumber) ? field.valueAsNumber : null;
        writeComponents(sections);
    }));
    document.getElementById('add-component').addEventListener('click', () => {
        const value = readInput();
        let sections = components(value);
        if (!sections) {
            if (value && (!Number.isFinite(lower.valueAsNumber) || !Number.isFinite(upper.valueAsNumber))) {
                message.textContent = 'Enter the lower and upper elevation for the first footprint.';
                return;
            }
            sections = value ? [{lower: lower.valueAsNumber, upper: upper.valueAsNumber, footprint: value}] : [];
        }
        if (sections.length >= 16) { message.textContent = 'A volume can have up to 16 components.'; return; }
        recordEdit();
        const start = sections.at(-1)?.upper ?? 0;
        sections.push({lower: start, upper: start + 3, footprint: []});
        componentIndex = sections.length - 1;
        message.textContent = 'Draw the selected component and check its elevations.';
        writeComponents(sections);
    });
    document.getElementById('remove-component').addEventListener('click', () => {
        const sections = components(readInput());
        if (sections?.length > 1) {
            recordEdit();
            sections.splice(componentIndex, 1);
            componentIndex = Math.max(0, componentIndex - 1);
            writeComponents(sections);
        }
    });

    function writeVertices(ring) {
        const sections = components(readInput());
        if (sections) {
            sections[componentIndex].footprint = ring;
            writeComponents(sections);
            return;
        }
        input.value = ring.length ? JSON.stringify(ring) : '';
        input.dispatchEvent(new Event('input', {bubbles: true}));
        draw(ring, unitOutline);
    }

    editor.addEventListener('pointerdown', event => {
        const active = activeFootprint();
        if (!frame || !event.isPrimary || event.button !== 0 || (active && !Array.isArray(active))) return;
        const ring = readVertices();
        const index = event.target.dataset.vertex;
        if (index !== undefined) {
            drag = {pointer: event.pointerId, index: Number(index), ring, next: ring};
            editor.setPointerCapture(event.pointerId);
        } else if (ring.length < 128) {
            recordEdit();
            writeVertices([...ring, coordinateAt(event)]);
        }
    });
    editor.addEventListener('pointermove', event => {
        if (drag?.pointer !== event.pointerId) return;
        drag.next = drag.ring.map((point, index) => index === drag.index ? coordinateAt(event) : point);
        draw(drag.next, unitOutline);
        drawHandles(drag.next);
    });
    editor.addEventListener('pointerup', event => {
        if (drag?.pointer !== event.pointerId) return;
        const {ring, next} = drag;
        drag = null;
        if (next !== ring) { recordEdit(); writeVertices(next); }
    });
    editor.addEventListener('lostpointercapture', () => {
        if (drag) { drag = null; drawInput(); }
    });
    select.addEventListener('change', () => {
        past.length = future.length = 0;
        loadBuilding();
    });
    input.addEventListener('input', event => {
        if (event.isTrusted) past.length = future.length = 0;
        drawInput();
    });
    undo.addEventListener('click', () => applyEdit(past, future));
    redo.addEventListener('click', () => applyEdit(future, past));
    document.getElementById('clear-vertices').addEventListener('click', () => {
        recordEdit();
        writeVertices([]);
    });
    const preview = document.getElementById('preview-unit');
    const output = document.getElementById('preview-result');
    const form = preview.form;
    const edgeControls = document.getElementById('edge-controls');
    const edgeSelect = document.getElementById('move-edge-index');
    const eastInput = document.getElementById('translate-east');
    const northInput = document.getElementById('translate-north');
    let query;
    let disposePreview;
    const viewport = document.getElementById('draft-volume-preview');
    function clearPreview() {
        disposePreview?.();
        disposePreview = null;
        viewport.replaceChildren();
        viewport.hidden = true;
        edgeControls.hidden = true;
    }
    form.addEventListener('input', event => {
        if ([edgeSelect, eastInput, northInput].includes(event.target)) {
            query?.abort();
            return;
        }
        query?.abort();
        output.textContent = '';
        clearPreview();
    });
    preview.addEventListener('click', () => checkVolume());
    function shiftGeometry(operation, index) {
        const east = eastInput.value;
        const north = northInput.value;
        if (!east || !north || (!Number(east) && !Number(north))) {
            output.textContent = 'Enter a nonzero east or north offset.';
            return;
        }
        checkVolume({operation, index, east, north});
    }
    document.getElementById('translate-ring').addEventListener('click', () => shiftGeometry('translate'));
    document.getElementById('move-edge').addEventListener('click', () => shiftGeometry('move_edge', edgeSelect.value));
    componentSelect.addEventListener('change', () => {
        query?.abort();
        clearPreview();
    });

    function loadIfcDraft(draft) {
        if (!draft || String(draft.building) !== select.value || !select.value) {
            throw new Error('Select the building named in the IFC draft before loading it.');
        }
        const rings = ringsOf(draft.footprint);
        if (!rings.length || rings.length > 31 || draft.footprint.type === 'MultiPolygon' ||
            !rings.every(ring => Array.isArray(ring) && ring.length >= 4 && ring.length <= 129 &&
                ring.every(point => Array.isArray(point) && point.length === 2 &&
                    point.every(Number.isFinite) && Math.abs(point[0]) <= 180 && Math.abs(point[1]) <= 85)) ||
            !Number.isFinite(draft.lower) || !Number.isFinite(draft.upper) || draft.lower >= draft.upper) {
            throw new Error('The IFC draft does not contain a valid polygon footprint and elevation range.');
        }
        recordEdit();
        lower.value = draft.lower;
        upper.value = draft.upper;
        input.value = JSON.stringify(draft.footprint);
        input.dispatchEvent(new Event('input', {bubbles: true}));
        const overlaps = Array.isArray(draft.batch_overlaps) ? draft.batch_overlaps.length : 0;
        output.textContent = 'IFC draft loaded. Review the footprint and elevations, then check conflicts.' +
            (overlaps ? ` This draft overlaps ${overlaps} other selected IFC space(s).` : '');
    }

    const ifcBatchControls = document.getElementById('ifc-batch-controls');
    const ifcBatchSelect = document.getElementById('ifc-batch-space');
    let ifcDrafts = [];
    document.getElementById('ifc-batch-load')?.addEventListener('click', () => {
        try {
            loadIfcDraft(ifcDrafts[Number(ifcBatchSelect.value)]);
        } catch (error) {
            output.textContent = error.message;
        }
    });
    document.getElementById('ifc-draft')?.addEventListener('change', async event => {
        const upload = event.target;
        const file = upload.files[0];
        if (!file) return;
        ifcBatchControls.hidden = true;
        ifcDrafts = [];
        try {
            if (file.size > 4_000_000) throw new Error('Choose an IFC draft JSON file below 4 MB.');
            const data = JSON.parse(await file.text());
            if (data?.type === 'Bhu3DIfcDraftBatch') {
                if (!Array.isArray(data.drafts) || data.drafts.length < 2 || data.drafts.length > 16 ||
                    !data.drafts.every(draft => typeof draft?.space_guid === 'string' &&
                        /^[A-Za-z0-9_$]{22}$/.test(draft.space_guid))) {
                    throw new Error('The IFC batch must contain 2 to 16 identified spaces.');
                }
                ifcDrafts = data.drafts;
                ifcBatchSelect.replaceChildren(...ifcDrafts.map((draft, index) => new Option(draft.space_guid, index)));
                ifcBatchControls.hidden = false;
                output.textContent = 'Choose an IFC space to review.';
            } else {
                loadIfcDraft(data);
            }
        } catch (error) {
            output.textContent = error.message;
        } finally {
            upload.value = '';
        }
    });

    async function checkVolume(move) {
        query?.abort();
        const controller = new AbortController();
        query = controller;
        const payload = new FormData(form);
        payload.set('preview', '1');
        payload.set('edit_component', componentIndex);
        if (move) {
            if (move.index !== undefined) payload.set('move_vertex', move.index);
            payload.set('vertex_operation', move.operation);
            payload.set('east', move.east);
            payload.set('north', move.north);
        }
        output.textContent = 'Checking stored volumes…';
        try {
            const response = await fetch(location.href, {method: 'POST', body: payload, signal: controller.signal});
            const result = await response.json();
            if (!response.ok) throw new Error(result.error);
            if (result.edited_footprint) {
                recordEdit();
                input.value = JSON.stringify(result.edited_footprint);
                drawInput();
            }
            const focusedVertex = viewport.contains(document.activeElement)
                ? [...viewport.querySelectorAll('.volume-vertex:not(.volume-edge)')].indexOf(document.activeElement) : -1;
            const selectedEdge = edgeSelect.value;
            clearPreview();
            if (result.vertex_editor) {
                const {points} = result.vertex_editor;
                edgeSelect.replaceChildren(...points.map((_, index) =>
                    new Option(`Vertex ${index + 1} to ${(index + 1) % points.length + 1}`, index)));
                if (selectedEdge && Number(selectedEdge) < points.length) edgeSelect.value = selectedEdge;
                edgeControls.hidden = false;
            }
            viewport.hidden = false;
            disposePreview = renderVolumePreview(viewport, result, (index, east, north, operation = 'move') => checkVolume({index, east, north, operation}));
            const vertices = viewport.querySelectorAll('.volume-vertex:not(.volume-edge)');
            const focusIndex = move?.operation === 'insert' ? move.index + 1 : focusedVertex;
            vertices[Math.min(focusIndex, vertices.length - 1)]?.focus({preventScroll: true});
            const collisions = result.conflicts.map(item => `${item.unit}: ${item.volume.toFixed(2)} m³ overlap`);
            output.textContent = `Proposed volume ${result.volume.toFixed(2)} m³. ` + (collisions.length ? collisions.join(' · ') : 'No overlap among measured units.') +
                (result.missing ? ` ${result.missing} legacy units could not be checked.` : '') +
                (result.vertex_editor ? ' Drag a yellow vertex, select an edge marker to insert a vertex, or focus a vertex and press Delete.' : '');
        } catch (error) {
            if (error.name !== 'AbortError') output.textContent = error.message;
        }
    }
    loadBuilding();
})();
