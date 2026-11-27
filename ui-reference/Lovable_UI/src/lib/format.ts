/** Indian grouping: 1234567 -> 12,34,567 */
export function inGroup(n: number, decimals = 0): string {
  return n.toLocaleString("en-IN", { minimumFractionDigits: decimals, maximumFractionDigits: decimals });
}

/** Rupees in lakhs / crores: ≥1 Cr → "₹1.28 Cr", ≥1 L → "₹71.3 L", else grouped rupees. */
export function inr(n: number): string {
  const abs = Math.abs(n);
  const sign = n < 0 ? "-" : "";
  if (abs >= 1e7) return `${sign}₹${trim(abs / 1e7, 2)} Cr`;
  if (abs >= 1e5) return `${sign}₹${trim(abs / 1e5, 1)} L`;
  return `${sign}₹${inGroup(Math.round(abs))}`;
}

/** Packs in lakhs: 565000 -> "5.65 L" */
export function packs(n: number): string {
  if (n >= 1e5) return `${trim(n / 1e5, 2)} L`;
  return inGroup(n);
}

function trim(v: number, d: number): string {
  return Number(v.toFixed(d)).toString();
}
