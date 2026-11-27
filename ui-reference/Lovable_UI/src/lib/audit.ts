import { AUDIT_DATE, BATCHES, PAST_CLAIMS, SALES, SKUS } from "./data";
import { inGroup, inr } from "./format";

export type ClaimInput = {
  claimNo: string; stockist: string; cfa: string; sku?: string; batch: string; qty: number; invoice: string; claimDate?: string;
};
export type RuleStatus = "pass" | "fail" | "escalate" | "skip";
export type RuleResult = { id: number; name: string; status: RuleStatus; detail: string; source: string };
export type Verdict = "APPROVED" | "REJECTED" | "ESCALATE TO PERSON";
export type AuditResult = { verdict: Verdict; rules: RuleResult[]; value: number; summary: string };

const DAY = 86400000;
const days = (a: string, b: string) => Math.round((new Date(a).getTime() - new Date(b).getTime()) / DAY);
const norm = (s: string) => s.trim().toLowerCase();

export const RULE_NAMES = [
  "Batch exists in master",
  "Batch is expired",
  "Within 90-day claim window",
  "Duplicate check",
  "Invoice reconciliation",
  "Quantity cap (invoiced + free)",
  "PTS valuation",
];

export function auditClaim(c: ClaimInput): AuditResult {
  const date = c.claimDate || AUDIT_DATE;
  const rules: RuleResult[] = [];
  const add = (status: RuleStatus, detail: string, source: string) =>
    rules.push({ id: rules.length + 1, name: RULE_NAMES[rules.length] ?? "", status, detail, source });

  const batch = BATCHES.find((b) => norm(b.batch) === norm(c.batch));
  if (!batch) {
    add("fail", `Batch ${c.batch || "(blank)"} not found in batch master.`, "batch_master.csv");
    for (let i = 1; i < 7; i++) add("skip", "Not evaluated — batch unknown.", "—");
    return finish(rules, 0);
  }
  add("pass", `Found ${batch.batch} (${batch.sku}), expiry ${batch.expiry}.`, `batch_master.csv, row ${batch.row}`);

  const sinceExpiry = days(date, batch.expiry);
  if (sinceExpiry < 0) add("fail", `Batch expires ${batch.expiry} — ${-sinceExpiry} days in the future.`, `batch_master.csv, row ${batch.row}`);
  else add("pass", `Expired ${sinceExpiry} days before claim date ${date}.`, `batch_master.csv, row ${batch.row}`);

  if (sinceExpiry < 0) add("skip", "Not applicable — batch not yet expired.", "CO-POL-014 §5.3");
  else if (sinceExpiry > 90) add("fail", `Claim filed ${sinceExpiry} days after expiry (limit 90).`, "CO-POL-014 §5.3");
  else add("pass", `Filed ${sinceExpiry} days after expiry — within 90.`, "CO-POL-014 §5.3");

  const dup = PAST_CLAIMS.find(
    (p) => norm(p.claimNo) === norm(c.claimNo) ||
      (norm(p.stockist) === norm(c.stockist) && norm(p.batch) === norm(c.batch) && c.invoice && norm(p.invoice) === norm(c.invoice)),
  );
  if (dup) add("fail", `Matches prior claim ${dup.claimNo} (${dup.status}, ${inGroup(dup.qty)} packs).`, `expiry_claims.csv, row ${dup.row}`);
  else add("pass", "No prior claim for this claim no. / stockist + batch + invoice.", "expiry_claims.csv");

  const sku = SKUS.find((s) => s.code === batch.sku)!;
  if (!c.invoice.trim()) {
    add("escalate", "No invoice reference supplied — needs Area Manager ledger sign-off.", "CO-POL-014 §5.6");
    add("escalate", "Cannot cap quantity without an invoice.", "primary_sales.csv");
  } else {
    const sale = SALES.find((s) => norm(s.invoice) === norm(c.invoice));
    if (!sale) {
      add("escalate", `Invoice ${c.invoice} not in primary sales — verify with stockist ledger.`, "primary_sales.csv");
      add("escalate", "Cannot cap quantity without a matched invoice.", "primary_sales.csv");
    } else if (norm(sale.batch) !== norm(c.batch) || norm(sale.stockist) !== norm(c.stockist)) {
      add("fail", `Invoice belongs to ${sale.stockist}, batch ${sale.batch} — mismatch.`, `primary_sales.csv, row ${sale.row}`);
      add("skip", "Not evaluated — invoice mismatch.", `primary_sales.csv, row ${sale.row}`);
    } else {
      add("pass", `Invoice ${sale.invoice} dated ${sale.date} matches stockist and batch.`, `primary_sales.csv, row ${sale.row}`);
      const cap = sale.qty + sale.free;
      if (c.qty > cap) add("fail", `Claimed ${inGroup(c.qty)} > invoiced ${inGroup(sale.qty)} + free ${inGroup(sale.free)} = ${inGroup(cap)}.`, `primary_sales.csv, row ${sale.row}`);
      else add("pass", `Claimed ${inGroup(c.qty)} ≤ cap ${inGroup(cap)}.`, `primary_sales.csv, row ${sale.row}`);
    }
  }

  const value = Math.round(c.qty * sku.pts * 100) / 100;
  if (!(c.qty > 0)) add("fail", "Quantity must be a positive number.", `sku_master.csv, row ${sku.row}`);
  else add("pass", `${inGroup(c.qty)} × PTS ₹${sku.pts} = ${inr(value)}.`, `sku_master.csv, row ${sku.row}`);
  return finish(rules, value);
}

function finish(rules: RuleResult[], value: number): AuditResult {
  const fails = rules.filter((r) => r.status === "fail");
  const esc = rules.filter((r) => r.status === "escalate");
  const verdict: Verdict = fails.length ? "REJECTED" : esc.length ? "ESCALATE TO PERSON" : "APPROVED";
  const summary =
    verdict === "REJECTED" ? `Failed: ${fails.map((f) => f.name).join(", ")}.`
    : verdict === "ESCALATE TO PERSON" ? "Data is incomplete — route to Area Manager rather than guess."
    : `All 7 rules passed. Payable value ${inr(value)}.`;
  return { verdict, rules, value, summary };
}

/** Pulls claim fields out of a messy stockist email. */
export function parseEmail(text: string): ClaimInput {
  const get = (re: RegExp) => text.match(re)?.[1]?.trim() ?? "";
  const claimNo = get(/(EXP-\d{4}-\d{2,5})/i).toUpperCase();
  const batch = get(/\b(K\d{6,8})\b/i).toUpperCase();
  const qty = Number(get(/(?:qty|quantity)\s*[:\-]?\s*(\d[\d,]*)/i).replace(/,/g, "") || get(/(\d[\d,]*)\s*(?:packs|strips)/i).replace(/,/g, "") || 0);
  const invoice = get(/(INV\/[A-Z]{3}\/\d{2}\/\d{3,6})/i).toUpperCase();
  const cfa = get(/\b(Kolkata|Lucknow|Delhi|Mumbai|Ahmedabad|Chennai)\b/i);
  let stockist = get(/stockist\s*:\s*([^\n]+)/i) || get(/our firm\s+([^.\n]+?)\.\s/i) || get(/-\s*([A-Z][^\n-]+)$/);
  stockist = stockist.replace(/\s+$/, "");
  return { claimNo, stockist, cfa: cfa ? cfa.charAt(0).toUpperCase() + cfa.slice(1).toLowerCase() : "", batch, qty, invoice };
}
