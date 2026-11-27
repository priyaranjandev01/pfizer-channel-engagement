"""Export a small, source-backed UI snapshot; never include .env or secrets.

Run: python discovery/export_ui_snapshot.py
This does not implement or execute the production claim-approval workflow.
"""
import csv
import json
from collections import defaultdict
from pathlib import Path
from profile_primary_sales import sales_date

ROOT=Path(__file__).resolve().parents[1];D=ROOT/'discovery';C=D/'cleaned'


def read(name):
    with (C/(name+'.csv')).open(encoding='utf-8-sig',newline='') as f:
        return [r for r in csv.DictReader(f) if r.get('provisional_analysis_included','true')=='true']


def main():
    baseline=json.loads((D/'business_baseline.json').read_text())
    casebook=json.loads((D/'claim_casebook.json').read_text())
    mailbox=json.loads((D/'claim_emails_profile.json').read_text())
    opportunities=json.loads((D/'ranked_opportunities.json').read_text())
    stock_profile=json.loads((D/'stock_snapshot_profile.json').read_text())
    fefo=json.loads((D/'fefo_check.json').read_text())
    cities={'CF-N01':'Gurugram','CF-N02':'Lucknow','CF-E01':'Kolkata','CF-W01':'Bhiwandi','CF-S01':'Chennai','CF-S02':'Hyderabad'}
    locations=[]
    for code,city in cities.items():
        groups=[g for g in stock_profile['group_summaries'] if g['snapshot_date']=='2026-09-30' and g['cnf_code']==code]
        locations.append({'code':code,'city':city,'observed_skus':len(groups),
            'zero_skus':sum(g['zero_total_quantity'] is True for g in groups),
            'ambiguous_skus':sum(g['repeated_batch_grain'] for g in groups),
            'source_rows':[n for g in groups for n in g['source_rows']],
            'fefo_candidates':fefo['potential_fefo_by_cnf'].get(code,{}).get('distinct_invoice_sku',0)})
    stockists={r['stockist_code']:r for r in read('stockist_master')}
    skus={r['sku_code']:r for r in read('sku_master')}
    sales=defaultdict(list)
    for r in read('primary_sales'):
        sales[r['batch_no']].append(r)
    batches=[]
    for r in read('batch_master'):
        s=skus[r['sku_code']];matches=sales[r['batch_no']]
        batches.append({**r,'product':s['product_description'],'pack':s['pack'],'pts':float(s['pts_inr']),
                        'sku_source_row':int(s['source_row']),'sales_lines':len(matches),
                        'sales_sample':[{'invoice':x['invoice_no'],'date':x['invoice_date'],
                            'stockist':stockists[x['stockist_code']]['stockist_name'],'stockist_code':x['stockist_code'],
                            'paid':x['invoiced_qty'],'free':x['free_qty'],'source_row':int(x['source_row'])} for x in matches[:6]]})
    for c in casebook['cases']:
        party=stockists[c['claim']['stockist_code'].strip().upper()]
        c['stockist_name']=party['stockist_name']
        c['normalized_claim_date']=sales_date(c['claim']['claim_date'])[0].isoformat()
    snapshot={'baseline':{'quarterly':baseline['quarterly'],'regional':baseline['regional'],
                         'phasing':baseline['fy26_daily_phasing'],'tailShare':baseline['fy26_last_9_days_share_pct']},
              'cases':casebook['cases'],'emails':mailbox['messages'],'emailFlags':mailbox['issues'],
              'batches':batches,'stockists':list(stockists.values()),'skus':list(skus.values()),
              'opportunityMoney':opportunities['money'],'counts':opportunities['counts'],
              'locations':locations,'fefoExample':fefo['signals'][0] if fefo['signals'] else None}
    target=ROOT/'frontend/src/lib/snapshot.json';target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(json.dumps(snapshot,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
    print('Exported source-backed UI snapshot:',target)


if __name__=='__main__':main()
