import { createFileRoute } from "@tanstack/react-router";
import { useState } from "react";
import { motion } from "framer-motion";
import { Search } from "lucide-react";
import { Input } from "@/components/ui/input";
import { PageHeader, Panel, Source } from "@/components/sankalp/ui";
import { BATCHES, PAST_CLAIMS, SALES, SKUS, STOCK_BY_BATCH } from "@/lib/data";
import { inGroup, inr } from "@/lib/format";

export const Route = createFileRoute("/batches")({
  head: () => ({ meta: [{ title: "Batch Intelligence · Sankalp" }, { name: "description", content: "Look up any batch's sales history, warehouse stock and past claims." }, { property: "og:title", content: "Batch Intelligence · Sankalp" }, { property: "og:description", content: "Look up any batch's sales history, warehouse stock and past claims." }, { property: "og:type", content: "website" }, { name: "twitter:card", content: "summary" }] }),
  component: Batches,
});

function Batches() {
  const [q, setQ] = useState("K2300101");
  const b = BATCHES.find((x) => x.batch.toLowerCase() === q.trim().toLowerCase());
  const sku = b && SKUS.find((s) => s.code === b.sku);
  const sales = b ? SALES.filter((s) => s.batch === b.batch) : [];
  const claims = b ? PAST_CLAIMS.filter((c) => c.batch === b.batch) : [];
  const stock = b ? STOCK_BY_BATCH[b.batch] ?? [] : [];
  return (
    <>
      <PageHeader eyebrow="Traceability" title="Batch Intelligence">Every pack, from primary invoice to expiry claim.</PageHeader>
      <div className="relative mb-4 max-w-md">
        <Search className="absolute left-3 top-3 h-4 w-4 text-muted-foreground" />
        <Input value={q} onChange={(e) => setQ(e.target.value)} className="h-11 bg-card pl-9 font-mono text-base" placeholder="Batch number" />
      </div>
      <div className="mb-8 flex flex-wrap gap-2">
        {BATCHES.map((x) => <button key={x.batch} onClick={() => setQ(x.batch)} className="rounded-full border border-border bg-card px-3 py-1 font-mono text-xs hover:border-primary hover:text-primary">{x.batch}</button>)}
      </div>
      {!b || !sku ? (
        <Panel><p className="text-escalate font-semibold">Batch not found in batch_master.csv.</p><p className="text-sm text-muted-foreground">Claims on unknown batches are rejected by Rule 1.</p></Panel>
      ) : (
        <motion.div key={b.batch} initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="space-y-6">
          <Panel>
            <div className="flex flex-wrap items-end justify-between gap-4">
              <div><p className="font-mono text-sm text-muted-foreground">{b.batch}</p><h2 className="text-3xl font-semibold">{sku.name}</h2></div>
              <div className="flex gap-8 text-sm">
                <div><p className="text-muted-foreground">Mfg</p><p className="font-semibold tabular">{b.mfg}</p></div>
                <div><p className="text-muted-foreground">Expiry</p><p className="font-semibold tabular text-reject">{b.expiry}</p></div>
                <div><p className="text-muted-foreground">PTS</p><p className="font-semibold tabular">₹{sku.pts}</p></div>
              </div>
            </div>
            <div className="mt-3 flex gap-2"><Source>batch_master.csv, row {b.row}</Source><Source>sku_master.csv, row {sku.row}</Source></div>
          </Panel>
          <div className="grid gap-6 lg:grid-cols-3">
            <Panel className="lg:col-span-2" delay={0.1}>
              <h3 className="mb-3 text-xl font-semibold">Primary sales</h3>
              <Rows empty="No primary invoices." heads={["Invoice", "Stockist", "Qty + free", "Value", "Source"]}
                rows={sales.map((s) => [s.invoice, s.stockist, `${inGroup(s.qty)} + ${inGroup(s.free)}`, inr(s.qty * sku.pts), <Source key="s">row {s.row}</Source>])} />
            </Panel>
            <Panel delay={0.2}>
              <h3 className="mb-3 text-xl font-semibold">Warehouse stock</h3>
              {stock.length ? stock.map((s) => (
                <div key={s.cfa} className="flex justify-between border-b border-border py-2 text-sm"><span>{s.cfa}</span><span className={`tabular font-semibold ${s.packs === 0 ? "text-reject" : ""}`}>{s.packs ? inGroup(s.packs) : "OUT OF STOCK"}</span></div>
              )) : <p className="text-sm text-muted-foreground">No stock held.</p>}
              <Source className="mt-3">cfa_inventory.csv</Source>
            </Panel>
          </div>
          <Panel delay={0.3}>
            <h3 className="mb-3 text-xl font-semibold">Past expiry claims</h3>
            <Rows empty="No claims filed on this batch." heads={["Claim", "Date", "Stockist", "Qty", "Status", "Source"]}
              rows={claims.map((c) => [c.claimNo, c.date, c.stockist, inGroup(c.qty), c.status, <Source key="c">expiry_claims.csv, row {c.row}</Source>])} />
          </Panel>
        </motion.div>
      )}
    </>
  );
}

function Rows({ heads, rows, empty }: { heads: string[]; rows: React.ReactNode[][]; empty: string }) {
  if (!rows.length) return <p className="text-sm text-muted-foreground">{empty}</p>;
  return (
    <div className="overflow-x-auto"><table className="w-full text-sm">
      <thead><tr className="text-left text-xs uppercase tracking-wider text-muted-foreground">{heads.map((h) => <th key={h} className="pb-2 pr-4">{h}</th>)}</tr></thead>
      <tbody>{rows.map((r, i) => <tr key={i} className="border-t border-border">{r.map((c, j) => <td key={j} className="py-2 pr-4 tabular">{c}</td>)}</tr>)}</tbody>
    </table></div>
  );
}
