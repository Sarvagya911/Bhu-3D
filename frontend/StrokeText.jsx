import React, { useId, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { gsap } from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import './StrokeText.css';

gsap.registerPlugin(ScrollTrigger);

const getWipeFrames = (box, direction) => {
  const end = { x: box.x, y: box.y, width: box.width, height: box.height };
  if (direction === 'right') return { start: { ...end, x: box.x + box.width, width: 0 }, end };
  if (direction === 'top') return { start: { ...end, height: 0 }, end };
  if (direction === 'bottom') return { start: { ...end, y: box.y + box.height, height: 0 }, end };
  return { start: { ...end, width: 0 }, end };
};

const getDashPattern = (style, length, strokeWidth) => {
  const width = Math.max(Number(strokeWidth) || 0, 0.1);
  const dash = Math.max(Number(length) || 0, 1);
  if (style === 'dotted') {
    const gap = Math.max(dash, width * 1.8);
    return { array: `0 ${gap}`, period: gap };
  }
  if (style === 'dashed') {
    const on = Math.max(dash - width, 0.5);
    const off = dash * 0.6 + width;
    return { array: `${on} ${off}`, period: on + off };
  }
  return null;
};

export default function StrokeText({
  text, strokeColor = '#91efce', fillColor = 'currentColor', strokeWidth = 1.4,
  drawDuration = 1.15, fillDelay = 0.08, stagger = 0.035, ease = 'power2.out',
  trigger = 'mount', fillMode = 'wipe', wipeFrom = 'left', fontSize = 58,
  fontWeight = 750, fontFamily = 'inherit', letterSpacing = -1.5, reverse = false,
  strokeStyle = 'solid', dashLength = 10, marching = false, hoverRedraw = false,
  className = '', style = {}
}) {
  const rootRef = useRef(null);
  const textRef = useRef(null);
  const wipeRef = useRef(null);
  const [box, setBox] = useState(null);
  const id = useId().replace(/[^a-zA-Z0-9_-]/g, '');
  const lines = useMemo(() => String(text ?? '').split('\n'), [text]);
  const characters = useMemo(() => Array.from(lines.join('')), [lines]);
  const dash = Math.max(fontSize * 7, 200);
  const pattern = getDashPattern(strokeStyle, dashLength, strokeWidth);
  const fontStyle = { fontFamily, fontSize: `${fontSize}px`, fontWeight, letterSpacing: `${letterSpacing}px` };

  useLayoutEffect(() => {
    const root = rootRef.current;
    const node = textRef.current;
    if (!root || !node) return;
    let cancelled = false;
    const measure = () => {
      if (cancelled) return;
      try {
        const b = node.getBBox();
        if (!b.width) return;
        document.documentElement.classList.add('stroke-text-ready');
        const pad = Math.max(Number(strokeWidth) || 1, fontSize * 0.1);
        setBox({ x: b.x - pad, y: b.y - pad, width: b.width + pad * 2, height: b.height + pad * 2 });
      } catch { /* SVG may not be laid out yet. */ }
    };
    measure();
    document.fonts?.ready?.then(measure).catch(() => {});
    const observer = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(measure);
    observer?.observe(root);
    return () => { cancelled = true; observer?.disconnect(); };
  }, [characters, fontSize, fontWeight, fontFamily, letterSpacing, strokeWidth]);

  useLayoutEffect(() => {
    if (!box || !rootRef.current || !textRef.current) return;
    const root = rootRef.current;
    const strokes = [...root.querySelectorAll('[data-stroke-char]')];
    const fills = [...root.querySelectorAll('[data-fill-char]')];
    const wipe = wipeRef.current;
    const frames = getWipeFrames(box, wipeFrom);
    const fillDuration = Math.max(0.3, drawDuration * 0.48);
    const start = () => {
      gsap.set(strokes, { strokeDasharray: dash, strokeDashoffset: dash });
      gsap.set(fills, { opacity: fillMode === 'wipe' ? 1 : 0 });
      if (wipe) gsap.set(wipe, { attr: frames.start });
    };
    const end = () => {
      gsap.set(strokes, { strokeDasharray: dash, strokeDashoffset: 0 });
      gsap.set(fills, { opacity: fillMode === 'none' ? 0 : 1 });
      if (wipe) gsap.set(wipe, { attr: frames.end });
    };
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (reduce || !strokes.length) { end(); return; }
    const timeline = gsap.timeline({ paused: true });
    timeline.to(strokes, { strokeDashoffset: 0, duration: drawDuration, ease, stagger: { each: stagger, from: reverse ? 'end' : 'start' } });
    if (fillMode === 'wipe' && wipe) timeline.to(wipe, { attr: frames.end, duration: fillDuration, ease: 'power2.inOut' }, drawDuration + fillDelay);
    else if (fillMode !== 'none') timeline.to(fills, { opacity: 1, duration: fillDuration, stagger }, drawDuration + fillDelay);
    let scrollTrigger;
    if (trigger === 'scroll') scrollTrigger = ScrollTrigger.create({ trigger: root, start: 'top 82%', once: true, onEnter: () => timeline.play(0) });
    else if (trigger === 'hover') { end(); root.addEventListener('pointerenter', play); }
    else if (trigger === 'loop') { timeline.repeat(-1).repeatDelay(0.8).yoyo(true).play(0); }
    else timeline.play(0);
    function play() { timeline.restart(); }
    let redraw;
    if (hoverRedraw && trigger !== 'hover' && trigger !== 'loop') {
      redraw = () => { if (timeline.progress() >= 1) timeline.restart(); };
      root.addEventListener('pointerenter', redraw);
    }
    const march = pattern && marching ? gsap.to(textRef.current, { strokeDashoffset: -pattern.period, duration: pattern.period / (fontSize * 0.22), ease: 'none', repeat: -1 }) : null;
    return () => {
      root.removeEventListener('pointerenter', play);
      if (redraw) root.removeEventListener('pointerenter', redraw);
      scrollTrigger?.kill(); timeline.kill(); march?.kill(); gsap.killTweensOf([...strokes, ...fills, wipe].filter(Boolean));
    };
  }, [box, dash, drawDuration, fillDelay, stagger, ease, trigger, fillMode, wipeFrom, reverse, pattern?.array, pattern?.period, marching, hoverRedraw, fontSize]);

  const viewBox = box ? `${box.x} ${box.y} ${box.width} ${box.height}` : `0 ${-fontSize} 600 ${fontSize * 1.3}`;
  const frames = box ? getWipeFrames(box, wipeFrom) : null;
  const revealId = `stroke-reveal-${id}`;
  const clipId = `stroke-clip-${id}`;
  const renderLines = (kind = '') => lines.map((line, lineIndex) => <tspan key={`line-${lineIndex}`} x="0" dy={lineIndex === 0 ? 0 : '1em'}>{Array.from(line).map((c, charIndex) => <tspan {...(kind ? { [`data-${kind}-char`]: true } : {})} key={`${lineIndex}-${charIndex}`}>{c}</tspan>)}</tspan>);
  return <span ref={rootRef} className={`stroke-text ${className}`} style={{ ...style, '--stroke-text-width': `${box?.width ?? 600}px` }} role="img" aria-label={text}>
    <svg className="stroke-text__svg" viewBox={viewBox} preserveAspectRatio="xMinYMin meet" aria-hidden="true" style={box ? undefined : { visibility: 'hidden' }}>
      <defs>
        {fillMode === 'wipe' && frames && <clipPath id={clipId} clipPathUnits="userSpaceOnUse"><rect ref={wipeRef} {...frames.start} /></clipPath>}
        {pattern && <mask id={revealId} maskUnits="userSpaceOnUse" x={box?.x ?? 0} y={box?.y ?? -fontSize} width={box?.width ?? 600} height={box?.height ?? fontSize * 1.3}>
          <text x="0" y="0" fill="none" stroke="white" strokeWidth={Number(strokeWidth) + 2} style={fontStyle}>{renderLines()}</text>
          <text x="0" y="0" fill="black" stroke="none" style={fontStyle}>{renderLines()}</text>
        </mask>}
      </defs>
      <text className="stroke-text__fill" x="0" y="0" fill={fillColor} stroke="none" style={fontStyle} clipPath={fillMode === 'wipe' && frames ? `url(#${clipId})` : undefined}>{renderLines('fill')}</text>
      {/* Draw the outline last so the filled glyphs do not paint over it. */}
      <text ref={textRef} className="stroke-text__stroke" x="0" y="0" fill="none" stroke={strokeColor} strokeWidth={strokeWidth} strokeLinejoin="round" strokeLinecap="round" strokeDasharray={pattern?.array} mask={pattern ? `url(#${revealId})` : undefined} style={fontStyle}>{renderLines('stroke')}</text>
    </svg>
  </span>;
}
