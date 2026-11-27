"""Repeat the frozen claims acceptance checks. No hosted calls or source-data writes.

Run from the project root: backend/.venv/Scripts/python.exe backend/validate_claims.py
Email tests simulate provider JSON; real evidence lookup, graph and API still run.
The generated report is discovery/claims-validation-results.json.
"""
import hashlib
import json
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient
from app import app

ROOT = Path(__file__).resolve().parents[1]
client = TestClient(app)


def expect(condition, message):
    if not condition:
        raise AssertionError(message)


def post(payload, code=200):
    response = client.post('/api/workflows/review', json=payload)
    expect(response.status_code == code, f'Expected HTTP {code}, got {response.status_code}: {response.text[:300]}')
    return response.json()


def quote(text):
    return {'text': text, 'quote': text}


def email_request(text, intent, lines, sender=None):
    reply = {'request_type': intent, 'request_evidence': text, 'lines': lines}
    fake = SimpleNamespace(invoke=lambda messages: SimpleNamespace(content=json.dumps(reply), usage_metadata=None))
    with patch('agent.extraction.get_extraction_llm', return_value=fake):
        return post({'mode': 'claims', 'input_kind': 'email', 'email_text': text,
                     **({'sender_name': sender} if sender else {})})


def form(fields):
    return post({'mode': 'claims', 'input_kind': 'form', 'fields': fields})


def rules(body):
    return {check['rule_id']: check for check in body['checks']}


COMPLETE = dict(stockist_code='STK0016', cnf_code='CF-N01', sku_code='PFL1401',
                batch_no='J2440123', claim_date='2026-08-25', claim_type='Near expiry',
                qty_claimed=447, quantity_unit='packs', expiry_date_as_claimed='2026-08-31',
                original_invoice_ref='INV/N01/2503/030759', claim_value_inr='44118.90')


def complete_claim():
    body = form(COMPLETE)
    checks = rules(body)
    for name in ('invoice_identity', 'claim_window', 'quantity_ceiling', 'pts_valuation'):
        expect(checks[name]['outcome'] == 'pass', f'{name} did not pass')
    value = checks['pts_valuation']['calculations']['reconstructed_claim_value_inr']
    expect(Decimal(value) == Decimal('44118.90'), '447 x 98.70 must equal 44,118.90')
    expect(checks['required_evidence']['outcome'] == 'needs_review', 'Documents must not be approved by CSV checks')
    expect(body['model_calls'] == 0 and body['status'] == 'needs_information', 'Form must remain deterministic review support')
    return {'status': body['status'], 'value_inr': value, 'checks': len(body['checks']),
            'evidence_gap': 'Signed documents, receipt date, physical verification and Finance approval still require evidence.'}


def missing_invoice():
    body = form(dict(stockist_code='STK0025', cnf_code='CF-N01', sku_code='PFL1401',
                     batch_no='F2440122', claim_date='2026-05-12', claim_type='Near expiry',
                     qty_claimed=272, quantity_unit='packs', expiry_date_as_claimed='2026-05-31',
                     original_invoice_ref='', claim_value_inr='26846.40'))
    check = rules(body)['invoice_identity']
    expect(check['outcome'] == 'needs_review', 'Missing invoice must require evidence')
    expect('ledger' in check['message'].lower() and 'manager' in check['message'].lower(), 'Alternative evidence route missing')
    expect(Decimal(rules(body)['pts_valuation']['calculations']['reconstructed_claim_value_inr']) == Decimal('26846.40'), 'Wrong PTS value')
    return {'status': body['status'], 'invoice_check': check['message'], 'evidence_gap': 'Dated batch ledger and written claim-linked Area Manager approval are not supplied.'}


def missing_batch():
    fields = {key: value for key, value in COMPLETE.items() if key != 'batch_no'}
    body = post({'mode':'claims', 'input_kind':'form', 'fields':fields}, code=422)
    expect(any('batch_no' in issue['loc'] for issue in body['detail']), 'Missing batch must block form submission')
    text = 'New Near expiry claim, 168 strips. Batch unknown.'
    result = email_request(text, 'new_claim', [{'line_evidence':text, 'qty_claimed':quote('168'), 'quantity_unit':quote('strips')}])
    item = result['email_extraction']['prepared_lines'][0]
    expect('batch_no' not in item['fields'] and 'batch_no' in item['missing_fields'], 'Batch was inferred')
    expect(not item['tool_results'], 'Unknown batch must not launch a batch-only search')
    return {'form_http':422, 'extracted_batch':None, 'evidence_gap':'Obtain batch identity; a purchase-month candidate does not establish the contents of sealed cartons.'}


def known_status():
    text = 'Status CLM-2608-02345 please.'
    body = email_request(text, 'status_enquiry', [])
    lookup = body['email_extraction']['prepared_lines'][0]['tool_results']['lookup_claim_status']
    record = lookup['records'][0]
    expect(record['values']['status'] == 'Pending' and record['source_row'] == 4243, 'Wrong known claim status/source')
    expect(not body['checks'], 'Status lookup must not automatically audit or approve')
    review = post({'mode':'claims','input_kind':'record','record_id':'CLM-2608-02345'})
    expect(len(review['checks']) == 10, 'Review button API must return all 10 record checks')
    return {'claim_no':'CLM-2608-02345', 'recorded_status':'Pending', 'source_row':4243, 'review_checks':10}


def unknown_status():
    text = 'Status CLM-9999-99999 please.'
    body = email_request(text, 'status_enquiry', [])
    lookup = body['email_extraction']['prepared_lines'][0]['tool_results']['lookup_claim_status']
    expect(not lookup['found'] and not lookup['records'], 'Unknown status must not be invented')
    post({'mode':'claims','input_kind':'record','record_id':'CLM-9999-99999'}, code=404)
    return {'found':False, 'record_http':404, 'limitation':'Not found in the supplied extract does not prove no submission exists.'}


def ambiguous_name():
    text = 'Resending batch A2530386, 206 strips.'
    body = email_request(text, 'resubmission', [{'line_evidence':text,'batch_no':quote('A2530386')}], 'Matrix Medicos')
    item = body['email_extraction']['prepared_lines'][0]
    result = item['tool_results']['find_claims_by_name']
    groups = {group['stockist']['values']['stockist_code']:group for group in result['stockist_candidates']}
    expect(set(groups) == {'STK0028','STK0143'}, 'Both same-name stockists must be shown')
    expect(not groups['STK0028']['candidates'], 'No unrelated Varanasi claim may be substituted')
    expect(groups['STK0143']['candidates'][0]['values']['claim_no'] == 'CLM-2607-02943', 'Wrong Vijayawada candidate')
    expect(result['requires_stockist_confirmation'] and 'stockist_code' not in item['fields'], 'Name must not become authenticated identity')
    return {'stockist_candidates':list(groups), 'candidate_claim':'CLM-2607-02943', 'confirmation_required':True}


def credited_resubmission():
    text = 'Resending claim CLM-2607-02943. Credit note not received.'
    body = email_request(text, 'resubmission', [{'line_evidence':text,'claim_no':quote('CLM-2607-02943')}])
    record = body['email_extraction']['prepared_lines'][0]['tool_results']['lookup_claim_status']['records'][0]
    expect(record['values']['status'] == 'Credited', 'Sender wording must not replace recorded status')
    expect(record['values']['credit_note_no'] == 'CN/S02/2609/84578', 'Credit-note evidence missing')
    return {'recorded_status':'Credited','credit_note':'CN/S02/2609/84578','issued_date':'2026-09-05',
            'evidence_gap':'Confirm credit-note delivery and reconciliation; issuance does not establish receipt.'}


def mixed_email():
    rows = ['New claim DEMO-B1, 142 packs, invoice INV-DEMO-1.',
            'New claim DEMO-B2, 134 packs, invoice INV-DEMO-2.',
            'New claim DEMO-B3, 42 packs, invoice INV-DEMO-3.',
            'Status CLM-9999-99999 please.', 'Please explain transport charges.']
    lines = [{'line_evidence':row,'request_type':'new_claim','request_evidence':'New claim',
              'batch_no':quote(f'DEMO-B{i}'),'qty_claimed':quote(str(qty)),
              'quantity_unit':quote('packs'),'original_invoice_ref':quote(f'INV-DEMO-{i}')}
             for i,(row,qty) in enumerate(zip(rows[:3],(142,134,42)),1)]
    lines += [{'line_evidence':rows[3],'request_type':'status_enquiry','request_evidence':'Status','claim_no':quote('CLM-9999-99999')},
              {'line_evidence':rows[4],'request_type':'other','request_evidence':rows[4]}]
    body = email_request('\n'.join(rows), 'mixed', lines)
    items = body['email_extraction']['prepared_lines']
    expect(len(items) == 5, 'All five requests must remain separate')
    expect([item['fields'].get('qty_claimed') for item in items[:3]] == [142,134,42], 'Row quantities were mixed')
    expect([item['request_type'] for item in items] == ['new_claim']*3+['status_enquiry','other'], 'Wrong per-item routing')
    expect('lookup_claim_status' in items[3]['tool_results'] and set(items[4]['tool_results']) == {'routing'}, 'Status/other got wrong tools')
    return {'items':5,'quantities':[142,134,42],'types':[item['request_type'] for item in items]}


def main():
    paths = sorted([*(ROOT/'data-pack/data').glob('*.csv'), *(ROOT/'discovery/cleaned').glob('*.csv')])
    hashes = lambda: {str(path.relative_to(ROOT)):hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}
    before = hashes()
    cases = []
    for name, check in [('Complete new claim',complete_claim),('Missing invoice',missing_invoice),
                        ('Missing batch',missing_batch),('Known status and review',known_status),
                        ('Unknown status',unknown_status),('Ambiguous stockist name',ambiguous_name),
                        ('Credited resubmission',credited_resubmission),('Multiple and mixed requests',mixed_email)]:
        try:
            cases.append({'case':name,'result':'PASS','observed':check()})
        except Exception as err:
            cases.append({'case':name,'result':'FAIL','error':str(err)})
        print(f"{cases[-1]['result']}: {name}")
    unchanged = before == hashes()
    report = {'run_at_utc':datetime.now(timezone.utc).isoformat(),
              'scope':'API acceptance with simulated hosted extraction; real validated evidence and rules. Not a live LLM or browser test.',
              'cases':cases,'source_csvs_unchanged':unchanged,'csv_sha256':before}
    output = ROOT/'discovery/claims-validation-results.json'
    output.write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(f"Source CSVs unchanged: {unchanged}\nReport: {output}")
    return 0 if unchanged and all(case['result']=='PASS' for case in cases) else 1


if __name__ == '__main__':
    raise SystemExit(main())
