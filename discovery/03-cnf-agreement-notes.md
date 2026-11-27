# C&F agreement and SOP: discovery notes

Source: [Carrying and Forwarding Agency Agreement](../data-pack/03_cnf_agreement_and_sop.pdf), SC-AGR-CF-003, 2024 edition rev. 1, effective 1 July 2024. Owner: Kavita Rao, Head of Supply Chain. Printed pages 1–4. Fictional case rules, not independent statements of current law.

## Role, ownership, and commercial terms (pages 1–2)

- Applies to all six C&Fs; individual territory, fee schedule and premises differ.
- C&F receives, stores, picks, packs, dispatches and accounts for products, and processes returns/claims.
- It is a service provider: company retains title until invoicing to a stockist.
- Competitor products cannot be handled from the same premises without written company consent.
- Agreement: three years, renewing for one-year periods unless either party gives 90 days' notice.
- Material breach has a 30-day notice/remedy provision; clause references include FEFO and service-level breaches for two consecutive quarters.
- Agent maintains the specified licences, registrations and records at its cost.
- Storage follows labelled conditions below 25°C or 30°C; annual temperature mapping and remapping after layout changes; calibrated logging/MKT reporting, five-year temperature records, pest control, fire NOC and security.
- Fees: handling percentage of dispatched value, storage fee per pallet position, and INR 45 per processed claim line. Actual handling/storage rates are absent.
- Agent arranges approved transport; freight is reimbursed at contracted rates.
- Full PTS-value insurance for usual custody risks names company as loss payee. Agent liable for custody loss/damage except product defects.
- Audit on 48 hours' notice, stock count at least quarterly, and quarterly self-assessment.

## Systems and picking controls (page 2; Schedule 2.3, page 3)

- WMS records receipt, putaway, replenishment, pick, pack and dispatch by batch and bin.
- Company SAP generates billing documents, IRN and e-way bills. Dispatch only against outbound deliveries; post goods issue before vehicle departure.
- WMS changes, including upgrades, migrations and picking-rule changes, require at least 30 days' written notice.
- Company Distribution must confirm correct batch-picking configuration in writing before go-live.
- Physical, WMS and ERP batch stock must agree; report differences within one working day.
- FEFO: pick earliest-expiring stock first unless company gives written batch-specific instructions otherwise.
- Orders cleared of credit block are released in two waves daily.
- WMS proposes the batch in FEFO order; picker scans cartons. Deviating from the proposal requires a logged supervisor override. A logged override alone does not establish the separate written exception required by clause 6.3.
- Stock below 60 days to expiry is blocked and cannot be picked. Read alongside the trade policy's separate 60% RSL rule.
- Dispatch within 24 hours of delivery document; LR/e-way bill required. Upload POD within seven days (the clause does not explicitly name the date anchor for this seven-day requirement).

## Receipt and replenishment (Schedule 2.1–2.2, page 3)

- Check seal, temperature printout and carton count against stock-transfer note/e-way bill; inspect damage and count by batch.
- Record WMS receipt and SAP goods receipt against stock-transfer order within 24 hours of arrival.
- Damaged/short cartons go to discrepancy report, not putaway. One batch per reserve pallet; no mixed-batch pallets there.
- CDC replenishes each C&F monthly.
- National SKU forecast is split using SKU-specific C&F allocation shares.
- Top up C&F stock to two months of allocated volume; a single shipment cannot exceed 1.2 months of allocated volume.
- Annual planning sets allocation shares; mid-year change requests go through Regional Distribution Manager.

Illustration only: monthly allocation 1,000 packs implies a 2,000-pack target and a 1,200-pack shipment ceiling. With 500 packs on hand, the target gap is 1,500; one capped shipment would bring stock to 1,700. Actual planning adjustments need confirmation.

## Shortage and transfer mechanics (Schedule 2.4–2.5, page 3)

- If stock cannot fill an order, invoice available quantity and cancel the remainder. Stockist must reorder; no back orders.
- Cancelled demand is not a standing backlog, and repeat orders can represent earlier unmet demand.
- No direct C&F-to-C&F stock transfers.
- Regional Distribution Manager requests excess-stock return to CDC; Head of Supply Chain approves; company bears freight.
- Typical return takes 10–14 days to become available at CDC. This is not a guaranteed service level and excludes subsequent outbound time.

## Claims, destruction and records (Schedule 2.6–2.8, pages 3–4)

- Log on arrival with CLM-yymm-nnnnn format.
- Apply trade policy section 5: window, invoice and quantity checks; search for earlier same-stockist/batch claims.
- Physical verification within 10 working days; record result in remarks.
- Forward verified claim to Finance for credit note; quarantine verified stock until destruction.
- Monthly destruction through SPCB-authorised incineration vendor; agent and company representatives witness.
- Send batch/quantity destruction certificate and vendor manifest to Finance.
- Keep Schedule records for five years or until one year after expiry of the last relevant batch, whichever is later.
- SOP controls supplement the trade policy, including its dated missing-invoice exception and Finance's approval authority.

## Service-level targets and remedies (Schedule 4, page 4)

- Dispatch within 24 hours: 98% target; remedy stated as 2% of monthly handling fee.
- Stock accuracy: 99.5%; stock difference charged at PTS.
- FEFO compliance: 100%, defined here as picks matching WMS proposal with no unlogged overrides; root-cause report within seven days if missed.
- Claim verification within 10 working days: 95%; remedy stated as 1% of handling fee.
- Unreported temperature-excursion hours: zero; investigation report if missed.

## What the Q1 FY27 self-assessment reveals (page 4)

- All six report claim verification below 95%: Gurugram 91%, Lucknow 94%, Kolkata 82%, Bhiwandi 93%, Chennai 89%, Hyderabad 90%.
- Kolkata has the lowest reported claim-verification timeliness, despite 98.9% dispatch timeliness and 99.8% stock accuracy. Notes mention a new WMS and additional storage positions.
- Lucknow reports dispatch timeliness 97.9%, below 98%, and requests higher allocation due to shortages.
- All six report stock accuracy above 99.5% and self-declare FEFO compliance as Yes.

These are self-reported quarterly results. Confirm contractual assessment periods and evidence before alleging recoverable penalties or termination rights. Missing fee rates prevent monetary penalty calculations from this document alone.

## Investigation implications and limitations

- Separate national forecast accuracy from territorial allocation adequacy. The document establishes distinct planning steps; it does not prove which has failed.
- Test regional shortages versus excess/expiry by SKU and comparable date.
- Repeated stockist orders may overstate unique unmet demand; no back-order identifiers are supplied.
- High on-time dispatch does not demonstrate full supply: partial orders can dispatch promptly.
- High stock accuracy does not demonstrate appropriate stock selection or low expiry risk.
- Self-declared FEFO may conceal incorrectly configured WMS proposals: investigate configuration approvals and batch selection. This is a hypothesis, not an established breach.
- Batch snapshots and invoices can surface warning signals but cannot prove exact picking actions without bin/pick/override/receipt logs.
- Transfer recommendations must respect return-to-CDC approval, shelf life, lead time and cost; never suggest immediate direct cross-C&F transfer.
- No receipt/delivery/POD/physical-verification timestamp set, detailed WMS logs, fee schedules or full approval records is provided here. Identify gaps rather than invent them.
- INR 45 per claim line is a processing fee, not proof of misconduct or automatically avoidable cost.
