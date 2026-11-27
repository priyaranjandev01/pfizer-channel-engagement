import { FileText, X, Info, ArrowUpRight } from 'lucide-react';
import { useEffect, useId, useRef, type ReactNode } from 'react';

export type Evidence = { title: string; content: unknown; note?: string };
export function Source({ label, content, onOpen }: { label: string; content: unknown; onOpen: (value: Evidence) => void }) {
  return <button className="source" onClick={() => onOpen({ title: label, content })}><FileText size={12} /><span>{label}</span><ArrowUpRight size={11} /></button>;
}
export function Header({ eyebrow, title, children }: { eyebrow: string; title: string; children: ReactNode }) {
  return <header className="page-header"><div className="eyebrow">{eyebrow}</div><h1>{title}</h1><div className="subtitle">{children}</div><div className="header-rule" /></header>;
}
export function Panel({ children, className = '' }: { children: ReactNode; className?: string }) {
  return <section className={`panel ${className}`}>{children}</section>;
}
export function Badge({ children, tone = 'neutral' }: { children: ReactNode; tone?: string }) {
  return <span className={`badge ${tone}`}>{children}</span>;
}
export function Notice({ children }: { children: ReactNode }) {
  return <div className="notice"><Info size={17} /><div>{children}</div></div>;
}
export function EvidenceDialog({ evidence, close }: { evidence: Evidence | null; close: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);const titleId=useId();
  useEffect(() => { if (evidence) dialog.current?.showModal(); else dialog.current?.close(); }, [evidence]);
  return <dialog ref={dialog} aria-labelledby={titleId} className="evidence-dialog" onCancel={close} onClick={e => { if(e.target===e.currentTarget) close(); }}><header><div><span className="eyebrow">Source evidence</span><h2 id={titleId}>{evidence?.title}</h2></div><button className="icon-button" onClick={close} aria-label="Close evidence"><X /></button></header><p className="muted">Original record references and calculation context. A source match is not an approval.</p><pre>{JSON.stringify(evidence?.content, null, 2)}</pre></dialog>;
}
