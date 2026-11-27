# Ranked financial opportunities: working priority

This is a decision list, not a guaranteed savings forecast. Ranking considers exposure, evidence, controllability and useful pilot actions. Missing margins, movement costs, stockist sell-through and approval evidence prevent a strict ranking by net profit.

Source basis: cleaned CSVs with raw exact-repeat exclusion; row membership and exact amounts in `ranked_opportunities.json`. Money below is deliberately separated by period and meaning.

## 1. Prevent expiry and improve batch/replenishment decisions

- **Measured exposure:** Apr–Sep 2026 NE/expiry claims at master PTS: INR 3.096 crore. This includes all logged statuses, not verified physical wastage.
- **Illustrative envelope:** doubling that half-year gives INR 6.193 crore/year. A 10–20% reduction would be INR 61.9–123.9 lakh/year before costs. This is a sensitivity scenario, not validated savings or a seasonally adjusted forecast.
- **Evidence:** rising claim rate; 1176 Kolkata invoice/SKU FEFO candidates, not confirmed breaches. No defensible current-inventory expiry valuation yet.
- **Action/user:** Kavita, Vaishali and Distribution review aging batches, dispatch eligibility, replenishment holds and approved CDC returns; RSMs confirm stock before schemes.
- **Money test:** reduction in eventual valid returns/write-offs, net of movement/handling costs and lost margin. Use one shared returns-benefit envelope for FEFO, allocation and scheme-related expiry prevention.
- **Confidence:** high that returns burden is rising; medium for driver signals; low for the assumed preventable fraction. Need WMS/hold/transfer evidence and batch-grain resolution.

## 2. Reduce free-goods spend where it does not protect profitable sales

- **Measured spend:** FY26 QS free goods at PTS: INR 7.725 crore, or 3.784% of INR 204.145 crore paid primary sales.
- **Illustrative opportunity:** a 0.25–0.50 percentage-point reduction on the same sales base is INR 51.0–102.1 lakh/year of PTS-valued trade-spend reduction, assuming no lost business. It is not automatically cash cost or incremental profit.
- **Action/user:** Arjun and Finance compare scheme economics by SKU/stockist, seek earlier territory-specific volume plans and verify stock norms before issuing offers.
- **Money test:** avoidable free-goods economic cost minus lost contribution and implementation cost. Any expiry reduction remains inside opportunity 1, not an additional saving here.
- **Confidence:** high for measured PTS spend; low for safe reduction without secondary data and margin/competitive evidence. CFO-approved cap exceptions are not unauthorized expenditure.

## 3. Protect contribution from genuine unmet demand, starting with Lucknow

- **Measured signal:** Jul–Sep 2026 Lucknow has 414,233 provisional unfilled packs, valued at INR 3.950 crore at PTS.
- **Interpretation:** this is an unfilled-pack valuation ceiling under the order-group assumption, not proven lost revenue. It includes expected free packs, potential reorders and quantities that might later be supplied.
- **Action/user:** Vaishali and Kavita review same-SKU regional needs, allocation shares and replenishment; Sales confirms live orders. Respect return-to-CDC routes and lead times.
- **Money test:** unique recoverable paid demand x price x contribution margin, less freight/handling and additional expiry risk. No net-profit or annual estimate until order linkage and margins are available.
- **Confidence:** high for reported availability problems; medium for provisional gap calculation; low for recoverable contribution. Allocation changes must not merely move a shortage elsewhere.

## 4. Prevent or recover incorrect credits with evidence-based claim checks

- **Duplicate scenario:** 61 later-credit records total INR 11.13 lakh over the full Apr 2024–Sep 2026 extract. This assumes matching goods, keeps the earliest credit and ignores unknown reversals. It is a historical review amount, not confirmed recovery or an annual benefit.
- **Quantity scenario:** 32 credited cases exceed observed positive supply. Only the excess packs correspond to approximately INR 14,580.14 using proportional recorded credit. The entire claims total INR 56.44 lakh, which must NOT be presented as excess payment.
- **Window review:** 399 distinct credited cases carry expiry/invoice-window signals, with INR 43.77 lakh of whole credits. This is flagged value only; receipt dates, coverage and policy applicability need confirmation.
- **Action/user:** Neha receives a pre-credit verification queue with original-supply matches, prior credits, policy reasons and explicit missing evidence. Finance approves; the tool does not auto-credit or auto-reject.
- **Money test:** confirmed reversible overcredit or future avoided invalid payment only. Deduplicate overlap between repeats, windows and quantity flags; never add these headline amounts. Exclude such credits from a separate physical-expiry savings claim.
- **Confidence:** high for reference-backed candidate records; low-to-medium for actual overpayment until physical goods, approvals and reversals are reviewed. This is the clearest first build slice despite not being the largest demonstrated exposure.

## 5. Settle valid claims faster and reduce repeat processing

- **Measured queue:** 360 pending claims; 129 older than 30 days at 30 September 2026, assuming claim_date means receipt. Master-PTS value is INR 95.95 lakh.
- **Interpretation:** valid pending credits are liabilities to settle, not money to save by refusing payment. Emails describe payment withholding, but receivables data is absent.
- **Action/user:** Neha prioritizes complete/overdue cases and responds with existing status before accepting another submission.
- **Money test:** evidenced processing time avoided, documented cash-release/financing benefit and genuinely avoided repeat fees. The INR 45/claim-line fee is not automatically avoidable. No automatic late-credit penalty is specified in the case.
- **Confidence:** high for backlog size; low for monetary benefit without time, fee and receivables evidence.

## 6. Reduce avoidable storage, destruction and transport costs selectively

- **Evidence:** Kolkata capacity complaints and reported returns/aging warrant review. QBR places breakage at 0.02% of sales, suggesting lower financial priority than expiry and schemes.
- **Action/user:** Distribution and Supply Chain verify extra pallet costs, destruction charges, preventable damage and contractual service remedies.
- **Money test:** actual avoidable invoices or enforceable recoveries, less corrective costs. Handling/storage rates, destruction bills and transport costs are missing; no reliable savings estimate is supplied.
- **Confidence:** directionally supported, financially unquantified. Do not count disposal or storage savings again if already included in another net benefit.

## Recommended small pilot

Build one shared decision workflow: first a Finance claim-check slice, then an expiry/availability review using the same validated product, batch and supply tools. Keep scheme reductions and allocation recommendations as named-owner decisions. No separate agents, forecasting model or extra platform is justified yet.

## Benefit ledger rules

1. Keep historical recovery, prospective avoided cost, contribution upside and cash timing separate.
2. Attach every validated benefit to a unique claim/credit or stock/demand event and an owner.
3. Do not add the scenario figures above. They overlap, cover different periods and are not equally certain.
4. Measure actual intervention outcomes; record baseline, comparison period, costs and unintended lost sales.

## Reproduce

```powershell
python discovery/rank_opportunities.py
```

Standard library only. JSON preserves exact values, assumptions and source-row membership; the review ledger lists overlapping payment signals without declaring them recoverable.
