# Instructions for the coding agent

Read this file before every task. Keep it short and keep it true.

## What we are building
Sankalp supports Finance claim review, Supply Chain batch/availability investigations,
and Sales scheme review using source-backed evidence. React Claims Auditor in
../frontend calls the backend for forms/original-record review; Mailbox now adds hosted
OpenRouter extraction and human-confirmed line audits. Batch Intelligence reads the
validated backend masters, full batch supply and claim history through the shared
controller/tool. Stock & Allocation now uses dated inventory, batch/SKU masters and
Python rules. Scheme Review uses registered circulars and observed purchase history.
Overview GET /api/overview now reuses the stock tool, claim-register summary and
scheme catalog. No separate snapshot figures or approval decisions are aggregated.

## Architecture
One product LangGraph controller validates and routes claims, stock and schemes.
Existing claim IDs and typed single-line claim forms retrieve evidence and run Python
screens; emails route to extract_email for quoted candidates and explicit human review.
Stock forms route through review_stock using get_stock_allocation; stock record inputs
and scheme record inputs return not_implemented (HTTP 501). Scheme forms use
review_scheme, with conditional minimum/entitlement results and explicit evidence gaps. Outputs need evidence or conflict review, never
automatic credit approval/rejection. The original tool loop is
retained separately for the legacy /api/ask demo. Python handles rules, ledger facts
and source evidence. See ../discovery/solution-architecture-plan.md.

## Rules
- Product facts come from agent/evidence.py reading the manifest-validated discovery/cleaned
  bundle (or SANKALP_DATA_DIR). Legacy tools read data/. The extraction model may quote
  literal unverified email values; Python validates source quotes and never promotes
  these into verified ledger facts or approval. No invented dates, quantities or IDs.
- Business rules (claim windows, quantity limits, thresholds) live in plain Python in
  `agent/rules.py`, each with a pytest test.
- One small change per task. Run `pytest -q` after each change. Do not touch files the task
  does not need.
- Do not add a database, a vector store, a new framework or a new folder without asking.
- The user approved React + Vite + TypeScript + Tailwind in ../frontend. public/ is legacy starter UI.
- Secrets live only in `.env` locally and in Vercel environment variables. Never commit them.

## How to run
pip install -r requirements.txt uvicorn pytest httpx
pytest -q
uvicorn app:app --reload

## Current task
Controller, existing-claim evidence and Python claim screens complete, with boundary
tests. Keep claim_date, incomplete supply and master-PTS assumptions explicit.
Structured single-line forms now reuse those screens. SubmittedClaim is not a CSV
record; preserve user_form vs csv provenance and never hide same-number existing
claims/credits. React Claims API wiring is complete, including errors and stale-result
clearing. Email extraction now uses OpenRouter, one call plus one bounded validation
retry, and mocked tests. Source emails require the applicable transmission authorization;
use synthetic content for provider smoke tests. Required documents/physical verification
remain evidence gaps; do not infer their approval from CSV status or remarks.

Scheme Review: agent/scheme_register.py transcribes the 18 Annexure B entries with
original PDF hash/page references; never extrapolate future codes. SchemeForm holds
unverified proposed packs/date. History uses the prior three complete calendar months
across C&Fs provisionally, with both paid and paid-plus-free bases. Missing months,
invalid quantities/dates, incomplete coverage and excluded repeats need review.
No invented zero-history or rounding rule. Conditional free packs require an eligible
SKU/date, unique master identity, no definite minimum conflict and multiples of ten.
Stockist stock norms, quarterly cap evidence and approvals remain explicit gaps.

Overview get_overview calls get_stock_allocation with the same defaults as the stock
workflow. Claim metrics count included register entries, not distinct/approved claims;
flagged repeat exclusions and ambiguous IDs stay explicit. Pending ages use the latest
recorded claim_date, not today or verified receipt. The oldest-pending table is limited
to 25 entries after full-register counts. Scheme windows are labelled against the stock
snapshot date, never called active today. Tests assert equality with workflow evidence.

Return-rate trend is backend-derived in quarterly_return_rates, reusing pts_valuation
for logged NE/expired claims and master PTS for paid primary denominator. Keep this
separate from inventory expiry exposure; never call logged claims confirmed losses.

Pending money uses claim_value_summary -> pts_valuation. Keep missing values explicit
and never present these overlapping master-PTS values as confirmed savings or losses.

Expiry savings opportunity is an explicitly illustrative sensitivity, not a forecast:
Apr–Sep 2026 shared claim valuations × 2 × 10–20%. Confirmed/net savings remain null;
never count overlapping expiry benefits separately for schemes, allocation and FEFO.

Savings moved to GET /api/savings and the seventh React route. Overview only links
to it. Reuse shared expiry valuations. Credit pool uses recorded credit values and
requires goods/reversal review; scheme sensitivity is PTS trade-spend reduction,
not profit. No combined/validated/realised amount or status is invented.

Ask Sankalp is an eighth React route, backed by POST /api/chat and agent/chat.py.
Its separate bounded LangGraph loop calls only existing read-only product tools
(plus wrappers for the existing claim-ID audit and scheme catalog). Python remains
authoritative. There are at most four model calls, six tools and three tools per
batch; no provider retries. Only explicit hosted_processing_consent allows a request.
Compact sanitized summaries go to OpenRouter; full local evidence stays inspectable.
Email extraction's local-lookup behaviour is unchanged. Never expose arbitrary file,
query, write, external-message or approval tools. Tests mock chat providers by default.
One synthetic batch lookup and one specifically user-approved CLM-2608-02345 status
lookup passed live hosted checks. No other internal-data live test was authorized.
