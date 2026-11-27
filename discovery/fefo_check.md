# FEFO check: evidence screen, not a confirmed violation

Source: cleaned sales, stock snapshots, SKU and batch masters. Script: `check_fefo.py`. Original source rows are retained in CSV/JSON. Policy: C&F agreement clause 6.3 and Schedule 2.3; trade policy §7.1.

## FIFO versus FEFO

- FIFO means first received into this warehouse, first dispatched. Receipt/GRN history is absent, so FIFO cannot be tested. Manufacturing date is not warehouse receipt date.
- FEFO means earliest-expiring eligible batch first. This is the case policy. Exceptions, holds and dispatch eligibility must still be considered.

## Conservative screen

- Restrict to April–September 2026 and adjacent snapshots no more than 31 days apart. Prior snapshot is strictly before invoice date; following snapshot is on or after it.
- Same C&F and SKU; later-expiry batch supplied while an earlier-expiry batch appears with positive stock in both bracketing snapshots.
- Exclude earlier batches whose snapshot grain repeats; do not sum their ambiguous quantities.
- Subtract ALL observed paid/free supply of the earlier batch from previous snapshot through the invoice date, including the full same-day quantity. Flag only a positive remainder scenario.
- For FEFO candidates, earlier batch must pass 60-day minimum and both 60%-RSL screens: actual manufacturing-to-expiry days and a conservative 31-days-per-labelled-month upper bound. This is a screening convention pending agreement on the exact RSL denominator.
- Other earlier-expiry stock is reported separately as aging-only evidence, not a batch we assume could legally be supplied.

## Results

- `positive_supply_lines_in_monthly_period`: 17635.
- `monthly_bracketed_supply_lines`: 17635.
- Potential FEFO signal pairs: 1737.
- Aging-only pairs: 1082.
- Earlier-batch pairs excluded for repeated snapshot grain: 1914.

Each pair is one supplied line versus one earlier batch. Pairs are not unique orders, units lost, or independent breaches.

## Potential FEFO signals by C&F

- CF-E01: 1737 pairs; 1191 supplied rows; 1176 invoice/SKU combinations; 73 earlier batches.

## Examples to inspect

### INV/E01/2604/070446: CF-E01, PFL1505

- Sales row 74584, dated 2026-04-01: supplied 1525 packs of `K2550580`, expiry 2028-09-30.
- Earlier-expiry `G2550578` expires 2028-06-30; 821 days remain at invoice.
- Snapshot 2026-03-31, row 2357: 4920.00 packs. Snapshot 2026-04-30, row 2725: 4920.00 packs.
- Observed intervening outward: 0; no-unobserved-movements remainder scenario: 4920.00 packs.

### INV/E01/2604/070128: CF-E01, PFL1103

- Sales row 74675, dated 2026-04-02: supplied 554 packs of `B2610304`, expiry 2027-07-31.
- Earlier-expiry `A2610303` expires 2027-06-30; 454 days remain at invoice.
- Snapshot 2026-03-31, row 2293: 478 packs. Snapshot 2026-04-30, row 2653: 478 packs.
- Observed intervening outward: 0; no-unobserved-movements remainder scenario: 478 packs.

### INV/E01/2604/070128: CF-E01, PFL1103

- Sales row 74675, dated 2026-04-02: supplied 554 packs of `B2610304`, expiry 2027-07-31.
- Earlier-expiry `L2510302` expires 2027-04-30; 393 days remain at invoice.
- Snapshot 2026-03-31, row 2294: 4295 packs. Snapshot 2026-04-30, row 2651: 3662.00 packs.
- Observed intervening outward: 0; no-unobserved-movements remainder scenario: 4295 packs.

### INV/E01/2604/070134: CF-E01, PFL1103

- Sales row 74676, dated 2026-04-02: supplied 536 packs of `B2610304`, expiry 2027-07-31.
- Earlier-expiry `A2610303` expires 2027-06-30; 454 days remain at invoice.
- Snapshot 2026-03-31, row 2293: 478 packs. Snapshot 2026-04-30, row 2653: 478 packs.
- Observed intervening outward: 0; no-unobserved-movements remainder scenario: 478 packs.

### INV/E01/2604/070134: CF-E01, PFL1103

- Sales row 74676, dated 2026-04-02: supplied 536 packs of `B2610304`, expiry 2027-07-31.
- Earlier-expiry `L2510302` expires 2027-04-30; 393 days remain at invoice.
- Snapshot 2026-03-31, row 2294: 4295 packs. Snapshot 2026-04-30, row 2651: 3662.00 packs.
- Observed intervening outward: 0; no-unobserved-movements remainder scenario: 4295 packs.

### INV/E01/2604/070167: CF-E01, PFL1201

- Sales row 74678, dated 2026-04-02: supplied 482 packs of `K2520155`, expiry 2028-09-30.
- Earlier-expiry `G2520153` expires 2028-06-30; 820 days remain at invoice.
- Snapshot 2026-03-31, row 2302: 27790 packs. Snapshot 2026-04-30, row 2659: 22623 packs.
- Observed intervening outward: 0; no-unobserved-movements remainder scenario: 27790 packs.

## What this does NOT establish

- The same earlier batch might have been returned to CDC, held, quarantined, destroyed, received again, reserved or otherwise unavailable between snapshots. Those events are not supplied.
- Neither snapshot proves continuous availability or bin accessibility at the exact picking time. Invoice date is not a pick timestamp.
- No WMS proposal, override log, batch-specific company exception or physical stock reconciliation is available. Thus no signal proves a contractual breach or fraud.
- Selected data cannot establish that a WMS change caused these signals. Quarterly pre-period snapshots are not directly comparable to monthly observations.
- Signal counts are not a network-wide breach rate; locations differ in exposure and excluded grain ambiguity.

## Client evidence to request

For the listed invoice/SKU/batch cases: WMS pick and proposal timestamps, GRNs, transfer/return/hold records, blocked status, supervisor overrides and written batch exceptions. Compare the software-configured batch order with actual expiry order and both shelf-life restrictions.

## Reproduce

```powershell
python discovery/check_fefo.py
```

Standard library only. JSON includes evidence and exclusions; `fefo_signal_pairs.csv` holds all stronger candidates. No cleaning, stock valuation, monetary loss estimate or approval change is applied.
