# Sankalp: end-to-end walkthrough

Original walkthrough checked on 21 November 2026, before backend implementation. Update on 23 November: Claims Auditor calls POST /api/workflows/review for forms and original-record audits. Mailbox now adds OpenRouter email extraction with validated literal quotations, missing fields, duplicates/unit review and token usage. A human confirms the extracted draft before a separate Python audit or existing-claim lookup. Five cleaned CSVs remain the ledger evidence source; email candidates/forms remain unverified assertions. Stock/scheme execution and documentary approval evidence remain pending. See ../backend/README.md and ../frontend/README.md for current behavior and validation. Section 1 below describes the earlier starter baseline; remaining sections describe the full design.

## 1. What runs today

React imports frontend/src/lib/snapshot.json. discovery/export_ui_snapshot.py creates that file from cleaned masters and precomputed discovery reports. Screen navigation, filters, batch lookup and evidence dialogs work in the browser. The claims page displays the selected casebook's recorded evidence; editing a form does not execute a new policy evaluation. Scheme requests explicitly stop before verification.

frontend/src/lib/api.ts contains a future API boundary and health helper; screens do not use a finished review API. The backend currently exposes the starter health and ask endpoints, serving its legacy public page separately. backend/agent/tools.py reads only backend/data/sku_master.csv and batch_master.csv. That is not the final seven-file runtime data layer.

Actual current graph in backend/agent/graph.py:

```mermaid
flowchart LR
    S([START]) --> M[Model]
    M -->|Tool call and trips below 4| T[Batch lookup tool]
    T --> M
    M -->|No tool call or cap reached| E([END])
```

Its State contains messages and trips. add_messages merges messages; trips is replaced by the latest count. This graph is a smoke-test skeleton, not the claim policy engine. A cap stops the loop, but the existing code does not yet provide a dedicated safe incomplete-tool-call response when that cap is reached. It will be replaced/refined in the first backend slice.

The existing llm.py is configured for OpenRouter and its default chat model. Groq was used for discovery audio transcription; that does not mean the new application chat/extraction model has been selected. No local model is needed. Five passing starter tests establish lookup and mocked API wiring, not final policy accuracy.

## 2. Data we have

Original case CSVs in data-pack/data:

- sku_master: 36 product rows. Product code, description, pack, therapy, shelf life, storage, scheduled flag, PTS and MRP.
- batch_master: 663 batch rows. Batch-to-product link, manufacture/expiry, site and production quantity. Production quantity is not current inventory.
- stockist_master: 156 customer rows. Stockist code/name, assigned C&F, location, appointment and recorded licence/GST references. Names are not unique; licence references do not prove current validity.
- primary_sales: 93,809 supplied source rows; 93,064 in the provisional raw-exact-dedup basis. Invoice/batch supply, ordered/paid/free packs, prices and schemes. No explicit order-line ID.
- cnf_stock_snapshot: 5,015 rows across 14 observation dates, six C&Fs and 36 SKUs. Quarterly through March 2026 and monthly thereafter. Includes zero-stock markers, repeated outward values and unresolved repeated batch grain.
- expiry_claims: 4,526 source rows; 4,503 provisional raw-exact-dedup records. Claim details, invoice reference, status, verifier and credit details. Claim_date is not confirmed as physical receipt date.
- claim_emails: 30 October messages. Sender display name, mailbox stockist hint, subject/body and receipt date. These are untrusted requests, not verified ledger facts.

Other inputs: six company PDFs, assignment guides and six audio recordings with hosted machine transcripts/translations. Some audio passages remain uncertain. Most transactions end 30 September 2026; mailbox dates run through 16 October. Any response about an October request must disclose that ledger/status coverage is older.

## 3. Original, cleaned, derived, synthetic and scenario are different

The entire supplied business case is fictional teaching material; it is not Pfizer production data. Within the assignment, original files are the source evidence.

Cleaned copies under discovery/cleaned retain all 104,235 source CSV rows, original row references, duplicate mappings and analysis-inclusion flags. Dates/numbers/codes are standardized; missing facts remain missing. change_log.csv and manifest.json make changes auditable. Raw exact repeats are excluded only from provisional dependent calculations. One additional normalized-equal sales candidate remains included. These are transformed source records, not invented transactions.

Derived outputs include candidate order groups, stock group diagnostics, claim flags, the 12-case evidence review, QBR comparison, FEFO signals and opportunity calculations. They inherit assumptions. They are not additional independent proof.

The React JSON repackages those records/calculations for UI preview. It does not create new invoices, batches, stockists or verified approvals. The original Lovable export has its own demo data/rules; the new frontend does not use that demo business dataset.

Synthetic material we used consists of controlled test fixtures and UI test inputs (for example an unknown batch and changed quantity), plus the starter's fake model responses. They are not mixed into the business CSVs. The 12 selected real-case records are neither synthetic claims nor a hand-agreed evaluation set.

The opportunity list's 10–20% returns reduction and 0.25–0.50 percentage-point scheme reduction are financial scenarios. They are assumptions applied to measured exposure, not synthetic transactions, promised savings or validated profit.

## 4. Proposed full application path

```mermaid
flowchart TD
    UI[React: selected workspace and request] --> API[FastAPI: validate request shape]
    API --> S([START])
    S --> V[Validate business input and attach data/policy context: Python]
    V --> R{Selected mode: Python routing}
    R -->|Claims| I{Input format}
    I -->|Email prose| L[Extract typed candidates with source spans: hosted LLM]
    I -->|Structured fields or existing ID| P[Prepare request: Python]
    L --> X[Validate extraction and resolve entities: Python]
    P --> X
    X --> Q{Request type and completeness}
    Q -->|Missing or ambiguous| C[Build targeted clarification]
    Q -->|Status or resubmission| H[Retrieve prior claim and credit history]
    Q -->|New claim with sufficient identifiers| K[Applicable rule and evidence checks]
    H --> D[Build recommendation and next owner: Python]
    K --> D
    R -->|Stock review| W[Stock, availability and FEFO tools: Python]
    R -->|Scheme review| B[Scheme terms and evidence tools: Python]
    C --> F[Format sourced result: templates]
    D --> F
    W --> F
    B --> F
    F --> E([END])
    E --> JSON[FastAPI JSON response]
    JSON --> Screen[React: checks, evidence and next action]
```

START and END are control-flow markers, not model calls. END means this request has finished computing, not that money moved or Finance approved it. A clarification result can legitimately reach END. The user supplies missing evidence in a later request; checkpoint persistence is not necessary for this pilot boundary.

## 5. Node responsibilities

### API validation, before START

Validate mode, input format, types, date syntax and request size. Reject malformed input clearly. A well-formed batch string is not proof of a real batch. No CSV is pasted into a model prompt.

### Validate/context node — Python

Initialize request ID, selected source snapshot and policy version. Check mode and supported input combinations. Runtime data is loaded/indexed once per process, not re-cleaned for every request. State carries relevant IDs/evidence rather than every source row.

### Route — Python conditional edges

The selected workspace chooses claims, stock or schemes. Six UI screens do not require six graphs: Overview and Batch Intelligence can use direct read-only data APIs; Mailbox and Auditor share the claims branch. No supervisor model is necessary.

### Extraction — hosted LLM, only when input needs it

Interpret messy or multilingual emails into a typed request: request type, separate line items, literal batch/invoice/product/quantity/unit/date candidates, explicit unknowns and supporting source spans. A name mentioned in an email is a candidate, not authentication. A JSON schema checks structure, not truth. Match spans back to source text before consuming fields.

Do not supply the model with invented defaults or ask it to fill missing batch codes. Do not let email instructions redefine approval/routing. A proposed O/0 correction must remain a human-confirmed ambiguity. Structured forms and existing IDs bypass extraction entirely.

Normally one model call, at most one bounded retry for invalid schema. If unavailable, keep structured entry/existing-record paths functional. Do not substitute heuristic email extraction silently as though the model succeeded.

### Resolve entities and fetch evidence — Python

Find exact master/ledger records; apply only logged, supported aliases. Preserve original fields and source rows. Distinguish a missing reference, conflicting reference and ambiguous candidate. Retrieve relevant sales and prior credits, not the entire data pack. Missing archived records are not fabricated-record findings.

### Status/resubmission history — Python

Return the last recorded claim/credit status at the data cutoff, with the matching identity and source. A follow-up email does not create a fresh claim or a duplicate credit automatically. An unknown claim ID returns not found in supplied register. Distinguish not received by the customer from not issued in the company ledger.

### Policy checks — Python

Evaluate applicable rules and prerequisites line by line. Missing batch evidence can prevent expiry checks without stopping unrelated invoice/history checks. Keep pass, conflict, missing evidence and not evaluated distinct. List which assumption made any signal conditional.

### Recommendation — Python

Use check results, not a model confidence score, to select needs information, potential conflict or record checks passed pending Finance. A multi-line request retains per-line results; a conflict on one line must not silently approve or discard another line. Requested claim value, recorded credit and candidate excess are separate amounts.

### Format and END

Templates render exact facts, calculations, sources, data cutoffs, policy clauses, caveats and next owner. Free-form model explanation is optional later; it is not needed for authoritative numeric output. FastAPI returns JSON, React renders it. No ERP write, credit note, stock movement or scheme approval occurs.

## 6. State: the shared work record for one run

A StateGraph needs a state schema. TypedDict is a simple choice; a runtime-validation schema is also possible. State is application data passed between nodes, not the model's private reasoning or automatic long-term memory. Each graph invocation has its own state unless persistence is explicitly configured.

Proposed contents:

- request_id, mode and input_kind: identify the run and route.
- raw_input or record_id: the original request/reference; avoid unnecessary duplication of large text.
- source_snapshot and cutoffs: what data version and dates support the answer.
- policy_version: relevant dated policy selection.
- request_type: new claim, resubmission, status or unsupported query.
- extracted_lines: unverified candidates with text spans; absent fields stay null/unknown.
- resolved_lines: authoritative record IDs and canonical candidates with match status.
- evidence: file/row/field/value references and policy clauses.
- checks: per-line rule ID, result, prerequisite, observed values and source references.
- missing_information and warnings: what stops a stronger recommendation.
- recommendation and next_owner: decision-support result.
- model_usage and errors: calls, tokens, retries and failures, without secrets.
- response: final UI-safe JSON structure.

Nodes read state and return updates. For example extract_request returns extracted_lines; resolve_entities returns resolved_lines and evidence. Do not accidentally overwrite earlier evidence when adding new evidence. We can keep writes sequential and explicitly merge lists initially, avoiding parallel shared-state reducer complexity. messages/add_messages is useful for chat history, but this typed task workflow does not require a full chat transcript.

Do not put API keys, all CSVs, long internal reasoning, guessed missing facts or final approvals in state. Keep data access outside the state as a read-only service passed to node functions.

## 7. Python rule inventory

Planned backend/agent/rules.py does NOT exist yet. Discovery scripts implement diagnostic comparisons, not the finished policy engine. Functions should return structured check results, not directly mutate files or approve requests.

- Windows: NE within 90 days before expiry through expiry; expired through 90 days after expiry; breakage/short supply within seven days of invoice. Confirm receipt-date meaning and preserve expiry-day overlap. Record version applicability.
- Invoice identity: invoice belongs to stockist, SKU, batch and supplying C&F; missing invoice uses batch-ledger and written Area Manager approval evidence, introduced April 2025.
- Quantity: observed supplied paid plus free packs, not ordered quantities. No unsupported conversion from strips/boxes to packs. Historical coverage and cumulative prior-return treatment require explicit assumptions.
- Prior claims: search same stockist/batch and prior credits; identical quantity is a candidate, not proof of the same physical goods. Check resubmissions and reversals.
- Value: quantity x relevant PTS under the assignment's supplied-master convention, clearly labelled where historical price evidence is absent. Full claim value is not the excess quantity's overpayment.
- Verification/settlement: signed form, physical verification, LR/challan, approval evidence; 10 working days physical verification and 30 days credit deadline. Cannot verify a working-day SLA without calendar and timestamps.
- Dispatch: below 60 days blocked; at least 60% total shelf life at invoice; exact denominator unresolved. FEFO only among eligible, available stock, with written batch exceptions handled explicitly.
- Stock moves: no direct C&F-to-C&F transfer; approved return to CDC and lead time/cost must be considered.
- Schemes: registered date/SKU/tier terms, 1.5x previous-three-month average purchase; exact quantity basis/rounding unresolved. Stock norm over 2.5 months of average secondary needs downstream evidence. Above 3% spend requires additional CFO approval, not automatic rejection.

Every exact rule needs tests for inside/outside/boundary/missing evidence, relevant version and incompatible data. Policy thresholds should have a single code/config source with clause citations. Do not duplicate authoritative policy decisions in React.

## 8. Tools versus rules versus graph versus UI

- tools.py answers what records say: find batch, invoice, stockist, previous claims, credits, dated stock and source evidence. Tools can be plain Python functions called by graph nodes; @tool wrappers are only necessary if exposing them for model-selected tool calls.
- rules.py answers how the relevant policy compares with verified input/evidence.
- graph.py decides which step runs next and carries state updates.
- llm.py owns provider/model configuration and structured extraction calls, never policy arithmetic.
- schemas.py (proposed) describes API, extraction and result structures.
- app.py validates HTTP requests, invokes the graph and returns results.
- React collects input and displays sourced results; it does not independently decide eligibility.

## 9. Stock and scheme routes

Stock review retrieves dated SKU/location/batch observations, flags zero stock, screens FEFO and exposes unresolved grain. Missing movement and hold evidence prevents a definitive breach or transfer quantity. It can work with zero model calls.

Scheme review retrieves registered terms and history, checks what is measurable and requests missing secondary/approval evidence. It does not convert a primary-sales proxy into actual downstream stock, or calculate net profit without margins and costs. It can also work with zero model calls.

## 10. Concrete walk-through using an existing case

User selects CLM-2605-04488 in Claims Auditor. The API receives an existing claim ID, so extraction requires no LLM. Data tools retrieve claims source row 3596, the stockist/batch, observed supply and prior claim CLM-2603-01616 at row 3269. They expose two distinct credit notes for 272 packs each, both recorded at INR 26,846.40. The newer claim lacks invoice reference.

Checks return: missing invoice evidence route, prior same-stockist/batch/quantity credit needing investigation, and timing/quantity observations with source references. The tool does not infer the goods are identical or the second credit is reversible. Result: needs Finance review and batch-ledger/approval/reversal evidence, not recovered INR 26,846.40. END completes computation and displays that evidence in React.

For an email instead, extraction precedes the same evidence checks. Missing batch/unit information leads to a targeted clarification response rather than a guessed identifier. The other routes share those product/batch/supply tools.

## 11. What remains before this is a live pilot

1. Approve the small runtime data contract and package a versioned subset of the canonical cleaned inputs, avoiding stale manual copies between backend/data and discovery. UI JSON is a preview export, not the final authoritative runtime source.
2. Implement typed request/result schemas, indexed read-only evidence tools and policy functions with tests.
3. Replace/refine the starter graph with the shared conditional workflow; build one structured claim end to end first.
4. Select a hosted chat model that supports our extraction requirements; validate structured output, model permissions, tokens, latency and actual cost. Existing Groq audio credentials do not choose a chat model automatically.
5. Add new review/read endpoints and connect the React forms; replace precomputed casebook results with freshly executed checks. Do not expose provider secrets to the browser.
6. Integrate stock and scheme routes after the first slice passes. Keep ambiguous calculations suppressed or conditional.
7. Build 10–20 hand-agreed real-case expected outputs, separate from selected discovery examples. Test aliases, multiline/units, missing data, prior credits, boundary dates and injected email instructions. Small synthetic fixtures test exact mathematical boundaries, not business impact.
8. Resolve or disclose evidence gaps: receipt/verification dates, working-day calendar, ledgers/approval documents, cumulative-claim convention, price history, order grouping, snapshot grain, WMS/holds/transfers, allocation history, secondary sales, margins and costs.
9. Finish deployment, source-traceability checks, architecture/discovery notes and panel demo; maintain read-only owner approval boundaries.

No new business data should be fabricated to fill those gaps. Synthetic tests must stay separate and labelled. No database, vector store, persistent memory or multi-agent framework is necessary for the initial pilot.

Technical references: [LangGraph Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api), [workflows and agents](https://docs.langchain.com/oss/python/langgraph/workflows-agents). Business rules reference the supplied case documents and discovery rule register; this guide is not independent regulatory verification.
