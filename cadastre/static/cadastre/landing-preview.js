(() => {
    const assets = document.currentScript.dataset;
    const mount = document.getElementById('hero-scene');
    const button = document.getElementById('hero-orbit');
    const status = document.getElementById('hero-status');
    const illustration = [...mount.children];
    let dispose;

    const load = url => new Promise((resolve, reject) => {
        const script = document.createElement('script');
        script.src = url;
        script.onload = resolve;
        script.onerror = reject;
        document.head.append(script);
    });

    const footprint = (width, length, east = 0) => [[[
        [east - width, -length], [east + width, -length],
        [east + width, length], [east - width, length], [east - width, -length],
    ]]];

    button.addEventListener('click', async () => {
        if (dispose) {
            dispose();
            dispose = undefined;
            mount.append(...illustration);
            button.textContent = 'Explore in 3D';
            status.hidden = true;
            return;
        }

        button.disabled = true;
        status.textContent = 'Loading the interactive section…';
        status.hidden = false;
        try {
            if (!window.THREE) await load(assets.three);
            if (!window.THREE.OrbitControls) await load(assets.orbit);
            if (!window.renderVolumePreview) await load(assets.preview);
            const sections = Array.from({length: 7}, (_, level) => ({
                bottom: level * 4,
                top: level * 4 + 2.8,
                polygons: level < 2 ? footprint(10, 8) : footprint(7, 6, 1),
            }));
            mount.replaceChildren();
            dispose = window.renderVolumePreview(mount, {
                bottom: -1,
                sections,
                conflicts: [],
                comparison_sections: [{bottom: -1, top: -.6, polygons: footprint(15, 12)}],
            }, undefined, {background: 0x132b24, primary: 0xa7efd3, scrollZoom: false, distance: 2.2, grid: true});
            if (!dispose) throw new Error('WebGL preview unavailable');
            button.textContent = 'Show illustration';
            status.textContent = 'Drag the model to rotate.';
        } catch {
            mount.replaceChildren(...illustration);
            status.textContent = 'Interactive 3D is unavailable on this device.';
        } finally {
            button.disabled = false;
            button.focus();
        }
    });
})();
