"""Invoice code suggestions retain source facts without changing email assertions."""
from copy import deepcopy
from agent.claim_tools import invoice_identity_suggestion, lookup_batch, lookup_invoice, enrich_email_report
from agent.extraction import EmailLine, ExtractedEmail, ExtractionReport, QuotedField, prepare_lines

FIELDS = {'batch_no':'L2420268','original_invoice_ref':'INV/N02/2505/036911'}


def sources():
    return lookup_invoice.invoke({'invoice_ref':FIELDS['original_invoice_ref'],'batch_no':FIELDS['batch_no']}), lookup_batch.invoke({'batch_no':FIELDS['batch_no']})


def test_split_supply_rows_can_agree_on_a_single_invoice_identity():
    invoice,batch = sources()
    result = invoice_identity_suggestion(invoice,batch,FIELDS)
    assert result['status']=='unique' and len(result['matching_rows'])==2
    assert result['identity']=={'stockist_code':'STK0047','cnf_code':'CF-N02','sku_code':'PFL1202'}
    assert not result['field_conflicts']


def test_disagreeing_invoice_identities_and_batch_skus_block_use():
    invoice,batch = sources()
    conflict = deepcopy(invoice)
    conflict['matching_invoice_records'][1]['values']['stockist_code']='STK0043'
    assert invoice_identity_suggestion(conflict,batch,FIELDS)['identity'] is None
    mismatch=deepcopy(batch)
    mismatch['batch_records'][0]['values']['sku_code']='PFL1503'
    assert invoice_identity_suggestion(invoice,mismatch,FIELDS)['status']=='needs_review'


def test_conflicting_email_codes_are_reported_not_overwritten():
    invoice,batch = sources()
    fields={**FIELDS,'stockist_code':'STK0043'}
    result=invoice_identity_suggestion(invoice,batch,fields)
    assert result['field_conflicts']==['stockist_code']
    assert fields['stockist_code']=='STK0043'


def test_enrichment_keeps_suggested_codes_separate_from_quoted_fields():
    text='Return batch L2420268, invoice INV/N02/2505/036911, 43 boxes.'
    q=lambda t:QuotedField(text=t,quote=t)
    extraction=ExtractedEmail(request_type='new_claim',request_evidence='Return',lines=[
        EmailLine(line_evidence=text,batch_no=q(FIELDS['batch_no']),original_invoice_ref=q(FIELDS['original_invoice_ref']),qty_claimed=q('43'),quantity_unit=q('boxes'))])
    report=ExtractionReport(state='ready',model='test',extraction=extraction,prepared_lines=prepare_lines(extraction))
    line=enrich_email_report(report).prepared_lines[0]
    assert line.tool_results['invoice_identity']['identity']['stockist_code']=='STK0047'
    assert not {'stockist_code','cnf_code','sku_code'}.intersection(line.fields)
    assert line.fields['qty_claimed']==43 and line.fields['quantity_unit']=='boxes'
