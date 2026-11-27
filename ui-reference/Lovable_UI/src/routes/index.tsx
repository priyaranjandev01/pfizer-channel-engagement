import { createFileRoute } from "@tanstack/react-router";
import { motion } from "framer-motion";
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis, ReferenceArea } from "recharts";
import { CountUp, PageHeader, Panel, Source, toneBg, toneText } from "@/components/sankalp/ui";
import { CFAS, KPIS, STUFFING } from "@/lib/data";
import { inr, packs } from "@/lib/format";

export const Route = createFileRoute("/")({
  head: () => ({ meta: [{ title: "Executive Dashboard · Sankalp" }, { name: "description", content: "Recoverable claims, unverified exposure and lost sales at a glance." }, { property: "og:title", content: "Executive Dashboard · Sankalp" }, { property: "og:description", content: "Recoverable claims, unverified exposure and lost sales at a glance." }, { property: "og:type", content: "website" }, { name: "twitter:card", content: "summary" }] }),
  component: Dashboard,
});

const tip = { contentStyle: { background: "var(--card)", border: "1px solid var(--border)", borderRadius: 10, fontSize: 12 } };

function Dashboard() {
  return (
    <>
      <PageHeader eyebrow="Steering group · FY26 Q3" title="Where the money leaks.">
        ₹2.06+ Cr in wrongful expiry claims and ₹18.38 Cr in lost sales — every figure traced to its source.
      </PageHeader>
      <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-4">
        {KPIS.map((k, i) => (
          <motion.div key={k.key} initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.1 + i * 0.1 }}
            whileHover={{ y: -4 }} className="relative overflow-hidden rounded-2xl border border-border bg-card p-5">
            <div className={`absolute inset-x-0 top-0 h-1 ${toneBg[k.tone]}`} />
            <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">{k.label}</p>
            <p className={`mt-3 font-display text-4xl font-semibold ${toneText[k.tone]}`}>
              <CountUp to={k.value} format={(n) => (k.kind === "pct" ? `${n.toFixed(2)}%` : inr(n))} />
            </p>
            <p className="mt-1 text-sm">{k.note}</p>
            <Source className="mt-4">{k.source}</Source>
          </motion.div>
        ))}
      </div>

      <div className="mt-6 grid gap-6 xl:grid-cols-5">
        <Panel className="xl:col-span-3" delay={0.4}>
          <h2 className="text-2xl font-semibold">Channel stuffing → expiry surge</h2>
          <p className="text-sm text-muted-foreground"><b className="text-escalate">35% of monthly sales</b> booked in the last 9 days, followed by a claims spike.</p>
          <div className="mt-4 h-72">
            <ResponsiveContainer>
              <AreaChart data={STUFFING}>
                <defs>
                  <linearGradient id="gs" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="var(--chart-1)" stopOpacity={0.4} /><stop offset="100%" stopColor="var(--chart-1)" stopOpacity={0} /></linearGradient>
                  <linearGradient id="gc" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="var(--chart-3)" stopOpacity={0.35} /><stop offset="100%" stopColor="var(--chart-3)" stopOpacity={0} /></linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} />
                <XAxis dataKey="day" tick={{ fontSize: 11 }} stroke="var(--muted-foreground)" interval={3} />
                <YAxis yAxisId="l" tick={{ fontSize: 11 }} stroke="var(--muted-foreground)" unit="%" />
                <YAxis yAxisId="r" orientation="right" tick={{ fontSize: 11 }} stroke="var(--muted-foreground)" unit="L" />
                <ReferenceArea yAxisId="l" x1="D22" x2="D30" fill="var(--escalate)" fillOpacity={0.08} />
                <Tooltip {...tip} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Area yAxisId="l" type="monotone" dataKey="sales" name="Daily share of sales (%)" stroke="var(--chart-1)" fill="url(#gs)" strokeWidth={2} animationDuration={1800} />
                <Area yAxisId="r" type="monotone" dataKey="claims" name="Expiry claims (₹ L)" stroke="var(--chart-3)" fill="url(#gc)" strokeWidth={2} animationDuration={2200} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
          <Source>primary_sales.csv · expiry_claims.csv (daily aggregation)</Source>
        </Panel>
        <Panel className="xl:col-span-2" delay={0.5}>
          <h2 className="text-2xl font-semibold">CFA inventory imbalance</h2>
          <p className="text-sm text-muted-foreground">Kolkata holds <b className="text-escalate">{packs(CFAS[0]!.stock)} packs</b>; Lucknow has <b className="text-reject">23 of 36 SKUs</b> out of stock.</p>
          <div className="mt-4 h-72">
            <ResponsiveContainer>
              <BarChart data={CFAS} layout="vertical" margin={{ left: 10 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" horizontal={false} />
                <XAxis type="number" tick={{ fontSize: 11 }} stroke="var(--muted-foreground)" tickFormatter={(v) => packs(v)} />
                <YAxis type="category" dataKey="name" tick={{ fontSize: 12 }} stroke="var(--muted-foreground)" width={78} />
                <Tooltip {...tip} formatter={(v: number) => [`${packs(v)} packs`, "Stock"]} />
                <Bar dataKey="stock" radius={[0, 6, 6, 0]} animationDuration={1600}>
                  {CFAS.map((c) => <Cell key={c.name} fill={c.name === "Kolkata" ? "var(--chart-2)" : c.name === "Lucknow" ? "var(--chart-3)" : "var(--chart-5)"} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
          <Source>cfa_inventory.csv</Source>
        </Panel>
      </div>
    </>
  );
}
