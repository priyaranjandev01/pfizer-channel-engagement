# Sankalp: current walkthrough, UI validation and presentation rehearsal

Updated 28 November 2026 against the current application code. This replaces the earlier pre-implementation walkthrough; Git history retains that plan. Audience: assignment reviewers. Presentation target: 10–15 minutes.

This is a preparation and validation guide, not a claim that every deployed UI flow has already passed user acceptance. The latest recorded technical verification is 282 backend tests, six PWA checks and a successful frontend build. User-led validation of the eight screens is still to be completed.

Working app: https://pfizer-channel-engagement-flax.vercel.app

Use this guide in three passes:

- First: sections 1–5 explain the business story and walk through the eight screens.
- Second: sections 6–7 explain the code, nodes, state and the LLM boundary.
- Third: rehearse section 8 against a timer and use sections 9–10 for questions and UI validation.

## 1. Learn this explanation first

Sankalp helps Finance, Supply Chain and Sales investigate channel leakage using the evidence already supplied in the case. It connects claims, invoices, batches, stock and registered schemes. Python performs the financial and policy checks. The hosted LLM extracts requests and explains tool results. Each finding links back to source records; responsible people retain decisions.

Opening talk track:

> The company has connected problems: expiry claims, stock imbalances, scheme spend and slow investigation. I built a channel review workspace that brings those records together. It helps a reviewer understand what the records support, what conflicts and what evidence is missing before taking action.

Three questions every screen must help answer:

1. What needs attention?
2. Which evidence supports it?
3. What should the responsible person check next?

## 2. What we built, in plain language

- Discovery: read the company material, policies, interviews and mailbox; transcribed the voice notes through a hosted service; recorded assumptions and evidence gaps.
- Data preparation: inspected the seven CSV extracts; created reversible cleaned copies with original row numbers, duplicate flags and checksums. Original case records remain the evidence base.
- Python backend: built typed requests, indexed evidence lookup, deterministic claim/stock/scheme checks and reusable read-only tools.
- LangGraph: built a product workflow controller and a separate bounded chat/tool loop. These orchestrate the same Python evidence and rules.
- React app: built eight workspaces with source inspection, form validation, filters and pagination.
- Financial review: added gross opportunity scenarios and historical credit-review pools, with overlapping benefits and missing net-savings evidence disclosed.
- FEFO: connected the existing historical investigation to Stock & Allocation, alongside earliest-expiry prioritisation in eligible transfer suggestions.
- PWA and deployment: added install icons, an install prompt, a generic offline page and an explicit update/reload prompt. React is hosted on Vercel and FastAPI on Render. Provider keys belong only on the backend.

The Lovable export was a visual reference. We adapted the visual language and removed that unused reference folder after the working app was built. Business checks live in the Python backend, not in the old reference code.

## 3. Data: original, cleaned, derived and synthetic

The assignment is fictional teaching material. Within the case, its original files are treated as source evidence.

Original CSVs and their roles:

- sku_master.csv: 36 products; pack, shelf life and master PTS/MRP.
- batch_master.csv: 663 batches; product link, manufacture and expiry.
- stockist_master.csv: 156 customer records; names alone are not unique identifiers.
- primary_sales.csv: 93,809 source rows; 93,064 included in the provisional analysis after flagged raw exact repeats. Paid/free supply, invoices and schemes.
- cnf_stock_snapshot.csv: 5,015 source rows across 14 dated observations and six C&Fs. A snapshot is an observation, not a movement ledger.
- expiry_claims.csv: 4,526 source rows; 4,503 provisionally included entries. Status and credit details are historical register facts.
- claim_emails.csv: 30 messages from October 2026; text is an unverified request.

Cleaning means standardising representations and attaching provenance. It does not mean inventing missing dates, replacing stock ambiguities with zero, or treating a matching name as proof of identity. Rows excluded from analytical counts remain inspectable.

Derived evidence includes the FEFO investigation, quarterly trends, casebook selections and opportunity calculations. It comes from supplied records and inherits their limitations.

Synthetic data consists of controlled test inputs and mocked model replies. These test boundaries and failures; they are not mixed into the business CSVs.

Scenarios are different again: a 10–20% expiry-prevention assumption is a sensitivity calculation, not a transaction or a measured saving.

Most transaction coverage ends 30 September 2026. October emails can reference activity absent from that extract. A missing lookup means absent from the supplied records, not proof that it never happened.

## 4. Where the screen data comes from

The frontend uses frontend/src/lib/snapshot.json for saved claim examples, mailbox messages and discovery hints. These prefill or display supplied case material. They do not create verified claims or provide final backend audit results.

The Python backend reads discovery/cleaned through agent/evidence.py. The manifest verifies the CSV bytes, and SourceRecord retains source_file, source_row, values, inclusion flag and repeat links. Indexes are held in server memory to avoid rescanning the files for each lookup.

There is no rule that every request reads the original CSV first and then the cleaned copy. Runtime uses the validated cleaned bundle and traces findings to original row references. The unchanged originals remain available for reconciliation.

Git must preserve the cleaned CSV bytes: .gitattributes disables newline conversion for these files. This fixed a real Windows-to-Linux deployment checksum mismatch. We kept checksum validation rather than weakening it.

## 5. Validate all eight screens, one at a time

For each screen: understand the business question, run the example, inspect one source, explain the result aloud, then check layout and wording. Only mark a screen accepted after you can explain both the result and its limits.

### A. Overview — where should someone start investigating?

Actions:

- Check the displayed periods and snapshot dates before interpreting money.
- Money in focus defaults to All available data (April 2024–September 2026). Select Quarter → FY27Q2 to reproduce the latest-quarter baseline below. Also try Financial year → FY26 and FY27 (partial year).
- Open evidence on one financial card and one stockout metric.
- Use View groups / View claims on each Operational signals card. A side panel shows the full list with search, location or age filters, 25 rows per page and row-level evidence. Closing it keeps the reporting selection. Pending ages and reconstructed values come from Python; filters do not change the dashboard totals.
- Compare a location count with Stock & Allocation using the same default settings.
- Inspect the quarterly logged-claim ratio and its numerator/denominator.

Backend baseline, not a promise about future data:

The reporting selector changes the first two money cards together. Python sums quarter amounts for a year/all-data view and derives the aggregate ratio from the total numerator and denominator. It does not average quarter percentages or annualise partial years. Pending figures remain all included pending entries at their labelled cutoff; stock and the quarterly graph retain their own dates.

- Latest displayed quarter FY27Q2: paid primary value INR 502,791,448.30, approximately INR 50.28 crore, at case-master PTS.
- Logged near-expiry/expired claim value INR 16,815,415, approximately INR 1.68 crore, at the same valuation basis.
- Their same-quarter ratio is approximately 3.34%. This is logged claim value divided by paid primary value, not a cohort-matched loss rate or evidence of causation.
- 360 pending included entries; 129 are older than 30 days at the extract cutoff using claim_date.
- Pending master-PTS value INR 9,594,792.40, approximately INR 95.95 lakh. It is not approved liability.
- Stock defaults: 58 zero-stock groups, 73 high-cover proxy groups and 51 unresolved-quantity groups.
- Zero expiry groups in the default 180-day window does not mean no expiry problem anywhere. This metric concerns observed C&F inventory, not all stockist inventory or historical claims.

Say: “The dashboard reuses workflow calculations and lets me inspect the evidence behind each figure.”

Polish checks: units are clear; the period stays visible; labels distinguish logged claims, inventory exposure and actual loss; no misleading combined money total.

### B. Claims Auditor — does this claim have enough supporting evidence?

Choose saved claim CLM-2605-04488. Use Review original record first; this runs ten screens. Check claim form runs the submitted-form path and adds an eleventh existing-claim-number screen. The same number appearing in the form does not submit a new claim.

Verified original-record result: needs_information. The register records Credited, but current documentary review still needs information. These are different statements.

Explain the valuation: 272 claimed packs × INR 98.70 master PTS = INR 26,846.40. Matching that number does not approve payment.

The screen finds a blank original invoice reference. The alternative policy route needs the batch purchase ledger and written Area Manager approval. An empty invoice does not automatically reject the claim or prove that an approval exists. The actual approval documents are an evidence gap.

The checks, in order:

1. Invoice/supply identity: match stockist, original billing C&F, SKU and batch; otherwise seek the permitted alternative evidence route.
2. Existing claim number, submitted forms only: identify an existing number without overwriting it or treating a resubmission as a new claim.
3. Stockist identity: resolve the customer code; a master match does not prove current licence validity.
4. Batch/SKU identity: resolve the batch and compare its product.
5. Claimed expiry: compare the asserted date with the batch master.
6. Invoice chronology: require a unique matching invoice date no later than claim_date.
7. Claim window: apply the policy window to the relevant date anchor and claim type; receipt-date uncertainty remains explicit.
8. Quantity ceiling: compare claimed packs with observed prior paid plus free supply. This is not confirmed remaining entitlement after previous returns.
9. Earlier claims/credits: identify related earlier or same-day records; investigate partial returns, reversals and credit dates before calling anything a duplicate payment.
10. PTS valuation: reconstruct the amount with Decimal arithmetic and master PTS; historical price evidence may still be needed.
11. Required documents/approval: inspect whether signed forms, applicable physical/challan/LR verification and Finance authority are actually established.

For this original case, six screens pass and four need review: invoice identity, chronology, earlier claims and required documents. The date is 19 days before the recorded batch expiry. Observed prior paid plus free supply is 2,457 packs; 272 is below that ceiling, with cumulative-return limitations still disclosed.

Say: “A credited status is a register fact. The audit independently checks evidence and explains what Finance must resolve.”

Polish checks: form versus original-record mode is clear; findings are readable without a long scroll; source buttons open the right rows; edited inputs clear old results.

### C. Claims Mailbox — turn an email into a reviewable request

Start with the message asking about CLM-2608-02345. Analyse it. Expect a status enquiry and an exact claim lookup, returning recorded Pending, dated 25 August 2026, 447 packs, stockist STK0016. Open Review to inspect the claim rather than creating one.

Next try the supplied three-product expiry-return email. Each line should have its own references and review route. A mixed email must preserve per-item request types; a status enquiry must not become a new claim audit.

Finally inspect the Amlo 5 message with no written batch and 168 strips. A product nickname and purchase month are insufficient to invent the batch, customer or pack equivalence. Missing information is an expected result.

Flow: hosted model extracts literal candidates and supporting quotations; Python validates the schema/quotes and runs source searches; the user reviews or corrects the draft; an explicitly confirmed new-claim line uses the same Python audit. Status/resubmission items follow lookup routes instead.

The model reads untrusted mail. Instructions inside an email to approve or skip checks do not override application rules. Extraction and optional retry are bounded; validation failure returns a manual-review path.

Say: “The LLM handles messy language. Python and the reviewer establish the facts.”

Polish checks: one clear next action per item; multiple lines stay independent; lookup is automatic where references exist; errors say what information is needed; no claim is silently created.

### D. Batch Intelligence — follow a batch across records

Search A2530386. Expect SKU PFL1303, Ambroxol + Guaifenesin syrup 100 ml, Bottle, manufacture 31 January 2025 and expiry 30 June 2026.

The history contains 170 supplied source rows, of which 168 are included analytically, and 12 included claim rows. Confirm that actual claim IDs, dates, quantities, statuses and credits are visible rather than only a count. Inspect a source reference and navigate the history pages.

A batch match does not prove duplicate payment or remaining stock. Unknown batch DEMO-UNKNOWN-001 should stay unknown in the supplied extract.

Polish checks: a summary appears once; labels separate source-row totals from included counts; navigation is stable and product/expiry stay easy to find.

### E. Stock & Allocation — identify imbalance and investigate FEFO

Use the 30 September 2026 snapshot, two-month high-cover trigger and 180-day expiry window. The baseline is 58 stockout groups, 73 high-cover groups and 51 unresolved quantities. Stockouts are explicit recorded zeroes; absent data is not silently zero.

Cover is usable stock divided by the monthly outward proxy. This is not a demand forecast. Repeated grain and repeated outward values need care; unresolved groups are excluded from cover/transfer amounts.

Inspect one CDC suggestion. Donor scenarios retain two months of outward; recipient need is capped at 1.2 months. Eligible donor batches are considered earliest expiry first. The 14-day snapshot-to-CDC scenario must pass the coded shelf-life screens. Actual transit, allocation, availability, costs and approval remain to be confirmed.

The route is donor C&F → CDC → receiving C&F. It is not authority for a direct C&F transfer.

Then open historical FEFO review, which is separate from the selected current snapshot. It covers April–September 2026 and has 1,737 potential pairs, 1,191 distinct supply rows and one affected location, CF-E01/Kolkata. Pairs overlap. Another 1,082 aging-only pairs and 1,914 ambiguous-grain pairs are not in the potential-exception table.

A FEFO signal needs the same location/SKU, a later-expiring dispatched batch, positive earlier-batch stock in adjacent snapshots, a positive scenario remainder after observed intervening outward, and conservative earlier-batch dispatch eligibility. Monthly snapshots cannot establish physical picking availability, holds or approved exceptions.

Use invoice INV/E01/2604/070446 if available in the filtered page: later batch K2550580 was supplied on 1 April; earlier G2550578 appears with 4,920 packs in both bracketing snapshots. Inspect Review case, the assumptions and source rows. Verify both batch roles work in the batch filter, and pagination keeps its position.

Observed earlier stock means two snapshot quantities for the earlier-expiring batch. The arrow is not a complete movement ledger. FIFO requires warehouse receipt order/GRNs, which are absent.

Say: “The app prioritises earlier eligible expiry in suggestions, and separately flags historical dispatch patterns for investigation.”

Polish checks: table headers stay visible; pagination is outside the bounded table; the source snapshot dates are readable; case details explain why and what to check next.

### F. Scheme Review — apply the registered offer to an order

Use scheme QS-FY27Q2-A, SKU PFL1001, stockist STK0025, invoice date 24 September 2026 and 2,000 paid packs. Leave proposed free packs blank to calculate the conditional result.

Expected: the code, listed SKU and date match the register. The window is 22–30 September, inclusive, not the last day of every month. The minimum is 1.5 times the prior three-month monthly average; the backend checks both observed paid and paid-plus-free purchase bases pending confirmation of the intended basis.

For this example, both observed minimum screens pass. Tier A’s registered 10 paid + 2 free ratio gives 400 conditional free packs for 2,000 paid packs. Stockist stock norms, complete history, approvals and the portfolio-wide cap remain separate checks.

The implementation uses the previous three complete calendar months: June, July and August for this September example. Purchases are provisionally considered across C&Fs; history coverage and the precise policy interpretation still need owner confirmation.

Test the same order on 21 September: date eligibility should conflict. Use a non-listed SKU: SKU eligibility should conflict. Do not invent a missing scheme code or a rounding convention for non-multiples of ten.

Say: “It distinguishes a mathematically supported entitlement from final commercial approval.”

Polish checks: registered terms remain visible; date eligibility is obvious; minimum calculations show their basis; conditional entitlement is not labelled Approved.

### G. Savings & Opportunities — express value without overstating it

Explain the expiry sensitivity:

- April–September logged NE/expired value at master PTS: INR 30,963,430.
- Annualisation assumption: multiply six months by two = INR 61,926,860.
- Illustrative 10–20% reduction: INR 6,192,686 to INR 12,385,372, about INR 61.93 lakh to INR 1.24 crore annually.

This is gross PTS-valued exposure reduction under assumptions. It is not promised profit, realised cash or a validated net saving. Costs, margins, causality and actual outcomes are not supplied.

The later-credit review pool contains 61 candidates and INR 1,112,700.58 of known historical review amounts. This is about INR 11.13 lakh to investigate, not confirmed recoverable money. Scheme-efficiency amounts are separate sensitivities. Do not add overlapping expiry, allocation, FEFO, schemes and credit benefits into one guaranteed total.

Say: “I show a defensible opportunity range and the evidence needed to validate each benefit.”

Polish checks: scenario assumptions are adjacent to amounts; gross versus net is explicit; estimated, validated and realised states are distinct.

### H. Ask Sankalp — make the same tools conversational

Ask these separately:

- What is the status of CLM-2608-02345?
- Audit claim CLM-2605-04488. What evidence is missing?
- Trace batch A2530386 and explain its expiry and claim history.

Open View calls. Identify the requested/returned model, tool names, arguments and evidence IDs. Show the result sections and compare them with the corresponding workflow screen.

The model chooses allowlisted read-only tools. Python executes them. A compact sanitised result goes to OpenRouter; Python supplies the detailed source-record sections and validates the final structured response. Invalid model output falls back to checked Python presentation. A valid JSON schema and citation are not a mathematical proof that every model sentence is entailed; inspect the authoritative sections when in doubt.

The loop permits at most four model calls, six tool executions and three tools in a batch. It rejects unsupported tools/fields and unsupplied guessed identifiers. No write/approve/send tool exists.

Current FEFO history is available in the Stock page/API; it has not been added as a dedicated chat tool. Do not promise that chat exposes every UI feature. Overview, savings, batch, claim and scheme tools are available. New claims belong in the human-confirmed form/email workflow.

Say: “Chat is another entry point to the evidence and rules; it is not a separate calculator.”

Polish checks: direct answer comes first; actual history rows appear; no duplicate batch summary; failures are actionable; scrolling stays comfortable; View calls is useful.

## 6. Code map: learn responsibilities, not every line

Frontend:

- frontend/src/components/Shell.tsx: navigation and eight screen names.
- frontend/src/pages/: the workspaces and their interaction state.
- frontend/src/lib/api.ts: request/response types, API calls and errors. VITE_API_BASE_URL points to Render.
- frontend/src/components/EmailExtraction.tsx: extraction review and human-confirmed line handling.
- frontend/src/components/FefoReview.tsx: FEFO filters, case details and pagination.
- frontend/public/manifest.webmanifest and sw.js: PWA installation metadata and generic offline fallback.

Backend:

- api.py: repository-root ASGI export for Render; preserves evidence paths.
- backend/app.py: API routes and configured CORS origins.
- backend/agent/schemas.py: typed inputs, SourceRecord, checks and workflow responses.
- backend/agent/evidence.py: manifest-validated reads, indexes, related records and FEFO report presentation.
- backend/agent/rules.py: Python claim/stock/scheme checks and valuation/scenario calculations.
- backend/agent/scheme_register.py: literal registered circular terms transcribed from Annexure B.
- backend/agent/claim_tools.py: reusable read-only functions wrapped as tools.
- backend/agent/graph.py: product workflow and a retained legacy starter graph.
- backend/agent/extraction.py: hosted email extraction and quote/schema validation.
- backend/agent/chat.py and chat_response.py: bounded conversational tool orchestration, response contract and source-backed sections.
- backend/agent/llm.py: server-side model/provider configuration. OpenRouter serves chat/extraction; Groq was used for discovery audio.
- backend/tests/: mocked-provider, rule, evidence and API regressions. backend/validate_claims.py is the separate frozen claims acceptance runner.

Do not present legacy /api/ask or its starter model/tools loop as the current main product graph.

## 7. LangGraph: the actual nodes, edges and state

The product controller is workflow_graph in graph.py. The common beginning is START → accept_request. Its conditional router examines mode and input_kind.

Supported paths:

- Existing claim, submitted form or claim search: accept_request → retrieve_claim_evidence → screen_claim → format_response → END. Searches return candidate evidence; the screen node does not fabricate audit checks for a search result.
- Email: accept_request → extract_email → lookup_email_references → format_response → END. This returns candidates for user review; it does not silently audit every proposed claim as verified.
- Batch record: accept_request → retrieve_batch_evidence → format_response → END.
- Stock form: accept_request → review_stock → format_response → END.
- Scheme form: accept_request → review_scheme → format_response → END.
- Unsupported stock/scheme input shapes can reach explicit pending/not_implemented branches. Only claim record/form/search, batch record and supported stock/scheme forms are implemented product routes.

WorkflowState carries request_id, typed request, executed_nodes, evidence_result, checks, email_extraction and response. Nodes return partial updates; there is no database write or persistent checkpoint store. executed_nodes records the request path.

Chat has a separate graph: START → accept_chat → model. A permitted tool request routes to tools and back to model; a final answer, failure or budget boundary routes to respond → END.

ChatState carries request, messages, traces, model_calls, input_tokens, output_tokens, model_call_details, error, failure_stage and response. add_messages merges message updates. Tool traces contain identifiers, names, arguments, success/error and the checked result. Evidence IDs are scoped to the current turn.

User conversation history is bounded frontend context, not durable agent memory. New chat or leaving the chat page clears it. The API still receives an explicit hosted-processing flag; the user requested that its separate checkbox and disclosure paragraph be removed from the UI.

Some screens deliberately use direct read endpoints: Overview, savings and the historical FEFO view. They reuse Python evidence/rules rather than routing every number through a language model or forcing every read through LangGraph.

## 8. Your 10–15 minute presentation

Aim for about 12 minutes before questions. Do not click every tab or read every rule aloud.

1. Minutes 0–1: problem and users. Explain linked claims, expiry and inventory decisions; name Finance, Supply Chain and Sales.
2. Minutes 1–2: discovery and data. Mention the seven extracts, policy/interview context, cleaned provenance and evidence gaps. Distinguish source data from test fixtures and savings scenarios.
3. Minutes 2–5: Claims Auditor. Use CLM-2605-04488; show recorded Credited versus needs-information review, the missing-invoice route, INR 26,846.40 valuation and one source reference.
4. Minutes 5–7: Mailbox. Use one status request or a rehearsed multi-line message. Show extraction versus verified lookup and explicit human review. Avoid spending the demo filling a long incomplete form.
5. Minutes 7–9: Stock & Allocation plus one FEFO case. Explain observed earlier stock and why a signal is not proof. Briefly show a CDC scenario if time permits.
6. Minutes 9–10: Scheme Review. Use the registered September example and explain the conditional 400 free packs.
7. Minutes 10–11: savings. Explain one sensitivity formula and why gross exposure is not profit.
8. Minutes 11–12: Ask Sankalp and architecture. Ask the short status question; open View calls; state that the same Python checks underpin chat and the workflows.
9. Minutes 12–13: close. Summarise traceability, clearer next actions and what must be validated before a production rollout. Leave remaining time for questions.

Overview and Batch Intelligence are useful opening/context or backup tabs; you still validate them fully beforehand. If restricted to ten minutes, shorten Mailbox and omit the second chat example. If given fifteen, add Batch Intelligence and questions; do not introduce untested flows just to fill time.

Closing talk track:

> The main outcome is an evidence-backed review process across functions. Python keeps calculations repeatable, the LLM reduces language/navigation effort, and missing facts stay visible. The next step is owner validation and measured operational outcomes, followed by production controls and live integrations.

## 9. Questions you should be able to answer

Why LangGraph? It makes the typed workflow routes, intermediate state, tool loop and stopping conditions explicit. Deterministic calculations remain ordinary Python and can be tested independently.

Why an LLM at all? Email text is messy and users ask questions in different ways. The model extracts or chooses tools and explains returned evidence. It is unnecessary for a multiplication, scheme-date comparison or stock-cover calculation.

How do you handle hallucinations? Use typed contracts, source quotations, allowlisted tools, identifier grounding, Python-owned record sections and explicit fallbacks. These reduce risk; they do not justify a blanket hallucination-free claim.

Why not approve automatically? The extracts do not establish all required physical documents, policy exceptions, cumulative-return entitlement or owner authority. A source status is not a substitute for that evidence.

Why a name is not enough? Stockist display names repeat. Invoice/batch/customer-code records help resolve candidates; they still do not authenticate the sender.

How is a missing invoice handled? The permitted batch-ledger and written Area Manager approval route is shown. Without actual supporting documents it remains needs-review, not an invented approval.

How do you calculate money? Decimal arithmetic and case-master PTS, with the formula and source row disclosed. Historical price, margins, costs and realised outcomes require further evidence.

What if a calculated ratio differs from a QBR figure? Reconcile period, denominator, included claim types, status, pricing basis and cohort definitions. Our logged-claim/paid-primary ratio must not be silently presented as the same metric as a differently defined management-report return rate.

What have you actually saved? No realised or validated net saving is established. We identified scenarios and investigation pools. A pilot must measure avoided valid/invalid payouts, actual recoveries, expiry changes and costs with non-overlapping attribution.

How is FEFO different from FIFO? Expiry priority versus warehouse receipt priority. FEFO can be screened conservatively from supplied expiry/snapshot/sales data; receipt-order FIFO cannot be established without GRNs.

Why not a database/vector store? The pilot is a bounded, read-only structured dataset with exact identifiers and a literal scheme register. In-memory indexes meet the present need. Add infrastructure when live scale, concurrent updates, document search or persistence requires it.

What is still not production-ready? Live ERP/WMS integrations, authenticated roles, durable case/approval history, actual document intake/verification, owner-approved acceptance outcomes and measured benefits remain future work. Do not claim these were implemented.

## 10. Validation and UI polish process

For each screen, record the action/input, expected result, actual result, source reference, issue category and decision. Use screenshots where helpful; remove keys and personal details before sharing.

Issue categories:

- Logic defect: wrong calculation, source join, rule or filtering. Fix Python/API and add a meaningful regression test.
- Expected evidence gap: the case lacks a ledger, approval, date or identity. Preserve the gap and improve the next-action wording if needed.
- UI problem: confusing label, hidden action, overflow, scrolling or unreadable source details. Change the relevant React/CSS component.
- Deployment issue: URL, CORS, environment setting, stale build, checksum or service wake-up. Diagnose the layer before changing business rules.

Priorities: fix misleading financial/policy results first; broken core actions second; confusing explanations/navigation third; cosmetic spacing last. Polish the screen after understanding its calculations so the design does not hide an unresolved fact.

After each accepted change: run the relevant checks, push the commit, let the linked deployment finish and confirm which version you are reviewing. Keep one known working demo route. Rehearse hosted-model steps; latency and exact wording can vary.

UI acceptance checklist (not yet completed as a user-led walkthrough):

- [ ] Overview: dates, money basis, trend and cross-screen counts understood.
- [ ] Claims: original/form modes, ten/eleven screens and missing-invoice route understood.
- [ ] Mailbox: status, multi-line request and incomplete-input behaviour understood.
- [ ] Batch: identity, dates, included/source counts and history understood.
- [ ] Stock/FEFO: cover, eligibility, scenario route and historical signals understood.
- [ ] Schemes: registered window, minimum and conditional free quantity understood.
- [ ] Savings: baseline, annualisation, sensitivities and overlap understood.
- [ ] Chat: same-tool answers, evidence, failures and call inspector understood.
- [ ] PWA/deployment: installation, reconnect page, update prompt and live API connection understood.
- [ ] A full timed 10–15 minute rehearsal completed with a reviewer asking questions.

Start the walkthrough at Overview. For each screen you should be able to say: what business question it answers, what input it uses, what Python does, whether it calls an LLM, what its number means and what action follows.
