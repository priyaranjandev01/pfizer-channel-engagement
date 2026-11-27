# Stakeholder interviews: beliefs, users and evidence questions

Source: [Stakeholder Interview Notes](../data-pack/04_stakeholder_interview_notes.pdf), CE-SNK-NOTE-01, draft dated 23 October 2026; printed pages 1–3.

The interviewer explicitly states that these are working notes, not minutes, and that interview claims and numbers have not been checked against data. Every claim below is attributed; it is not a verified finding. This is a fictional teaching case.

## 1. Rohan Mehta — CFO (page 1)

- Belief: returns around 3%, formerly under 1%, together with falling fill rate indicate planning failure.
- Vendor claim reported by him: 30% better forecast accuracy in three months; no supporting evaluation provided here.
- Concern: auditors increased returns provision; wants to avoid a further year-end increase.
- Says he approves scheme-cap exceptions because Sales says they are needed; open to evidence that schemes cause harm.
- Desired result: expiry returns as a percentage of sales moving back towards 1%, plus a working pilot.
- Test: reproduce returns/sales ratios with explicit periods and numerator definitions; separate forecast, allocation, commercial and execution explanations.
- Limitation: no forecast series here to substantiate forecast accuracy or the vendor uplift claim. Provision changes are accounting measures, not automatically cash savings.

## 2. Kavita Rao — Head of Supply Chain (pages 1–2)

- Belief: scheme-SKU primary sales double in the quarter's last ten days, then drop sharply in the next quarter's first month; she regards this as artificial purchasing rather than demand.
- Says FY25 allocation shares may have rolled forward after the FY26 review was disrupted by the Cipla transition; explicitly uncertain whether later changes occurred.
- Describes return-to-CDC as slow and operationally difficult; reports two such returns last year.
- Says Hooghly's WMS went live in February and was reported as smooth; trusts strong KPIs.
- Desired tool: advance visibility of stock likely to expire, rather than another forecast.
- Tests: compare quarter-end versus other-day primary rates, post-scheme troughs, regional fill rates, stock cover and expiry exposure. Align daily rates when windows have different lengths.
- Evidence gaps: allocation workbook, receipt/transfer history, WMS configuration and approvals. Good dispatch KPIs alone do not establish sound picking configuration.

## 3. Arjun Sethi — National Sales Manager (page 2)

- Belief: schemes defend business against competitors and Tier A products have prescription support; cites field POB numbers.
- Says schemes expanded and moved to 10+2 from December 2024 when targets increased.
- Attributes expiry problems to short-dated supply in Bengal.
- Reports six new UP stockists from November of the preceding year (November 2025 in the interview context), shortages at Lucknow, and competitor substitution.
- Acknowledges no secondary data; RSMs ask stockists about stock norms.
- Desired tool: identify stockists potentially overstocked before the next scheme.
- Tests: dated appointment records and ordering/fill patterns; scheme versus non-scheme product purchasing and later returns; dispatch residual shelf life.
- Limitations: POB is not verified downstream consumption. Missing secondary sales prevent exact stockist closing-stock or 2.5-month norm calculations. Any estimated overstock must be labelled a proxy.

## 4. Neha Bansal — Commercial Finance Controller (pages 2–3)

- Says two people settle all portfolio claims from monthly C&F spreadsheets.
- Describes checking C&F verification and PTS valuation, but insufficient time to check every claim against billing history.
- Estimates around 4,000 claim lines per year and around 45 days to credit note; these remain estimates to test.
- Reports repeated submissions and same-stockist/same-batch claims, without a quantified duplicate rate.
- Says missing-invoice approvals may contain only the word approved, leaving underlying checks unclear.
- Says scheme spend exceeded 3% in most quarters since late 2024, with CFO approval.
- Attributes some breakage to transport in Odisha and Assam.
- Desired tool: pre-check claims and prioritize those needing human attention.
- Tests: policy windows, stockist/batch/invoice matches, quantity including FOC, earlier claims and credits, valuation, credit turnaround, outstanding aging, missing evidence and regional claim-type value.
- Cautions: repeated stockist/batch claims are not automatically duplicates. Measure receipt-to-credit using an agreed date interpretation; missing credits create open cases, not completed turnaround observations. Do not reject a missing invoice without considering the dated ledger exception.

## 5. Subhajit Banerjee — Regional Distribution Manager, East (page 3)

- Says Bengal demand fell after two Kolkata hospital pharmacies switched supplier around October of the preceding year (October 2025 in context).
- Reports continued allocation, storage pressure and three extra pallet positions in June.
- Says he has not seen a dispatch problem and recalls few short-dated complaints.
- Believes transport is the bigger East problem: five–six days to Odisha/Assam and associated BED claims.
- Desired tool: early warning of batches likely to require destruction.
- Tests: East primary trends and stock cover, batch aging, dispatch RSL, and breakage value versus expiry/other claim value.
- Limitations: transport times and customer-loss causality need evidence. Hospital/institutional business is excluded from project scope; clarify whether the pharmacies were downstream retail customers of in-scope stockists before using that account loss as a scoped explanation.

## 6. Vaishali Kapoor — Lead, Demand Planning (page 3)

- Shows separate national SKU-month forecast, allocation and scheme-overlay tabs.
- Says forecast accuracy is national, not measured by C&F.
- Describes allocation changes as annual-review decisions; does not give dated shares.
- Says Sales supplies scheme overlay roughly two weeks before quarter-end as one number per SKU.
- Desired tool: predict scheme spikes.
- Tests: regional mismatch and primary-sales phasing; obtain forecast/allocation versions before quantifying planning accuracy or changes.
- Limitation: scheme-driven purchases should not automatically be treated as consumer-demand growth.

## Cross-interview hypotheses to test

1. **Regional allocation mismatch:** changing needs may coexist with unchanged allocation shares. Compare regional availability and excess by SKU/date; verify shares from the workbook.
2. **Scheme-driven channel loading:** incentives may drive purchases beyond sell-through. Test timing, free-goods spend and later claims; do not assert causation from correlation alone.
3. **Claim-control leakage:** limited billing checks and resubmissions may allow invalid or duplicate credits. Distinguish suspicious claims, proven overcredits and unresolved cases.
4. **Batch-picking or RSL problems:** strong warehouse KPIs and short-dated complaints may coexist. Test signals and request WMS logs/configuration approvals.
5. **Transport may be overemphasized:** rank breakage against other losses in rupees before prioritizing it. Interviews alone do not establish materiality.
6. **Settlement delays may drive resubmissions:** compare claim timelines and repeat patterns; avoid calling every resubmission fraud.

## Candidate pilot users and decisions (design possibilities, not chosen scope)

- Finance claims reviewer: which claims need investigation before a credit recommendation?
- Supply planner / distribution manager: which SKU/batch/location exposures need replenishment review or an approved return-to-CDC request?
- RSM / Sales: which stockists need stock confirmation before a scheme is offered?

Rank these only after measuring business impact and evidence quality. One shared LangGraph workflow could serve multiple users, but no feature or savings estimate is committed by these interviews alone.

## Client questions to retain

- Provide dated allocation shares, forecast versions and scheme overlays; when were they last reviewed?
- Provide WMS configuration sign-off, batch-pick/override logs and short-dated complaints.
- What records substantiate the six new UP stockists and the East customer losses, and are those losses within scope?
- What evidence accompanies written Area Manager approvals and physical verification?
- How are resubmissions linked to original claims and credits?
- What receipt date, policy-version treatment and working-day calendar should be used for claim checks?

Next document: inbox export, to seek dated transaction references and corroborating or conflicting statements.
