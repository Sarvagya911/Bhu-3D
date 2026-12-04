import React from 'react';
import { createRoot } from 'react-dom/client';
import Strands from './Strands';
const host = document.querySelector('.bhu-help-orb');
if (host) {
  host.replaceChildren();
  host.classList.add('bhu-help-orb--strands');
  createRoot(host).render(<Strands speed={window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : 1} intro={!window.matchMedia('(prefers-reduced-motion: reduce)').matches} interactive={false} maxDevicePixelRatio={1.5} />);
}
