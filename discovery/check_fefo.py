"""Conservative monthly-snapshot FEFO screen, NOT a proven breach finding.

Run: python discovery/check_fefo.py
No FIFO test: warehouse receipt order is not supplied. FEFO screen considers
Apr-Sep 2026, where adjacent month-end snapshots are at most 31 days apart.
No exact picking availability, returns-to-CDC, blocked status or exceptions exist.
"""
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal as D
import csv
import json

from profile_masters import ROOT,digest
from profile_primary_sales import read_rows

BASE=ROOT/'discovery';CLEAN=BASE/'cleaned'


def rows(name):
    _,records=read_rows(CLEAN/(name+'.csv'))
    return [r for r in records if r['provisional_analysis_included']=='true']


def eligible(expiry,mfg,months,day):
    remaining=(expiry-day).days;actual=(expiry-mfg).days
    # Two conservative RSL screens, given the unresolved total-life definition.
    # 31 days/month is an upper bound, not a claim about the exact calendar life.
    return remaining>=60 and actual>0 and D(remaining)>=D('0.6')*actual and D(remaining)>=D('0.6')*months*31


def run():
    manifest=json.loads((CLEAN/'manifest.json').read_text())
    for n in ['primary_sales','cnf_stock_snapshot','batch_master','sku_master']:
        if digest(CLEAN/(n+'.csv'))!=manifest['files'][n]['cleaned_sha256']:raise ValueError('Cleaned inputs changed; regenerate/verify first')
    batches={r['batch_no']:r for r in rows('batch_master')};skus={r['sku_code']:r for r in rows('sku_master')}
    snapshots=defaultdict(list);dates=set()
    for r in rows('cnf_stock_snapshot'):
        day=date.fromisoformat(r['snapshot_date']);dates.add(day)
        if r['batch_no']:snapshots[(day,r['cnf_code'],r['sku_code'],r['batch_no'])].append(r)
    dates=sorted(dates);sales=rows('primary_sales');dispatch=defaultdict(list)
    for r in sales:
        if r['batch_no']:
            dispatch[(r['cnf_code'],r['sku_code'],r['batch_no'])].append((date.fromisoformat(r['invoice_date']),D(r['invoiced_qty'])+D(r['free_qty'])))
    old_by_location=defaultdict(set)
    for d,c,s,b in snapshots:old_by_location[(d,c,s)].add(b)
    counts=Counter();signals=[];aging=[];excluded=[];screened_rows=defaultdict(set)
    for r in sales:
        day=date.fromisoformat(r['invoice_date']);qty=D(r['invoiced_qty'])+D(r['free_qty'])
        if not date(2026,4,1)<=day<=date(2026,9,30) or qty<=0 or not r['batch_no']:continue
        counts['positive_supply_lines_in_monthly_period']+=1
        sold=batches.get(r['batch_no'])
        if not sold or sold['sku_code']!=r['sku_code']:continue
        sold_exp=date.fromisoformat(sold['expiry_date'])
        previous=max((d for d in dates if d<day),default=None)
        following=min((d for d in dates if d>=day),default=None)
        if not previous or not following or (following-previous).days>31:continue
        counts['monthly_bracketed_supply_lines']+=1
        screened_rows[r['cnf_code']].add(int(r['source_row']))
        for old in sorted(old_by_location[(previous,r['cnf_code'],r['sku_code'])]):
            if old==r['batch_no']:continue
            master=batches.get(old)
            if not master or master['sku_code']!=r['sku_code']:continue
            old_exp=date.fromisoformat(master['expiry_date'])
            if old_exp>=sold_exp:continue
            before=snapshots[(previous,r['cnf_code'],r['sku_code'],old)]
            after=snapshots.get((following,r['cnf_code'],r['sku_code'],old),[])
            if not after:continue
            # Do not sum conflicting same-batch rows; retain a separate excluded list.
            if len(before)!=1 or len(after)!=1:
                excluded.append({'sale_source_row':int(r['source_row']),'earlier_batch':old,
                                 'before_source_rows':[int(x['source_row']) for x in before],
                                 'after_source_rows':[int(x['source_row']) for x in after]})
                continue
            before_qty=D(before[0]['qty_on_hand_packs']);after_qty=D(after[0]['qty_on_hand_packs'])
            if before_qty<=0 or after_qty<=0:continue
            observed_outward=sum(q for d,q in dispatch[(r['cnf_code'],r['sku_code'],old)] if previous<d<=day)
            remainder=before_qty-observed_outward
            if remainder<=0:continue
            signal={'sales_source_row':int(r['source_row']),'invoice_no':r['invoice_no'],'invoice_date':day.isoformat(),
                    'cnf_code':r['cnf_code'],'sku_code':r['sku_code'],'sold_batch':r['batch_no'],
                    'sold_expiry':sold_exp.isoformat(),'sold_paid_plus_free_packs':str(qty),
                    'earlier_batch':old,'earlier_expiry':old_exp.isoformat(),
                    'previous_snapshot':previous.isoformat(),'following_snapshot':following.isoformat(),
                    'before_stock_source_row':int(before[0]['source_row']),'after_stock_source_row':int(after[0]['source_row']),
                    'before_packs':str(before_qty),'after_packs':str(after_qty),
                    'observed_prior_outward_packs':str(observed_outward),'scenario_remainder_packs':str(remainder),
                    'remaining_shelf_life_days':(old_exp-day).days,
                    'evidence_status':'potential_FEFO_bypass_under_no_unobserved_movements_or_holds_assumption'}
            if eligible(old_exp,date.fromisoformat(master['mfg_date']),D(skus[r['sku_code']]['shelf_life_months']),day):signals.append(signal)
            else:
                signal['evidence_status']='earlier_expiry_stock_present_but_conservative_dispatch_eligibility_not_met'
                aging.append(signal)
    def summary(cases):
        groups=defaultdict(list)
        for x in cases:groups[x['cnf_code']].append(x)
        return {c:{'signal_pairs':len(v),'distinct_sales_rows':len({x['sales_source_row'] for x in v}),
                   'distinct_invoice_sku':len({(x['invoice_no'],x['sku_code']) for x in v}),
                   'distinct_earlier_batches':len({x['earlier_batch'] for x in v})} for c,v in sorted(groups.items())}
    return {'scope':'Monthly Apr-Sep 2026 FEFO screen. Cannot establish FIFO or contractual breach.',
            'counts':dict(counts),'potential_fefo_by_cnf':summary(signals),'aging_only_by_cnf':summary(aging),
            'signals':signals,'aging_only':aging,'excluded_repeated_grain_pairs':excluded,
            'screened_source_rows_by_cnf':{c:sorted(v) for c,v in screened_rows.items()},
            'cleaned_source_sha256':{n:manifest['files'][n]['cleaned_sha256'] for n in ['primary_sales','cnf_stock_snapshot','batch_master','sku_master']}}


def report_text(r):
    lines=['# FEFO check: evidence screen, not a confirmed violation','',
           'Source: cleaned sales, stock snapshots, SKU and batch masters. Script: `check_fefo.py`. '
           'Original source rows are retained in CSV/JSON. Policy: C&F agreement clause 6.3 and Schedule 2.3; trade policy §7.1.','',
           '## FIFO versus FEFO','',
           '- FIFO means first received into this warehouse, first dispatched. Receipt/GRN history is absent, so FIFO cannot be tested. Manufacturing date is not warehouse receipt date.',
           '- FEFO means earliest-expiring eligible batch first. This is the case policy. Exceptions, holds and dispatch eligibility must still be considered.','',
           '## Conservative screen','',
           '- Restrict to April–September 2026 and adjacent snapshots no more than 31 days apart. Prior snapshot is strictly before invoice date; following snapshot is on or after it.',
           '- Same C&F and SKU; later-expiry batch supplied while an earlier-expiry batch appears with positive stock in both bracketing snapshots.',
           '- Exclude earlier batches whose snapshot grain repeats; do not sum their ambiguous quantities.',
           '- Subtract ALL observed paid/free supply of the earlier batch from previous snapshot through the invoice date, including the full same-day quantity. Flag only a positive remainder scenario.',
           '- For FEFO candidates, earlier batch must pass 60-day minimum and both 60%-RSL screens: actual manufacturing-to-expiry days and a conservative 31-days-per-labelled-month upper bound. This is a screening convention pending agreement on the exact RSL denominator.',
           '- Other earlier-expiry stock is reported separately as aging-only evidence, not a batch we assume could legally be supplied.','',
           '## Results','']
    lines += [f'- `{k}`: {v}.' for k,v in r['counts'].items()]
    lines += [f'- Potential FEFO signal pairs: {len(r["signals"])}.',f'- Aging-only pairs: {len(r["aging_only"])}.',
              f'- Earlier-batch pairs excluded for repeated snapshot grain: {len(r["excluded_repeated_grain_pairs"])}.','',
              'Each pair is one supplied line versus one earlier batch. Pairs are not unique orders, units lost, or independent breaches.','',
              '## Potential FEFO signals by C&F','']
    lines += [f'- {c}: {v["signal_pairs"]} pairs; {v["distinct_sales_rows"]} supplied rows; {v["distinct_invoice_sku"]} invoice/SKU combinations; {v["distinct_earlier_batches"]} earlier batches.' for c,v in r['potential_fefo_by_cnf'].items()] or ['No pairs passed this conservative screen. This would not prove compliance.']
    lines += ['', '## Examples to inspect','']
    chosen=[]
    # One example per C&F first, then up to six total, to avoid cherry-picking one location.
    for c in r['potential_fefo_by_cnf']:
        chosen.append(next(x for x in r['signals'] if x['cnf_code']==c))
    for x in r['signals']:
        if len(chosen)>=6:break
        if x not in chosen:chosen.append(x)
    for x in chosen:
        lines += [f'### {x["invoice_no"]}: {x["cnf_code"]}, {x["sku_code"]}', '',
                  f'- Sales row {x["sales_source_row"]}, dated {x["invoice_date"]}: supplied {x["sold_paid_plus_free_packs"]} packs of `{x["sold_batch"]}`, expiry {x["sold_expiry"]}.',
                  f'- Earlier-expiry `{x["earlier_batch"]}` expires {x["earlier_expiry"]}; {x["remaining_shelf_life_days"]} days remain at invoice.',
                  f'- Snapshot {x["previous_snapshot"]}, row {x["before_stock_source_row"]}: {x["before_packs"]} packs. '
                  f'Snapshot {x["following_snapshot"]}, row {x["after_stock_source_row"]}: {x["after_packs"]} packs.',
                  f'- Observed intervening outward: {x["observed_prior_outward_packs"]}; no-unobserved-movements remainder scenario: {x["scenario_remainder_packs"]} packs.', '']
    lines += ['## What this does NOT establish','',
              '- The same earlier batch might have been returned to CDC, held, quarantined, destroyed, received again, reserved or otherwise unavailable between snapshots. Those events are not supplied.',
              '- Neither snapshot proves continuous availability or bin accessibility at the exact picking time. Invoice date is not a pick timestamp.',
              '- No WMS proposal, override log, batch-specific company exception or physical stock reconciliation is available. Thus no signal proves a contractual breach or fraud.',
              '- Selected data cannot establish that a WMS change caused these signals. Quarterly pre-period snapshots are not directly comparable to monthly observations.',
              '- Signal counts are not a network-wide breach rate; locations differ in exposure and excluded grain ambiguity.', '',
              '## Client evidence to request','',
              'For the listed invoice/SKU/batch cases: WMS pick and proposal timestamps, GRNs, transfer/return/hold records, blocked status, supervisor overrides and written batch exceptions. '
              'Compare the software-configured batch order with actual expiry order and both shelf-life restrictions.', '',
              '## Reproduce','', '```powershell','python discovery/check_fefo.py','```','',
              'Standard library only. JSON includes evidence and exclusions; `fefo_signal_pairs.csv` holds all stronger candidates. '
              'No cleaning, stock valuation, monetary loss estimate or approval change is applied.','']
    return '\n'.join(lines)


if __name__=='__main__':
    result=run()
    (BASE/'fefo_check.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    (BASE/'fefo_check.md').write_text(report_text(result),encoding='utf-8')
    fields=list(result['signals'][0]) if result['signals'] else ['sales_source_row','invoice_no','evidence_status']
    with (BASE/'fefo_signal_pairs.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(result['signals'])
    print('Counts:',result['counts'])
    print('Potential FEFO:',result['potential_fefo_by_cnf'])
    print('Aging only:',result['aging_only_by_cnf'])
