'use strict';

(() => {
    const versions = JSON.parse(document.getElementById('timeline-versions').textContent);
    const primary = document.getElementById('timeline-primary');
    const comparison = document.getElementById('timeline-compare');
    const legend = document.getElementById('timeline-legend');
    const viewport = document.getElementById('timeline-volume');
    let dispose;

    function refresh() {
        dispose?.();
        viewport.replaceChildren();
        const selected = versions[primary.value].geometry;
        const previous = comparison && comparison.value !== primary.value ? versions[comparison.value] : null;
        legend.textContent = previous ? 'Primary version in blue. Comparison version in amber.' : 'Primary version in blue.';
        dispose = renderVolumePreview(viewport, {
            ...selected, comparison_sections: previous?.geometry.sections ?? [],
        });
    }
    primary.addEventListener('change', refresh);
    comparison?.addEventListener('change', refresh);
    refresh();
})();
