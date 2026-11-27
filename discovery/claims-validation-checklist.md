# Claims acceptance baseline — 25 November 2026

Scope is frozen for the mini-project: structured single-line claim screening,
email extraction with independent request items, exact record/status lookup,
invoice/batch and name/batch candidate searches, source evidence and human review.
No registration, credit-note issuance, payment, final approval or rejection occurs.
Stock, scheme execution and chat are outside this validation slice.

## Result

- PASS: 166 backend regression tests.
- PASS: eight API acceptance scenarios below.
- PASS: production frontend build; existing large-bundle advisory remains.
- PASS: browser checks of form calculations, editing, missing fields, stockist
  confirmation, recorded reviews, mixed-item isolation, backend failure and recovery.
- Original and cleaned CSV hashes remained unchanged during the acceptance run.
- One UI defect found and fixed: repeating an email review no longer leaves an
  old audit result underneath a failed request. Other items retain their own results.

The machine-readable run is `claims-validation-results.json`. It separates actual
observations from evidence gaps. API email scenarios simulate provider JSON while
running the real validation, graph, evidence retrieval and policy screens. They
do not establish hosted model extraction quality. A separate live browser check
used a constructed four-request email and OpenRouter, not a source company email:
one demo new claim, an unknown status ID, a batch-only resubmission reference and
a transport question. The selected Matrix Medicos mailbox name stayed local.

## Repeat the eight cases

1. **Complete new claim — PASS**
   Submit no claim number, stockist STK0016, C&F CF-N01, SKU PFL1401, batch
   J2440123, date 2026-08-25, Near expiry, 447 packs, claimed expiry 2026-08-31,
   invoice INV/N01/2503/030759 and amount 44118.90. Expected reconstruction:
   **447 × 98.70 = INR 44,118.90**. Invoice, timing, quantity and valuation checks
   pass. Overall needs information: documentary approval and earlier-claim
   entitlement still require review. A complete form is not a complete evidence pack.

2. **Missing invoice — PASS; client evidence required**
   Load CLM-2605-04488 in Claims Auditor and Check claim form. Expect
   **INR 26,846.40**, needs information, and a request for the dated batch purchase
   ledger and written Area Manager approval. CSV remarks or a manager's name do
   not establish claim-linked approval. Editing quantity to 2458 clears old findings
   and flags one pack above the observed 2457 packs. Review original record restores
   the recorded 272-pack result while preserving the edited draft.

3. **Missing or unknown batch — PASS; client evidence required**
   Remove the batch from a new-claim form: submission is blocked (API HTTP 422).
   A new-claim email saying the batch is unknown must keep that field empty and
   require clarification. Enter F244O122 (letter O) in the saved example: the batch
   is not corrected to F2440122; batch/timing checks require review. No candidate
   based on a purchase month proves what is inside sealed return cartons.

4. **Known claim status and review — PASS**
   Look up CLM-2608-02345. Expect **Pending**, claim date 2026-08-25, quantity 447,
   no recorded credit note, and expiry_claims.csv source row **4243**. Review opens
   ten record checks, brings them into view and preserves recorded status separately
   from screening findings. Status lookup itself does not run an approval audit.

5. **Unknown claim status — PASS**
   Look up CLM-9999-99999. Expect no source record, not an invented status.
   Direct record review returns HTTP 404. Explain that the supplied extract may
   be incomplete; not found does not prove no submission exists.

6. **Name and batch with duplicate stockist names — PASS**
   Matrix Medicos + A2530386 shows STK0028 (Varanasi) and STK0143 (Vijayawada).
   STK0028 has no matching claim; STK0143 has **CLM-2607-02943**, dated 2026-07-20,
   206 recorded packs, Credited, expiry_claims.csv row **4010**. Browser verified
   Review is disabled before stockist confirmation and enabled after selecting
   Vijayawada. Neither the name, quantity nor mailbox hint authenticates the sender.

7. **Resubmission of a credited claim — PASS; reconciliation evidence required**
   CLM-2607-02943 must remain **Credited**, with **CN/S02/2609/84578**, issued
   2026-09-05, even if the message says the credit note was not received.
   Check delivery/reconciliation; do not generate another credit. Browser verified
   its review opens ten checks with the missing-invoice/documentary gaps retained.

8. **Multiple and mixed requests — PASS**
   Acceptance input contains three claim rows (142, 134 and 42 packs), a status
   enquiry and another question. All five retain their own quantities, references
   and request types. Existing regressions also cover resubmissions and all four
   supported claim categories. Browser live input contained four different request
   types. Changing one item's quantity/type preserved other items' completed reviews.
   Other questions stay visible for team response; the app does not invent an answer
   or submit them as claims. Maximum supported extraction size is 20 items.

## Failure and recovery checks

Stop only the backend terminal, then repeat an existing email review. Expect a
clear error and **no old audit findings for that item**. Other item results may
remain because their own inputs have not changed. Restart the backend and retry:
the error clears and the record review returns. Browser checked this sequence.

Date inputs were checked with keyboard entry and a subsequent form re-render.
The automation library's date `fill` changed the DOM value without persisting it
in React; keyboard entry persisted correctly and matched the API results. This was
a test-input issue, not a change to claim-date parsing or policy behavior.

## Run locally

From the project root in PowerShell:

```powershell
cd backend
.\.venv\Scripts\python.exe validate_claims.py
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
.\.venv\Scripts\python.exe -m pytest tests -q
```

The acceptance runner needs the existing backend dependencies and validated data
bundle, but does not need a running server or provider key. It exits nonzero if a
scenario fails or a source CSV changes. It rewrites only its JSON report.
For the frontend, run `npm run build` from `frontend`.

## Evidence gaps and baseline limits

- Missing signed forms, physical/challan/LR evidence, receipt dates and written
  claim-linked approvals remain explicit gaps, not software failures.
- Sender identity, stockist appointment/licence validity, remaining entitlement
  after earlier returns, and credit-note receipt need independent confirmation.
- Pack conversion is human-confirmed. Month-only expiry comparison does not invent
  a day; generic expiry wording does not decide a claim category.
- Calculations use the supplied case-master PTS and observed supply with stated
  coverage limits. Findings are not established overpayments or savings.
- The latest claim date in the supplied file is 2026-09-30. This is coverage
  information, not the date of a matching claim or proof of a complete register.
- Hosted extraction is nondeterministic. Invalid/incomplete quotations must remain
  corrected, omitted with warnings, or rejected; this baseline is not a guarantee
  for every future email format or a production security certification.

New features and newly discovered business scenarios go on the next-slice list.
Reopen this baseline only for a reproducible failure or corrected policy/evidence.
