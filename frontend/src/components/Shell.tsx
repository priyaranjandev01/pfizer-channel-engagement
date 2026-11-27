import { LayoutDashboard, ShieldCheck, Search, Warehouse, Inbox, BadgePercent, ChevronRight, Menu, X, IndianRupee, MessageSquare } from 'lucide-react';
import type { ReactNode } from 'react';
import { useState } from 'react';

export const navigation = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard, group: 'Workspace' },
  { id: 'claims', label: 'Claims Auditor', icon: ShieldCheck },
  { id: 'mailbox', label: 'Claims Mailbox', icon: Inbox },
  { id: 'batches', label: 'Batch Intelligence', icon: Search },
  { id: 'stock', label: 'Stock & Allocation', icon: Warehouse },
  { id: 'schemes', label: 'Scheme Review', icon: BadgePercent },
  { id: 'savings', label: 'Savings & Opportunities', icon: IndianRupee },
  { id: 'chat', label: 'Ask Sankalp', icon: MessageSquare },
] as const;
export type Page = typeof navigation[number]['id'];

export function Shell({ page, navigate, children }: { page: Page; navigate: (page: Page) => void; children: ReactNode }) {
  const [open, setOpen] = useState(false);
  const current = navigation.find(n => n.id === page)!;
  return <div className="app-shell"><a className="skip-link" href="#main">Skip to content</a>
    {open && <button className="sidebar-scrim" aria-label="Close navigation" onClick={() => setOpen(false)} />}
    <aside className={`sidebar ${open ? 'open' : ''}`} aria-label="Main navigation">
      <a href="#overview" className="brand" onClick={() => { navigate('overview'); setOpen(false); }}><span className="brand-mark">स</span><span><strong>Sankalp</strong><small>GENERAL MEDICINES</small></span></a>
      <div className="nav-heading">CHANNEL OPERATIONS</div>
      <nav>{navigation.map(n => <a key={n.id} href={`#${n.id}`} aria-current={page === n.id ? 'page' : undefined} className={`nav-item ${page === n.id ? 'active' : ''}`} onClick={() => { navigate(n.id); setOpen(false); }}><n.icon size={18} /><span>{n.label}</span>{page === n.id && <ChevronRight size={15} />}</a>)}</nav>
      <div className="sidebar-footer"><div><span className="status-dot" />Discovery snapshot</div><p>Read-only review · no credits issued</p><span className="footer-date">Data through 30 Sep 2026</span></div>
    </aside>
    <div className="main-shell"><div className="topbar"><div className="breadcrumbs"><button className="mobile-menu icon-button" aria-label={open ? 'Close menu' : 'Open menu'} onClick={() => setOpen(!open)}>{open ? <X /> : <Menu />}</button><span>Project Sankalp</span><ChevronRight size={13} /><strong>{current.label}</strong></div><span className="topbar-status"><span />{page === 'claims' ? 'Claims · Python review' : page === 'mailbox' ? 'Mailbox · hosted extraction' : page === 'batches' ? 'Batch · record lookup' : page === 'stock' ? 'Stock · allocation review' : page === 'schemes' ? 'Scheme · order review' : page === 'savings' ? 'Savings · evidence and assumptions' : page === 'chat' ? 'Chat · hosted explanation' : 'Overview · shared workflow evidence'}</span></div><main id="main" key={page}>{children}</main><footer className="main-footer"><span>Fictional teaching case · FDE Academy</span><span>Evidence first. Every decision accountable.</span></footer></div>
  </div>;
}
