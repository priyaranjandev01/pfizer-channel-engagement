"""Stock rules use synthetic snapshots; API checks use validated case records."""
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from agent.rules import review_stock_snapshot
from agent.schemas import SourceRecord, StockOptions
import agent.graph as graph_module
from app import app

AS_OF = date(2026,9,30)


def record(file, row, **values):
    return SourceRecord(source_file=file, source_row=row, values={key:str(value) for key,value in values.items()},provisional_analysis_included=True)


def inventory(row,cnf,batch,qty,outward=100,expiry='2028-09-30',sku='SKU1'):
    return record('cnf_stock_snapshot.csv',row,snapshot_date=AS_OF.isoformat(),cnf_code=cnf,cnf_city=cnf,
                  sku_code=sku,batch_no=batch,expiry_date=expiry if batch else '',qty_on_hand_packs=qty,avg_monthly_outward_packs=outward)


def bundle(rows):
    return {'snapshot_date':AS_OF.isoformat(),'available_dates':[AS_OF.isoformat()],
            'locations':{cnf:[cnf] for cnf in ['CF1','CF2','CF3']},'data_snapshot':{},
            'evidence':{'inventory_records':rows,
                'sku_records':[record('sku_master.csv',2,sku_code='SKU1',product_description='Demo',pts_inr='10')],
                'batch_records':[record('batch_master.csv',2,batch_no='B1',sku_code='SKU1',mfg_date='2026-09-01',expiry_date='2028-09-30'),
                                 record('batch_master.csv',3,batch_no='B2',sku_code='SKU1',mfg_date='2026-09-01',expiry_date='2029-09-30')]}}


def run(data, **options):
    return review_stock_snapshot(data,StockOptions(**options))['stock_review']


def test_outward_counted_once_and_suggestions_conserve_stock():
    data=bundle([inventory(2,'CF1','B1',300),inventory(3,'CF1','B2',200,expiry='2029-09-30'),
                 inventory(4,'CF2','',0),inventory(5,'CF3','',0)])
    result=run(data)
    donor=next(g for g in result['groups'] if g['cnf_code']=='CF1')
    assert donor['quantity_packs']=='500' and donor['outward_once_packs']=='100' and donor['cover_months']=='5.00'
    assert donor['scenario_excess_packs']=='300'
    assert [p['scenario_packs'] for p in result['suggestions']]==['120','120']
    assert all(p['via']=='CDC' and p['from_cnf']!=p['to_cnf'] and p['sku_code']=='SKU1' for p in result['suggestions'])
    assert all('Human review required' in p['status'] for p in result['suggestions'])
    assert sum(Decimal(p['scenario_packs']) for p in result['suggestions']) <= 300
    assert result['suggestions'][0]['batch_no']=='B1'  # earliest eligible expiry first


def test_repeated_batch_grain_suppresses_quantity_cover_and_transfer():
    result=run(bundle([inventory(2,'CF1','B1',300),inventory(3,'CF1','B1',200),inventory(4,'CF2','',0)]))
    group=next(g for g in result['groups'] if g['cnf_code']=='CF1')
    assert group['quantity_packs'] is None and group['cover_months'] is None and not group['quantity_usable']
    assert group['source_rows']==[2,3] and not result['suggestions']


def test_missing_snapshot_group_is_not_zero_or_recipient():
    result=run(bundle([inventory(2,'CF1','B1',500),inventory(3,'CF2','',0)]))
    missing=next(g for g in result['groups'] if g['cnf_code']=='CF3')
    assert missing['status']=='missing' and not missing['stockout'] and missing['quantity_packs'] is None
    assert result['summary']['stockout_groups']==1 and result['summary']['missing_groups']==1
    assert all(p['to_cnf']!='CF3' for p in result['suggestions'])


@pytest.mark.parametrize('remaining,lifetime,eligible',[(60,100,True),(59,100,False),(100,200,False)])
def test_shelf_life_boundaries_at_cdc_planning_date(remaining,lifetime,eligible):
    expiry=AS_OF+timedelta(days=14+remaining)
    mfg=expiry-timedelta(days=lifetime)
    data=bundle([inventory(2,'CF1','B1',500,expiry=expiry.isoformat()),inventory(3,'CF2','',0)])
    data['evidence']['batch_records'][0].values.update(mfg_date=mfg.isoformat(),expiry_date=expiry.isoformat())
    result=run(data)
    assert bool(result['suggestions'])==eligible


def test_near_expiry_value_is_not_summed_when_grain_is_uncertain():
    expiry=(AS_OF+timedelta(days=40)).isoformat()
    data=bundle([inventory(2,'CF1','B1',300,expiry=expiry),inventory(3,'CF1','B1',200,expiry=expiry),inventory(4,'CF2','',0)])
    data['evidence']['batch_records'][0].values.update(mfg_date='2025-01-01',expiry_date=expiry)
    result=run(data)
    assert result['summary']['near_expiry_groups']==1 and result['summary']['near_expiry_unvalued_rows']==2
    assert result['summary']['near_expiry_known_value_inr'] is None
    assert all(row['screen']=='under_60_days' for row in result['near_expiry']) and not result['suggestions']


def test_zero_or_inconsistent_outward_does_not_generate_cover_or_plan():
    data=bundle([inventory(2,'CF1','B1',300,outward=100),inventory(3,'CF1','B2',200,outward=200,expiry='2029-09-30'),inventory(4,'CF2','',0,outward=0)])
    result=run(data)
    assert all(group['cover_months'] is None for group in result['groups']) and not result['suggestions']


def test_unique_expiry_batch_is_valued_when_sibling_batch_is_repeated():
    expiry=(AS_OF+timedelta(days=40)).isoformat()
    data=bundle([inventory(2,'CF1','B1',300,expiry=expiry),inventory(3,'CF1','B1',200,expiry=expiry),
                 inventory(4,'CF1','B2',234,expiry=expiry),inventory(5,'CF2','',0)])
    for master in data['evidence']['batch_records']:
        master.values.update(mfg_date='2025-01-01',expiry_date=expiry)
    result=run(data)
    unique=next(row for row in result['near_expiry'] if row['batch_no']=='B2')
    repeated=[row for row in result['near_expiry'] if row['batch_no']=='B1']
    assert unique['quantity_usable'] and not unique['group_quantity_usable'] and not unique['batch_repeated']
    assert unique['master_pts_exposure_inr']=='2340' and unique['related_batch_source_rows']==[4]
    assert all(row['batch_repeated'] and not row['quantity_usable'] and row['master_pts_exposure_inr'] is None for row in repeated)
    assert all(row['related_batch_source_rows']==[2,3] for row in repeated)
    assert result['summary']['near_expiry_known_value_inr']=='2340'
    assert result['summary']['near_expiry_unvalued_rows']==2
    group=next(g for g in result['groups'] if g['cnf_code']=='CF1')
    assert group['quantity_packs'] is None and group['cover_months'] is None and not result['suggestions']
    # Independent quantity does not bypass the batch master checks.
    data['evidence']['batch_records'][1].values['expiry_date']='2028-09-30'
    invalid=next(row for row in run(data)['near_expiry'] if row['batch_no']=='B2')
    assert invalid['master_pts_exposure_inr'] is None


def test_actual_stock_api_counts_and_proposal_bounds(monkeypatch):
    monkeypatch.setattr(graph_module,'get_llm',lambda:pytest.fail('Stock review must not call a model'))
    body=TestClient(app).post('/api/workflows/review',json={'mode':'stock','input_kind':'form','fields':{'snapshot_date':'2026-09-30'}}).json()
    result=body['stock_review']
    assert body['status']=='stock_review_ready' and body['model_calls']==0 and body['checks']==[]
    assert body['executed_nodes']==['accept_request','review_stock','format_response']
    assert result['summary']['stockout_groups']==58 and result['summary']['uncertain_quantity_groups']==51
    assert result['summary']['near_expiry_groups']==0 and result['summary']['missing_groups']==0
    assert next(location for location in result['locations'] if location['cnf_code']=='CF-N02')['stockout_skus']==23
    donor_totals,recipient_totals,batch_totals=defaultdict(Decimal),defaultdict(Decimal),defaultdict(Decimal)
    for plan in result['suggestions']:
        q=Decimal(plan['scenario_packs'])
        donor_totals[(plan['from_cnf'],plan['sku_code'])]+=q
        recipient_totals[(plan['to_cnf'],plan['sku_code'])]+=q
        batch_totals[(plan['from_cnf'],plan['sku_code'],plan['batch_no'])]+=q
        assert plan['via']=='CDC' and plan['remaining_days_at_cdc_plan']>=60 and Decimal(plan['remaining_shelf_life_pct'])>=60
    for group in result['groups']:
        key=(group['cnf_code'],group['sku_code'])
        if not group['quantity_usable']:
            assert key not in donor_totals and key not in recipient_totals
        if key in donor_totals:
            assert donor_totals[key] <= Decimal(group['quantity_packs'])-2*Decimal(group['outward_once_packs'])
        if key in recipient_totals:
            assert recipient_totals[key] <= Decimal('1.2')*Decimal(group['outward_once_packs'])
    assert 'cnf_stock_snapshot.csv' in body['data_snapshot']['cleaned_sha256']
    assert all(r['source_file']=='cnf_stock_snapshot.csv' and r['source_row']>=2 for r in body['evidence']['inventory_records'])


@pytest.mark.parametrize('fields',[{'excess_cover_months':1},{'near_expiry_days':0},{'near_expiry_days':180.5},{'snapshot_date':'30/09/2026'},{'execute_transfer':True}])
def test_stock_request_rejects_invalid_or_execution_inputs(fields):
    assert TestClient(app).post('/api/workflows/review',json={'mode':'stock','input_kind':'form','fields':fields}).status_code==422


def test_missing_date_returns_coverage_not_an_invented_snapshot():
    response=TestClient(app).post('/api/workflows/review',json={'mode':'stock','input_kind':'form','fields':{'snapshot_date':'2026-09-29'}})
    assert response.status_code==404 and response.json()['status']=='stock_snapshot_not_found'
    assert response.json()['stock_review']['available_dates'][-1]=='2026-09-30'


def test_window_changes_risk_membership_without_reinterpreting_stock_as_current():
    client=TestClient(app)
    narrow=client.post('/api/workflows/review',json={'mode':'stock','input_kind':'form','fields':{'snapshot_date':'2026-09-30','near_expiry_days':180}}).json()['stock_review']
    wider=client.post('/api/workflows/review',json={'mode':'stock','input_kind':'form','fields':{'snapshot_date':'2026-09-30','near_expiry_days':365}}).json()['stock_review']
    assert not narrow['near_expiry'] and wider['near_expiry']
    assert all(row['days_to_expiry']<=365 for row in wider['near_expiry'])
    assert wider['summary']['stockout_groups']==narrow['summary']['stockout_groups']
