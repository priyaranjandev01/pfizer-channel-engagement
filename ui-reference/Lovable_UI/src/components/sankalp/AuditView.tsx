import { AnimatePresence, motion } from "framer-motion";
import { useState } from "react";
import { Check, X, AlertTriangle, Minus, ChevronDown } from "lucide-react";
import type { AuditResult, RuleStatus } from "@/lib/audit";
import { inr } from "@/lib/format";
import { cn } from "@/lib/utils";
import { Source } from "./ui";

const icon: Record<RuleStatus, typeof Check> = { pass: Check, fail: X, escalate: AlertTriangle, skip: Minus };
const color: Record<RuleStatus, string> = {
  pass: "bg-approve-soft text-approve", fail: "bg-reject-soft text-reject", escalate: "bg-escalate-soft text-escalate", skip: "bg-muted text-muted-foreground",
};

export function VerdictStamp({ verdict }: { verdict: AuditResult["verdict"] }) {
  const c = verdict === "APPROVED" ? "border-approve text-approve" : verdict === "REJECTED" ? "border-reject text-reject" : "border-escalate text-escalate";
  return (
    <motion.div
      initial={{ scale: 2.4, opacity: 0, rotate: -18 }} animate={{ scale: 1, opacity: 1, rotate: -6 }}
      transition={{ type: "spring", stiffness: 260, damping: 16, delay: 7 * 0.12 }}
      className={cn("inline-block rounded-md border-[3px] px-4 py-1.5 font-display text-2xl font-bold uppercase tracking-wider", c)}
    >
      {verdict}
    </motion.div>
  );
}

export function AuditView({ result }: { result: AuditResult }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="space-y-5">
      <ol className="space-y-2">
        {result.rules.map((r, i) => {
          const I = icon[r.status];
          return (
            <motion.li key={r.id} initial={{ opacity: 0, x: -14 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: i * 0.12 }}
              className="flex items-start gap-3 rounded-lg border border-border bg-paper px-3 py-2.5">
              <span className={cn("mt-0.5 grid h-6 w-6 shrink-0 place-items-center rounded-full", color[r.status])}><I className="h-3.5 w-3.5" /></span>
              <div className="min-w-0">
                <p className="text-sm font-semibold">{r.id}. {r.name}</p>
                <p className="text-sm text-muted-foreground">{r.detail}</p>
              </div>
            </motion.li>
          );
        })}
      </ol>
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-dashed border-border p-4">
        <VerdictStamp verdict={result.verdict} />
        <div className="text-right">
          <p className="text-xs uppercase tracking-widest text-muted-foreground">Claim value at PTS</p>
          <p className="font-display text-2xl tabular">{inr(result.value)}</p>
        </div>
        <p className="w-full text-sm">{result.summary}</p>
      </div>
      <div className="rounded-xl border border-border">
        <button onClick={() => setOpen(!open)} className="flex w-full items-center justify-between px-4 py-3 text-sm font-semibold">
          Evidence dossier
          <ChevronDown className={cn("h-4 w-4 transition-transform", open && "rotate-180")} />
        </button>
        <AnimatePresence initial={false}>
          {open && (
            <motion.div initial={{ height: 0 }} animate={{ height: "auto" }} exit={{ height: 0 }} className="overflow-hidden">
              <table className="w-full text-sm">
                <tbody>
                  {result.rules.map((r) => (
                    <tr key={r.id} className="border-t border-border">
                      <td className="px-4 py-2 font-medium">Rule {r.id}</td>
                      <td className="px-4 py-2"><Source>{r.source}</Source></td>
                      <td className="px-4 py-2 uppercase text-xs text-muted-foreground">{r.status}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  );
}
