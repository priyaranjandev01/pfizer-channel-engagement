"""One business baseline, QBR comparison and three static charts.

Run: python discovery/business_baseline.py
Calculations use Python standard library; chart rendering uses Pillow (PIL).
No network/model, original edits, inventory valuation or savings estimates.
"""
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal as D
import csv
import json
from pathlib import Path

from profile_masters import ROOT,digest
from profile_primary_sales import read_rows

BASE=ROOT/'discovery';CLEAN=BASE/'cleaned';CRORE=D('10000000')
QBR={
 'FY26Q1':[52.52,4.68,0.62,1.18,99.5,47],
 'FY26Q2':[51.84,3.75,0.85,1.64,94.6,46],
 'FY26Q3':[50.42,3.47,1.21,2.41,91.5,44],
 'FY26Q4':[49.37,3.19,1.15,2.33,90.3,45],
 'FY27Q1':[51.36,3.69,1.41,2.75,90.9,46],
}
METRICS=['paid_primary_crore','qs_foc_pct','ne_expiry_master_pts_crore',
         'ne_expiry_master_pts_pct','fill_paid_plus_free_pct','claim_cohort_tat_days']


def quarter(text):
    dt=date.fromisoformat(text)
    return f'FY{str(dt.year+(dt.month>=4))[-2:]}Q{(dt.month-4)%12//3+1}'


def ratio(a,b):return float(a/b*100) if b else None


def rows(name,included=False):
    _,values=read_rows(CLEAN/(name+'.csv'))
    return [r for r in values if not included or r['provisional_analysis_included']=='true']


def calculate():
    manifest=json.loads((CLEAN/'manifest.json').read_text())
    for name,info in manifest['files'].items():
        if digest(CLEAN/(name+'.csv'))!=info['cleaned_sha256']:raise ValueError('Cleaned data changed: '+name)
        if digest(ROOT/'data-pack/data'/(name+'.csv'))!=manifest['original_sha256'][name+'.csv']:raise ValueError('Original data changed: '+name)
    sku={r['sku_code']:D(r['pts_inr']) for r in rows('sku_master')}
    sums=defaultdict(lambda:defaultdict(D));membership=defaultdict(lambda:defaultdict(list))
    tat=defaultdict(list);tat_ne=defaultdict(list);tat_credit=defaultdict(list)
    regional=defaultdict(lambda:defaultdict(D));phase=defaultdict(lambda:defaultdict(D))
    pending=[];unknown_claim_values=Counter();price_discrepancies=0
    for r in rows('primary_sales',True):
        q=quarter(r['invoice_date']);v=D(r['invoiced_qty'])*sku[r['sku_code']]
        sums[q]['sales']+=v
        sums[q]['line_sales']+=D(r['net_value_inr'])
        price_discrepancies+=int(D(r['pts_inr'])!=sku[r['sku_code']])
        if r['scheme_code'].startswith('QS-'):sums[q]['foc']+=D(r['free_qty'])*sku[r['sku_code']]
        membership[q]['sales_source_rows'].append(int(r['source_row']))
        if q.startswith('FY26'):
            dt=date.fromisoformat(r['invoice_date']);endmonth=((dt.month-1)//3+1)*3
            end=date(dt.year+1,1,1) if endmonth==12 else date(dt.year,endmonth+1,1)
            days_to_end=(end-dt).days-1
            phase[q][days_to_end]+=v
    for r in rows('sales_order_candidates'):
        if r['status']!='provisional_order_once_rule':raise ValueError('Unresolved order group; baseline cannot silently omit it')
        q=quarter(r['invoice_date']);ordered=D(r['candidate_order_packs']);paid=D(r['paid_packs']);free=D(r['free_packs'])
        sums[q]['order']+=ordered;sums[q]['paid_packs']+=paid;sums[q]['free_packs']+=free
        for k,v in [('ordered',ordered),('paid',paid),('free',free)]:regional[(q,r['cnf_code'])][k]+=v
    for r in rows('expiry_claims',True):
        q=quarter(r['claim_date']);cd=date.fromisoformat(r['claim_date'])
        ne=r['claim_type'] in {'Near expiry','Expired'}
        if ne:
            sums[q]['claims_pts']+=D(r['qty_claimed'])*sku[r['sku_code']]
            membership[q]['ne_expiry_claim_source_rows'].append(int(r['source_row']))
            if r['claim_value_inr']:sums[q]['claims_recorded']+=D(r['claim_value_inr'])
            else:unknown_claim_values[q]+=1
        if r['status']=='Credited':
            cn=date.fromisoformat(r['credit_note_date']);days=(cn-cd).days
            if days<0:raise ValueError('Negative credit timing')
            tat[q].append(days);tat_credit[quarter(r['credit_note_date'])].append(days)
            if ne:tat_ne[q].append(days)
            sums[q]['credited_alltypes_by_claimdate']+=D(r['credit_value_inr'])
            membership[q]['completed_credit_claim_source_rows'].append(int(r['source_row']))
        if r['status']=='Pending':
            age=(date(2026,9,30)-cd).days
            pending.append({'source_row':int(r['source_row']),'claim_no':r['claim_no'],'age_days':age,
                            'recorded_claim_inr':r['claim_value_inr'],
                            'master_pts_candidate_inr':str(D(r['qty_claimed'])*sku[r['sku_code']])})
    quarterly=[]
    for q,s in sorted(sums.items()):
        quarterly.append({'quarter':q,'paid_primary_crore':float(s['sales']/CRORE),
            'paid_plus_foc_crore':float((s['sales']+s['foc'])/CRORE),
            'net_line_sum_crore':float(s['line_sales']/CRORE),
            'qs_foc_pct':ratio(s['foc'],s['sales']),
            'ne_expiry_master_pts_crore':float(s['claims_pts']/CRORE),
            'ne_expiry_recorded_known_crore':float(s['claims_recorded']/CRORE),
            'ne_expiry_missing_amount_rows':unknown_claim_values[q],
            'ne_expiry_master_pts_pct':ratio(s['claims_pts'],s['sales']),
            'fill_paid_plus_free_pct':ratio(s['paid_packs']+s['free_packs'],s['order']),
            'fill_paid_only_pct':ratio(s['paid_packs'],s['order']),
            'claim_cohort_tat_days':sum(tat[q])/len(tat[q]) if tat[q] else None,
            'claim_cohort_completed_count':len(tat[q]),
            'ne_expiry_claim_cohort_tat_days':sum(tat_ne[q])/len(tat_ne[q]) if tat_ne[q] else None,
            'credit_date_cohort_tat_days':sum(tat_credit[q])/len(tat_credit[q]) if tat_credit[q] else None,
            'alltype_credit_value_by_claim_quarter_crore':float(s['credited_alltypes_by_claimdate']/CRORE)})
    comparisons=[]
    for r in quarterly:
        if r['quarter'] not in QBR:continue
        for metric,benchmark in zip(METRICS,QBR[r['quarter']]):
            calc=r[metric];halfunit=0.5 if metric.endswith('_days') else 0.05 if metric.startswith('fill_') else 0.005
            comparisons.append({'quarter':r['quarter'],'metric':metric,'calculated':calc,'qbr':benchmark,
                                'difference':calc-benchmark,'within_display_rounding':abs(calc-benchmark)<=halfunit+1e-10})
    region=[{'quarter':q,'cnf_code':c,'fill_pct':ratio(s['paid']+s['free'],s['ordered']),
             'ordered_packs':str(s['ordered']),'supplied_paid_plus_free_packs':str(s['paid']+s['free'])}
             for (q,c),s in sorted(regional.items())]
    phase_rows=[{'days_before_quarter_end':d,'mean_share_of_quarter_pct':sum(float(phase[q][d]/sums[q]['sales']*100) for q in phase)/len(phase)} for d in range(91,-1,-1)]
    tail9=sum(r['mean_share_of_quarter_pct'] for r in phase_rows if r['days_before_quarter_end']<=8)
    assert abs(sum(r['mean_share_of_quarter_pct'] for r in phase_rows)-100)<1e-8
    assert all(abs(r['paid_primary_crore']-r['net_line_sum_crore'])<1e-8 for r in quarterly)
    return {'quarterly':quarterly,'qbr_comparison':comparisons,'regional':region,'fy26_daily_phasing':phase_rows,
            'fy26_last_9_days_share_pct':tail9,'pending_at_2026_09_30':pending,
            'source_membership':dict(membership),'cleaned_manifest_sha256':digest(CLEAN/'manifest.json'),
            'line_pts_vs_master_price_differences':price_discrepancies,
            'source':'Cleaned views with original raw-exact-repeat exclusion only; candidate order rule and paid+free fill numerator remain provisional.',
            'qbr_source':'data-pack/06_qbr_finance_and_mis_pack.pdf, printed page 1; values transcribed explicitly in QBR constant.'}


def charts(report):
    from PIL import Image,ImageDraw,ImageFont
    import math
    def font(size):
        for filename in ['C:/Windows/Fonts/arial.ttf','C:/Windows/Fonts/segoeui.ttf']:
            if Path(filename).exists():return ImageFont.truetype(filename,size)
        return ImageFont.load_default(size=size)
    def canvas(title,subtitle):
        im=Image.new('RGB',(1400,900),'white');d=ImageDraw.Draw(im)
        d.text((65,25),title,font=font(30),fill='#17252f');d.text((65,72),subtitle,font=font(18),fill='#45545e')
        return im,d
    def panel(d,box,labels,series,ymax,ylabel):
        x0,y0,x1,y1=box
        for j in range(5):
            y=y1-(y1-y0)*j/4
            d.line((x0,y,x1,y),fill='#e1e5e8',width=1)
            d.text((x0-55,y-10),f'{ymax*j/4:.1f}',font=font(16),fill='#45545e')
        d.text((x0,y0-34),ylabel,font=font(19),fill='#17252f')
        for i,label in enumerate(labels):
            x=x0+(x1-x0)*i/max(len(labels)-1,1)
            d.text((x-30,y1+12),label,font=font(15),fill='#45545e')
        for values,color in series:
            pts=[(x0+(x1-x0)*i/max(len(values)-1,1),y1-(y1-y0)*v/ymax) for i,v in enumerate(values)]
            d.line(pts,fill=color,width=4)
            for x,y in pts:d.ellipse((x-4,y-4,x+4,y+4),fill=color)
    def save(im,name):im.save(BASE/name)
    q=report['quarterly'];labels=[r['quarter'].replace('FY','') for r in q]
    im,d=canvas('Quarterly paid primary sales and NE/expiry claims',
                'Separate panels; claim values reconstructed as quantity x supplied master PTS. Claims logged, not credited losses.')
    panel(d,(120,165,1320,400),labels,[([r['paid_primary_crore'] for r in q],'#236b8e')],60,'Paid primary sales (INR crore)')
    panel(d,(120,525,1320,760),labels,[([r['ne_expiry_master_pts_pct'] for r in q],'#ad4938')],4,'NE/expiry claims / paid primary sales (%)')
    d.text((560,810),'Financial-year quarter (e.g. 27Q1 = Apr-Jun 2026)',font=font(18),fill='#45545e')
    d.text((65,855),'Source: cleaned sales + claims + SKU master | Apr 2024-Sep 2026 | Raw exact-repeat candidates excluded',font=font(17),fill='#45545e')
    save(im,'baseline_01_sales_claims.png')
    latest=q[-1]['quarter'];region=[r for r in report['regional'] if r['quarter']==latest]
    im,d=canvas('Stockist fill rate by C&F: '+latest,
                'Provisional: paid + free supplied packs / candidate order quantity counted once per invoice/C&F/stockist/SKU.')
    x0,y0,x1,y1=120,165,1320,730
    for j in range(6):
        y=y1-(y1-y0)*j/5;d.line((x0,y,x1,y),fill='#e1e5e8');d.text((65,y-10),str(j*20),font=font(18),fill='#45545e')
    d.text((120,120),'Quantity fill rate (%)',font=font(20),fill='#17252f')
    for i,r in enumerate(region):
        x=180+i*190;h=(y1-y0)*r['fill_pct']/100;color='#ad4938' if r['cnf_code']=='CF-N02' else '#236b8e'
        d.rectangle((x,y1-h,x+110,y1),fill=color);d.text((x,y1-h-30),f'{r["fill_pct"]:.1f}%',font=font(21),fill='#17252f')
        d.text((x+5,y1+18),r['cnf_code'],font=font(19),fill='#17252f')
    d.text((475,795),'C&F location (CF-N02 = Lucknow, highlighted)',font=font(20),fill='#45545e')
    d.text((65,855),'Source: cleaned sales/order candidates | Jul-Sep 2026 | Unfilled quantities are not proven lost sales',font=font(17),fill='#45545e')
    save(im,'baseline_02_regional_fill.png')
    im,d=canvas('Quarter-end sales concentration: FY26',
                'Mean daily share of quarterly paid primary sales across four quarters; aligned by days before quarter-end.')
    phase=report['fy26_daily_phasing'];maxy=math.ceil(max(r['mean_share_of_quarter_pct'] for r in phase)*1.15)
    x0,y0,x1,y1=120,175,1320,730
    left=x0+(x1-x0)*(91-9)/91;d.rectangle((left,y0,x1,y1),fill='#f6e8e3')
    for j in range(5):
        y=y1-(y1-y0)*j/4;d.line((x0,y,x1,y),fill='#e1e5e8');d.text((65,y-10),f'{maxy*j/4:.1f}',font=font(17),fill='#45545e')
    points=[(x0+(x1-x0)*i/91,y1-(y1-y0)*r['mean_share_of_quarter_pct']/maxy) for i,r in enumerate(phase)]
    d.line(points,fill='#236b8e',width=4)
    for i in [0,15,30,45,60,75,91]:
        x=x0+(x1-x0)*i/91;d.text((x-12,y1+14),str(91-i),font=font(18),fill='#45545e')
    d.text((120,130),'Share of quarter sales per day (%)',font=font(20),fill='#17252f')
    d.text((480,785),'Days before quarter-end (0 = final day)',font=font(20),fill='#45545e')
    d.text((160,205),f'Final nine days: {report["fy26_last_9_days_share_pct"]:.1f}% of quarter sales',font=font(24),fill='#17252f')
    d.text((160,245),'Shading: final 10 days, covering the 9-10 day scheme window',font=font(18),fill='#45545e')
    d.text((65,855),'Source: cleaned paid primary sales | Apr 2025-Mar 2026 | Primary purchases do not establish consumer demand',font=font(17),fill='#45545e')
    save(im,'baseline_03_quarter_end.png')


def write_report(r):
    lines=['# Business baseline and QBR reconciliation','',
           'Generated by `business_baseline.py`. Comparison source: [QBR finance pack](../data-pack/06_qbr_finance_and_mis_pack.pdf), page 1. '
           'Source row membership for quarterly calculations is retained in `business_baseline.json`.','',
           '## Definitions and limits','',
           '- Basis: formatting-cleaned copies, excluding only raw exact-repeat candidates provisionally. No additional normalized-equal row is removed.',
           '- Paid primary = paid invoiced packs x supplied master PTS. FOC is valued separately at master PTS; QS FOC percentage uses paid primary as denominator.',
           '- NE/expiry logged = all Near expiry and Expired claims in the claim-date quarter, irrespective of status, valued as claimed quantity x supplied master PTS. This reconstructs a comparison measure; it does not fill original missing amounts or prove eligibility.',
           '- Recorded known claim amounts are also exported; missing amounts stay unknown. Claims logged, credit value and pending exposure are distinct and must not be added as separate losses.',
           '- Provisional fill = (paid + free supplied packs) / candidate order packs counted once within invoice/C&F/stockist/SKU. No order-line ID is supplied; this metric remains a candidate definition.',
           '- Main TAT = mean claim_date-to-credit_date days for credited cases grouped by claim-date quarter. NE/expiry-only and credit-date-cohort alternatives are exported; not selected just to match QBR.',
           '- Pending status is the register cutoff; pending aging date is 30 September 2026. Latest completed-only TAT can look better because slower claims remain open.',
           '- No inventory valuation/cover, forecast accuracy, causal claims, or recoverable savings are calculated.','',
           '## Quarter-by-quarter baseline','']
    for v in r['quarterly']:
        lines += [f'### {v["quarter"]}','',
                  f'- Paid sales INR {v["paid_primary_crore"]:.4f} crore; QS FOC {v["qs_foc_pct"]:.3f}% of paid sales.',
                  f'- NE/expiry reconstructed at master PTS: INR {v["ne_expiry_master_pts_crore"]:.4f} crore ({v["ne_expiry_master_pts_pct"]:.3f}% of sales). '
                  f'Recorded known amounts: INR {v["ne_expiry_recorded_known_crore"]:.4f} crore; missing amount rows: {v["ne_expiry_missing_amount_rows"]}.',
                  f'- Provisional fill: {v["fill_paid_plus_free_pct"]:.3f}% (paid-only alternative: {v["fill_paid_only_pct"]:.3f}%).',
                  f'- Completed-credit mean TAT: {v["claim_cohort_tat_days"]:.2f} days from {v["claim_cohort_completed_count"]} cases.','']
    lines += ['## QBR comparison','',
              'Difference = calculated minus QBR; percentage differences are percentage points. '
              'A match means within half the last displayed unit, not independent proof that the definition is correct.','']
    for q in QBR:
        lines += ['### '+q,'']
        for v in r['qbr_comparison']:
            if v['quarter']==q:lines.append(f'- `{v["metric"]}`: calculated {v["calculated"]:.4f}; QBR {v["qbr"]}; delta {v["difference"]:+.4f}; '+('within displayed rounding.' if v['within_display_rounding'] else '**not reconciled at displayed precision**.'))
        lines.append('')
    lines += ['## How to read the differences','',
              '- Sales and FOC are compared using explicit paid-sales denominator; paid-plus-FOC sales are exported as an alternative and must not be substituted silently.',
              '- A lower total of recorded claim amounts is partly explained by missing amount fields. Quantity x master PTS reconstructs the assignment valuation basis without overwriting the register.',
              '- Remaining fill differences require checking order-grain and free-pack conventions, rounding and source version; do not force a match.',
              '- TAT differences require Finance to confirm cohort, included claim types, receipt date and cutoff. The raw data does not contain all those definitions.',
              '- These are not sources of guaranteed savings. Scheme-cap exceptions were approved; claim windows and duplicate-credit candidates still need case evidence.','',
              '## Three charts','',
              '![Quarterly sales and expiry claims](baseline_01_sales_claims.png)','',
              '![Regional fill rate](baseline_02_regional_fill.png)','',
              '![Quarter-end sales phasing](baseline_03_quarter_end.png)','',
              f'FY26 last-nine-days share calculated here: **{r["fy26_last_9_days_share_pct"]:.2f}%**, versus QBR approximately 30%.', '',
              '## Reproduce','', '```powershell','python discovery/business_baseline.py','```','',
              'No new packages were installed for this run. Calculations use standard Python; PNG charts use the existing Pillow package. '
              'Keep existing helper scripts and cleaned files in place. CSV/JSON outputs expose calculations; PNGs are static charts, not a dashboard.','']
    (BASE/'business_baseline.md').write_text('\n'.join(lines),encoding='utf-8')


if __name__=='__main__':
    report=calculate()
    (BASE/'business_baseline.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    for name,values in [('baseline_quarterly',report['quarterly']),('baseline_qbr_comparison',report['qbr_comparison']),('baseline_regional_fill',report['regional'])]:
        with (BASE/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(values[0]));w.writeheader();w.writerows(values)
    charts(report);write_report(report)
    print('QBR values within displayed rounding:',sum(v['within_display_rounding'] for v in report['qbr_comparison']),'/',len(report['qbr_comparison']))
    print('FY26 final-nine-day share:',round(report['fy26_last_9_days_share_pct'],2),'percent')
    print('Latest regional fill:',[v for v in report['regional'] if v['quarter']==report['quarterly'][-1]['quarter']])
