"""Scheme boundary tests: literal register, ambiguous terms and read-only API."""
from pathlib import Path
import hashlib

import pytest
from fastapi.testclient import TestClient
from agent.schemas import SchemeForm, SourceRecord
from agent.scheme_register import registered_schemes, POLICY_SOURCE
from agent.rules import review_scheme_order
from agent.evidence import get_evidence_store
from app import app
import agent.graph as graph_module


def row(file,n,**values):
    return SourceRecord(source_file=file,source_row=n,values={k:str(v) for k,v in values.items()},provisional_analysis_included=True)


def form(**values):
    return SchemeForm(**dict(dict(scheme_code='QS-FY27Q2-A',stockist_code='STK1',sku_code='PFL1001',invoice_date='2026-09-22',paid_packs=200),**values))


def bundle():
    return {'history_start':'2026-06-01','history_end_exclusive':'2026-09-01',
        'data_snapshot':{'date_ranges':{'primary_sales.invoice_date':{'min':'2024-04-01','max':'2026-09-30'}}},
        'evidence':{'stockist_records':[row('stockist_master.csv',2,stockist_code='STK1')],
            'sku_records':[row('sku_master.csv',2,sku_code='PFL1001')], 'invalid_date_records':[],
            'purchase_records':[row('primary_sales.csv',i+2,invoice_date=f'2026-{m:02}-15',invoiced_qty=100,free_qty=20) for i,m in enumerate([6,7,8])]}}


def run(data=None,**values):
    return review_scheme_order(data or bundle(),form(**values))


def checks(result):
    return {c.rule_id:c for c in result['checks']}


def test_register_is_literal_and_versioned():
    entries=registered_schemes()
    assert len(entries)==18 and len({s['scheme_code'] for s in entries})==18
    assert entries[0]['free_ratio']==1 and entries[1]['free_ratio']==1
    assert entries[2]['free_ratio']==2 and entries[3]['free_ratio']==1
    assert entries[0]['valid_from']=='2024-06-22' and entries[0]['valid_to']=='2024-06-30'
    assert entries[-1]['scheme_code']=='QS-FY27Q2-B'
    path=Path(__file__).resolve().parents[2]/POLICY_SOURCE['source_file']
    assert hashlib.sha256(path.read_bytes()).hexdigest()==POLICY_SOURCE['source_sha256']


@pytest.mark.parametrize('invoice_date,outcome',[('2026-09-21','conflict'),('2026-09-22','pass'),('2026-09-30','pass'),('2026-10-01','conflict'),('2026-08-25','conflict')])
def test_inclusive_quarter_window(invoice_date,outcome):
    assert checks(run(invoice_date=invoice_date))['validity_window'].outcome==outcome


def test_wrong_tier_unknown_code_and_unknown_master():
    assert checks(run(scheme_code='QS-FY27Q2-B'))['eligible_sku'].outcome=='conflict'
    unknown=run(scheme_code='QS-FY28Q1-A')
    assert checks(unknown)['scheme_code'].outcome=='needs_review'
    assert unknown['scheme_review']['conditional_free_packs'] is None
    data=bundle();data['evidence']['stockist_records']=[]
    assert checks(run(data))['stockist_identity'].outcome=='needs_review'


@pytest.mark.parametrize('paid,outcome',[(149,'conflict'),(150,'needs_review'),(179,'needs_review'),(180,'pass')])
def test_minimum_both_bases_without_average_rounding(paid,outcome):
    result=run(paid_packs=paid)
    rule=checks(result)['minimum_purchase']
    assert rule.outcome==outcome
    assert rule.calculations['minimum_paid_basis']=='150'
    assert rule.calculations['minimum_paid_plus_free_basis']=='180'


@pytest.mark.parametrize('change',['missing_month','invalid_qty','excluded_repeat','coverage','invalid_date'])
def test_history_gaps_never_become_verified_zero(change):
    data=bundle()
    if change=='missing_month':data['evidence']['purchase_records'].pop()
    if change=='invalid_qty':data['evidence']['purchase_records'][0].values['invoiced_qty']='bad'
    if change=='excluded_repeat':data['evidence']['purchase_records'][0].provisional_analysis_included=False
    if change=='coverage':data['data_snapshot']['date_ranges']['primary_sales.invoice_date']['min']='2026-07-01'
    if change=='invalid_date':data['evidence']['invalid_date_records']=[row('primary_sales.csv',999,invoice_date='bad')]
    assert checks(run(data))['minimum_purchase'].outcome=='needs_review'
    assert run(data)['scheme_review']['history_issues']


def test_conditional_entitlement_and_no_rounding_guess():
    result=run(proposed_free_packs=40)
    assert result['scheme_review']['conditional_free_packs']==40
    assert checks(result)['free_quantity'].outcome=='pass'
    assert checks(run(proposed_free_packs=41))['free_quantity'].outcome=='conflict'
    fractional=run(paid_packs=201)
    assert fractional['scheme_review']['unrounded_ratio_result']=='40.2'
    assert fractional['scheme_review']['conditional_free_packs'] is None
    assert checks(fractional)['free_quantity'].outcome=='needs_review'
    assert run(paid_packs=100)['scheme_review']['conditional_free_packs'] is None
    assert all(checks(result)[key].outcome=='needs_review' for key in ['stock_norm','approvals_and_cap'])


def test_history_is_same_stockist_sku_across_cnfs_and_excludes_proposed_month():
    store=get_evidence_store();data=store.scheme_evidence(form(stockist_code='STK0025'))
    for r in data['evidence']['purchase_records']:
        assert r.values['stockist_code']=='STK0025' and r.values['sku_code']=='PFL1001'
        assert '2026-06-01'<=r.values['invoice_date']<'2026-09-01'
    assert data['evidence']['purchase_records']


def test_api_catalog_and_graph_never_call_model(monkeypatch):
    monkeypatch.setattr(graph_module,'get_llm',lambda:pytest.fail('No model on scheme route'))
    client=TestClient(app)
    catalog=client.get('/api/schemes/catalog').json()
    assert len(catalog['schemes'])==18 and len(catalog['skus'])==36
    response=client.post('/api/workflows/review',json={'mode':'schemes','input_kind':'form','fields':form(stockist_code='STK0025').model_dump(mode='json')})
    assert response.status_code==200
    body=response.json()
    assert body['status']=='scheme_review_ready' and body['model_calls']==0
    assert body['executed_nodes']==['accept_request','review_scheme','format_response']
    assert body['evidence']['purchase_records'] and len(body['checks'])==8
    assert body['scheme_review']['assessment'] in ['needs_information','potential_conflict']


@pytest.mark.parametrize('change',[{'paid_packs':True},{'paid_packs':1.5},{'paid_packs':0},{'invoice_date':'09/22/2026'},{'approve':True},{'proposed_free_packs':-1}])
def test_bad_scheme_inputs_rejected(change):
    fields=form().model_dump(mode='json');fields.update(change)
    assert TestClient(app).post('/api/workflows/review',json={'mode':'schemes','input_kind':'form','fields':fields}).status_code==422
