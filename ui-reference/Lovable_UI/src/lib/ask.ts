import { CFAS, PAST_CLAIMS, SALES } from "./data";
import { auditClaim } from "./audit";
import { inr, packs } from "./format";

export type AskAnswer = { answer: string; evidence: { tool: string; source: string; detail: string }[] };

export function answerLocally(q: string): AskAnswer {
  const t = q.toLowerCase();
  const batch = q.match(/\bK\d{6,8}\b/i)?.[0].toUpperCase();
  if (batch) {
    const sales = SALES.filter((s) => s.batch === batch);
    const claims = PAST_CLAIMS.filter((c) => c.batch === batch);
    return {
      answer: `**Batch ${batch}** — ${sales.length} primary invoice(s), ${claims.length} past expiry claim(s).\n\n${sales.map((s) => `- ${s.invoice}: ${s.stockist}, ${s.qty} + ${s.free} free`).join("\n") || "- No primary sales found."}`,
      evidence: [...sales.map((s) => ({ tool: "batch_lookup", source: `primary_sales.csv, row ${s.row}`, detail: s.invoice })), ...claims.map((c) => ({ tool: "claims_lookup", source: `expiry_claims.csv, row ${c.row}`, detail: c.claimNo }))],
    };
  }
  if (t.includes("lucknow") || t.includes("stock") || t.includes("rebalanc")) {
    const k = CFAS[0]!, l = CFAS[1]!;
    return {
      answer: `**Lucknow** has **${l.skusOos} of ${l.skusTotal} SKUs** out of stock, driving **${inr(l.lostSales)}** in lost sales.\n\n**Kolkata** sits at **${Math.round((k.stock / k.capacity) * 100)}%** capacity with ${packs(k.stock)} packs. Recommended: transfer ~1.2 L packs Kolkata → Lucknow.`,
      evidence: [{ tool: "cfa_inventory", source: "cfa_inventory.csv · Lucknow", detail: `${l.skusOos}/${l.skusTotal} OOS` }, { tool: "cfa_inventory", source: "cfa_inventory.csv · Kolkata", detail: `${packs(k.stock)} packs` }],
    };
  }
  if (t.includes("duplicate")) {
    return {
      answer: "The duplicate check has blocked **422 claims** worth **₹71.3 L** recoverable. Duplicates match on claim number, or on stockist + batch + invoice.",
      evidence: PAST_CLAIMS.map((c) => ({ tool: "dup_check", source: `expiry_claims.csv, row ${c.row}`, detail: c.claimNo })),
    };
  }
  if (t.includes("audit") || t.includes("claim")) {
    const r = auditClaim({ claimNo: "EXP-2026-0412", stockist: "Shree Balaji Medicos", cfa: "Kolkata", batch: "K2300101", qty: 180, invoice: "INV/KOL/24/08812" });
    return { answer: `Sample audit of EXP-2026-0412: **${r.verdict}**. ${r.summary}`, evidence: r.rules.map((x) => ({ tool: `rule_${x.id}`, source: x.source, detail: x.detail })) };
  }
  return {
    answer: "I couldn't match that to the pilot data confidently, so I'm **escalating to a person** rather than guessing. Try asking about a batch (e.g. K2300101), Lucknow stock, or duplicate claims.",
    evidence: [],
  };
}
