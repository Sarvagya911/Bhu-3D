import React, {useEffect, useState} from 'react';
import {createRoot} from 'react-dom/client';
import NeonGlyphs from './NeonGlyphs';
import DitherVeil from './DitherVeil';

const palette = ['#b5f3d7', '#64b9ca', '#7f97ea', '#507d99'];
const mount = document.getElementById('earth-glyphs');

function EarthGlyphs() {
    const [paused, setPaused] = useState(false);

    useEffect(() => {
        function syncMotion() {
            setPaused(mount.dataset.paused === 'true');
        }
        const observer = new MutationObserver(syncMotion);
        observer.observe(mount, {attributeFilter: ['data-paused']});
        syncMotion();
        return () => observer.disconnect();
    }, []);

    return <NeonGlyphs
        colors={palette}
        characters="0123456789·+×"
        cellSize={19}
        depth={5}
        tilt={18}
        turn={-8}
        density={0.20}
        speed={0.28}
        brightness={1.15}
        opacity={0.82}
        fade={0.55}
        flicker={0.05}
        scramble={0.35}
        aberration={0.25}
        glow={0.55}
        intro={false}
        dpr={0.75}
        mouseInteraction={!paused}
        burstOnClick={!paused}
        paused={paused}
    />;
}

if (mount) createRoot(mount).render(<EarthGlyphs />);

const mapMount = document.getElementById('earth-dither-map');

function EarthDitherMap() {
    const [revealed, setRevealed] = useState(false);

    return <>
        <div className="earth-dither-surface" aria-hidden="true">
            <img src={mapMount.dataset.texture} alt="" />
            {!revealed && <DitherVeil
                src={mapMount.dataset.texture}
                pattern="bayer"
                pixelSize={3}
                levels={3}
                inkColor="#101c23"
                paperColor="#9bd9b9"
                revealRadius={135}
                softness={0.64}
                linger={0.65}
                rimColor="#91dbc8"
                rim={0.16}
                clickBurst={false}
            />}
        </div>
        <figcaption className="earth-dither-caption">
            <span>World land map · Natural Earth</span>
            <button type="button" onClick={() => setRevealed(value => !value)}>
                {revealed ? 'Restore dither' : 'Show full map'}
            </button>
        </figcaption>
    </>;
}

if (mapMount) {
    const observer = new IntersectionObserver(([entry]) => {
        if (!entry.isIntersecting) return;
        observer.disconnect();
        createRoot(mapMount).render(<EarthDitherMap />);
    });
    observer.observe(mapMount);
}
