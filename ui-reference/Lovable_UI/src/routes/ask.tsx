import { createFileRoute } from "@tanstack/react-router";
import { useState } from "react";
import { motion } from "framer-motion";
import ReactMarkdown from "react-markdown";
import { Send, Sparkles } from "lucide-react";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { PageHeader, Panel, Source } from "@/components/sankalp/ui";
import { ask, isLive } from "@/lib/api";
import type { AskAnswer } from "@/lib/ask";

export const Route = createFileRoute("/ask")({
  head: () => ({ meta: [{ title: "Ask Sankalp · Sankalp" }, { name: "description", content: "Ask plain-language questions about claims, batches and depot stock." }, { property: "og:title", content: "Ask Sankalp · Sankalp" }, { property: "og:description", content: "Ask plain-language questions about claims, batches and depot stock." }, { property: "og:type", content: "website" }, { name: "twitter:card", content: "summary" }] }),
  component: Ask,
});

type Msg = { role: "user" | "bot"; text: string; ev?: AskAnswer["evidence"] };
const prompts = ["Why is Lucknow out of stock?", "Tell me about batch K2300101", "How many duplicate claims were blocked?", "Audit claim EXP-2026-0412"];

function Ask() {
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [q, setQ] = useState("");
  const [busy, setBusy] = useState(false);
  const send = async (text: string) => {
    if (!text.trim()) return;
    setMsgs((m) => [...m, { role: "user", text }]); setQ(""); setBusy(true);
    const a = await ask(text);
    setMsgs((m) => [...m, { role: "bot", text: a.answer, ev: a.evidence }]); setBusy(false);
  };
  return (
    <>
      <PageHeader eyebrow={isLive ? "Live · POST /api/ask" : "Demo answers"} title="Ask Sankalp">Every answer comes with the evidence behind it.</PageHeader>
      <Panel className="flex min-h-[60vh] flex-col">
        <div className="flex-1 space-y-4">
          {!msgs.length && (
            <div className="grid gap-3 sm:grid-cols-2">
              {prompts.map((p) => <button key={p} onClick={() => send(p)} className="rounded-xl border border-border bg-paper p-4 text-left text-sm transition hover:border-escalate"><Sparkles className="mb-2 h-4 w-4 text-escalate" />{p}</button>)}
            </div>
          )}
          {msgs.map((m, i) => (
            <motion.div key={i} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} className={m.role === "user" ? "flex justify-end" : ""}>
              <div className={m.role === "user" ? "max-w-[75%] rounded-2xl bg-ink px-4 py-2.5 text-ink-foreground" : "max-w-[85%] rounded-2xl border border-border bg-paper px-4 py-3"}>
                <div className="prose-sm space-y-2 [&_ul]:list-disc [&_ul]:pl-5"><ReactMarkdown>{m.text}</ReactMarkdown></div>
                {!!m.ev?.length && (
                  <details className="mt-3 text-xs"><summary className="cursor-pointer font-semibold text-muted-foreground">Evidence ({m.ev.length})</summary>
                    <ul className="mt-2 space-y-1">{m.ev.map((e, j) => <li key={j} className="flex flex-wrap items-center gap-2"><span className="font-mono">{e.tool}</span><Source>{e.source}</Source><span className="text-muted-foreground">{e.detail}</span></li>)}</ul>
                  </details>
                )}
              </div>
            </motion.div>
          ))}
          {busy && <div className="flex gap-1 px-2">{[0, 1, 2].map((d) => <motion.span key={d} className="h-2 w-2 rounded-full bg-escalate" animate={{ y: [0, -6, 0] }} transition={{ repeat: Infinity, duration: 0.8, delay: d * 0.15 }} />)}</div>}
        </div>
        <form onSubmit={(e) => { e.preventDefault(); send(q); }} className="mt-6 flex gap-2">
          <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Ask about a batch, a depot, or a claim…" className="h-11 bg-paper" />
          <Button type="submit" size="lg" disabled={busy}><Send className="h-4 w-4" /></Button>
        </form>
      </Panel>
    </>
  );
}
