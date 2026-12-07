'use client';

import {useEffect, useRef, type ComponentProps, type ReactNode} from 'react';

export function Button({variant = 'secondary', className = '', type = 'button', ...props}: ComponentProps<'button'> & {variant?: 'primary' | 'secondary'}) {
  return <button {...props} type={type} className={`v4-button v4-button--${variant} ${className}`}/>;
}

export function Field({label, children}: {label: string; children: ReactNode}) {
  return <label className="v4-field"><span>{label}</span>{children}</label>;
}

export function Card({title, children, id}: {title?: string; children: ReactNode; id: string}) {
  return <section className="v4-card" aria-labelledby={id}>{title && <h2 id={id}>{title}</h2>}{children}</section>;
}

export function Table({label, children}: {label: string; children: ReactNode}) {
  return <div className="v4-table-region" role="region" aria-label={label} tabIndex={0}>
    <table className="v4-table" aria-label={label}>{children}</table>
  </div>;
}

export function Badge({tone = 'neutral', children}: {tone?: 'neutral' | 'blue' | 'amber' | 'green' | 'red'; children: ReactNode}) {
  return <span className={`v4-badge v4-badge--${tone}`}>{children}</span>;
}

export function Alert({children, error = false}: {children: ReactNode; error?: boolean}) {
  return <div className={`v4-alert${error ? ' v4-alert--error' : ''}`} role={error ? 'alert' : 'status'}>{children}</div>;
}

export function Skeleton({label}: {label: string}) {
  return <div className="v4-skeleton" role="status"><span>{label}</span></div>;
}

export function EmptyState({children}: {children: ReactNode}) {
  return <p className="v4-empty">{children}</p>;
}

export function Dialog({open, title, titleId, onClose, children}: {open: boolean; title: string; titleId: string; onClose: () => void; children: ReactNode}) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const node = dialog.current;
    if (open && node && !node.open) node.showModal();
    if (!open && node?.open) node.close();
  }, [open]);
  return <dialog className="v4-dialog" ref={dialog} aria-labelledby={titleId} onClose={onClose}>
    <h2 id={titleId}>{title}</h2>{children}
  </dialog>;
}

export function ResponsiveNav({label, id, open, onToggle, toggleContent, children}: {label: string; id: string; open: boolean; onToggle: () => void; toggleContent: ReactNode; children: ReactNode}) {
  return <nav className="v4-navigation" aria-label={label}>
    <Button className="v4-nav-toggle" aria-expanded={open} aria-controls={id} onClick={onToggle}>{toggleContent}</Button>
    <div id={id} className="v4-nav-items" data-open={open}>{children}</div>
  </nav>;
}
