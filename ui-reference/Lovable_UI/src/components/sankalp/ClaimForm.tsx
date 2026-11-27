import { useState } from "react";
import { motion } from "framer-motion";
import { Loader2, ScanLine, Wand2 } from "lucide-react";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import type { ClaimInput } from "@/lib/audit";

const fields: { k: keyof ClaimInput; label: string; ph: string }[] = [
  { k: "claimNo", label: "Claim No", ph: "EXP-2026-0601" },
  { k: "stockist", label: "Stockist", ph: "Maa Tara Pharma" },
  { k: "cfa", label: "CFA", ph: "Kolkata" },
  { k: "batch", label: "Batch", ph: "K2300101" },
  { k: "qty", label: "Quantity (packs)", ph: "240" },
  { k: "invoice", label: "Invoice Ref", ph: "INV/KOL/24/08840" },
  { k: "claimDate", label: "Claim date", ph: "2026-11-13" },
];

export const blankClaim: ClaimInput = { claimNo: "", stockist: "", cfa: "", batch: "", qty: 0, invoice: "", claimDate: "2026-11-13" };

export function ClaimForm({ value, onChange, onSubmit, busy }: { value: ClaimInput; onChange: (c: ClaimInput) => void; onSubmit: () => void; busy: boolean }) {
  return (
    <form onSubmit={(e) => { e.preventDefault(); onSubmit(); }} className="grid gap-4 sm:grid-cols-2">
      {fields.map((f, i) => (
        <motion.div key={f.k} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.04 }} className="space-y-1.5">
          <Label htmlFor={f.k}>{f.label}</Label>
          <Input id={f.k} placeholder={f.ph} className="bg-paper font-mono"
            type={f.k === "qty" ? "number" : f.k === "claimDate" ? "date" : "text"}
            value={f.k === "qty" ? (value.qty || "") : (value[f.k] as string) ?? ""}
            onChange={(e) => onChange({ ...value, [f.k]: f.k === "qty" ? Number(e.target.value) : e.target.value })} />
        </motion.div>
      ))}
      <div className="flex items-end">
        <Button type="submit" disabled={busy} className="w-full gap-2">
          {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <ScanLine className="h-4 w-4" />} Run 7-rule audit
        </Button>
      </div>
    </form>
  );
}

export function SampleButtons({ onPick }: { onPick: (c: ClaimInput) => void }) {
  const samples: { label: string; c: ClaimInput }[] = [
    { label: "Clean claim", c: { claimNo: "EXP-2026-0601", stockist: "Maa Tara Pharma", cfa: "Kolkata", batch: "K2300101", qty: 240, invoice: "INV/KOL/24/08840", claimDate: "2026-11-13" } },
    { label: "Duplicate", c: { claimNo: "EXP-2026-0412", stockist: "Shree Balaji Medicos", cfa: "Kolkata", batch: "K2300101", qty: 180, invoice: "INV/KOL/24/08812", claimDate: "2026-11-13" } },
    { label: "Missing invoice", c: { claimNo: "EXP-2026-0602", stockist: "Capital Pharma", cfa: "Delhi", batch: "K2400113", qty: 120, invoice: "", claimDate: "2026-11-13" } },
    { label: "Over quantity", c: { claimNo: "EXP-2026-0603", stockist: "Navkar Pharma", cfa: "Ahmedabad", batch: "K2300144", qty: 410, invoice: "INV/AHM/24/02218", claimDate: "2026-11-13" } },
  ];
  return (
    <div className="mb-5 flex flex-wrap items-center gap-2 text-xs">
      <Wand2 className="h-3.5 w-3.5 text-escalate" /> Try:
      {samples.map((s) => (
        <button key={s.label} type="button" onClick={() => onPick(s.c)} className="rounded-full border border-border bg-paper px-3 py-1 transition hover:border-escalate hover:text-escalate">{s.label}</button>
      ))}
    </div>
  );
}
