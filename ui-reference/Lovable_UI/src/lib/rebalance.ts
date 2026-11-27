import type { Cfa } from "./data";

/** Surplus = stock above 70% of capacity; deficit weighted by out-of-stock SKUs. */
export function suggestTransfers(cfas: Cfa[]) {
  const surplus = cfas.map((c) => ({ name: c.name, left: Math.max(0, c.stock - c.capacity * 0.7) })).filter((s) => s.left > 0).sort((a, b) => b.left - a.left);
  const deficit = cfas.filter((c) => c.skusOos > 0).sort((a, b) => b.skusOos - a.skusOos)
    .map((c) => ({ name: c.name, need: Math.round((c.skusOos / c.skusTotal) * c.capacity * 0.5) }));
  const moves: { from: string; to: string; packs: number }[] = [];
  for (const d of deficit) {
    for (const s of surplus) {
      if (d.need <= 0) break;
      if (s.left <= 0 || s.name === d.name) continue;
      const q = Math.round(Math.min(s.left, d.need) / 1000) * 1000;
      if (q <= 0) continue;
      moves.push({ from: s.name, to: d.name, packs: q });
      s.left -= q; d.need -= q;
    }
  }
  return moves;
}
