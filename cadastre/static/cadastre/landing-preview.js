(() => {
    const assets = document.currentScript.dataset;
    const mount = document.getElementById('hero-scene');
    const button = document.getElementById('hero-orbit');
    const status = document.getElementById('hero-status');
    const illustration = [...mount.children];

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

    async function showScene() {
        try {
            if (!window.THREE) await load(assets.three);
            if (!window.THREE.OrbitControls) await load(assets.orbit);
            if (!window.renderVolumePreview) await load(assets.preview);

            const sections = Array.from({length: 8}, (_, level) => ({
                bottom: level * 3.8,
                top: level * 3.8 + 3.2,
                polygons: level < 2 ? footprint(12, 9) : footprint(9, 7, 1),
                color: level === 3 ? 0xffce80 : 0x8ee7d1,
                opacity: level === 3 ? .48 : .22,
            }));
            sections.unshift({bottom: -4.5, top: -1.2, polygons: footprint(13, 10), color: 0x999bfa});
            mount.replaceChildren();
            const dispose = window.renderVolumePreview(mount, {
                bottom: -4.5,
                sections,
                conflicts: [],
                comparison_sections: [{bottom: -.6, top: 0, polygons: footprint(18, 14)}],
            }, undefined, {
                background: 0x101f20, scrollZoom: false, distance: 1.85, grid: true, motionButton: button,
            });
            if (!dispose) throw new Error('WebGL preview unavailable');
        } catch {
            mount.replaceChildren(...illustration);
            status.textContent = 'Static model preview';
            status.hidden = false;
        }
    }

    showScene();
})();
