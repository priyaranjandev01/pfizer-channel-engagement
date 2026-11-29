"""Missing-batch purchase hints stay candidates until a person confirms the goods."""
import pytest

from agent.claim_tools import enrich_email_report, find_purchase_candidates
from agent.extraction import EmailLine, ExtractedEmail, ExtractionReport, QuotedField, prepare_lines, validate_grounding


def quote(text):
    return QuotedField(text=text, quote=text)


def test_real_abbreviation_strength_month_and_ambiguous_name_search():
    result = find_purchase_candidates.invoke({'product_text': 'Amlo 5', 'purchase_month': '2024-04', 'stockist_name': 'New Medicos'})
    assert {r['values']['stockist_code'] for r in result['stockist_candidates']} == {'STK0043', 'STK0078'}
    assert [r['values']['sku_code'] for r in result['sku_candidates']] == ['PFL1503']
    assert result['total_candidates'] == 1 and result['requires_confirmation']
    candidate = result['candidates'][0]
    assert candidate['invoice']['values']['invoice_no'] == 'INV/N02/2404/000599'
    assert candidate['invoice']['values']['batch_no'] == 'L2350331'
    assert candidate['invoice']['values']['invoice_date'] == '2024-04-02'
    assert candidate['invoice']['source_file'] == 'primary_sales.csv'
    assert candidate['batch_records'][0]['source_file'] == 'batch_master.csv'


def test_explicit_stockist_cannot_fall_back_to_other_same_name_customer():
    result = find_purchase_candidates.invoke({'product_text': 'Amlo 5', 'purchase_month': '2024-04',
        'stockist_code': 'STK0078', 'stockist_name': 'New Medicos'})
    assert result['candidates'] == []
    assert [r['values']['stockist_code'] for r in result['stockist_candidates']] == ['STK0078']


def test_unknown_identity_and_different_strength_do_not_infer_purchases():
    no_identity = find_purchase_candidates.invoke({'product_text': 'Amlo 5', 'purchase_month': '2024-04'})
    assert not no_identity['candidates'] and not no_identity['stockist_candidates']
    wrong_strength = find_purchase_candidates.invoke({'product_text': 'Amlo 999', 'purchase_month': '2024-04', 'stockist_name': 'New Medicos'})
    assert not wrong_strength['sku_candidates'] and not wrong_strength['candidates']


def test_purchase_hints_are_grounded_and_do_not_fill_verified_claim_fields():
    text = 'The Amlo 5 we got in April 2024 is near expiry, 168 strips. Batch unknown.'
    extracted = ExtractedEmail(request_type='new_claim', request_evidence='near expiry', lines=[
        EmailLine(line_evidence=text, product_text=quote('Amlo 5'), purchase_month=quote('April 2024'),
                  qty_claimed=quote('168'), quantity_unit=quote('strips'))])
    validate_grounding(extracted, text)
    report = ExtractionReport(state='ready', model='test', extraction=extracted, prepared_lines=prepare_lines(extracted))
    enriched = enrich_email_report(report, 'New Medicos')
    line = enriched.prepared_lines[0]
    assert line.fields['purchase_month'] == '2024-04'  # month precision, no inferred day
    assert line.fields['qty_claimed'] == 168 and line.fields['quantity_unit'] == 'strips'
    assert not {'batch_no', 'original_invoice_ref', 'stockist_code', 'sku_code', 'claim_date'}.intersection(line.fields)
    assert 'batch_no' in line.audit_missing_fields
    assert line.tool_results['purchase_candidates']['total_candidates'] == 1
    assert not report.prepared_lines[0].tool_results  # original report also stays unchanged


def test_product_and_month_cannot_be_borrowed_from_another_item():
    line = EmailLine(line_evidence='Return 168 strips.', product_text=quote('Amlo 5'), purchase_month=quote('April 2024'))
    extracted = ExtractedEmail(request_type='new_claim', request_evidence='Return', lines=[line])
    with pytest.raises(ValueError, match='outside its line'):
        validate_grounding(extracted, 'Return 168 strips.\nOther item: Amlo 5 purchased April 2024.')


def test_underspecified_month_is_not_guessed():
    with pytest.raises(ValueError):
        find_purchase_candidates.invoke({'product_text': 'Amlo 5', 'purchase_month': 'April', 'stockist_name': 'New Medicos'})
