"""Reproduce the working financial-opportunity list; no net-profit guarantees.

Run: python discovery/rank_opportunities.py
Standard library only. Historical exposure, run-rate scenarios and incremental
benefit remain separate. No categories are summed into a savings promise.
"""
from collections import defaultdict
from datetime import date
from decimal import Decimal as D
import csv
import json
import re

from profile_masters import ROOT,digest
from profile_primary_sales import read_rows

BASE=ROOT/'discovery';CLEAN=BASE/'cleaned';CR=D('10000000');LAKH=D('100000')


def rows(name):
    _,values=read_rows(CLEAN/(name+'.csv'))
    return [r for r in values if r.get('provisional_analysis_included','true')=='true']


def run():
    manifest=json.loads((CLEAN/'manifest.json').read_text())
    for n,v in manifest['files'].items():
        if digest(CLEAN/(n+'.csv'))!=v['cleaned_sha256']:raise ValueError('Cleaned file changed: '+n)
        if digest(ROOT/'data-pack/data'/(n+'.csv'))!=manifest['original_sha256'][n+'.csv']:raise ValueError('Original file changed: '+n)
    claims=rows('expiry_claims');index={int(r['source_row']):r for r in claims}
    skus={r['sku_code']:D(r['pts_inr']) for r in rows('sku_master')}
    h1_ne=[r for r in claims if '2026-04-01'<=r['claim_date']<='2026-09-30' and r['claim_type'] in {'Near expiry','Expired'}]
    h1_value=sum(D(r['qty_claimed'])*skus[r['sku_code']] for r in h1_ne)
    fy26_sales=D(0);fy26_foc=D(0);sales_rows=[]
    for r in rows('primary_sales'):
        if '2025-04-01'<=r['invoice_date']<='2026-03-31':
            fy26_sales+=D(r['invoiced_qty'])*skus[r['sku_code']]
            if r['scheme_code'].startswith('QS-'):fy26_foc+=D(r['free_qty'])*skus[r['sku_code']]
            sales_rows.append(int(r['source_row']))
    unmet=defaultdict(lambda: {'packs':D(0),'pts_pack_value':D(0),'source_rows':[]})
    for r in rows('sales_order_candidates'):
        if '2026-07-01'<=r['invoice_date']<='2026-09-30':
            gap=D(r['candidate_order_packs'])-D(r['paid_packs'])-D(r['free_packs'])
            if gap<0:raise ValueError('Negative unfilled quantity requires review')
            u=unmet[r['cnf_code']];u['packs']+=gap;u['pts_pack_value']+=gap*skus[r['sku_code']]
            if gap:u['source_rows']+=json.loads(r['source_rows'])
    checks=json.loads((CLEAN/'claims_recheck.json').read_text())
    later_credits={}
    for group in checks['same_quantity_multi_credit_candidates']:
        items=sorted((index[x['source_row']] for x in group['claims']),key=lambda r:(r['credit_note_date'],r['claim_date'],r['claim_no']))
        for r in items[1:]:later_credits[int(r['source_row'])]=r
    duplicate_value=sum(D(r['credit_value_inr']) for r in later_credits.values())
    quantity_excess=D(0);quantity_whole=D(0);quantity_rows=[];window_rows=set();ledger=[]
    for i in checks['issues']:
        r=index[i['source_row']]
        if r['status']!='Credited':continue
        if i['check'] in {'outside_master_expiry_window','outside_invoice_window'}:window_rows.add(i['source_row'])
        if i['check']=='exceeds_observed_prior_supply':
            match=re.search(r'= ([0-9.]+);',i['detail'])
            if not match:raise ValueError('Cannot read observed-supply diagnostic; review the source schema')
            supply=D(match.group(1));excess=D(r['qty_claimed'])-supply
            amount=excess*D(r['credit_value_inr'])/D(r['qty_claimed'])
            quantity_excess+=amount;quantity_whole+=D(r['credit_value_inr']);quantity_rows.append(i['source_row'])
            ledger.append({'source_row':i['source_row'],'claim_no':r['claim_no'],'opportunity_signal':'excess_quantity',
                           'scenario_inr':str(amount),'basis':'Only excess packs, proportional to recorded credit; supply coverage/credit allocation unverified'})
    for n,r in later_credits.items():ledger.append({'source_row':n,'claim_no':r['claim_no'],'opportunity_signal':'later_credit_candidate',
        'scenario_inr':r['credit_value_inr'],'basis':'Keep earliest credit, flag subsequent equal-quantity credit; assumes same goods, no reversals'})
    # Window amounts are disclosed as flagged whole credits, not recoverable amounts.
    window_credit=sum(D(index[n]['credit_value_inr']) for n in window_rows)
    pending=[r for r in claims if r['status']=='Pending']
    pending_value=sum(D(r['qty_claimed'])*skus[r['sku_code']] for r in pending)
    overdue=sum((date(2026,9,30)-date.fromisoformat(r['claim_date'])).days>30 for r in pending)
    fefo=json.loads((BASE/'fefo_check.json').read_text())
    fefo_invoices=len({(x['invoice_no'],x['sku_code']) for x in fefo['signals']})
    money={'h1_fy27_ne_claims_inr':str(h1_value),'annualized_h1_returns_run_rate_inr':str(h1_value*2),
        'returns_reduction_10pct_annual_runrate_scenario_inr':str(h1_value*2*D('.10')),
        'returns_reduction_20pct_annual_runrate_scenario_inr':str(h1_value*2*D('.20')),
        'fy26_paid_primary_inr':str(fy26_sales),'fy26_qs_foc_inr':str(fy26_foc),
        'scheme_025pp_scenario_inr':str(fy26_sales*D('.0025')),'scheme_050pp_scenario_inr':str(fy26_sales*D('.005')),
        'later_credit_candidate_inr':str(duplicate_value),'quantity_excess_proportional_scenario_inr':str(quantity_excess),
        'whole_credits_for_quantity_flagged_cases_inr_NOT_savings':str(quantity_whole),
        'window_flagged_whole_credits_inr_NOT_recovery':str(window_credit),
        'pending_master_pts_value_inr_NOT_savings':str(pending_value)}
    result={'ranking_basis':'Working priority by financial exposure, evidence, controllability and pilot usefulness. Not a proven ranking of incremental net profit.',
        'money':money,'periods':{'returns':'Apr-Sep 2026','schemes':'Apr 2025-Mar 2026','unfilled':'Jul-Sep 2026','claim_review':'Apr 2024-Sep 2026'},
        'counts':{'later_credit_candidates':len(later_credits),'quantity_flagged_credited_claims':len(quantity_rows),
                  'window_flagged_credited_union':len(window_rows),'pending_claims':len(pending),'pending_over_30_days':overdue,
                  'fefo_invoice_sku_candidates':fefo_invoices},
        'unfilled_by_cnf':{c:{'packs':str(v['packs']),'pts_pack_value':str(v['pts_pack_value']),'source_rows':v['source_rows']} for c,v in unmet.items()},
        'source_membership':{'h1_ne_claim_rows':[int(r['source_row']) for r in h1_ne],'fy26_sales_rows':sales_rows,
            'later_credit_rows':sorted(later_credits),'quantity_flagged_rows':quantity_rows,'window_flagged_rows':sorted(window_rows),
            'pending_rows':[int(r['source_row']) for r in pending]},
        'cleaned_manifest_sha256':digest(CLEAN/'manifest.json'),
        'assumptions':['Raw exact-repeat exclusion remains provisional.','No historical recovery is annualized.',
                       'Returns run rate doubles six months and ignores seasonality; scenarios are not forecasts.',
                       'FOC reductions assume no lost sales/margin and constant FY26 sales; incremental profit is not established.',
                       'Unfilled pack value includes expected free packs and repeated customer orders; not unique lost sales.',
                       'Claim evidence flags overlap and may be legitimate; never add full flag amounts.',
                       'Avoid adding scheme-driven/FEFO returns benefits or claim disallowances again inside the same returns envelope.']}
    text=['# Ranked financial opportunities: working priority','',
          'This is a decision list, not a guaranteed savings forecast. Ranking considers exposure, evidence, controllability and useful pilot actions. '
          'Missing margins, movement costs, stockist sell-through and approval evidence prevent a strict ranking by net profit.', '',
          'Source basis: cleaned CSVs with raw exact-repeat exclusion; row membership and exact amounts in `ranked_opportunities.json`. '
          'Money below is deliberately separated by period and meaning.', '',
          '## 1. Prevent expiry and improve batch/replenishment decisions','',
          f'- **Measured exposure:** Apr–Sep 2026 NE/expiry claims at master PTS: INR {h1_value/CR:.3f} crore. This includes all logged statuses, not verified physical wastage.',
          f'- **Illustrative envelope:** doubling that half-year gives INR {h1_value*2/CR:.3f} crore/year. A 10–20% reduction would be INR {h1_value*2*D(".10")/LAKH:.1f}–{h1_value*2*D(".20")/LAKH:.1f} lakh/year before costs. This is a sensitivity scenario, not validated savings or a seasonally adjusted forecast.',
          f'- **Evidence:** rising claim rate; {fefo_invoices} Kolkata invoice/SKU FEFO candidates, not confirmed breaches. No defensible current-inventory expiry valuation yet.',
          '- **Action/user:** Kavita, Vaishali and Distribution review aging batches, dispatch eligibility, replenishment holds and approved CDC returns; RSMs confirm stock before schemes.',
          '- **Money test:** reduction in eventual valid returns/write-offs, net of movement/handling costs and lost margin. Use one shared returns-benefit envelope for FEFO, allocation and scheme-related expiry prevention.',
          '- **Confidence:** high that returns burden is rising; medium for driver signals; low for the assumed preventable fraction. Need WMS/hold/transfer evidence and batch-grain resolution.', '',
          '## 2. Reduce free-goods spend where it does not protect profitable sales','',
          f'- **Measured spend:** FY26 QS free goods at PTS: INR {fy26_foc/CR:.3f} crore, or {fy26_foc/fy26_sales*100:.3f}% of INR {fy26_sales/CR:.3f} crore paid primary sales.',
          f'- **Illustrative opportunity:** a 0.25–0.50 percentage-point reduction on the same sales base is INR {fy26_sales*D(".0025")/LAKH:.1f}–{fy26_sales*D(".005")/LAKH:.1f} lakh/year of PTS-valued trade-spend reduction, assuming no lost business. It is not automatically cash cost or incremental profit.',
          '- **Action/user:** Arjun and Finance compare scheme economics by SKU/stockist, seek earlier territory-specific volume plans and verify stock norms before issuing offers.',
          '- **Money test:** avoidable free-goods economic cost minus lost contribution and implementation cost. Any expiry reduction remains inside opportunity 1, not an additional saving here.',
          '- **Confidence:** high for measured PTS spend; low for safe reduction without secondary data and margin/competitive evidence. CFO-approved cap exceptions are not unauthorized expenditure.', '',
          '## 3. Protect contribution from genuine unmet demand, starting with Lucknow','',
          f'- **Measured signal:** Jul–Sep 2026 Lucknow has {unmet["CF-N02"]["packs"]:,.0f} provisional unfilled packs, valued at INR {unmet["CF-N02"]["pts_pack_value"]/CR:.3f} crore at PTS.',
          '- **Interpretation:** this is an unfilled-pack valuation ceiling under the order-group assumption, not proven lost revenue. It includes expected free packs, potential reorders and quantities that might later be supplied.',
          '- **Action/user:** Vaishali and Kavita review same-SKU regional needs, allocation shares and replenishment; Sales confirms live orders. Respect return-to-CDC routes and lead times.',
          '- **Money test:** unique recoverable paid demand x price x contribution margin, less freight/handling and additional expiry risk. No net-profit or annual estimate until order linkage and margins are available.',
          '- **Confidence:** high for reported availability problems; medium for provisional gap calculation; low for recoverable contribution. Allocation changes must not merely move a shortage elsewhere.', '',
          '## 4. Prevent or recover incorrect credits with evidence-based claim checks','',
          f'- **Duplicate scenario:** {len(later_credits)} later-credit records total INR {duplicate_value/LAKH:.2f} lakh over the full Apr 2024–Sep 2026 extract. This assumes matching goods, keeps the earliest credit and ignores unknown reversals. It is a historical review amount, not confirmed recovery or an annual benefit.',
          f'- **Quantity scenario:** {len(quantity_rows)} credited cases exceed observed positive supply. Only the excess packs correspond to approximately INR {quantity_excess:,.2f} using proportional recorded credit. The entire claims total INR {quantity_whole/LAKH:.2f} lakh, which must NOT be presented as excess payment.',
          f'- **Window review:** {len(window_rows)} distinct credited cases carry expiry/invoice-window signals, with INR {window_credit/LAKH:.2f} lakh of whole credits. This is flagged value only; receipt dates, coverage and policy applicability need confirmation.',
          '- **Action/user:** Neha receives a pre-credit verification queue with original-supply matches, prior credits, policy reasons and explicit missing evidence. Finance approves; the tool does not auto-credit or auto-reject.',
          '- **Money test:** confirmed reversible overcredit or future avoided invalid payment only. Deduplicate overlap between repeats, windows and quantity flags; never add these headline amounts. Exclude such credits from a separate physical-expiry savings claim.',
          '- **Confidence:** high for reference-backed candidate records; low-to-medium for actual overpayment until physical goods, approvals and reversals are reviewed. This is the clearest first build slice despite not being the largest demonstrated exposure.', '',
          '## 5. Settle valid claims faster and reduce repeat processing','',
          f'- **Measured queue:** {len(pending)} pending claims; {overdue} older than 30 days at 30 September 2026, assuming claim_date means receipt. Master-PTS value is INR {pending_value/LAKH:.2f} lakh.',
          '- **Interpretation:** valid pending credits are liabilities to settle, not money to save by refusing payment. Emails describe payment withholding, but receivables data is absent.',
          '- **Action/user:** Neha prioritizes complete/overdue cases and responds with existing status before accepting another submission.',
          '- **Money test:** evidenced processing time avoided, documented cash-release/financing benefit and genuinely avoided repeat fees. The INR 45/claim-line fee is not automatically avoidable. No automatic late-credit penalty is specified in the case.',
          '- **Confidence:** high for backlog size; low for monetary benefit without time, fee and receivables evidence.', '',
          '## 6. Reduce avoidable storage, destruction and transport costs selectively','',
          '- **Evidence:** Kolkata capacity complaints and reported returns/aging warrant review. QBR places breakage at 0.02% of sales, suggesting lower financial priority than expiry and schemes.',
          '- **Action/user:** Distribution and Supply Chain verify extra pallet costs, destruction charges, preventable damage and contractual service remedies.',
          '- **Money test:** actual avoidable invoices or enforceable recoveries, less corrective costs. Handling/storage rates, destruction bills and transport costs are missing; no reliable savings estimate is supplied.',
          '- **Confidence:** directionally supported, financially unquantified. Do not count disposal or storage savings again if already included in another net benefit.', '',
          '## Recommended small pilot','',
          'Build one shared decision workflow: first a Finance claim-check slice, then an expiry/availability review using the same validated product, batch and supply tools. '
          'Keep scheme reductions and allocation recommendations as named-owner decisions. No separate agents, forecasting model or extra platform is justified yet.', '',
          '## Benefit ledger rules','',
          '1. Keep historical recovery, prospective avoided cost, contribution upside and cash timing separate.',
          '2. Attach every validated benefit to a unique claim/credit or stock/demand event and an owner.',
          '3. Do not add the scenario figures above. They overlap, cover different periods and are not equally certain.',
          '4. Measure actual intervention outcomes; record baseline, comparison period, costs and unintended lost sales.', '',
          '## Reproduce','', '```powershell','python discovery/rank_opportunities.py','```','',
          'Standard library only. JSON preserves exact values, assumptions and source-row membership; the review ledger lists overlapping payment signals without declaring them recoverable.','']
    (BASE/'ranked_opportunities.md').write_text('\n'.join(text),encoding='utf-8')
    (BASE/'ranked_opportunities.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    with (BASE/'opportunity_claim_review_ledger.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['source_row','claim_no','opportunity_signal','scenario_inr','basis']);w.writeheader();w.writerows(ledger)
    print('Money:',money);print('Counts:',result['counts'])
    return result


if __name__=='__main__':run()
