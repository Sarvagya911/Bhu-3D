const appearanceButton = document.getElementById('toggle-appearance');
const palette = document.getElementById('command-dialog');
const filter = document.getElementById('command-search');
const results = document.getElementById('command-results');
const empty = document.getElementById('command-empty');
const openButton = document.getElementById('open-command');

function updateAppearanceButton() {
    const light = document.documentElement.dataset.theme === 'light';
    appearanceButton.textContent = light ? 'Dark' : 'Light';
    appearanceButton.setAttribute('aria-label', light ? 'Dark theme' : 'Light theme');
    appearanceButton.setAttribute('aria-pressed', String(light));
}

appearanceButton.addEventListener('click', () => {
    const light = document.documentElement.dataset.theme === 'light';
    window.bhuAppearance.save(light ? 'dark' : 'light');
    updateAppearanceButton();
});
updateAppearanceButton();

const destinations = Array.from(
    document.querySelectorAll('.app-nav a, .app-officer-menu a, .app-officer-link'),
    (item) => {
        const link = document.createElement('a');
        link.href = item.href;
        link.textContent = item.textContent.trim();
        results.append(link);
        return link;
    },
);

function filterDestinations() {
    const query = filter.value.trim().toLowerCase();
    for (const link of destinations) {
        link.hidden = !link.textContent.toLowerCase().includes(query);
    }
    empty.hidden = destinations.some((link) => !link.hidden);
}

function showPalette() {
    if (palette.open) return;
    filter.value = '';
    filterDestinations();
    palette.showModal();
    filter.focus();
}

openButton.addEventListener('click', showPalette);
filter.addEventListener('input', filterDestinations);
filter.addEventListener('keydown', (event) => {
    const first = results.querySelector('a:not([hidden])');
    if (event.key === 'ArrowDown' && first) {
        event.preventDefault();
        first.focus();
    }
    if (event.key === 'Enter' && first) {
        event.preventDefault();
        first.click();
    }
});
document.addEventListener('keydown', (event) => {
    if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault();
        showPalette();
    }
});
