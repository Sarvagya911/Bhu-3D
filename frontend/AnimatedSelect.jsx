import React, {useEffect, useRef, useState} from 'react';
import {createRoot} from 'react-dom/client';
import './AnimatedSelect.css';

function AnimatedSelect({select}) {
  const [open, setOpen] = useState(false);
  const [value, setValue] = useState(select.value);
  const [active, setActive] = useState(0);
  const root = useRef(null);
  const options = Array.from(select.options);
  useEffect(() => {
    const change = () => setValue(select.value);
    select.addEventListener('change', change);
    const outside = event => { if (!root.current?.contains(event.target)) setOpen(false); };
    document.addEventListener('pointerdown', outside);
    return () => {select.removeEventListener('change', change); document.removeEventListener('pointerdown', outside);};
  }, [select]);
  const choose = index => {
    select.value = options[index].value;
    select.dispatchEvent(new Event('change', {bubbles:true}));
    setValue(select.value);
    setOpen(false);
    root.current?.querySelector('button')?.focus();
  };
  const onKeyDown = event => {
    if (event.key === 'Escape') {setOpen(false); return;}
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault();
      const next = Math.max(0, Math.min(options.length - 1, active + (event.key === 'ArrowDown' ? 1 : -1)));
      setActive(next); setOpen(true);
      return;
    }
    if (open && (event.key === 'Enter' || event.key === ' ')) {event.preventDefault(); choose(active);}
  };
  return <div className="animated-select" ref={root} onKeyDown={onKeyDown}>
    <button type="button" className="animated-select__trigger" aria-label={select.labels?.[0]?.textContent?.trim() || 'Choose an option'} aria-haspopup="listbox" aria-expanded={open} onClick={() => {setActive(Math.max(0, options.findIndex(o => o.value === value))); setOpen(!open);}}>
      <span>{options.find(o => o.value === value)?.text || 'Select an option'}</span><span aria-hidden="true">⌄</span>
    </button>
    {open && <div className="animated-select__list" role="listbox" aria-label={select.labels?.[0]?.textContent?.trim() || 'Options'}>
      {options.map((option, index) => <button type="button" role="option" aria-selected={value === option.value} className={index === active ? 'is-active' : ''} key={`${option.value}-${index}`} onPointerMove={() => setActive(index)} onClick={() => choose(index)}>{option.text}</button>)}
    </div>}
  </div>;
}

for (const id of ['id_building', 'id_unit_type']) {
  const select = document.getElementById(id);
  if (!select) continue;
  const host = document.createElement('div');
  host.className = 'animated-select-host';
  select.insertAdjacentElement('afterend', host);
  select.required = false; // The mirrored control is keyboard accessible; Django still validates its value.
  select.tabIndex = -1;
  select.classList.add('animated-select__native');
  select.labels?.[0]?.addEventListener('click', () => host.querySelector('button')?.focus());
  createRoot(host).render(<AnimatedSelect select={select}/>);
}
