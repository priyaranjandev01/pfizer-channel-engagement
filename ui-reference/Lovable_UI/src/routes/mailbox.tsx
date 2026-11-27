import { createFileRoute } from "@tanstack/react-router";
import { useMemo, useState } from "react";
import { motion } from "framer-motion";
import { Mail } from "lucide-react";
import { Button } from "@/components/ui/button";
import { PageHeader, Panel, Source } from "@/components/sankalp/ui";
import { AuditView } from "@/components/sankalp/AuditView";
import { EMAILS } from "@/lib/emails";
import { auditClaim, parseEmail, type AuditResult } from "@/lib/audit";
import { runAudit } from "@/lib/api";
import { cn } from "@/lib/utils";

export const Route = createFileRoute("/mailbox")({
  head: () => ({ meta: [{ title: "Claims Mailbox · Sankalp" }, { name: "description", content: "Thirty stockist claim emails, parsed and ready for one-click audit." }, { property: "og:title", content: "Claims Mailbox · Sankalp" }, { property: "og:description", content: "Thirty stockist claim emails, parsed and ready for one-click audit." }, { property: "og:type", content: "website" }, { name: "twitter:card", content: "summary" }] }),
  component: Mailbox,
});

const dot = { APPROVED: "bg-approve", REJECTED: "bg-reject", "ESCALATE TO PERSON": "bg-escalate" } as const;

function Mailbox() {
  const [sel, setSel] = useState(EMAILS[0]!.id);
  const [result, setResult] = useState<AuditResult | null>(null);
  const [run, setRun] = useState(0);
  const previews = useMemo(() => Object.fromEntries<AuditResult["verdict"]>(EMAILS.map((e) => [e.id, auditClaim({ ...parseEmail(e.body), claimDate: "2026-11-13" }).verdict])), []);
  const email = EMAILS.find((e) => e.id === sel)!;
  const parsed = parseEmail(email.body);
  const counts = Object.values(previews).reduce<Record<string, number>>((a, v) => ((a[v] = (a[v] ?? 0) + 1), a), {});
  return (
    <>
      <PageHeader eyebrow="Inbox" title="Claims Mailbox">
        {EMAILS.length} emails · {counts["APPROVED"] ?? 0} clean · {counts["REJECTED"] ?? 0} reject · {counts["ESCALATE TO PERSON"] ?? 0} escalate <Source>claim_emails.csv</Source>
      </PageHeader>
      <div className="grid gap-6 lg:grid-cols-[320px_1fr]">
        <Panel className="max-h-[75vh] overflow-y-auto p-2">
          {EMAILS.map((e, i) => (
            <motion.button key={e.id} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: i * 0.02 }}
              onClick={() => { setSel(e.id); setResult(null); }}
              className={cn("flex w-full items-start gap-3 rounded-lg p-3 text-left transition hover:bg-secondary", sel === e.id && "bg-secondary")}>
              <span className={cn("mt-1.5 h-2 w-2 shrink-0 rounded-full", dot[previews[e.id]!])} />
              <span className="min-w-0"><span className="block truncate text-sm font-semibold">{e.subject}</span><span className="block truncate text-xs text-muted-foreground">{e.from} · {e.received}</span></span>
            </motion.button>
          ))}
        </Panel>
        <div className="space-y-6">
          <Panel key={sel}>
            <div className="flex items-center gap-2 text-sm text-muted-foreground"><Mail className="h-4 w-4" />{email.from} <Source>claim_emails.csv, row {email.row}</Source></div>
            <h2 className="mt-2 text-2xl font-semibold">{email.subject}</h2>
            <pre className="mt-4 whitespace-pre-wrap rounded-lg bg-paper p-4 font-mono text-sm">{email.body}</pre>
            <div className="mt-4 grid grid-cols-2 gap-2 text-sm sm:grid-cols-3">
              {Object.entries(parsed).map(([k, v]) => (
                <div key={k} className="rounded-lg border border-border px-3 py-2"><p className="text-xs text-muted-foreground">{k}</p><p className={cn("truncate font-mono", !v && "text-escalate")}>{v || "missing"}</p></div>
              ))}
            </div>
            <Button className="mt-4" onClick={async () => { setResult(await runAudit({ ...parsed, claimDate: "2026-11-13" })); setRun((r) => r + 1); }}>Audit this claim</Button>
          </Panel>
          {result && <Panel><AuditView key={run} result={result} /></Panel>}
        </div>
      </div>
    </>
  );
}
