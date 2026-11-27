// Demo datasets modelled on the pilot CSVs. Row numbers mirror the source files (header = row 1).
export const AUDIT_DATE = "2026-11-13";

export type Sku = { row: number; code: string; name: string; pts: number; pack: string };
export const SKUS: Sku[] = [
  { row: 2, code: "GM-AMLO5", name: "Amlogard 5mg Tab 30s", pts: 142.5, pack: "30s" },
  { row: 3, code: "GM-ATOR10", name: "Lipitor 10mg Tab 15s", pts: 236.8, pack: "15s" },
  { row: 4, code: "GM-AZI500", name: "Azithral 500mg Tab 5s", pts: 98.4, pack: "5s" },
  { row: 5, code: "GM-BECO", name: "Becosules Cap 20s", pts: 41.2, pack: "20s" },
  { row: 6, code: "GM-COREX", name: "Corex DX Syrup 100ml", pts: 112.0, pack: "100ml" },
  { row: 7, code: "GM-DOLO", name: "Dolonex DT 20mg 15s", pts: 164.9, pack: "15s" },
  { row: 8, code: "GM-GELU", name: "Gelusil MPS 200ml", pts: 128.6, pack: "200ml" },
  { row: 9, code: "GM-MINI", name: "Minipress XL 5mg 30s", pts: 318.4, pack: "30s" },
];

export type Batch = { row: number; batch: string; sku: string; mfg: string; expiry: string };
export const BATCHES: Batch[] = [
  { row: 2, batch: "K2300101", sku: "GM-AMLO5", mfg: "2023-09-01", expiry: "2026-09-30" },
  { row: 3, batch: "K2300144", sku: "GM-ATOR10", mfg: "2023-10-01", expiry: "2026-10-31" },
  { row: 4, batch: "K2300187", sku: "GM-AZI500", mfg: "2024-02-01", expiry: "2026-06-30" },
  { row: 5, batch: "K2400022", sku: "GM-BECO", mfg: "2024-04-01", expiry: "2026-08-31" },
  { row: 6, batch: "K2400059", sku: "GM-COREX", mfg: "2024-05-01", expiry: "2027-04-30" },
  { row: 7, batch: "K2400091", sku: "GM-DOLO", mfg: "2024-01-01", expiry: "2026-10-15" },
  { row: 8, batch: "K2400113", sku: "GM-GELU", mfg: "2024-03-01", expiry: "2026-09-15" },
  { row: 9, batch: "K2400140", sku: "GM-MINI", mfg: "2024-07-01", expiry: "2027-06-30" },
  { row: 10, batch: "K2300166", sku: "GM-AMLO5", mfg: "2023-06-01", expiry: "2026-05-31" },
];

export type Sale = { row: number; invoice: string; date: string; stockist: string; cfa: string; batch: string; qty: number; free: number };
export const SALES: Sale[] = [
  { row: 2, invoice: "INV/KOL/24/08812", date: "2025-03-22", stockist: "Shree Balaji Medicos", cfa: "Kolkata", batch: "K2300101", qty: 600, free: 60 },
  { row: 3, invoice: "INV/KOL/24/08840", date: "2025-03-27", stockist: "Maa Tara Pharma", cfa: "Kolkata", batch: "K2300101", qty: 1200, free: 120 },
  { row: 4, invoice: "INV/LKO/24/03311", date: "2025-03-25", stockist: "Awadh Drug House", cfa: "Lucknow", batch: "K2300144", qty: 400, free: 40 },
  { row: 5, invoice: "INV/MUM/24/11920", date: "2025-03-29", stockist: "Sai Krupa Distributors", cfa: "Mumbai", batch: "K2400091", qty: 800, free: 80 },
  { row: 6, invoice: "INV/DEL/24/07745", date: "2025-03-30", stockist: "Capital Pharma", cfa: "Delhi", batch: "K2400113", qty: 500, free: 50 },
  { row: 7, invoice: "INV/CHN/24/05510", date: "2025-02-11", stockist: "Lakshmi Medical Agencies", cfa: "Chennai", batch: "K2400022", qty: 900, free: 90 },
  { row: 8, invoice: "INV/AHM/24/02218", date: "2025-03-28", stockist: "Navkar Pharma", cfa: "Ahmedabad", batch: "K2300144", qty: 300, free: 30 },
  { row: 9, invoice: "INV/KOL/24/08901", date: "2025-03-31", stockist: "Shree Balaji Medicos", cfa: "Kolkata", batch: "K2400113", qty: 700, free: 70 },
  { row: 10, invoice: "INV/LKO/24/03350", date: "2024-12-02", stockist: "Gomti Medical Stores", cfa: "Lucknow", batch: "K2300187", qty: 250, free: 25 },
];

export type Claim = { row: number; claimNo: string; date: string; stockist: string; batch: string; qty: number; invoice: string; status: string };
export const PAST_CLAIMS: Claim[] = [
  { row: 89, claimNo: "EXP-2026-0412", date: "2026-10-08", stockist: "Shree Balaji Medicos", batch: "K2300101", qty: 180, invoice: "INV/KOL/24/08812", status: "Paid" },
  { row: 112, claimNo: "EXP-2026-0455", date: "2026-10-20", stockist: "Awadh Drug House", batch: "K2300144", qty: 120, invoice: "INV/LKO/24/03311", status: "Paid" },
  { row: 140, claimNo: "EXP-2026-0498", date: "2026-11-02", stockist: "Sai Krupa Distributors", batch: "K2400091", qty: 300, invoice: "INV/MUM/24/11920", status: "Under review" },
];

export type Cfa = { name: string; region: string; stock: number; capacity: number; skusOos: number; skusTotal: number; lostSales: number };
export const CFAS: Cfa[] = [
  { name: "Kolkata", region: "East", stock: 565000, capacity: 588000, skusOos: 0, skusTotal: 36, lostSales: 0 },
  { name: "Lucknow", region: "North", stock: 61000, capacity: 320000, skusOos: 23, skusTotal: 36, lostSales: 183800000 },
  { name: "Delhi", region: "North", stock: 248000, capacity: 410000, skusOos: 4, skusTotal: 36, lostSales: 21400000 },
  { name: "Mumbai", region: "West", stock: 352000, capacity: 450000, skusOos: 1, skusTotal: 36, lostSales: 3100000 },
  { name: "Ahmedabad", region: "West", stock: 176000, capacity: 260000, skusOos: 2, skusTotal: 36, lostSales: 4600000 },
  { name: "Chennai", region: "South", stock: 289000, capacity: 380000, skusOos: 0, skusTotal: 36, lostSales: 0 },
];

export const STOCK_BY_BATCH: Record<string, { cfa: string; packs: number }[]> = {
  K2300101: [{ cfa: "Kolkata", packs: 42000 }, { cfa: "Mumbai", packs: 3800 }],
  K2300144: [{ cfa: "Delhi", packs: 6100 }, { cfa: "Lucknow", packs: 0 }],
  K2400091: [{ cfa: "Mumbai", packs: 9200 }],
  K2400113: [{ cfa: "Kolkata", packs: 18700 }, { cfa: "Delhi", packs: 2100 }],
};

export const KPIS = [
  { key: "dup", label: "Recoverable duplicate claims", value: 7130000, kind: "inr", note: "422 duplicate claims blocked", source: "expiry_claims.csv · dup check (rows 2–4,118)", tone: "approve" },
  { key: "unv", label: "Unverified claims — no invoice", value: 12800000, kind: "inr", note: "Needs Area Manager ledger sign-off", source: "primary_sales.csv ⟂ expiry_claims.csv", tone: "escalate" },
  { key: "lost", label: "Lost sales · North / Lucknow", value: 183800000, kind: "inr", note: "23 of 36 SKUs out of stock", source: "cfa_inventory.csv · Lucknow", tone: "reject" },
  { key: "rate", label: "Expiry returns rate", value: 2.75, kind: "pct", note: "vs 1.5% policy ceiling", source: "CO-POL-014 §2.1", tone: "ink" },
] as const;

// Daily share of month's primary sales vs expiry-claim value (₹ L), last 30 days of quarter.
export const STUFFING = Array.from({ length: 30 }, (_, i) => {
  const day = i + 1;
  const late = day > 21;
  const sales = late ? 3.4 + ((day * 7) % 5) * 0.35 : 1.6 + ((day * 3) % 4) * 0.25;
  const claims = late ? 4 + day * 0.9 + ((day * 5) % 3) : 2 + ((day * 2) % 5) * 0.6;
  return { day: `D${day}`, sales: Number(sales.toFixed(2)), claims: Number(claims.toFixed(1)) };
});
