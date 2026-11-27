# Project Sankalp — Executive Claims Audit & Supply Chain Console

A polished internal tool for Pfizer General Medicines (FDE Academy pilot), designed for CEO/CFO review. No sign-in.

## Visual direction: "Ivory Ledger"
- Warm ivory paper background, deep navy ink, teal (approved/positive), brass gold (escalate/highlight), brick red (rejected/risk).
- Serif display headings (Fraunces) + clean sans body (Manrope), tabular figures for all money.
- Animated polish: count-up KPI numbers, staggered card reveals, charts that draw in, verdict "stamp" animation on audit results, smooth tab/collapse transitions, subtle hover lift on cards.
- Left sidebar navigation with the Sankalp mark; header shows data source badge ("Demo data" or "Live API").

## Pages (each its own page)
1. **Dashboard** — 4 KPI cards (₹71.3L duplicates, ₹1.28 Cr unverified, ₹18.38 Cr lost sales Lucknow, 2.75% expiry rate), channel-stuffing vs expiry-surge chart, CFA inventory chart (Kolkata 5.65L packs overstock vs Lucknow 23/36 SKUs out of stock). Every figure shows its source citation.
2. **Claims Auditor** — Manual form tab + "From Email" tab (paste email, auto-extract fields). Runs the 7 policy rules with a step-by-step animated checklist, then a verdict: APPROVED / REJECTED / ESCALATE TO PERSON. Collapsible Evidence Dossier with file + row references.
3. **Batch Intelligence** — Search a batch (e.g. K2300101): sales history, warehouse stock, past claims.
4. **CFA Stock & Allocation** — 6 CFA cards with capacity gauges, out-of-stock highlights, and suggested surplus→deficit transfers.
5. **Claims Mailbox** — 30 sample messy emails, parsed fields, one-click audit.
6. **Ask Sankalp** — Chat with markdown answers and expandable evidence.

## Rules applied everywhere
- Indian ₹ formatting in lakhs/crores.
- Ambiguous data → amber ESCALATE, never a guess.
- Every number carries a source citation.

## Technical details
- Realistic built-in demo datasets (batches, SKUs, sales, claims, CFAs, emails) modelled on the CSVs named in the brief; audit engine runs locally on them.
- API switch: if `VITE_API_BASE_URL` is set, pages call the FastAPI endpoints (e.g. `POST /api/ask`, audit, batch lookup) and fall back to demo data on failure.
- Recharts for charts, framer-motion for animation, shadcn components themed with design tokens.
- Unit tests for the 7 audit rules and ₹ lakh/crore formatting.
