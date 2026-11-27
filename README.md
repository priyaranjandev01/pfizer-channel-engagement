# The Pfizer Channel Engagement: learner pack

## Current application

- `frontend/`: React + Vite + TypeScript + Tailwind UI, adapted from the Lovable reference.
- `backend/`: FastAPI/LangGraph controller, shared evidence and Python claim screens.
- `discovery/`: document notes, reproducible analysis scripts and derived evidence.
- `data-pack/`: unchanged original company inputs.
- `ui-reference/Lovable_UI/`: unchanged design reference, not the application to run.

Run the UI:

```powershell
cd frontend
npm install
npm run dev
```

Start FastAPI in a second terminal from backend with
`.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000`.
Open http://127.0.0.1:5173/#claims. Claims Auditor now checks forms and original claim
IDs through Python. Batch Intelligence now queries the validated backend for product,
expiry, full supply history and related claims. Stock & Allocation now screens dated
inventory for stockouts, high cover and expiry exposure, with evidence-backed CDC
reallocation scenarios for human review. Scheme Review checks registered code, SKU,
validity, purchase minimums and conditional free packs, flagging unclear terms.
Overview now loads those shared backend calculations and evidence, with recorded
claim-status counts and separately labelled stock/claim dates. Mailbox now supports OpenRouter extraction, quoted-field review and
human-confirmed Python audits. No credit is issued or record changed.
Run `npm run build` for the frontend production check. See `frontend/README.md`
and `backend/README.md` for details. The original `starter/` directory was renamed `backend/`.

## Installable app and deployment

The production UI includes a web manifest, install icons and a service worker.
Only the generic reconnect page is stored offline; API responses, business data,
chat messages and application pages are fetched from the network. Installation is
offered where the browser supports it. App updates wait for an explicit reload.
Service-worker registration is production-only; use `npm run build` followed by
`npm run preview` inside `frontend` to check it locally. Run `npm run test:pwa`
for the offline/cache policy checks.

Vercel deploys from the repository root using `vercel.json`. The React build and
the FastAPI entrypoint `api.py` share the same origin; `/api/*` routes to Python.
The validated `discovery/cleaned` bundle is packaged with the API. `.vercelignore`
excludes local secrets, recordings, original PDFs, development dependencies and
unused analysis exports. Configure `OPENROUTER_API_KEY` as a server-side Vercel
environment variable before deploying. Do not use a `VITE_` prefix for provider keys.
`CHAT_MODEL` and `EXTRACTION_MODEL` optionally override the configured defaults.

From the repository root, sign in using `npx vercel login`, then link/deploy using
`npx vercel`. Promote the tested deployment using `npx vercel --prod`. Keep the
repository private. Deployment verification should check `/api/health`, each
workflow, installation and update behaviour, and the generic offline page.

## Original learner-pack guide

Start with `01_readers_guide.pdf`, then read `02_project_brief.pdf`.

**Submissions open on Fri 20 Nov. The deadline is Sun 22 Nov, end of day. Projects submitted after the deadline will not be considered for evaluation.**

| File | What it is |
|---|---|
| `01_readers_guide.pdf` | What is in the pack, what is missing on purpose, and how to work through it |
| `02_project_brief.pdf` | The goal, what you hand in, what you can use, limits, and how you are evaluated |
| `03_build_and_deploy_guide.pdf` | Building with an AI coding agent, folder layout, frontend, and deploying on Vercel step by step |
| `data-pack/01` to `06` | Six client documents |
| `data-pack/data/` | Seven raw extracts from the client's systems |
| `data-pack/voice-notes/` | Six recordings forwarded by field, CFA and office staff |
| `backend/` | Original optional starter, relocated for the React/FastAPI project layout |

Fictional teaching case created by FDE Academy. Pfizer Limited is not involved. Keep your repository private.

Savings & Opportunities is a separate seventh screen at /#savings. It contains the
expiry-prevention scenario formerly shown on Overview, historical credit-review
candidates, scheme-efficiency sensitivity, and unquantified allocation/operating/
processing opportunities. Overview links to this workspace. Estimated, validated
and realised benefits stay separate; no combined savings total is asserted.

Ask Sankalp at /#chat adds a thin OpenRouter explanation interface. It chooses
existing read-only Python tools and displays cited results; hosted-processing consent
is required. Business calculations and policy checks remain in the existing rules.

Chat requests JSON final replies through its instructions, validated against `ModelAnswer` in
`backend/agent/chat_response.py`: response_type, summary, evidence_ids and referenced
sections. Invalid schema, response types or references fall back to Python-rendered
source facts without another model call. This validates structure and references;
it does not prove every sentence. The Python-generated record/check sections remain
authoritative.

Responses include `structured`: summary, typed sections, missing_information,
lookup_completed, coverage and explanation_source. Coverage describes returned
records and evidence gaps, not complete real-world history or claim approval.
React paginates every returned batch claim/supply row with original CSV provenance;
flagged repeats remain visible with inclusion labels. Overlapping batch tools render
one summary while retaining both traces. JSON mode is sent through extra_body,
which merges into the HTTP request without selecting the SDK auto-parser that
rejects the existing non-strict tool definitions. A regression test exercises the
real SDK with mocked HTTP transport. Structured evidence_ids supply source markers
even when the model omits duplicate inline citations. Each checked turn also gives
the model the expected response_type; batch traces reuse get_batch_intelligence.
After explicit user authorization, live real-data status CLM-2608-02345 and batch
A2530386 tests returned model-written summaries with checked Python record sections.
The batch history retained all 12 claim and 170 supply source rows (168 included).
