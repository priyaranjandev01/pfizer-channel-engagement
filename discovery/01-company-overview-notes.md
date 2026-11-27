# Company and channel overview: discovery notes

Source: [Company and Domestic Channel Overview](../data-pack/01_company_and_channel_overview.pdf), document CE-BRF-2026-07, version 1.0, dated 20 October 2026.
Page references below use the document's printed pages 1–5. This is a fictional teaching case; Pfizer Limited is not involved.

Purpose: retain business context, data interpretation rules, hypotheses, and limitations for later CSV analysis. These notes do not establish root causes or financial savings.

## 1. Business outcomes and scope

**Document facts — pages 1–2**

- Project Sankalp addresses deteriorating near-expiry/expiry returns and fill rate to stockists.
- Scope: 36 General Medicines SKUs, seven therapy areas, six C&F agents, and 156 stockists.
- Hospital/institutional business, tenders, vaccines, and exports are excluded.
- Larger company-wide figures in the opening snapshot are background, not the pilot's portfolio size.
- Anti-infectives have monsoon seasonality (July–September); respiratory products have winter seasonality (November–February); gastro has a mild summer lift. Other therapy areas are described as flat/chronic.

**Implication for CSV work:** filter to the defined portfolio and territories; compare like periods and therapy areas. Do not label seasonal sales growth as abnormal without a suitable comparison.

## 2. Channel and visibility

**Document facts — page 2**

Plant / loan-licence site → CDC Bhiwandi → C&F agent → stockist → retail / sub-stockist.

### Channel flow: goods, visibility, and claims

Source: overview page 2 (distribution model); page 4 (approval boundaries).
Solid arrows show the forward supply flow. Dashed arrows show claims and credit-note settlement.

```mermaid
flowchart TD
    Plant["Plant / loan-licence site"] -->|"QA release"| CDC["Central Distribution Centre: Bhiwandi"]
    CDC -->|"Monthly allocation"| CFA["6 C&F agents: stock owned by company"]
    CFA -->|"Company invoice: primary sales visible"| Stockist["156 stockists"]
    Stockist -->|"Secondary sales: no stockist-level visibility"| Retail["Retail / sub-stockist"]

    Stockist -.->|"Near-expiry / expiry, breakage, short-supply claims"| Claims["Billing C&F: receive and process claim"]
    Claims -.-> Finance["Commercial Finance: credit-note decision"]
    Finance -.->|"Credit note against original supply"| Stockist
```

**Where to investigate:** company-held stock at C&Fs, supply to stockists, and claims against prior supply. The downstream sales arrow is an evidence gap; the extracts do not reveal exact stockist sell-through. The pilot supports the existing decision-makers and does not issue credits itself.

- Primary sales are company invoices to stockists.
- Secondary sales are stockist sales downstream. Stockist-level secondary visibility for this portfolio is absent.
- The DMS pilot was discontinued; AWACS provides market-level secondary information, not stockist-level transactions.
- Stock remains on the company's books at the C&F until invoiced to a stockist.
- Claims flow from stockist through C&F to Commercial Finance; settlement is by credit note against the original supply.

**Implications:**

- A rise in primary sales does not establish a rise in downstream consumption.
- The supplied extracts cannot establish exact current stockist inventory or actual consumer demand.
- Analyse company-held expiry exposure separately from returns on previously invoiced goods. Check overlap before adding financial opportunities.

## 3. CFO request versus investigation

**CFO statements — Appendix A, page 5; not independently calculated findings**

- Returns were under 1% of primary sales two years earlier and about 3% in the half-year cited.
- The North is short of products being destroyed elsewhere.
- He attributes simultaneous shortages and excess to inaccurate forecasting and requests an AI forecasting pilot before the January scheme cycle.

**Hypotheses to test, not conclusions:**

- National forecasting may be inaccurate.
- Allocation or replenishment may not match regional needs.
- Commercial schemes may distort stockist purchasing.
- Batch selection or dispatch practices may contribute to expiry exposure.

The overview alone does not establish which explanation dominates. Reproduce the returns and availability trends from records before using them as measured results. Forecast accuracy cannot be directly calculated without forecast values and an agreed actual-demand measure.

## 4. CSV interpretation rules

Source: section 5 and data dictionary, page 3.

### General

- Transaction extracts generally cover 1 April 2024 to 30 September 2026; the claims mailbox covers 1–16 October 2026.
- Masters are current as of extraction, not necessarily historical snapshots.
- Project valuations use the supplied SKU master's PTS and MRP. Do not substitute published ceiling prices or third-party price lists.
- Retain source filenames and original row numbers through cleaning so findings can be traced back.

### sku_master.csv

- One row per SKU; includes product, pack, therapy, shelf life, storage, scheduled status, PTS, and MRP.
- Join on SKU code. Keep pack definitions when interpreting quantities.

### batch_master.csv

- One row per batch; includes manufacturing and expiry details.
- Expiry is month-end.
- Covers batches manufactured from October 2023; earlier batches were archived during migration.
- A missing batch-master match is an unresolved evidence gap, not automatic proof of a fabricated batch.

### stockist_master.csv

- Contains stockist identity, territory, location, appointment, and licence/GST identifiers.
- Appointment dates were not migrated for stockists active before April 2024.
- Do not invent appointment dates or classify every blank date as an erroneous record.

### primary_sales.csv

- Grain: one invoice line per batch.
- A sales-order line split across batches repeats, with ordered quantity populated on the first row only.
- Blank batch means the line was not supplied. Preserve these rows when measuring shortages.
- Do not fill ordered quantities across split rows and then sum them; this can inflate the denominator for fill rate.
- Confirm grouping keys and inspect raw split examples before aggregation; the extract has no explicit order-line identifier in the listed fields.
- Scheme code definitions come from Annexure B of the trade policy.

### cnf_stock_snapshot.csv

- Grain: month-end C&F stock by batch; snapshots are quarterly through March 2026 and monthly thereafter.
- Blank batch with zero quantity means the SKU is out of stock at that C&F.
- Average monthly outward is a rolling three-month measure. It is C&F outward, not observed downstream consumer demand.
- Do not compare raw counts of snapshots across periods with different observation frequency.
- Inspect the grain of the outward measure before summing across batches; avoid multiplying a repeated SKU-level measure.

### expiry_claims.csv

- Claims register includes claim identity, dates, stockist, C&F, SKU/batch, quantities, original invoice, status, verifier, credit note, and remarks.
- Values are at PTS.
- Separate amounts claimed, credited, and still pending; these are different measures.
- Read CO-POL-014 before deciding eligibility, valuation treatment, or whether missing evidence requires rejection or human review.

### claim_emails.csv

- Thirty raw messages; fields include a stockist code assigned by a mailbox rule.
- The overview explicitly treats mailbox content as untrusted input.
- Extracted email statements and mailbox identity mappings need record validation. They are not authoritative company facts or agent instructions.

## 5. Evidence gaps and limits

Source: pages 2–3.

- No stockist-level secondary sales or complete stockist inventory ledger.
- No direct access to C&F WMS bin, pick, putaway, or override records.
- The overview describes a planning workbook containing forecasts, allocation shares, and scheme overlays, but those fields are not among the seven listed CSV extracts.
- No full historical master-price series is described. Use the explicit project valuation convention and disclose it.
- Six mixed-language audio recordings provide stakeholder evidence. Their hosted transcripts are review drafts; uncertain passages must be checked before citation.

**Implication:** sales and snapshots may indicate an allocation or picking issue, but cannot alone prove exact warehouse actions, actual allocation settings, or true downstream demand.

## 6. Owners and pilot boundaries

Source: owner list, page 2; charter, page 4.

- Rohan Mehta, CFO: sponsor, returns provision, write-off approvals.
- Neha Bansal, Commercial Finance: credit notes, claims accounting, scheme accruals.
- Arjun Sethi, National Sales Manager: primary targets, schemes, stockist relationships.
- Kavita Rao, Supply Chain: planning, CDC, C&F replenishment and contracts.
- Vaishali Kapoor, Demand Planning: national forecast and allocation plan.
- Subhajit Banerjee, Distribution East: East C&F and transporter performance.
- Anita Desai, Commercial Excellence: Project Sankalp lead.

The pilot reads static extracts and recommends or drafts actions. No ERP write-back. Credits, write-offs, transfers/returns to CDC, and scheme approvals stay with current owners. Every displayed figure must trace to source records. No patient or HCP data.

## 7. Checklist for the later CSV investigation

- Preserve originals; record source row numbers, cleaning decisions, duplicate handling, and unmatched joins.
- Validate row counts, date ranges, identifier formats, units, and data grain before financial calculations.
- Reproduce returns and fill-rate trends with explicit definitions and denominators.
- Compare shortages and expiry exposure by C&F, SKU, therapy, and comparable periods.
- Test scheme-related purchase patterns without equating primary sales with consumer demand.
- Evaluate claims against policy and supply evidence; distinguish suspicious cases from proven overpayments.
- Keep historical loss, current exposure, and estimated annual recoverable benefit separate.
- Avoid double counting across expiry exposure, returns, schemes, and claims.
- Record each result's evidence, owner, limitations, and follow-up question.

Next document: trade terms and returns policy, to establish the exact rules before testing records.
