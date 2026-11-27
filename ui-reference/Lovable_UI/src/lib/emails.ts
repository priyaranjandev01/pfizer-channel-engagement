import { BATCHES, SALES, PAST_CLAIMS } from "./data";

export type Email = { id: number; row: number; from: string; subject: string; received: string; body: string };

const stockists = ["Shree Balaji Medicos", "Maa Tara Pharma", "Awadh Drug House", "Sai Krupa Distributors", "Capital Pharma", "Lakshmi Medical Agencies", "Navkar Pharma", "Gomti Medical Stores"];
const cfaOf: Record<string, string> = { "Shree Balaji Medicos": "Kolkata", "Maa Tara Pharma": "Kolkata", "Awadh Drug House": "Lucknow", "Sai Krupa Distributors": "Mumbai", "Capital Pharma": "Delhi", "Lakshmi Medical Agencies": "Chennai", "Navkar Pharma": "Ahmedabad", "Gomti Medical Stores": "Lucknow" };

const templates = [
  (c: Ctx) => `Dear Sir/Madam,\nPls find expiry claim no ${c.claim} for our firm ${c.st}. Batch ${c.batch} qty ${c.qty} packs, ref invoice ${c.inv}. CFA ${c.cfa}.\nKindly process asap.\nRegards`,
  (c: Ctx) => `hi team\nclaim#${c.claim}\nstockist: ${c.st}\nbatch no-${c.batch}   QTY:${c.qty}\ninv ${c.inv || "will share later"}\n${c.cfa} depot\nthx`,
  (c: Ctx) => `Respected Pfizer team, we are returning ${c.qty} strips/packs of batch ${c.batch} (expired). Our claim reference ${c.claim}. Invoice: ${c.inv || "NA - lost in flood"}. Through ${c.cfa} CFA. - ${c.st}`,
];
type Ctx = { claim: string; st: string; batch: string; qty: number; inv: string; cfa: string };

export const EMAILS: Email[] = Array.from({ length: 30 }, (_, i) => {
  let ctx: Ctx;
  if (i % 10 === 3) {
    const p = PAST_CLAIMS[i % PAST_CLAIMS.length]!;
    ctx = { claim: p.claimNo, st: p.stockist, batch: p.batch, qty: p.qty, inv: p.invoice, cfa: cfaOf[p.stockist]! };
  } else if (i % 7 === 5) {
    const st = stockists[i % stockists.length]!;
    ctx = { claim: `EXP-2026-${600 + i}`, st, batch: BATCHES[i % BATCHES.length]!.batch, qty: 90 + i * 7, inv: "", cfa: cfaOf[st]! };
  } else if (i % 9 === 8) {
    ctx = { claim: `EXP-2026-${600 + i}`, st: "Navkar Pharma", batch: `K24999${i}`, qty: 50, inv: "INV/AHM/24/02218", cfa: "Ahmedabad" };
  } else {
    const s = SALES[i % SALES.length]!;
    const over = i % 6 === 0;
    ctx = { claim: `EXP-2026-${600 + i}`, st: s.stockist, batch: s.batch, qty: over ? s.qty + s.free + 40 : Math.round((s.qty * (20 + (i % 5) * 8)) / 100), inv: s.invoice, cfa: s.cfa };
  }
  const day = 1 + (i % 12);
  return {
    id: i + 1,
    row: i + 2,
    from: `${ctx.st.toLowerCase().replace(/[^a-z]+/g, ".")}@gmail.com`,
    subject: i % 2 ? `Expiry claim ${ctx.claim}` : `RE: FW: expiry return - ${ctx.st}`,
    received: `2026-11-${String(day).padStart(2, "0")}`,
    body: templates[i % templates.length]!(ctx),
  };
});
