import { createFileRoute } from "@tanstack/react-router";
import { useState } from "react";
import { ShieldCheck } from "lucide-react";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import { Button } from "@/components/ui/button";
import { PageHeader, Panel, Source } from "@/components/sankalp/ui";
import { AuditView } from "@/components/sankalp/AuditView";
import { ClaimForm, SampleButtons, blankClaim } from "@/components/sankalp/ClaimForm";
import { parseEmail, type AuditResult, type ClaimInput } from "@/lib/audit";
import { runAudit } from "@/lib/api";
import { EMAILS } from "@/lib/emails";

export const Route = createFileRoute("/auditor")({
  head: () => ({ meta: [{ title: "Claims Auditor · Sankalp" }, { name: "description", content: "Validate stockist expiry claims against seven policy rules with full evidence." }, { property: "og:title", content: "Claims Auditor · Sankalp" }, { property: "og:description", content: "Validate stockist expiry claims against seven policy rules with full evidence." }, { property: "og:type", content: "website" }, { name: "twitter:card", content: "summary" }] }),
  component: Auditor,
});

function Auditor() {
  const [claim, setClaim] = useState<ClaimInput>(blankClaim);
  const [email, setEmail] = useState(EMAILS[0]!.body);
  const [result, setResult] = useState<AuditResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [runId, setRunId] = useState(0);
  const go = async (c = claim) => { setBusy(true); setResult(null); const r = await runAudit(c); setResult(r); setRunId((x) => x + 1); setBusy(false); };

  return (
    <>
      <PageHeader eyebrow="Core tool" title="Claims Auditor">
        Seven strict rules from <Source>CO-POL-014</Source>. When data is ambiguous, the claim is escalated to a person — never guessed.
      </PageHeader>
      <div className="grid gap-6 xl:grid-cols-2">
        <Panel>
          <Tabs defaultValue="form">
            <TabsList className="mb-5"><TabsTrigger value="form">Claim form</TabsTrigger><TabsTrigger value="email">From email</TabsTrigger></TabsList>
            <TabsContent value="form">
              <SampleButtons onPick={(c) => { setClaim(c); go(c); }} />
              <ClaimForm value={claim} onChange={setClaim} onSubmit={() => go()} busy={busy} />
            </TabsContent>
            <TabsContent value="email" className="space-y-3">
              <Textarea rows={9} value={email} onChange={(e) => setEmail(e.target.value)} className="bg-paper font-mono text-sm" />
              <Button onClick={() => { const c = { ...parseEmail(email), claimDate: "2026-11-13" }; setClaim(c); go(c); }} className="gap-2" disabled={busy}>
                Extract fields & audit
              </Button>
              <p className="text-xs text-muted-foreground">Extracted fields appear in the Claim form tab for review.</p>
            </TabsContent>
          </Tabs>
        </Panel>
        <Panel delay={0.1}>
          <h2 className="mb-4 text-2xl font-semibold">Audit result</h2>
          {result ? <AuditView key={runId} result={result} /> : (
            <div className="grid h-64 place-items-center rounded-xl border border-dashed border-border text-center text-muted-foreground">
              <div><ShieldCheck className="mx-auto mb-2 h-8 w-8 opacity-50" />{busy ? "Auditing…" : "Pick a sample or enter a claim to begin."}</div>
            </div>
          )}
        </Panel>
      </div>
    </>
  );
}
