import { createFileRoute } from "@tanstack/react-router";
import { motion } from "framer-motion";
import { ArrowRight, Truck } from "lucide-react";
import { PageHeader, Panel, Source } from "@/components/sankalp/ui";
import { CFAS } from "@/lib/data";
import { inr, packs } from "@/lib/format";
import { suggestTransfers } from "@/lib/rebalance";

export const Route = createFileRoute("/cfa")({
  head: () => ({ meta: [{ title: "CFA Stock & Allocation · Sankalp" }, { name: "description", content: "Depot capacity, stock-outs and suggested rebalancing across all six CFAs." }, { property: "og:title", content: "CFA Stock & Allocation · Sankalp" }, { property: "og:description", content: "Depot capacity, stock-outs and suggested rebalancing across all six CFAs." }, { property: "og:type", content: "website" }, { name: "twitter:card", content: "summary" }] }),
  component: Cfa,
});

function Cfa() {
  const moves = suggestTransfers(CFAS);
  return (
    <>
      <PageHeader eyebrow="Supply chain" title="CFA Stock & Allocation">Six depots. One is drowning, one is starving.</PageHeader>
      <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">
        {CFAS.map((c, i) => {
          const util = c.stock / c.capacity;
          const tone = util > 0.9 ? "bg-escalate" : c.skusOos > 10 ? "bg-reject" : "bg-approve";
          return (
            <motion.div key={c.name} initial={{ opacity: 0, y: 18 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.08 }} whileHover={{ y: -4 }}
              className="rounded-2xl border border-border bg-card p-5">
              <div className="flex items-baseline justify-between"><h3 className="text-2xl font-semibold">{c.name}</h3><span className="text-xs uppercase tracking-widest text-muted-foreground">{c.region}</span></div>
              <div className="mt-4 flex justify-between text-sm"><span>Capacity used</span><span className="tabular font-semibold">{Math.round(util * 100)}%</span></div>
              <div className="mt-1.5 h-2.5 overflow-hidden rounded-full bg-muted">
                <motion.div className={`h-full rounded-full ${tone}`} initial={{ width: 0 }} animate={{ width: `${util * 100}%` }} transition={{ duration: 1.2, delay: 0.2 + i * 0.08 }} />
              </div>
              <dl className="mt-4 grid grid-cols-3 gap-2 text-sm">
                <div><dt className="text-xs text-muted-foreground">Stock</dt><dd className="tabular font-semibold">{packs(c.stock)}</dd></div>
                <div><dt className="text-xs text-muted-foreground">SKUs OOS</dt><dd className={`tabular font-semibold ${c.skusOos > 10 ? "text-reject" : ""}`}>{c.skusOos}/{c.skusTotal}</dd></div>
                <div><dt className="text-xs text-muted-foreground">Lost sales</dt><dd className="tabular font-semibold">{c.lostSales ? inr(c.lostSales) : "—"}</dd></div>
              </dl>
              <Source className="mt-4">cfa_inventory.csv · {c.name}</Source>
            </motion.div>
          );
        })}
      </div>
      <Panel className="mt-8" delay={0.5}>
        <h2 className="flex items-center gap-2 text-2xl font-semibold"><Truck className="h-5 w-5 text-escalate" />Suggested rebalancing</h2>
        <p className="mb-4 text-sm text-muted-foreground">Move surplus above 70% utilisation into depots with stock-outs. Final quantities need Supply Chain sign-off.</p>
        <div className="space-y-3">
          {moves.map((m, i) => (
            <motion.div key={i} initial={{ opacity: 0, x: -20 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.6 + i * 0.1 }}
              className="flex flex-wrap items-center gap-4 rounded-xl border border-border bg-paper p-4">
              <span className="font-display text-lg">{m.from}</span>
              <ArrowRight className="h-5 w-5 text-escalate" />
              <span className="font-display text-lg">{m.to}</span>
              <span className="ml-auto tabular text-lg font-semibold">{packs(m.packs)} packs</span>
            </motion.div>
          ))}
        </div>
      </Panel>
    </>
  );
}
