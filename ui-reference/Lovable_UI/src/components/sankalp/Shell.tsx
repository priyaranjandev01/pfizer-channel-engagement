import { Link } from "@tanstack/react-router";
import type { ReactNode } from "react";
import { LayoutDashboard, ShieldCheck, Search, Warehouse, Inbox, MessageSquareText } from "lucide-react";
import { isLive } from "@/lib/api";

const nav = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard },
  { to: "/auditor", label: "Claims Auditor", icon: ShieldCheck },
  { to: "/batches", label: "Batch Intelligence", icon: Search },
  { to: "/cfa", label: "CFA Stock & Allocation", icon: Warehouse },
  { to: "/mailbox", label: "Claims Mailbox", icon: Inbox },
  { to: "/ask", label: "Ask Sankalp", icon: MessageSquareText },
] as const;

export function Shell({ children }: { children: ReactNode }) {
  return (
    <div className="flex min-h-screen">
      <aside className="sticky top-0 hidden h-screen w-64 shrink-0 flex-col bg-ink text-ink-foreground lg:flex">
        <div className="px-6 pt-7 pb-8">
          <div className="flex items-center gap-3">
            <div className="grid h-10 w-10 place-items-center rounded-full border border-escalate font-display text-lg text-escalate">स</div>
            <div>
              <p className="font-display text-xl leading-none">Sankalp</p>
              <p className="mt-1 text-[10px] uppercase tracking-[0.2em] opacity-60">General Medicines</p>
            </div>
          </div>
        </div>
        <nav className="flex-1 space-y-1 px-3">
          {nav.map((n) => (
            <Link key={n.to} to={n.to} activeOptions={{ exact: n.to === "/" }}
              className="group flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm opacity-70 transition hover:bg-ink-foreground/10 hover:opacity-100 data-[status=active]:bg-ink-foreground/10 data-[status=active]:opacity-100 data-[status=active]:text-escalate">
              <n.icon className="h-4 w-4" />{n.label}
            </Link>
          ))}
        </nav>
        <div className="m-4 rounded-lg border border-ink-foreground/15 p-3 text-xs opacity-80">
          <span className={`mr-2 inline-block h-2 w-2 rounded-full ${isLive ? "bg-approve" : "bg-escalate"} animate-pulse`} />
          {isLive ? "Live API connected" : "Demo data"}
          <p className="mt-1 opacity-60">Open pilot · Steering group</p>
        </div>
      </aside>
      <div className="min-w-0 flex-1">
        <div className="flex gap-1 overflow-x-auto border-b border-border bg-ink px-3 py-2 lg:hidden">
          {nav.map((n) => (
            <Link key={n.to} to={n.to} activeOptions={{ exact: n.to === "/" }} className="whitespace-nowrap rounded-md px-3 py-1.5 text-xs text-ink-foreground/70 data-[status=active]:bg-ink-foreground/10 data-[status=active]:text-escalate">{n.label}</Link>
          ))}
        </div>
        <main className="mx-auto max-w-7xl px-5 py-8 md:px-10 md:py-12">{children}</main>
      </div>
    </div>
  );
}
