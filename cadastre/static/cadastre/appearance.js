(() => {
    const key = 'bhu3d-theme';
    const root = document.documentElement;
    let stored;
    try {
        stored = localStorage.getItem(key);
    } catch {
        // The theme still works for the current page when storage is unavailable.
    }
    root.dataset.theme = stored === 'light' ? 'light' : 'dark';

    window.bhuAppearance = {
        save(theme) {
            root.dataset.theme = theme;
            try {
                localStorage.setItem(key, theme);
            } catch {
                // No persistence is available in this browser context.
            }
        },
    };
})();
