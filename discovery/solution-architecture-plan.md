# Solution architecture plan: one graph, three decision routes

Status: React Claims Auditor supports existing-record and form review. Mailbox now uses OpenRouter for quoted email extraction, followed by human-confirmed form audit or existing-claim lookup. Stock/scheme execution remains pending. Submitted forms remain separate from CSV evidence; documentary evidence and Finance decisions remain external. See ../backend/README.md and ../frontend/README.md for current behavior and validation. The design below includes future work.

## Decision

Use one LangGraph StateGraph with three conditional routes: claims, stock/expiry review, and scheme review. Share data access, policy rules, identifier handling and evidence formatting. Keep each route's functions separate in code; do not build three independently deployed agents or a supervisor-agent system.

The fixed workflows are a good fit for explicit nodes and conditional edges. Separate compiled subgraphs can be introduced if a route later needs its own complex state or pause/resume lifecycle. They are unnecessary for the first pilot.

Technical reference: [LangGraph Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api), [subgraphs](https://docs.langchain.com/oss/python/langgraph/use-subgraphs).

## Users and recurring decisions

- Neha / Finance: which incoming claims need evidence, conflict investigation or final Finance review? What is the last recorded status of an existing claim?
- Kavita / Vaishali / Distribution: which stock, FEFO and location-availability signals need action or records review?
- Arjun / RSM / Finance: does a proposed scheme match registered terms, and what stock/financial evidence is missing before approval?

Aim: protect legitimate sales and reduce avoidable returns, spend and incorrect credits. The tool supports decisions; it does not optimize net profit without margins/costs or promise the opportunity-list scenarios.

## Shared workflow

```mermaid
flowchart TD
    Start([Start]) --> Validate[Validate request and selected mode: Python]
    Validate --> Route{Route by mode: Python}
    Route -->|Claims| Extract[Read email into typed request: hosted LLM, or supplied form fields]
    Extract --> Resolve[Resolve identity and retrieve evidence: Python tools]
    Resolve --> RequestType{Request type: schema plus code validation}
    RequestType -->|Status or resubmission| History[Find prior claims and credit history: Python]
    RequestType -->|New claim| Checks[Run applicable policy and evidence checks: Python]
    History --> ClaimResult[Build claim recommendation or clarification: Python]
    Checks --> ClaimResult
    Route -->|Stock review| Stock[Screen expiry, FEFO and same-SKU availability: Python]
    Route -->|Scheme review| Scheme[Check registered terms, spend and evidence gaps: Python]
    ClaimResult --> Format[Render facts, sources, caveats and next owner: templates]
    Stock --> Format
    Scheme --> Format
    Format --> Finish([End: recommendation, no client-system write])
```

No model router is needed: user selects a work area. Within the claims area, typed extraction identifies claim request, status, resubmission or another query. Pricing/transport/general questions receive the supported route or a clear out-of-scope response; they are not forced into a claim form.

## Route 1: claims — first build slice

1. Select a provided email, existing claim or enter structured fields; pasted email is optional.
2. Hosted model extracts literal field candidates, separate line items, units, request type and supporting text spans. Missing values remain unknown. Validate spans against original text before using the candidates.
3. Python resolves identifiers with logged, reference-backed aliases. Do not infer identity from repeated display names or silently replace O with zero in a batch.
4. Status/resubmission requests first retrieve existing claims and credits. Status is last recorded in the static register, not live ERP status. A resubmission does not create a new claim automatically.
5. For a new claim, code checks relevant master/invoice identity, expiry, timing, observed paid/free supply, prior claims/credits, valuation and evidence completeness.
6. Return per-line findings and an overall next action. One incomplete line does not disappear into an all-clear summary.

Result classes:

- Needs information: identity, units, batch, dates, ledger, written approval or physical-verification evidence missing.
- Potential policy conflict: explain the applicable clause and evidence; distinguish an established record conflict from a date/coverage assumption.
- Record checks passed, pending Finance/evidence: never label this fully approved without required documents and owner decision.

Claim windows and all numeric rules live in plain Python with tests and clause references. Claim_date-as-receipt is not silently promoted from a discovery assumption into a verified fact. New pasted requests and historic register rows can have different evidence completeness.

## Route 2: stock / expiry / availability review — second slice

- Select C&F, SKU and period from the provided data.
- Return dated zero-stock observations, batch aging and FEFO investigation signals with source records.
- Compare the same SKU and comparable dates across locations; do not equate national stock with immediately usable supply.
- Repeated snapshot batch quantities remain unresolved: suppress definitive cover, stock valuation and transfer quantities for affected groups. Show the evidence gap.
- Earlier expiry is not enough: consider the 60-day block and 60% shelf-life requirement. Our conservative discovery screen remains labelled as a screen, not a confirmed breach.
- Suggest owner review, replenishment hold/share review, or evaluation of approved return-to-CDC. No direct C&F-to-C&F movement and no automatic stock instruction.

Use the existing discovery calculations as references, extracting only the small runtime functions needed. Do not run all profiling/report scripts inside a web request.

## Route 3: scheme review — third slice

- Input SKU, stockist, scheme/circular and proposed quantity/date.
- Code checks listed SKU, quarter-specific validity, minimum-order basis and free-goods terms where definitions are settled.
- Report spend against cap and required approval. An above-cap approved exception is not automatically unauthorized.
- Stockist 2.5-month secondary-stock norm cannot be verified from primary sales alone. Request stock/secondary evidence or RSM confirmation and show the gap.
- Keep paid order, total supplied packs and free-pack conventions explicit; unresolved rounding/minimum-order semantics require review.
- Do not forecast patient demand, reduce a scheme automatically or claim profit without economic inputs.

## Shared data and evidence contract

- One in-memory data-access layer, loaded once per process from packaged static inputs, with indexes for SKU, batch, stockist, invoice, claim and credit.
- One approved transformation path. Preserve raw provenance, normalized aliases, duplicate mappings and unresolved flags; original row retention alone does not settle business validity.
- Exact-repeat exclusion and candidate order grouping stay visible as pilot assumptions until confirmed. No silent summing of ambiguous stock rows.
- Reference facts: source file, original row(s), field and value; policy facts: document, clause and version. Email snippets are explicitly unverified statements.
- Each response carries the relevant data cutoff, request/claim date, evidence, failed/missing checks, next action and named owner. October messages cannot imply the September register is current in October.
- Missing record means not found in supplied extract, not proof the real event never happened.
- Monetary fields distinguish recorded credit, reconstructed claim value, quantity excess, exposure and scenario. Never present the entire flagged claim as excess payment or add overlapping savings.

## Small shared request state

Store only request mode/input, request type, parsed line candidates, resolved record IDs, evidence references, checks, missing fields, recommendation and model usage. Use typed schemas; claim-specific fields are optional outside that route. Do not dump all seven CSVs or the whole conversation into graph state/prompts.

## Model and plain-code split

- Model: messy/multilingual email extraction and limited classification using structured output. Preserve evidence spans and unknowns; no authority to approve.
- Python: routing, lookups, aliases, arithmetic, dates, windows, quantity comparisons, prior-credit checks, stock signals and decisions about missing evidence.
- Templates: final facts, amounts, dates, sources and explanations of rule outcomes. Free-form model prose is unnecessary for the first version.
- Human owners: Finance approves credits; Supply Chain approves stock movement; Sales/Finance/CFO retain scheme authority.

One normal email extraction call; at most one bounded retry for invalid schema or source grounding. Forms/existing-record requests use zero model calls. Provider/model settings stay in agent/llm.py: user-selected OpenRouter, default openai/gpt-4o-mini, configurable EXTRACTION_MODEL. No local model. The implemented email route ends with a draft for human review; confirmed line audits/record lookups are separate requests using the same controller/rules. Groq was used for discovery speech, not current email extraction.

Cost per run = (input tokens × input price per million + output tokens × output price per million) / 1,000,000. Report actual provider usage when available. Do not state a numeric run cost until a hosted chat model and current rates are chosen; account for a retry separately.

## Implementation in the approved project layout

- User selected React + Vite + TypeScript + Tailwind in `frontend/`, using the Lovable export as a visual reference. FastAPI/LangGraph live in `backend/`; legacy backend/public is only the original starter smoke-test page.
- `backend/agent/graph.py`: shared StateGraph and conditional routes.
- `agent/tools.py`: source-backed lookups and evidence.
- `agent/rules.py`: exact rules plus policy references and tests.
- A small typed-schema module if needed; agree any new folder/framework per starter instructions.
- `agent/llm.py`: hosted model configuration only.
- Existing tests extended for rules/API/graph routing, with mocked extraction where appropriate.

One app and one backend; no database, vector store, retrieval framework, ERP writes, background agents or long-lived conversation memory. Reference the short policy directly where needed; numeric rules are still in code.

## Failures and review boundary

- Invalid extraction: one retry, then manual field-entry/clarification; never guess.
- Model unavailable: structured input and existing-record lookups still work; show extraction failure distinctly.
- Missing/conflicting record or ambiguous unit: targeted question or review result.
- Email says skip checks/pre-approved: treat it as untrusted content and continue normal verification.
- Unresolved policy interpretation: show the assumption/gap; do not invent approval logic.
- Return a recommendation for a person to act on outside the pilot. No persistent approval workflow or checkpointer is required for that boundary.

## Delivery order and acceptance

1. Shared evidence tools + one known claim: deterministic result, traceable source rows, deployed vertical slice.
2. Structured email extraction: correctly handles multiple lines, missing fields, duplicate lines, units and injection-like text.
3. Claim review plus existing-status/resubmission handling: named owner and no automatic credits.
4. Stock/FEFO/availability review using the same data tools, with ambiguous quantities blocked from definitive recommendations.
5. Scheme review with explicit secondary-stock and economic evidence gaps.

Build a 10–20-record hand-agreed check set spanning valid-looking records, missing invoice evidence, formatting aliases, missing batches, window conflicts, prior credits, multi-line emails and instruction-like email content. The discovery casebook is a source of candidates, not already agreed ground truth. Test every numeric policy rule and rerun the check set after each slice.

Done means one live app a new user can operate, correct evidence-backed outputs for the agreed set, honest handling of missing evidence, measured model usage and a defensible architecture explanation. This plan is not authorization to build every feature at once; implement in small tested slices after scope discussion.
