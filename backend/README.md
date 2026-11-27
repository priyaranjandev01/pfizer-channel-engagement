# Sankalp backend

The original optional FastAPI/LangGraph starter has been relocated here from `starter/`.
The React app is now in `../frontend/`. The existing public/ page remains as the legacy
starter smoke test; it is not the new product UI.

## Backend: controller, evidence, rules, forms and hosted email extraction

`POST /api/workflows/review` validates a typed request and routes it through the
LangGraph controller in `agent/graph.py`. Select `claims`, `batch`, `stock` or `schemes` as
the mode. Input kinds are `form` (nonempty `fields`), `record` (`record_id`), and
claims-only `email` (`email_text`). Supply only the selected input kind's payload.
Claims form fields are validated by ClaimForm and remain unverified assertions.

## Stock & Allocation

Send the following to `POST /api/workflows/review`:

```json
{"mode":"stock","input_kind":"form","fields":{"snapshot_date":null,"excess_cover_months":"2","near_expiry_days":180}}
```

The path is `accept_request -> review_stock -> format_response -> END`.
`get_stock_allocation` lazily loads manifest/hash-validated `cnf_stock_snapshot.csv`
and reuses `batch_master.csv` and `sku_master.csv`. `null` selects the latest available
snapshot; an unavailable date returns 404 with available dates. No model runs.
All counts and exposure are as of the selected snapshot, not today's inventory.

Stockout means an explicit, usable zero quantity. Missing SKU/location coverage stays
missing. Repeated batch quantities, blank/batch mixtures and invalid quantities block
group totals and quantified scenarios. The rolling monthly outward value is used once
per location/SKU; it is a provisional planning proxy, not an allocated forecast.
High cover means usable stock divided by positive outward exceeds the selected
threshold (default two months). Expiry exposure uses positive observed batch rows and
master dates; usable quantities are valued at master PTS. Uncertain row quantities
remain visible but are excluded from valued totals. PTS exposure is not a loss estimate.

CDC scenarios allocate the same SKU in expiry order, retain two months of outward at
each donor, and cap each recipient's total proposed receipts at 1.2 months of outward.
Quantities are whole packs and cannot reuse donor stock. Only batches with at least
60 days and 60% shelf life at snapshot +14 days qualify; this is a planning check,
not confirmation of shelf life at actual onward dispatch. Outward-based limits need
replacement with actual allocated volumes before operational use.

SC-AGR-CF-003 Schedule 2 prohibits direct C&F-to-C&F movement. Every proposal routes
via CDC, needs an RDM request and Head of Supply Chain approval. The 14-day assumption
covers return to CDC only; onward transit, holds, physical stock, demand and freight
remain unresolved. Each scenario carries source rows, arithmetic and policy references.
Nothing is executed and no savings are asserted.

Latest supplied snapshot (2026-09-30): 58 explicit stockout SKU/location groups,
73 high-cover proxy groups, 51 unresolved quantity groups and zero positive stock
inside the default 180-day window. Increase to 365 days to inspect longer-term exposure.
`tests/test_stock.py` covers ambiguity, missing coverage, valuation, shelf boundaries,
allocation conservation, API validation and actual-data results.

## Batch Intelligence

Send `{"mode":"batch","input_kind":"record","record_id":"A2530386"}` to
the same workflow endpoint. The path is accept_request -> retrieve_batch_evidence
-> format_response -> END. The reusable get_batch_intelligence tool reads the same
manifest-validated evidence store and existing batch master lookup; no model runs.

The response includes master/SKU records, all exact-batch primary-sales and claim
rows, stockist master references, dataset coverage/hashes, warnings and raw/included
row counts. Histories are ordered by recorded date and original source row. Raw
repeat rows stay present with exclusion flags; no supply-minus-claims stock balance
or duplicate-credit conclusion is calculated. An unambiguous master returns
batch_found; missing/conflicting identity with available history returns
batch_needs_review; no records anywhere returns batch_not_found (HTTP 404).
Batch input supports exact record IDs only, with trim/case normalization and no O/0
correction. Scheme forms are implemented as described below.

Example JSON body:

```json
{"mode":"claims","input_kind":"record","record_id":"CLM-2605-04488"}
```

Existing-claim flow: START -> accept_request -> retrieve_claim_evidence ->
screen_claim -> format_response -> END. A record request returns HTTP 200 with
`status: needs_information` or `potential_conflict`, the matching claim rows,
batch/SKU/stockist masters, referenced invoice rows, same-identity supply candidates,
related claim/credit records and Python checks. Each check includes its outcome,
policy reference, source rows, calculations and applicable assumptions.
Multiple provisionally included rows for the same claim ID return
`needs_information` without choosing a row. A claim absent from the extract returns
HTTP 404; this does not prove it never existed outside the supplied data.

Each evidence record contains the original CSV filename and logical record number
(header is row 1), normalized values, duplicate mappings and the provisional
analysis-inclusion flag. Raw exact duplicate rows remain visible. Related claims
include both earlier and later dates; no duplicate-payment conclusion is made.
Calculated supply totals and PTS reconstructions are separate from source records;
no synthetic transactions or credits are written.

`agent/rules.py` implements claim-window boundaries, invoice identity/chronology,
stockist/batch/expiry identity, observed paid-plus-free quantity, prior-claim search,
case-master PTS valuation and the required-document evidence gap. Quantities are
positive whole packs; money uses Decimal. Future invoices, raw exact repeats and
wrong-identity supply cannot increase observed prior supply. Ambiguous normalized
duplicates or invalid supply values require review. The earlier-claim search uses
stockist and batch across C&Fs/SKUs; it is not a duplicate-payment verdict.

Claim-date-as-receipt, incomplete invoice coverage and case-master rather than
historical PTS remain explicit assumptions. Expiry day is a review case because
both written windows include it. A missing invoice after 1 April 2025 asks for
batch-ledger evidence plus written Area Manager approval; remarks are not approval.
Earlier missing-invoice claims require dated-policy clarification. LBE membership
and unconfirmed claim-type aliases are not inferred. The required documents and
physical/Finance verification are not established by the CSV, so even passing
record screens cannot produce an approved or fully eligible result.

Known example CLM-2605-04488: 272 packs, case-master PTS INR 98.7, reconstructed
claim value INR 26,846.40, 19 days before master expiry. Returns needs_information:
missing invoice, an earlier claim and documentary checks require review.

`agent/evidence.py` loads five cleaned CSVs once per process, validates their SHA-256
hashes against manifest.json and builds code-based indexes. It reads
`../discovery/cleaned` by default; a deployment must include that bundle or set
`SANKALP_DATA_DIR` to its packaged location. Missing/invalid bundles return HTTP 503.
Responses include dataset hashes and observed date ranges, not a promise of complete
ledger coverage. Restart the process after replacing the static bundle.

Scheme record inputs and stock record inputs return HTTP 501 and `status: not_implemented`.
Stock form requests are implemented as described below.
Invalid request shapes return HTTP 422. Forms and existing-record review make zero
model calls; email extraction uses the configured hosted model. Final credit approval and client-system writes are
outside the pilot. Receipt-based settlement SLA/working-day checks are not implemented.

The original `/api/ask` remains a separate legacy model/tool demo. React Claims Auditor
now calls the new controller for form and original-record review. Test locally with `python -m pytest tests -q`;
controller tests require no provider key or hosted model calls.

## Structured claim form

The same endpoint also accepts one structured claim line:

```json
{
  "mode": "claims",
  "input_kind": "form",
  "fields": {
    "stockist_code": "STK0025",
    "cnf_code": "CF-N01",
    "sku_code": "PFL1401",
    "batch_no": "F2440122",
    "claim_date": "2026-05-12",
    "claim_type": "Near expiry",
    "qty_claimed": 272,
    "quantity_unit": "packs",
    "expiry_date_as_claimed": "2026-05-31",
    "original_invoice_ref": "",
    "claim_value_inr": "26846.40"
  }
}
```

This example re-enters supplied case values as assertions; it does not register a
new claim. Required: stockist/C&F/SKU/batch codes, ISO claim date, supported claim
type and positive integer pack quantity (a JSON number, not a string or boolean).
Optional: claim_no, expiry_date_as_claimed, original_invoice_ref and claim_value_inr.
Dates must use YYYY-MM-DD; amount is nonnegative, finite and at most two decimal
places (prefer a decimal string). Blank optional invoice, expiry and amount values
remain unknown. No pack/strip conversion or inferred identifier aliases are applied.
Only whitespace trimming and uppercasing are applied to identifier fields.

Unknown fields such as status, approve, source_row or stockist_name return HTTP 422.
The form supports one line; multi-line extraction is not implemented in this slice.
Stockist display names are not resolved to identities automatically.

Execution uses the existing retrieve_claim_evidence -> screen_claim path and the
same Python rules as register review. submitted_claim contains the asserted values;
evidence contains only source CSV rows. Rule references distinguish source_kind:
user_form (input_reference: fields, no fabricated CSV filename/row) from source_kind:
csv (original filename/row). Optional claimed expiry/amount are never silently
backfilled from the master; independently derived results remain labelled.

When claim_no already exists, its register entries appear in claim_number_records
and the result requests status/resubmission review. The submitted fields are not
overwritten by that record, and matching same-number credit history is not hidden.
No claim ID is reserved, no request is saved and no credit is created. Missing
invoices or unknown batches return review findings, not automatic rejection.

React Claims Auditor now submits this endpoint and displays returned checks, source
records, assumptions, field errors and backend failures. Saved examples only prefill
the form; no static verdict is substituted. See ../frontend/README.md for end-to-end
run instructions and manual validation scenarios. Overview now reuses shared backend tools (see below). Missing-evidence document requests remain on hold.

## Hosted email extraction (OpenRouter)

Set OPENROUTER_API_KEY in the ignored root .env or backend environment, never browser
configuration. EXTRACTION_MODEL defaults to openai/gpt-4o-mini. Restart the backend
after changing secrets/model settings. Groq is not used by this email pipeline.
Provider details: https://openrouter.ai/docs/guides/features/structured-outputs

POST /api/workflows/review with mode: claims, input_kind: email and email_text.
The graph follows accept_request -> extract_email -> format_response -> END.
Extraction returns reviewable candidates, not policy decisions. Successful output
has status: extraction_ready and email_extraction containing:

- Request type (new_claim, status_enquiry, resubmission, other or unclear) with literal evidence.
- Up to 20 lines with literal field text and exact source quotes; unknowns remain null.
- Prepared drafts, missing required fields, date/unit issues and repeated-line flags.
- Provider/model, attempted model-call count and token usage when reported.

The hosted model receives only the submitted email and extraction schema/instructions,
not CSV ledgers, secrets in prompts, tools or policy-decision authority. JSON object
mode is followed by local Pydantic validation and exact quote grounding; it is not
a claim that provider JSON mode guarantees schema adherence or semantic correctness.
Line-specific quantity/batch/unit/expiry/invoice quotes must belong to that line's
quoted block. Unknown dates, names, codes and units are not inferred. Month-only
expiry and ambiguous numeric dates require confirmation; no received-date-to-claim-date
substitution or strip-to-pack conversion. Missing-invoice markers are not invoice IDs.

At most two SDK invocations: one normal call plus one retry for invalid schema or
grounding. SDK automatic retries are disabled; timeout is 30s per attempt. Network,
authentication or configuration failures return extraction_unavailable (HTTP 503).
After two invalid outputs, independently grounded fields may be retained as an
explicitly partial draft. Unrecoverable structure or quotations return
extraction_invalid (HTTP 502), without an ungrounded draft.
Provider exceptions are sanitized. Tokens aggregate successful reported responses;
unreported usage is null. No monetary cost estimate is invented.

React Mailbox displays quoted candidates and asks the reviewer to confirm request
type, complete each line, confirm pack interpretation and acknowledge the draft.
Audit confirmed line then sends a separate form request through the existing Python
rules. Its values remain user_form assertions, not fabricated CSV rows. A checkbox
confirms the draft only; documents and Finance approval remain external.
Status/resubmission uses an explicit existing-claim lookup before any new-claim action;
the displayed status is from a static extract. Other/unclear messages receive clarification.
When the claim number is absent, `input_kind: "claim_search"` accepts `fields` with
`batch_no` and either `original_invoice_ref` or `stockist_code`. Invoice matching
uses the recorded billing identity; names and quantities never select a stockist.
The response returns candidate claim rows, match reasons and original CSV evidence.
The reviewer explicitly selects a candidate for the existing-record checks. This
local search makes zero model calls and needs no claim date, category or unit conversion.
Missing audit fields remain relevant only when preparing a new-claim audit.

For invoice INV/N02/2506/039882 and batch D2500228, primary_sales.csv record 44141
identifies STK0043 / CF-N02 / PFL1002. No corresponding claim appears in the supplied
register, whose latest claim date is 2026-09-30. Request the previous claim number
or an updated register; absence from this extract does not prove no submission exists.
No claim, credit or external email is created. Repeated lines are retained for review,
not silently deduplicated, merged, or automatically treated as separate entitlements.

Tests use fake models and no keys. Live provider smoke tests used synthetic emails.
The email graph now runs `accept_request -> extract_email -> lookup_email_references
-> format_response`. The controller invokes allowlisted `lookup_batch`,
`lookup_invoice` and `find_existing_claims` tools in agent/claim_tools.py using
validated literal references. Each tool uses the manifest-checked discovery copies,
preserves original CSV row references and returns missing/ambiguous evidence explicitly.
There is no autonomous LLM tool loop on this route: CSV results stay local, with
at most three read-only lookups per line. Legacy /api/ask tools remain separate.

After one validation retry, a structurally valid, exactly quoted line can retain
independently grounded fields while dropping invalid fields. The response sets
`email_extraction.partial` and names each omitted field. Invalid JSON, unknown schema
keys or ungrounded line/intent envelopes still fail closed. The UI displays the
lookups separately from the user-confirmed claim form; results never fill missing
assertions or approve a claim. Edited draft references do not refresh extraction-time
lookups; rerun extraction or use the explicit history lookup as appropriate.
Expiry month text such as Oct-26 is compared with the batch master's month, without
inventing a claimed day. Box/strip conversion and claim dates still require confirmation.
Status/resubmission emails containing an exact claim number use `lookup_claim_status`
automatically. If the model returns no product lines for a status request, literal
CLM-YYYY-NNNNN references are recovered locally from the email. Recorded status,
claim date and credit-note evidence are shown without running a policy audit.
Missing or ambiguous records remain explicit; sender assertions do not set status.
An email may contain up to 20 request items. Each item has its own request_type and
literal intent evidence; the email uses mixed when types differ. New claims retain
their individual supported categories (near expiry, expired, transit breakage, short
supply). Status/resubmission IDs are split into individual lookups; other questions
are retained for team response, without an invented claim audit or automated answer.
React stores request type, confirmation and results per item. Changing one item does
not reset other items. One hosted extraction handles the email; local tools operate
independently per item. A bad field can be omitted while other grounded rows survive.
Quotation formatting can be aligned to exact source text only when a unique source
row contains both literal batch and invoice anchors (or an exact status ID anchors
its line). Field values are never changed, and ambiguous anchors remain invalid.
When batch is known but invoice/stockist code is absent, the Mailbox supplies an
unverified `sender_name` hint for a local exact-name stockist search. It is never
included in the hosted extraction prompt. `find_claims_by_stockist_name` returns
all matching stockist codes/cities and each one's batch claims, including zero-match
groups. Names are whitespace/case normalized only, with no fuzzy matching. React
requires an explicit stockist selection before a candidate Review action. Name
matches never fill an asserted stockist code, authenticate a sender or authorize credit.

The live send of supplied records EML-013/EML-017 was rejected by automatic approval
review, so those source emails were not sent by that call. Synthetic repeated-line and
instruction-like examples verified the corresponding behavior instead.

From this directory, with dependencies available:

```powershell
python -m pip install -r requirements.txt uvicorn pytest httpx
python -m pytest -q
python -m uvicorn app:app --reload --port 8000
```

Dependency pins and provider selection come from the supplied starter and require
validation before the backend implementation slice. Do not copy provider keys into frontend.
Policy rules and remaining workflow paths will be implemented here in small slices.

## Scheme Review

`GET /api/schemes/catalog` returns the 18 literal Annexure B entries and validated
SKU/stockist choices. `agent/scheme_register.py` records the PDF hash and printed
page references; it is a policy transcription, not generated transaction data.
The registry does not infer missing or future circulars.

Submit a proposed order to the shared controller:

```json
{"mode":"schemes","input_kind":"form","fields":{"scheme_code":"QS-FY27Q2-A","stockist_code":"STK0025","sku_code":"PFL1001","invoice_date":"2026-09-24","paid_packs":2000,"proposed_free_packs":400}}
```

Path: `accept_request -> review_scheme -> format_response -> END`. The reusable
`review_scheme` tool retrieves validated primary sales and masters, then calls plain
Python `review_scheme_order`. Zero LLM calls. Proposed values remain user assertions.

Checks cover registered code, unique stockist identity, eligible SKU, inclusive
quarter-specific invoice window, minimum purchase, conditional free quantity, stockist
stock confirmation, and approvals/quarterly cap evidence. No order is registered.

The prior three months are provisionally three complete calendar months before the
invoice month. Same-stockist/SKU invoiced quantities are summed across billing C&Fs.
The 1.5 × monthly average equals three-month sum / 2, without premature rounding.
Both paid-only and paid-plus-free histories are shown. Below both thresholds is a
conditional conflict; meeting both passes the arithmetic check; between them requires
clarification. Missing months are unknown, never verified zero. Incomplete coverage,
invalid dates/quantities or flagged repeat exclusions prevent a settled minimum.
Even a passed arithmetic screen depends on history completeness and the date/basis
interpretation. Original raw rows and flags remain inspectable.

Free quantity uses the registered 10+1 / 10+2 ratio, only conditionally. Non-multiples
of ten require clarification on proportional versus complete-block treatment and
rounding, even when the proportional number happens to be integral. Ineligible code,
SKU, date, ambiguous master identity or definite minimum conflict prevents an
entitlement result. An optional proposed free quantity is compared against the
conditional ratio result. Missing minimum evidence keeps the ratio conditional.

The 2.5-month norm needs actual stockist stock, secondary sales and RSM confirmation.
Sales, Commercial Finance and NSM approval, plus CFO approval above the 3% quarterly
portfolio cap, cannot be inferred from this order or a registered circular. These
remain needs-review checks. The overall assessment never becomes automatic approval.

Validation: `python -m pytest tests -q`; tests/test_schemes.py covers date boundaries,
tiers, unknown codes, policy hash, both history bases, missing/invalid history, rounding,
strict input validation, catalog, source provenance and zero-model graph routing.

## Connected overview

`GET /api/overview` invokes the reusable, read-only `get_overview` tool. It calls
`get_stock_allocation` with default options, reuses `claim_register_summary` from
the validated evidence store, and reads `scheme_catalog`. No model, separate static
report, rerun of discovery scripts or approval workflow runs for this dashboard.

Stock summary, location counts, expiry exposure, assumptions and original evidence
are exactly the same as the default Stock & Allocation result. Snapshot date, cover
trigger and expiry window travel with the result. Claims count provisionally included
register entries by recorded status, retain source row lists and manifest hashes, and
show repeat exclusions/ambiguous IDs. Recorded status is not a policy audit result.
Pending age uses the latest recorded claim date as its cutoff and claim_date as the
unverified receipt proxy; unknown ages stay separate. The table is capped at 25 oldest
pending entries after all-entry counts. There is no monetary recovery estimate.

Scheme entries/windows come from the exact same register as Scheme Review, compared
with the labelled stock snapshot date. A registered window is not approval of an order
and does not establish which schemes are available today. Stock and claim cutoffs are
labelled separately, rather than implying synchronized live ERP state. Missing or
invalid shared evidence produces HTTP 503, with no static fallback.

`tests/test_overview.py` checks exact stock/evidence/hash equality, scheme catalog
consistency, claim/status lookup agreement, 30-day age boundaries, unknown dates,
repeat exclusions, detached records and unavailable evidence.

Overview also includes return_rate: quarterly logged near-expiry/expired claim value
/ paid primary sales value at case-master PTS. quarterly_return_rates in rules.py
reuses pts_valuation for the numerator. Both amounts use the assignment's master-PTS
convention; free packs are excluded from paid sales. Recorded status is not filtered
to imply settlement. Unknown valuations/dates suppress rates; quarters retain original
claim/sales row references and manifest hashes. Claim-date and invoice-date cohorts
are distinct, and the measure is neither a loss rate nor current stock exposure.

Claim register summaries expose pending_valuation and over_30_valuation using
claim_value_summary, which reuses pts_valuation for every entry. They retain valued
entry counts, unvalued source rows, per-row calculations and master references. An
all-unvalued set has no value; an empty set is zero. No payable/recovery inference
is made. Monetary overview cards reuse these and the existing return-rate/stock
amounts, without new browser-side business calculations.

The overview expiry-prevention opportunity is a backend sensitivity scenario on the
shared Apr–Sep 2026 logged NE/expired master-PTS baseline (FY27Q1 + FY27Q2).
It multiplies six-month exposure by 2, then by a selected 10–20% assumption. The
slider chooses among backend-calculated percentages, with no model calls. Missing
periods, claim values or date coverage suppress the estimate. Gross exposure
reduction is not net profit or confirmed savings; costs, seasonality, actual
preventability and intervention outcomes still require validation. Source quarter
row memberships, formula and manifest hashes remain inspectable.

## Savings & Opportunities workspace

GET /api/savings invokes get_savings_opportunities against the validated evidence
store. The expiry scenario moved from the overview response into this endpoint.
Credit review groups included Credited records by stockist/batch/SKU/whole quantity
with distinct claim and credit references, provisionally retaining the earliest credit.
Candidate amounts use recorded later credit values, not claim reconstruction. Missing
credit dates/values suppress affected groups; goods identity, legitimate partial returns
and reversals require Finance review. This reproduces the earlier 61-record review
pool without loading static discovery reports. No recovery verdict is made.

Scheme efficiency uses the same quarterly sales/PTS basis as the return-rate tool,
plus FY26 QS-coded free quantities valued at unique master PTS. Missing coverage or
valuation suppresses scenarios. A 0.25–0.50 percentage-point reduction assumes fixed
sales and no lost contribution; true economics and approvals remain unverified.
Other opportunities expose methods/evidence gaps, not invented money. Estimated,
validated and realised stages have no persistence or automatic promotion. No total
combines different periods or overlapping benefits. Tests are in tests/test_savings.py.

## Thin hosted chat

POST /api/chat accepts message (up to 4000 chars), optional history (up to eight
user/assistant messages, 24k chars total) and hosted_processing_consent: true.
No client system/tool messages are accepted. OpenRouter uses CHAT_MODEL, falling
back to MODEL or openai/gpt-4o-mini, with timeout 30s, max_tokens 1800 and no SDK
retries. Secrets stay in the existing root/backend .env configuration.

LangGraph path: accept_chat -> model -> tools -> model ... -> respond -> END.
Limits: four model calls, six total tools, three tools per batch. Last model call
closes tool choice. Tool names/arguments are allowlisted and Pydantic-validated;
identifier arguments must occur in the conversation or successful checked evidence.
Failed guesses cannot authorize their own retries. Proposed scheme dates/quantities
must be explicit user assertions. There are no write/approval/file/query tools.
Existing tools own stock, savings, scheme and status calculations. review_existing_claim
is a wrapper around the unchanged record-ID workflow; get_registered_schemes reads
the same catalog. New claim form audits are left to human-confirmed workflow entry.

Every tool call returns a Tn reference, exact arguments and full evidence to the
local UI. Only bounded, labelled projections go to the model. Private contact fields,
remarks and email bodies are removed from model-bound records; sampled lists name
their omitted count. Large results are further shortened, never silently presented
as complete. Provider output must cite current-turn Tn references; invalid citations
are replaced by a request to inspect evidence. A tool-free reply cannot establish
ledger facts. This is still model-generated explanation: the source tool result is
authoritative, and no model assertion creates a financial or policy decision.

Responses expose ready/needs_clarification/limit_reached/unavailable, answer, tool
traces, call counts and token usage. Provider failure is HTTP 503, sanitizes exception
details and retains any completed tool evidence. All tests use fake chat models;
synthetic hosted smoke testing verified live tool calling. A real status check for
CLM-2608-02345 was sent only after explicit user approval and returned Pending.

The automatic approval review initially rejected that real-data smoke test because
it exported an internal claim identifier/status to OpenRouter without specific
permission. It was not sent by the rejected action. The user then explicitly
approved that one test; the UI/API now also require hosted-processing consent.
No additional internal-data provider tests should be assumed authorized from it.

Chat responses now expose per-model-call requested and returned model IDs (when
reported), status, token usage and requested tool names. The eye/View calls button
beside the call counts opens these details plus exact executed tool arguments and
results. No provider credentials or exception details are included. Older responses
without model metadata explicitly say it was not reported; no model ID is guessed.

Chat citation presentation accepts case/spacing and grouped Tn references without
inventing IDs. A completed status-only lookup with missing/invalid model citations
or empty model prose now renders the authoritative register facts directly with the
actual Tn reference. This avoids asking the user to repeat a successful lookup.
Unknown and ambiguous records stay explicit; failed lookups never generate a status.
Unsupported model prose is replaced, not retroactively endorsed by an added citation.
No extra provider call is needed. Other uncited tool explanations keep the existing guard.

Uncited/invalidly cited or empty model prose now falls back to a source-backed
summary for all existing read-only tool types, including claim audits, schemes,
batch/invoice history, stock, overview and savings. Audit summaries render the
existing Python messages, outcomes, valuation and next owner without recalculating
policy. Successful lookups no longer require the user to repeat their question.
Mixed requests preserve separate Tn references; failed/ambiguous tools remain
explicit. Unsupported model prose is discarded rather than endorsed by attaching
a citation. No additional model call or external test is needed for this fallback.
