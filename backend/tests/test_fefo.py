"""Historical FEFO view reuses the reproducible screen, with no hosted calls."""
import copy
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from agent.evidence import EvidenceStore, EvidenceUnavailable
import app as app_module

ROOT=Path(__file__).resolve().parents[2]


@pytest.fixture(scope='module')
def store():
    result=EvidenceStore(ROOT/'discovery'/'cleaned')
    result.stock_evidence()
    return result


def test_full_screen_counts_and_known_case_source_provenance(store):
    result=store.fefo_review()
    assert result['model_calls']==0
    assert result['summary']['signal_pairs']==1737
    assert result['summary']['distinct_sales_rows']==1191
    assert result['summary']['affected_locations']==1
    assert result['summary']['aging_only_pairs']==1082
    assert result['summary']['excluded_repeated_grain_pairs']==1914
    case=next(r for r in result['cases'] if r['sales_source_row']==74584)
    assert case['sold_batch']=='K2550580' and case['earlier_batch']=='G2550578'
    assert case['earlier_expiry']<case['sold_expiry']
    sources={(r['source_file'],r['source_row']) for r in case['source_records']}
    assert {('primary_sales.csv',74584),('cnf_stock_snapshot.csv',2357),('cnf_stock_snapshot.csv',2725)}<=sources
    assert case['next_steps'] and len(result['data_snapshot']['fefo_report_sha256'])==64


def test_filters_both_batch_roles_month_and_location_without_changing_global_exclusions(store):
    result=store.fefo_review(cnf_code=' cf-e01 ',sku_code='pfl1505',batch_no='g2550578',month='2026-04',page_size=100)
    assert result['cases'] and all(r['cnf_code']=='CF-E01' and r['sku_code']=='PFL1505'
        and r['earlier_batch']=='G2550578' and r['invoice_date'].startswith('2026-04') for r in result['cases'])
    assert store.fefo_review(batch_no='K2550580')['cases']
    assert result['summary']['excluded_repeated_grain_pairs']==1914
    empty=store.fefo_review(cnf_code='CF-N01')
    assert empty['summary']['signal_pairs']==0 and empty['summary']['affected_locations']==0 and not empty['cases']
    assert len(empty['options']['locations'])==6


def test_pagination_and_no_mutation_of_cached_report(store):
    first=store.fefo_review(page_size=10)
    second=store.fefo_review(page=2,page_size=10)
    identity=lambda r:(r['sales_source_row'],r['earlier_batch'])
    assert not set(map(identity,first['cases'])) & set(map(identity,second['cases']))
    first['cases'][0]['invoice_no']='CHANGED'
    assert store.fefo_review(page_size=10)['cases'][0]['invoice_no']!='CHANGED'
    end=store.fefo_review(page=999999,page_size=100)
    assert end['page']==18 and len(end['cases'])==37


@pytest.mark.parametrize('damage',['missing','hash','reference'])
def test_missing_stale_or_mismatched_evidence_returns_no_cases(store,tmp_path,damage):
    isolated=copy.copy(store);isolated._directory=tmp_path/'cleaned';isolated._fefo_cache=None
    if damage!='missing':
        report=json.loads((ROOT/'discovery'/'fefo_check.json').read_bytes())
        if damage=='hash':report['cleaned_source_sha256']['primary_sales']='wrong'
        if damage=='reference':report['signals'][0]['invoice_no']='wrong'
        (tmp_path/'fefo_check.json').write_text(json.dumps(report),encoding='utf8')
    with pytest.raises(EvidenceUnavailable):isolated.fefo_review()


def test_api_bounds_and_missing_bundle(monkeypatch,store):
    monkeypatch.setattr(app_module,'get_evidence_store',lambda:store)
    client=TestClient(app_module.app)
    result=client.get('/api/stock/fefo?month=2026-04&page_size=5')
    assert result.status_code==200 and len(result.json()['cases'])==5
    for query in ('month=2026-13','month=April','page=0','page_size=101'):
        assert client.get('/api/stock/fefo?'+query).status_code==422
    def unavailable():raise EvidenceUnavailable('Bundle unavailable')
    monkeypatch.setattr(app_module,'get_evidence_store',unavailable)
    failed=client.get('/api/stock/fefo')
    assert failed.status_code==503 and 'cases' not in failed.json()
