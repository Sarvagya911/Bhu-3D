import React, {useEffect, useState} from 'react';
import {createRoot} from 'react-dom/client';
import Topography from './Topography';

function SiteTopography() {
    const [light, setLight] = useState(document.documentElement.dataset.theme === 'light');
    useEffect(() => {
        const observer = new MutationObserver(() => setLight(document.documentElement.dataset.theme === 'light'));
        observer.observe(document.documentElement, {attributes: true, attributeFilter: ['data-theme']});
        return () => observer.disconnect();
    }, []);
    return <Topography
        color="#4f7cff" lineCount={22} lineWidth={1.2} elevation={1}
        foreground={0.2} tilt={32} speed={0.25} direction="forward"
        glow={0.6} depthOfField={0.4} fog={0.35} hoverEffect="lift"
        clickEffect="pulse" majorLines scale={1} detail={0.35} morph={0.2}
        brightness={1} markers="none" glitch={0} opacity={1}
        mouseInteraction mouseRadius={1} mouseStrength={0.6} trail={0.3}
        parallax={0.5} intro lightMode={light} dpr={1}
    />;
}

const mount = document.getElementById('site-topography');
if (mount) createRoot(mount).render(<SiteTopography />);
