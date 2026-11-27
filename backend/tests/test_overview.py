"""Dashboard consistency tests: shared workflow results and recorded provenance."""
from fastapi.testclient import TestClient
from app import app
from agent.claim_tools import get_stock_allocation, lookup_claim_status
from agent.evidence import get_evidence_store, EvidenceUnavailable, EvidenceStore
from agent.schemas import SourceRecord
import agent.graph as graph_module
import agent.claim_tools as tools
from agent.rules import quarterly_return_rates, pts_valuation, claim_value_summary, expiry_prevention_opportunity


def test_overview_exactly_reuses_stock_and_scheme_sources(monkeypatch):
    monkeypatch.setattr(graph_module,'get_llm',lambda:(_ for _ in ()).throw(AssertionError('No model')))
    client=TestClient(app)
    response=client.get('/api/overview')
    assert response.status_code==200
    body=response.json();stock=get_stock_allocation.invoke({})
    assert body['stock']['stock_review']==stock['stock_review']
    assert body['stock']['evidence']=={key:[r.model_dump() for r in rows] for key,rows in stock['evidence'].items()}
    assert body['stock']['data_snapshot']==stock['data_snapshot']
    assert body['model_calls']==0
    catalog=client.get('/api/schemes/catalog').json()
    assert body['schemes']['registered_count']==len(catalog['schemes'])==18
    assert body['schemes']['policy_source']==catalog['policy_source']
    assert body['schemes']['valid_on_stock_date']==[s for s in catalog['schemes'] if s['valid_from']<='2026-09-30'<=s['valid_to']]


def test_claim_summary_matches_same_records_and_status_tool():
    claims=get_evidence_store().claim_register_summary()
    assert sum(s['count'] for s in claims['statuses'])==claims['included_entries']
    assert all(s['count']==len(s['source_rows']) for s in claims['statuses'])
    assert claims['pending_entries']==360 and claims['pending_over_30_entries']==129
    assert claims['pending_age_cutoff']=='2026-09-30'
    assert len(claims['oldest_pending_records'])==25
    for row in claims['oldest_pending_records'][:2]:
        lookup=lookup_claim_status.invoke({'claim_no':row.values['claim_no']})
        assert row.model_dump() in lookup['records']
        assert row.values['status']=='Pending'
    claims['oldest_pending_records'][0].values['status']='modified'
    assert get_evidence_store().claim_register_summary()['oldest_pending_records'][0].values['status']=='Pending'


def test_claim_age_boundaries_invalid_dates_and_excluded_repeats():
    def row(n,status,claimed,include=True,claim='CLM'):
        return SourceRecord(source_file='expiry_claims.csv',source_row=n,values={'claim_no':f'{claim}{n}','claim_date':claimed,'status':status},provisional_analysis_included=include)
    store=object.__new__(EvidenceStore)
    store._snapshot={}
    store._tables={'expiry_claims':[row(2,'Pending','2026-08-31'),row(3,'Pending','2026-08-30'),row(4,'Pending','bad'),row(5,'Credited','2026-09-30'),row(6,'Pending','2026-01-01',False)]}
    result=store.claim_register_summary()
    assert result['pending_entries']==3 and result['pending_over_30_entries']==1
    assert result['pending_over_30_source_rows']==[3]
    assert result['pending_unknown_age_entries']==1 and result['excluded_repeat_entries']==1
    store._tables['expiry_claims']=[]
    empty=store.claim_register_summary()
    assert empty['pending_age_cutoff'] is None and empty['pending_entries']==0


def test_overview_unavailable_is_not_a_static_fallback(monkeypatch):
    def fail():raise EvidenceUnavailable('Bundle unavailable')
    monkeypatch.setattr(tools,'get_evidence_store',fail)
    response=TestClient(app).get('/api/overview')
    assert response.status_code==503 and 'stock' not in response.json()


def test_return_rate_reuses_claim_valuation_and_excludes_free_sales_and_repeats():
    def record(file,n,**values):
        return SourceRecord(source_file=file,source_row=n,values={k:str(v) for k,v in values.items()},provisional_analysis_included=True)
    sku=record('sku_master.csv',2,sku_code='SKU1',pts_inr=10)
    claim=record('expiry_claims.csv',2,sku_code='SKU1',claim_type='Expired',claim_date='2026-07-10',qty_claimed=2,status='Rejected')
    sale=record('primary_sales.csv',2,sku_code='SKU1',invoice_date='2026-07-01',invoiced_qty=100,free_qty=50)
    repeat=sale.model_copy(deep=True);repeat.provisional_analysis_included=False
    result=quarterly_return_rates([claim],[sale,repeat],[sku])['quarters'][0]
    assert result['quarter']=='FY27Q2' and result['start_date']=='2026-07-01'
    assert result['claim_value_inr']==pts_valuation(claim,[sku]).calculations['reconstructed_claim_value_inr']=='20'
    assert result['paid_primary_value_inr']=='1000' and result['rate_pct']=='2.00'
    assert result['sales_source_rows']==[2]
    claim.values['qty_claimed']='bad'
    unknown=quarterly_return_rates([claim],[sale],[sku])['quarters'][0]
    assert unknown['rate_pct'] is None and unknown['unvalued_claim_rows']==[2]
    claim.values['claim_date']='bad'
    assert quarterly_return_rates([claim],[sale],[sku])['quarters'][0]['rate_pct'] is None
    assert quarterly_return_rates([],[],[])['quarters']==[]


def test_actual_return_rate_has_original_quarter_evidence():
    trend=get_evidence_store().return_rate_trend()
    latest=trend['quarters'][-1]
    assert latest['quarter']=='FY27Q2' and round(float(latest['rate_pct']),2)==3.34
    assert latest['claim_source_rows'] and latest['sales_source_rows']
    assert not latest['unvalued_claim_rows'] and not latest['unvalued_sales_rows']


def test_pending_money_reuses_audit_values_without_hiding_unknowns():
    def row(file,n,**values):
        return SourceRecord(source_file=file,source_row=n,values={k:str(v) for k,v in values.items()},provisional_analysis_included=True)
    sku=row('sku_master.csv',2,sku_code='SKU',pts_inr='12.5')
    claim=row('expiry_claims.csv',2,claim_no='CLM',sku_code='SKU',qty_claimed=3)
    unknown=row('expiry_claims.csv',3,claim_no='OTHER',sku_code='MISSING',qty_claimed=3)
    values=claim_value_summary([claim,unknown],[sku])
    assert values['known_value_inr']=='37.5' and values['valued_entries']==1
    assert values['unvalued_source_rows']==[3]
    assert values['entries'][0]['calculations']==pts_valuation(claim,[sku]).calculations
    assert claim_value_summary([unknown],[sku])['known_value_inr'] is None
    assert claim_value_summary([],[sku])['known_value_inr']=='0'
    actual=get_evidence_store().claim_register_summary()
    assert actual['pending_valuation']['valued_entries']==actual['pending_entries']==360
    assert actual['pending_valuation']['known_value_inr']=='9594792.4'


def test_expiry_scenario_uses_shared_half_year_baseline_and_explicit_assumptions():
    trend=get_evidence_store().return_rate_trend()
    result=expiry_prevention_opportunity(trend)
    assert result['state']=='scenario_available'
    assert result['baseline_value_inr']=='30963430.0'
    assert result['annualised_exposure_inr']=='61926860.0'
    assert result['scenarios'][0]=={'reduction_pct':10,'annual_gross_reduction_inr':'6192686.0'}
    assert result['scenarios'][-1]=={'reduction_pct':20,'annual_gross_reduction_inr':'12385372.0'}
    assert len(result['scenarios'])==11
    assert result['confirmed_savings_inr'] is None and result['net_benefit_inr'] is None
    assert all(q in trend['quarters'] for q in result['source_quarters'])
    trend['quarters']=[q for q in trend['quarters'] if q['quarter']!='FY27Q1']
    assert expiry_prevention_opportunity(trend)['scenarios']==[]


def test_scenario_unknown_values_or_history_do_not_become_a_zero_opportunity():
    trend=get_evidence_store().return_rate_trend()
    next(q for q in trend['quarters'] if q['quarter']=='FY27Q1')['unvalued_claim_rows']=[123]
    result=expiry_prevention_opportunity(trend)
    assert result['state']=='needs_evidence' and result['baseline_value_inr'] is None
    trend=get_evidence_store().return_rate_trend()
    trend['data_snapshot']['date_ranges']['expiry_claims.claim_date']['min']='2026-05-01'
    assert expiry_prevention_opportunity(trend)['annualised_exposure_inr'] is None
