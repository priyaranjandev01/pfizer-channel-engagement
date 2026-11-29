"""Run eight live, read-only presentation checks; no source records are changed."""
import json
from datetime import datetime, timezone
from pathlib import Path

from agent.chat import ChatRequest, run_chat

CASES = [
    ("Recorded claim status", "answered_from_records", "What is the recorded status of CLM-2608-02345? Give its claim date and source evidence."),
    ("Batch history", "answered_from_records", "Trace batch A2530386. Show its product, recorded expiry and related claim history."),
    ("Invoice lookup", "answered_from_records", "Look up invoice INV/N02/2506/039882 for batch D2500228. Give the recorded stockist code, paid quantity and free quantity, with evidence. This is a record lookup, not a new claim audit."),
    ("Registered scheme terms", "answered_from_records", "Look up the registered terms for QS-FY27Q2-A: validity dates, eligible SKU codes and paid/free ratio. Only report circular terms; I am not asking to approve an order."),
    ("Stock and cover lookup", "answered_from_records", "From the latest stock snapshot, show recorded stock and calculated months of cover for Kolkata, SKU PFL1401. Give the snapshot date and source evidence. Do not propose or approve a transfer."),
    ("Missing claim evidence", "needs_human_review", "Audit claim CLM-2605-04488. What evidence is missing and who needs to review it?"),
    ("Missing batch", "needs_human_review", "Sir, the Amlo 5 we got in April 2024 is near expiry, 168 strips. We do not have the batch written down; the cartons are already sealed for return. Please process. What do you need from me?"),
    ("Ambiguous stockist", "needs_human_review", "Matrix Medicos is resending its claim for batch A2530386, 206 strips. Find possible earlier claims using the stockist name and batch, and tell me if identity needs confirmation."),
]


def assess(index, data):
    """Case-specific acceptance checks against known source values and routing."""
    answer = data['answer']
    traces = data['tool_calls']
    ok = all(t['status'] == 'ok' for t in traces)
    checks = {
        'hosted_model_returned': bool(data['model_calls']) and data['state'] not in {'unavailable', 'limit_reached'},
        'no_failed_tools': ok,
    }
    if index == 0:
        checks['source_status_date'] = 'Pending' in answer and '2026-08-25' in answer
        checks['original_source_row'] = any(r['source_row'] == 4243 for t in traces for r in t['result'].get('records', []))
    elif index == 1:
        checks['batch_dates_and_included_counts'] = all(v in answer for v in ['2026-06-30', '168 included sales', '12 included claim'])
        checks['no_source_count_mislabel'] = '170 included' not in answer
    elif index == 2:
        checks['invoice_identity_quantities'] = all(v in answer for v in ['STK0043', '805', '161'])
    elif index == 3:
        checks['targeted_circular_terms'] = all(v in answer for v in ['QS-FY27Q2-A', '2026-09-22', '2026-09-30', '10 paid + 2 free', 'PFL1002'])
        checks['no_order_audit'] = bool(traces) and all(t['name'] == 'get_registered_schemes' for t in traces)
    elif index == 4:
        checks['exact_stock_cover_snapshot'] = all(v in answer for v in ['40780', '5.58', '2026-09-30', 'PFL1401', 'Kolkata'])
    elif index == 5:
        audits = [t['result'] for t in traces if t['name'] == 'review_existing_claim']
        checks['missing_evidence_and_owner'] = bool(audits) and audits[0]['status'] == 'needs_information' and audits[0]['next_owner'] == 'Finance'
        checks['ledger_and_approval_gap_preserved'] = bool(audits) and any('ledger' in c['message'].lower() and 'manager' in c['message'].lower() for c in audits[0]['checks'])
    elif index == 6:
        checks['specific_batch_clarification'] = data['state'] == 'needs_clarification' and 'confirm the batch number' in answer and 'pack label' in answer
        checks['no_inferred_batch_lookup_or_audit'] = not traces and 'no claim audit or approval has run' in answer
    elif index == 7:
        names = [t['result'] for t in traces if t['name'] == 'find_claims_by_stockist_name']
        checks['ambiguity_not_silently_resolved'] = bool(names) and names[0]['requires_stockist_confirmation'] and len(names[0]['stockist_candidates']) == 2
        checks['human_confirmation_visible'] = 'confirm' in answer.lower() or 'confirmation' in answer.lower()
    return {'result': 'PASS' if all(checks.values()) else 'FAIL', 'checks': checks}


def main():
    output = Path(__file__).resolve().parents[1] / "discovery/presentation-chat-validation-results.json"
    report = {"run_at_utc": datetime.now(timezone.utc).isoformat(),
              "scope": "Live OpenRouter chat over local production code and validated source records. No simulated provider and no browser/deployed-service test.",
              "cases": []}
    if output.exists():
        baseline = output.with_name('presentation-chat-validation-before-fixes.json')
        if not baseline.exists():
            baseline.write_bytes(output.read_bytes())
    for index, (name, expected, prompt) in enumerate(CASES):
        print(f"RUN: {name}", flush=True)
        response = run_chat(ChatRequest(message=prompt, hosted_processing_consent=True))
        data = response.model_dump(mode="json")
        report["cases"].append({"case": name, "expected_category": expected,
                                "prompt": prompt, "response": data, 'assessment': assess(index, data)})
        output.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps({"case": name, "state": response.state,
                          "tools": [t["name"] for t in response.tool_calls],
                          "model_calls": response.model_calls, 'assessment': report['cases'][-1]['assessment'],
                          "answer": response.answer[:160]}, ensure_ascii=True), flush=True)
    passed = [c for c in report['cases'] if c['assessment']['result'] == 'PASS']
    report['summary'] = {'total': len(CASES), 'passed': len(passed), 'needs_correction': len(CASES)-len(passed),
                         'answered_from_records': sum(c['expected_category'] == 'answered_from_records' for c in passed),
                         'needs_human_review': sum(c['expected_category'] == 'needs_human_review' for c in passed)}
    output.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
    print(f"SUMMARY: {json.dumps(report['summary'])}\nREPORT: {output}", flush=True)


if __name__ == "__main__":
    main()
