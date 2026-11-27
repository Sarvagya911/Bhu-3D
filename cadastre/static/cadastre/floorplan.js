'use strict';

(() => {
    const canvas = document.getElementById('plan-canvas');
    const boundary = document.getElementById('id_boundary');
    const outline = document.getElementById('plan-outline');
    const markers = document.getElementById('plan-points');
    const status = document.getElementById('plan-status');
    const candidates = JSON.parse(document.getElementById('plan-candidate-data').textContent);
    const controls = ['a', 'b'].map(letter => document.getElementById('id_pixel_' + letter));
    let mode = null;

    function points(field) {
        try {
            return JSON.parse(field.value);
        } catch {
            return null;
        }
    }

    function redraw() {
        const vertices = points(boundary);
        const valid = Array.isArray(vertices) && vertices.every(p =>
            Array.isArray(p) && p.length === 2 && p.every(Number.isFinite));
        outline.setAttribute('points', valid ? vertices.map(p => p.join(',')).join(' ') : '');
        markers.replaceChildren();
        controls.forEach((field, index) => {
            const p = points(field);
            if (!Array.isArray(p) || p.length !== 2 || !p.every(Number.isFinite)) return;
            const marker = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
            marker.setAttribute('cx', p[0]);
            marker.setAttribute('cy', p[1]);
            marker.setAttribute('r', Math.max(canvas.viewBox.baseVal.width / 140, 4));
            marker.setAttribute('fill', index ? '#ea580c' : '#166534');
            markers.append(marker);
        });
    }

    function setBoundary(vertices) {
        boundary.value = JSON.stringify(vertices);
        redraw();
    }

    const list = document.getElementById('plan-candidates');
    candidates.forEach((candidate, index) => {
        const button = document.createElement('button');
        button.type = 'button';
        button.className = 'rounded border border-slate-500 px-2 py-1';
        button.textContent = `Space ${index + 1} · ${Math.round(candidate.fill * 100)}% fill`;
        button.addEventListener('click', () => {
            mode = null;
            setBoundary(candidate.points);
            status.textContent = 'Candidate selected. Review its vertices before continuing.';
        });
        list.append(button);
    });
    if (!candidates.length) status.textContent = 'No enclosed spaces found. Use Draw new boundary to trace a space.';
    document.getElementById('plan-redraw').addEventListener('click', () => {
        mode = 'boundary';
        setBoundary([]);
        status.textContent = 'Click the corners of the space in perimeter order.';
    });
    document.getElementById('plan-undo').addEventListener('click', () => {
        const current = points(boundary);
        if (Array.isArray(current)) setBoundary(current.slice(0, -1));
    });
    document.querySelectorAll('[data-control]').forEach(button => button.addEventListener('click', () => {
        mode = button.dataset.control;
        status.textContent = `Click the surveyed location of point ${mode.toUpperCase()} on the image.`;
    }));
    canvas.addEventListener('click', event => {
        if (!mode) return;
        const point = new DOMPoint(event.clientX, event.clientY).matrixTransform(canvas.getScreenCTM().inverse());
        if (point.x < 0 || point.y < 0 || point.x >= canvas.viewBox.baseVal.width ||
            point.y >= canvas.viewBox.baseVal.height) return;
        const picked = [Math.round(point.x), Math.round(point.y)];
        if (mode === 'boundary') {
            const current = points(boundary);
            if (Array.isArray(current) && current.length < 128) setBoundary([...current, picked]);
        } else {
            controls[mode === 'a' ? 0 : 1].value = JSON.stringify(picked);
            status.textContent = `Image point ${mode.toUpperCase()} set.`;
            mode = null;
            redraw();
        }
    });
    [boundary, ...controls].forEach(field => field.addEventListener('input', redraw));
})();
