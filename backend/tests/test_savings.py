"""Opportunities remain scenarios/review pools; no combined or realised benefit."""
from decimal import Decimal
from fastapi.testclient import TestClient
from app import app
from agent.evidence import get_evidence_store, EvidenceUnavailable
from agent.rules import credit_review_opportunity, scheme_efficiency_opportunity, expiry_prevention_opportunity
from agent.schemas import SourceRecord
import agent.claim_tools as tools


def record(n,**values):
    defaults={'stockist_code':'STK','batch_no':'B','sku_code':'SKU','qty_claimed':'10','status':'Credited','claim_no':f'CLM{n}','claim_date':'2026-05-01','credit_note_no':f'CN{n}','credit_note_date':f'2026-06-{n:02}','credit_value_inr':'100'}
    return SourceRecord(source_file='expiry_claims.csv',source_row=n,values={**defaults,**values},provisional_analysis_included=True)


def test_historical_credit_pool_is_not_a_duplicate_verdict():
    earlier,later=record(2),record(3,credit_value_inr='125')
    result=credit_review_opportunity([later,earlier])
    assert result['candidate_count']==1 and result['known_review_amount_inr']=='125'
    assert result['candidates'][0]['earlier_record']['source_row']==2
    assert result['confirmed_recovery_inr'] is None
    assert credit_review_opportunity([earlier,record(3,credit_note_no='CN2')])['candidate_count']==0
    assert credit_review_opportunity([earlier,record(3,qty_claimed='11')])['candidate_count']==0
    unknown=credit_review_opportunity([earlier,record(3,credit_note_date='bad')])
    assert unknown['candidate_count']==0 and unknown['unresolved_source_rows']==[2,3]
    later.provisional_analysis_included=False
    assert credit_review_opportunity([earlier,later])['candidate_count']==0


def test_savings_endpoint_reuses_baseline_and_matches_reviewed_analysis():
    client=TestClient(app);response=client.get('/api/savings')
    assert response.status_code==200
    body=response.json();store=get_evidence_store()
    assert body['expiry']==expiry_prevention_opportunity(store.return_rate_trend())
    assert body['credits']['candidate_count']==61
    assert Decimal(body['credits']['known_review_amount_inr'])==Decimal('1112700.58')
    assert Decimal(body['schemes']['paid_primary_value_inr'])==Decimal('2041448182.4')
    assert Decimal(body['schemes']['known_qs_foc_value_inr'])==Decimal('77246012.7')
    scenarios=body['schemes']['scenarios']
    assert Decimal(scenarios[0]['annual_pts_reduction_inr'])==Decimal('5103620.456')
    assert Decimal(scenarios[1]['annual_pts_reduction_inr'])==Decimal('10207240.912')
    assert body['model_calls']==0
    assert all(body[key] is None for key in ['confirmed_savings_inr','validated_opportunity_inr','realised_benefit_inr'])
    assert len(body['other_opportunities'])==3 and 'total_savings_inr' not in body
    assert 'expiry_opportunity' not in client.get('/api/overview').json()


def test_missing_scheme_history_suppresses_scenario():
    trend=get_evidence_store().return_rate_trend()
    trend['data_snapshot']['date_ranges']['primary_sales.invoice_date']['min']=None
    result=scheme_efficiency_opportunity(trend,[],[])
    assert result['state']=='needs_evidence' and result['scenarios']==[]
    trend=get_evidence_store().return_rate_trend()
    bad=record(2,invoice_date='2025-06-01',scheme_code='QS-UNKNOWN',free_qty='bad')
    assert scheme_efficiency_opportunity(trend,[bad],[])['unvalued_source_rows']==[2]


def test_savings_bundle_failure_does_not_show_fallback(monkeypatch):
    def fail():raise EvidenceUnavailable('Unavailable')
    monkeypatch.setattr(tools,'get_evidence_store',fail)
    response=TestClient(app).get('/api/savings')
    assert response.status_code==503 and 'expiry' not in response.json()
