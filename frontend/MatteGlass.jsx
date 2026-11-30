import React from 'react';

/** Shared panel primitive; the matching CSS tokens are loaded by Django's base shell. */
export default function MatteGlass({as: Element = 'section', className = '', children, ...props}) {
  return <Element className={`matte-glass ${className}`.trim()} {...props}>{children}</Element>;
}
