import React, { useEffect, useRef } from 'react';
import './CursorGrid.css';

/** A lightweight site-wide grid spotlight that follows the pointer. */
export default function CursorGrid() {
  const ref = useRef(null);
  useEffect(() => {
    const element = ref.current;
    if (!element) return;
    const move = (event) => {
      element.style.setProperty('--cursor-x', `${event.clientX}px`);
      element.style.setProperty('--cursor-y', `${event.clientY}px`);
      element.dataset.active = 'true';
    };
    const leave = () => { element.dataset.active = 'false'; };
    window.addEventListener('pointermove', move, { passive: true });
    document.documentElement.addEventListener('pointerleave', leave);
    return () => {
      window.removeEventListener('pointermove', move);
      document.documentElement.removeEventListener('pointerleave', leave);
    };
  }, []);
  return <div ref={ref} className="cursor-grid" aria-hidden="true" />;
}
