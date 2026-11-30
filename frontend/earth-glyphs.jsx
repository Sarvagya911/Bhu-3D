import React, {useEffect, useState} from 'react';
import {createRoot} from 'react-dom/client';
import NeonGlyphs from './NeonGlyphs';
import DitherVeil from './DitherVeil';
import CursorGrid from './CursorGrid';
import ScrollExpand from './ScrollExpand';
import StrokeText from './StrokeText';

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

function mountStrokeText(element) {
    if (element.dataset.strokeMounted === 'true') return;
    element.dataset.strokeMounted = 'true';
    const text = (element.dataset.strokeText || element.textContent.trim()).replaceAll('\\n', '\n');
    const heading = element.closest('h1, h2');
    const headingStyle = heading ? getComputedStyle(heading) : null;
    const root = createRoot(element);
    root.render(<StrokeText
        text={text}
        fontSize={Number(element.dataset.strokeSize) || (headingStyle ? parseFloat(headingStyle.fontSize) : 54)}
        fontWeight={headingStyle?.fontWeight || 750}
        fontFamily={headingStyle?.fontFamily || 'inherit'}
        letterSpacing={headingStyle ? parseFloat(headingStyle.letterSpacing) : -1.5}
        strokeColor={element.dataset.strokeColor || '#91efce'}
        strokeWidth={1.6}
        drawDuration={1.1}
        stagger={0.035}
        fillDelay={0.08}
        trigger="mount"
        fillMode="wipe"
        hoverRedraw
        className="site-heading-stroke"
    />);
    return root;
}

document.querySelectorAll('[data-stroke-text]').forEach(mountStrokeText);

const mapMount = document.getElementById('earth-dither-map');
const motionPreference = matchMedia('(prefers-reduced-motion: reduce)');
const cursorMount = document.getElementById('site-cursor-grid');

if (cursorMount) {
    const cursor = createRoot(cursorMount);
    cursor.render(<CursorGrid />);
}

function EarthDitherMap() {
    const [revealed, setRevealed] = useState(false);

    const media = <div className="earth-dither-surface" aria-hidden="true">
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
        </div>;

    return <>
        <ScrollExpand
            mediaContent={media}
            useWindowScroll
            enabled={!motionPreference.matches}
            startWidth={74}
            startHeight={76}
            maxStageHeight={560}
            scrollDistance={0.4}
            holdDistance={0}
            mediaZoom={1}
            startRadius={16}
            endRadius={0}
            overlayScrim={0}
        />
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
