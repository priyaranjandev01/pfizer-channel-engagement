# Discovery

## Current app revision and presentation practice

- [Current end-to-end walkthrough, eight-screen validation and 10–15 minute presentation rehearsal](end-to-end-walkthrough.md)

This guide describes the implemented code as of 27 November 2026 and separates
technical checks from the user-led UI acceptance walkthrough still to complete.

This step precedes business-data cleaning and reconciliation.

## Claims implementation acceptance baseline

- [Frozen scope, eight acceptance cases and repeatable UI checklist](claims-validation-checklist.md)
- [Latest acceptance results and source CSV hashes](claims-validation-results.json)
- [Runnable API acceptance check](../backend/validate_claims.py)

Validated on 25 November 2026. Client evidence gaps remain distinct from software
failures; screening does not authorize or issue credits.

## Stage 1: CSV master-data review

- [Readable profile and data dictionary](master_profile.md)
- [Runnable Python script](profile_masters.py)
- [Full machine-readable results, source hashes and relationship checks](master_profile.json)
- [Row-level missing-value and quality-check events](master_profile_issues.csv)

Run from the repository root: `python discovery/profile_masters.py`.
Python standard library only; no installation, API key or local model. Sources are unchanged.
This stage profiles the three masters only; transaction cleaning and business calculations follow later.

## Stage 2a: primary-sales profile

- [Readable primary-sales profile](primary_sales_profile.md)
- [Runnable Python script](profile_primary_sales.py)
- [Full diagnostics and split-line examples](primary_sales_profile.json)
- [Row-level duplicate, identifier and order-grain review events](primary_sales_profile_issues.csv)

Run: `python discovery/profile_primary_sales.py`. Standard library only; imports helpers
from `profile_masters.py` in the same folder. Original CSVs remain unchanged.
The exact-dedup view is provisional; order grouping and the fill-rate denominator require
review before cleaning or financial conclusions.

## Stage 2b: split-pattern inspection and proposed cleaning

- [Proposed rules, counts and real source-row examples](sales_split_cleaning_rules.md)
- [Runnable inspection script](inspect_sales_splits.py)
- [Multi-row groups for review](sales_split_review.csv)
- [All candidate groups and duplicate mappings](sales_split_inspection.json)

Run: `python discovery/inspect_sales_splits.py`. This documents candidate rules; it does
not apply cleaning or establish final fill-rate definitions. Preserve both helper scripts
in the same folder. The report distinguishes order quantities from paid/free supply lines.

## Stage 2c: C&F stock snapshots

- [Readable snapshot profile](stock_snapshot_profile.md)
- [Runnable Python script](profile_stock_snapshots.py)
- [Full results and source hashes](stock_snapshot_profile.json)
- [Row-level quality checks](stock_snapshot_issues.csv)
- [Date/C&F/SKU group diagnostics](stock_snapshot_groups.csv)

Run: `python discovery/profile_stock_snapshots.py`. Sources unchanged; no model or network.
Repeated batch-grain rows and outward-volume semantics require review before using
provisional inventory sums for stock-cover, valuation or transfer decisions.

## Stage 2d: claims register

- [Readable claims profile and verification caveats](expiry_claims_profile.md)
- [Runnable Python script](profile_expiry_claims.py)
- [Full diagnostics, repeat-credit candidates and source hashes](expiry_claims_profile.json)
- [Row-level verification and quality signals](expiry_claims_issues.csv)

Run: `python discovery/profile_expiry_claims.py`. Default pending-aging date: 30 September 2026.
Inputs unchanged; standard library only. Candidate repeats, window signals and unmatched
references are not final approval/rejection decisions or proven recoverable losses.

## Stage 2e: representative claim review and alias refinement

- [Twelve-case evidence review](claim_casebook.md)
- [Runnable case-review script](review_claim_cases.py)
- [Full case evidence, source rows and identifier audit](claim_casebook.json)

Run `python discovery/profile_expiry_claims.py` followed by `python discovery/review_claim_cases.py`.
The casebook tests reference-backed SKU/invoice punctuation rules. Read it before interpreting
the first-pass unmatched-identifier and mismatch counts. These selected examples are not
a random sample, final approval decisions or the pilot's manually agreed accuracy check set.

## Stage 2f: claim-email mailbox

- [Readable mailbox profile and per-message review](claim_emails_profile.md)
- [Runnable Python script](profile_claim_emails.py)
- [Full message and token evidence](claim_emails_profile.json)
- [Review events by message and source row](claim_emails_issues.csv)

Run: `python discovery/profile_claim_emails.py`. Standard library only, no hosted or local model.
The category/token checks are transparent heuristics, not complete multilingual extraction,
verified sender authentication, live claim status or approval decisions.
All seven source CSVs have now had an initial profile; cleaning and QBR reconciliation remain.

## Stage 3: traceable cleaned views and recalculated claims

- [Applied rules, provisional choices and recomputed counts](cleaning_rules_and_results.md)
- [Build the cleaned views](build_cleaned_views.py)
- [Verify hashes, row preservation and reversible changes](verify_cleaned_views.py)
- [Output manifest and assumptions](cleaned/manifest.json)
- [Field-by-field change log](cleaned/change_log.csv)
- [Recomputed claim signals with original row references](cleaned/claims_recheck_issues.csv)

```powershell
python discovery/build_cleaned_views.py
python discovery/verify_cleaned_views.py
```

The seven cleaned copies in `cleaned/` preserve every original row. Provenance and duplicate
flags separate source retention from provisional analysis inclusion. Order and stock group
views are candidates; unresolved stock grain and claim evidence are not silently resolved.
Use the recomputed claims basis for normalized identifiers; first-pass profiles remain for audit.
QBR reconciliation, charts and final money estimates are still outstanding.

## Stage 4: small business baseline and three charts

- [Baseline, metric definitions and QBR differences](business_baseline.md)
- [One runnable Python script](business_baseline.py)
- [Quarterly calculations](baseline_quarterly.csv)
- [QBR comparison](baseline_qbr_comparison.csv)
- [Regional fill-rate calculations](baseline_regional_fill.csv)
- [Source-row membership and full calculation outputs](business_baseline.json)

```powershell
python discovery/business_baseline.py
```

Calculations use the standard library; PNG charts use the existing Pillow package. No new
dependencies were installed. Three images are embedded in the report. This is a baseline,
not a dashboard or savings estimate. Inventory valuation remains deferred; fill rate and
claim timing retain their stated assumptions. Unreconciled QBR differences are preserved.

## FEFO investigation

- [Evidence screen and limitations](fefo_check.md)
- [Runnable script](check_fefo.py)
- [All stronger candidate pairs](fefo_signal_pairs.csv)
- [Full evidence and excluded repeated-grain pairs](fefo_check.json)

Run: `python discovery/check_fefo.py`. This tests monthly April–September 2026 signals,
not proven contractual breaches. FIFO cannot be assessed without receipt history.
FEFO candidates require earlier-expiry stock in both adjacent snapshots, a positive
remainder scenario, unambiguous earlier-batch grain and conservative shelf-life eligibility.
Picking/hold/transfer/exception evidence is still required before confirming a breach.

## Ranked financial opportunities

- [Working priority list, financial scenarios and owners](ranked_opportunities.md)
- [Runnable calculation script](rank_opportunities.py)
- [Exact amounts, assumptions and source rows](ranked_opportunities.json)
- [Payment-review signals, not confirmed recoveries](opportunity_claim_review_ledger.csv)

Run: `python discovery/rank_opportunities.py`. Rankings combine exposure, evidence and
actionability; they are not a proven ranking of net profit. Historical amounts, future
scenarios, contribution upside and cash timing remain separate. Do not add overlapping
headlines into a total savings promise.

## Proposed solution architecture

- [One shared graph, three decision routes, implementation sequence and acceptance checks](solution-architecture-plan.md)

Planning only: no application code has been changed by this architecture note.

- [Complete end-to-end walkthrough: current code, proposed nodes/state, rules, LLM role and data provenance](end-to-end-walkthrough.md)

## Company document notes

- [Company and channel overview: findings and CSV analysis reminders](01-company-overview-notes.md)
- [Trade policy: complete rule register and claim-verification cautions](02-trade-policy-notes.md)
- [C&F agreement and SOP: operations, controls and investigation notes](03-cnf-agreement-notes.md)
- [Stakeholder interviews: beliefs, users and evidence questions](04-stakeholder-interview-notes.md)
- [Inbox export: dated evidence leads and CSV checks](05-inbox-export-notes.md)
- [QBR finance and MIS: benchmarks, accounting cautions and reconciliation plan](06-qbr-finance-and-mis-notes.md)

## Completed draft documents

- [1 October voice note](voice-notes/AUD-20261001-WA0004.md)
- [3 October voice note](voice-notes/AUD-20261003-WA0011.md)
- [13 October voice note](voice-notes/AUD-20261013-WA0003.md)
- [14 October voice note](voice-notes/AUD-20261014-WA0007.md)
- [7 October call recording](voice-notes/CALL_REC_8662xxxx_20261007.md)
- [30 September call recording](voice-notes/CALL_REC_9935xxxx_20260930.md)

All six have original-language recognition and English translation. Several regional-language
transcripts omit speech or contain garbled words; the documents identify specific cautions.
These files are useful review drafts, not completed audio verification. The English-language
recording is substantially more readable. All passages with numbers still require audio review.

Additional hosted recognition passes were attempted. Glossary-assisted output introduced
unsupported glossary words, and alternate transcription did not resolve the problems. Those
responses are retained in JSON with exclusion labels; readable Markdown uses the first pass.

## Hosted processing

The script uploads the six original OGG/M4A recordings directly to Groq's hosted
`whisper-large-v3` model: once for original-language transcription and once for
English translation. No local speech model, audio conversion, or extra packages are required.

1. Add `GROQ_API_KEY=your_key` to `.env` in the repository root. That file is ignored by Git.
2. From the repository root run `python -u discovery/transcribe_groq.py`.
3. Read the six Markdown documents under `discovery/voice-notes/`.

Matching JSON files preserve provider responses and recognition metadata. Each completed
API call is saved, allowing a rerun to resume without repeating successful requests.
Original audio files are unchanged. No credentials are stored in the results.

## Review standard

Outputs are machine-generated drafts. Review unusual passages, names, dates, codes, and
quantities against the recordings before citing them. Recognition scores are review aids,
not a guarantee of accuracy. Speaker statements must later be checked against company
records and policy; do not silently correct them using those records.

API reference: https://console.groq.com/docs/speech-to-text
