"""Read-only claims profiling; NOT an approval engine or proven loss estimate.

Run: python discovery/profile_expiry_claims.py
Standard library only. Uses existing profiling helpers in this folder.
The register's claim_date is provisionally treated as receipt for timing flags;
this assumption needs client confirmation. Missing invoice is never auto-rejected.
"""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import date
from decimal import InvalidOperation
import json
from pathlib import Path
import re

from profile_masters import ROOT, code, number_value, digest
from profile_primary_sales import read_rows, sales_date

FIELDS=['claim_no','claim_date','stockist_code','cnf_code','sku_code','batch_no',
        'expiry_date_as_claimed','qty_claimed','claim_value_inr','claim_type',
        'original_invoice_ref','status','verified_by','credit_note_no','credit_note_date',
        'credit_value_inr','remarks']
TYPES={'Near expiry','Expired','Breakage in transit','Short supply'}


def inspect(data_dir, as_of, deduplicate=True):
    names=['expiry_claims','sku_master','batch_master','stockist_master','primary_sales']
    hashes={n+'.csv':digest(data_dir/(n+'.csv')) for n in names}
    fields,raw=read_rows(data_dir/'expiry_claims.csv')
    if fields!=FIELDS:raise ValueError('Unexpected claims schema')
    masters={}
    for name,key in [('sku_master','sku_code'),('batch_master','batch_no'),('stockist_master','stockist_code')]:
        _,rows=read_rows(data_dir/(name+'.csv'))
        keys=Counter(code(r[key]) for r in rows)
        if '' in keys or any(v!=1 for v in keys.values()):raise ValueError(name+': unresolved primary keys')
        masters[key]={code(r[key]):r for r in rows}
    _,sales=read_rows(data_dir/'primary_sales.csv')
    invoices=defaultdict(list);seen_sales=set();supply=defaultdict(list)
    for r in sales:
        sig=tuple(r.values())
        if sig in seen_sales and deduplicate:continue
        seen_sales.add(sig)
        d=sales_date(r['invoice_date'])[0]
        item={**r,'_date':d,'_supply':number_value(r['invoiced_qty'])+number_value(r['free_qty'])}
        invoices[code(r['invoice_no'])].append(item)
        supply[(code(r['stockist_code']),code(r['sku_code']),code(r['batch_no']))].append(item)
    issues=[];seen={};unique=[];dates=defaultdict(list);formats=defaultdict(Counter)
    claims_by_id=defaultdict(list);pairs=defaultdict(list);credit_ids=defaultdict(list)
    stats=Counter();status_counts=Counter();type_counts=Counter();completed_days=[];pending_ages=[]

    def flag(n,field,value,check,detail,level='review'):
        issues.append(dict(source_row=n,field=field,raw_value=value,check=check,level=level,detail=detail))

    for n,r in enumerate(raw,2):
        sig=tuple(r[f] for f in fields)
        if sig in seen and deduplicate:
            flag(n,'','','exact_duplicate_candidate',f'Identical to source row {seen[sig]}; excluded only from diagnostic view.','candidate')
            continue
        seen[sig]=n;unique.append((n,r))
    for n,r in unique:
        ids={f:code(r[f]) for f in ['claim_no','stockist_code','cnf_code','sku_code','batch_no','original_invoice_ref','credit_note_no']}
        claims_by_id[ids['claim_no']].append(n)
        for f,v in ids.items():
            if v!=r[f]:flag(n,f,r[f],'identifier_normalization','Candidate normalized value: '+v,'format')
            if not v and f not in ['original_invoice_ref','credit_note_no']:
                flag(n,f,r[f],'missing_identifier','Required identifier absent.','error')
        if not re.fullmatch(r'CLM-\d{4}-\d{5}',ids['claim_no']):flag(n,'claim_no',r['claim_no'],'claim_number_shape','Does not match CLM-yymm-nnnnn; shape check only.')
        parsed={}
        for f in ['claim_date','expiry_date_as_claimed','credit_note_date']:
            if not r[f].strip():
                parsed[f]=None
                if f!='credit_note_date':flag(n,f,r[f],'missing_date','Required claim/expiry date missing.','error')
                continue
            try:
                parsed[f],fmt=sales_date(r[f]);dates[f].append(parsed[f]);formats[f][fmt]+=1
            except ValueError:
                parsed[f]=None;flag(n,f,r[f],'invalid_date','Could not parse supported date formats.','error')
        nums={}
        for f in ['qty_claimed','claim_value_inr','credit_value_inr']:
            if not r[f].strip():
                nums[f]=None
                if f=='qty_claimed':flag(n,f,r[f],'missing_quantity','Do not replace with zero.','error')
                elif f=='claim_value_inr':flag(n,f,r[f],'missing_claim_value','Keep unknown; do not silently fill from credit value.','missing_evidence')
                continue
            try:
                nums[f]=number_value(r[f])
                if nums[f]<0 or (f=='qty_claimed' and (nums[f]<=0 or nums[f]!=nums[f].to_integral_value())):
                    flag(n,f,r[f],'numeric_domain','Expected nonnegative amount / positive integer claimed packs.','error')
            except (ValueError,InvalidOperation):
                nums[f]=None;flag(n,f,r[f],'invalid_number','Could not parse finite number.','error')
        status=r['status'].strip();kind=r['claim_type'].strip();status_counts[status]+=1;type_counts[kind]+=1
        if status not in {'Credited','Rejected','Pending'}:flag(n,'status',r['status'],'unknown_status','Unexpected status.','error')
        if kind not in TYPES:flag(n,'claim_type',r['claim_type'],'unknown_claim_type','No policy window selected.','error')
        sku=masters['sku_code'].get(ids['sku_code']);batch=masters['batch_no'].get(ids['batch_no']);stockist=masters['stockist_code'].get(ids['stockist_code'])
        for f,record in [('sku_code',sku),('batch_no',batch),('stockist_code',stockist)]:
            if record is None:flag(n,f,r[f],'unmatched_'+f,'Absent from supplied master; investigate coverage, not automatic rejection.','missing_evidence')
        if stockist and code(stockist['cnf_code'])!=ids['cnf_code']:flag(n,'cnf_code',r['cnf_code'],'stockist_cnf_mismatch','Current stockist master differs; confirm historical assignment.')
        authoritative_expiry=sales_date(batch['expiry_date'])[0] if batch else None
        if batch and code(batch['sku_code'])!=ids['sku_code']:flag(n,'batch_no',r['batch_no'],'batch_sku_mismatch','Batch assigned to different SKU.','error')
        if authoritative_expiry and parsed['expiry_date_as_claimed'] and authoritative_expiry!=parsed['expiry_date_as_claimed']:
            flag(n,'expiry_date_as_claimed',r['expiry_date_as_claimed'],'expiry_master_mismatch','Use verified master expiry for diagnostic window; claimed expiry conflicts.')
        cd=parsed['claim_date'];cn_date=parsed['credit_note_date']
        if cd and not date(2024,4,1)<=cd<=date(2026,9,30):flag(n,'claim_date',r['claim_date'],'outside_extract_period','Outside documented transaction period.')
        if cd and authoritative_expiry and batch and code(batch['sku_code'])==ids['sku_code'] and kind in {'Near expiry','Expired'}:
            delta=(cd-authoritative_expiry).days
            valid=(-90<=delta<=0) if kind=='Near expiry' else (0<=delta<=90)
            if not valid:flag(n,'claim_date',r['claim_date'],'outside_master_expiry_window',f'{kind}; claim date minus master expiry = {delta} days. Receipt-date assumption unconfirmed.','policy_signal')
        if ids['original_invoice_ref']:
            inv=invoices.get(ids['original_invoice_ref'],[])
            matching=[x for x in inv if code(x['stockist_code'])==ids['stockist_code'] and code(x['sku_code'])==ids['sku_code'] and code(x['batch_no'])==ids['batch_no'] and code(x['cnf_code'])==ids['cnf_code']]
            if not inv:flag(n,'original_invoice_ref',r['original_invoice_ref'],'invoice_not_found','No reference match in extract; not proof no invoice exists.','missing_evidence')
            elif not matching:flag(n,'original_invoice_ref',r['original_invoice_ref'],'invoice_identity_mismatch','Invoice exists but no matching stockist/C&F/SKU/batch line.','policy_signal')
            elif cd:
                if any(x['_date']>cd for x in matching):flag(n,'original_invoice_ref',r['original_invoice_ref'],'invoice_after_claim','Matched supply invoice date is later than claim.','policy_signal')
                if kind in {'Breakage in transit','Short supply'} and not any(0<=(cd-x['_date']).days<=7 for x in matching):
                    flag(n,'claim_date',r['claim_date'],'outside_invoice_window','No matching invoice line within preceding 7 days; receipt-date assumption unconfirmed.','policy_signal')
        else:
            stats['missing_invoice_by_status_'+status]+=1
            flag(n,'original_invoice_ref','','missing_invoice_evidence_route','Need batch purchase ledger and written Area Manager approval; no automatic rejection.','missing_evidence')
            if cd and cd<date(2025,4,1):stats['missing_invoice_before_v42']+=1
        if cd and nums['qty_claimed'] is not None:
            supplied=sum(x['_supply'] for x in supply.get((ids['stockist_code'],ids['sku_code'],ids['batch_no']),[]) if x['_date']<=cd)
            if supplied==0:
                flag(n,'qty_claimed',r['qty_claimed'],'no_observed_prior_supply',
                     'No positive matched supply before claim in extract. Historical coverage/identifiers need verification; do not infer zero real supply.','missing_evidence')
            elif nums['qty_claimed']>supplied:
                flag(n,'qty_claimed',r['qty_claimed'],'exceeds_observed_prior_supply',f'Observed paid+free supply before claim = {supplied}; exact-dedup assumption and historical coverage apply. No cumulative-claim adjudication.','policy_signal')
        if sku and nums['qty_claimed'] is not None and nums['claim_value_inr'] is not None:
            expected=nums['qty_claimed']*number_value(sku['pts_inr'])
            if abs(expected-nums['claim_value_inr'])>number_value('0.01'):
                flag(n,'claim_value_inr',r['claim_value_inr'],'differs_from_current_master_pts','Claim amount differs from quantity × current supplied master PTS; historical pricing not established.')
        cn_fields=[bool(ids['credit_note_no']),cn_date is not None,nums['credit_value_inr'] is not None]
        if status=='Credited' and not all(cn_fields):flag(n,'status',status,'credited_missing_credit_evidence','Credited row lacks complete credit reference/date/value.','error')
        if status!='Credited' and any(cn_fields):flag(n,'status',status,'noncredited_with_credit_fields','Review status versus recorded credit fields.')
        if ids['credit_note_no']:credit_ids[ids['credit_note_no']].append({'source_row':n,'claim_no':ids['claim_no']})
        if status=='Credited' and not r['verified_by'].strip():flag(n,'verified_by','','credited_without_verifier','No named verifier; does not establish absence of separate documents.','missing_evidence')
        if cd and cn_date:
            days=(cn_date-cd).days
            if days<0:flag(n,'credit_note_date',r['credit_note_date'],'credit_before_claim','Negative recorded turnaround.','error')
            elif status=='Credited':
                completed_days.append(days)
                if days>30:stats['credited_over_30_days']+=1
        if cd and status=='Pending':
            if cd<=as_of:pending_ages.append((as_of-cd).days)
            else:flag(n,'claim_date',r['claim_date'],'pending_after_as_of','Not yet received at selected as-of date; excluded from aging.')
        pairs[(ids['stockist_code'],ids['batch_no'])].append({'source_row':n,'claim_no':ids['claim_no'],
                'sku_code':ids['sku_code'],'qty_claimed':str(nums['qty_claimed']) if nums['qty_claimed'] is not None else None,
                'status':status,'credit_note_no':ids['credit_note_no'],'credit_value':str(nums['credit_value_inr']) if nums['credit_value_inr'] is not None else None})
    repeated_pairs=[{'stockist_code':k[0],'batch_no':k[1],'claims':v} for k,v in pairs.items() if len(v)>1]
    same_quantity=[]
    for key,items in pairs.items():
        qgroups=defaultdict(list)
        for item in items:
            if item['status']=='Credited' and item['qty_claimed'] is not None:qgroups[(item['sku_code'],item['qty_claimed'])].append(item)
        for (sku,qty),values in qgroups.items():
            if len({x['claim_no'] for x in values})>1 and len({x['credit_note_no'] for x in values if x['credit_note_no']})>1:
                same_quantity.append({'stockist_code':key[0],'batch_no':key[1],'sku_code':sku,'quantity':qty,'claims':values})
    if hashes!={n+'.csv':digest(data_dir/(n+'.csv')) for n in names}:raise RuntimeError('Input changed during profiling')
    return {'scope':'Diagnostic signals only; no approvals, automatic rejections or proven loss values',
            'source_sha256':hashes,'as_of':as_of.isoformat(),'raw_rows':len(raw),'diagnostic_rows':len(unique),
            'raw_blank_counts':{f:sum(not r[f].strip() for r in raw) for f in FIELDS},
            'status_counts_diagnostic':dict(status_counts),'claim_type_counts_diagnostic':dict(type_counts),
            'date_ranges':{f:{'min':min(v).isoformat(),'max':max(v).isoformat(),'formats':dict(formats[f])} for f,v in dates.items()},
            'counts':dict(stats),'check_event_counts':dict(Counter(i['check'] for i in issues)),
            'repeated_claim_ids':{k:v for k,v in claims_by_id.items() if len(v)>1},
            'reused_credit_note_ids':{k:v for k,v in credit_ids.items() if len(v)>1},
            'repeated_stockist_batch_groups':repeated_pairs,
            'same_quantity_multi_credit_candidates':same_quantity,
            'completed_timing':{'count':len(completed_days),'mean_days':sum(completed_days)/len(completed_days) if completed_days else None,
                                'min_days':min(completed_days) if completed_days else None,'max_days':max(completed_days) if completed_days else None},
            'pending_aging':{'count':len(pending_ages),'over_30_days':sum(d>30 for d in pending_ages),
                             'oldest_days':max(pending_ages) if pending_ages else None},'issues':issues}


def render(r):
    lines=['# Expiry claims: profile and verification signals','',
           'Source: `data-pack/data/expiry_claims.csv`, joined diagnostically to masters and primary sales. '
           'Generated by `profile_expiry_claims.py`. Inputs unchanged. Header = 1; source rows are logical CSV record numbers.','',
           '**No finding below is an approval, automatic rejection, allegation of fraud or proven recoverable amount.** '
           'Exact repeats are provisionally excluded from claims and supply checks, retaining row mappings. '
           'Sales split supply rows are retained; repeated order quantities are not used for the quantity ceiling.','',
           '**Read alongside [claim_casebook.md](claim_casebook.md):** the supplementary identifier audit tests known-reference punctuation aliases. '
           'Some unmatched and identity-conflict counts below are first-pass format effects, not residual business errors. '
           'This profile deliberately retains its original trim/uppercase matching definition for traceability.','',
           f'Raw rows: **{r["raw_rows"]}**; diagnostic rows: **{r["diagnostic_rows"]}**.','',
           '## Missing cells (raw)','']
    lines += [f'- `{f}`: {n}.' for f,n in r['raw_blank_counts'].items() if n]
    lines += ['', '## Date ranges and formats', '']
    lines += [f'- `{f}`: {v["min"]} to {v["max"]}; formats/counts: {v["formats"]}.' for f,v in r['date_ranges'].items()]
    for title,key in [('Statuses (diagnostic)','status_counts_diagnostic'),('Claim types (diagnostic)','claim_type_counts_diagnostic'),
                      ('Additional counts','counts'),('Check-event counts','check_event_counts')]:
        lines+=['','## '+title,'']+[f'- `{k}`: {v}.' for k,v in r[key].items()]
    lines+=['','## Timing','',
            f'- Completed credit timing: {r["completed_timing"]}.',
            f'- Pending aging as of {r["as_of"]}: {r["pending_aging"]}.',
            '- Timing assumes claim_date is receipt, which is not confirmed. Completed timing uses recorded credit status/date; pending cases are separate. '
            'Pending status is the extract status; changing --as-of cannot reconstruct historical status changes.', '',
            '## Repeat patterns','',
            f'- Repeated claim-number groups after exact-repeat exclusion: {len(r["repeated_claim_ids"])}.',
            f'- Reused credit-note-number groups: {len(r["reused_credit_note_ids"])}; a multi-line credit can be legitimate.',
            f'- Repeated stockist/batch groups: {len(r["repeated_stockist_batch_groups"])}; these are not automatically duplicates.',
            f'- Same stockist/batch/SKU/quantity with distinct claims and credit notes: {len(r["same_quantity_multi_credit_candidates"])} candidate groups. '
            'Physical goods overlap, partial returns, reversals and invoice histories must be reviewed before proving duplicate payment.','',
            '## Rules and evidence limits','',
            '- Master expiry is used for near-expiry [-90,0] and expired [0,90] day checks. Expiry-day overlap is preserved. '
            'Window flags use claim_date provisionally; claimed expiry conflicts are reported separately.',
            '- Breakage/short-supply checks use matched original invoice identity and a 0–7 day interval. Missing invoice is an evidence route, not an automatic rejection.',
            '- Invoice match requires invoice + stockist + C&F + SKU + batch. Not-found differs from an existing invoice with mismatched identity.',
            '- Quantity ceiling uses observed paid+free packs supplied to the stockist/SKU/batch on or before claim_date, not ordered quantities. '
            'Historical extract limits and provisional duplicate handling apply. Previous credited quantities have not been subtracted; cumulative adjudication remains unresolved.',
            '- Missing-invoice ledger verification and written Area Manager approval need underlying documents. Remarks or a verifier name do not independently prove these checks.',
            '- Valuation comparison uses supplied current master PTS as the assignment convention; it cannot establish historical claim-date price without a price series.',
            '- The v4.2 invoice exception starts April 2025; earlier missing-invoice cases need policy-version clarification.',
            '- No physical-verification dates, working-day calendar, signed forms, LR/challans, approval attachments or destruction evidence are validated here.',
            '- Actual credit dates may extend past the sales/claims extract period; retain them and establish the register extraction date before historical reconciliation.',
            '- Check-event counts overlap; do not add them as distinct bad claims or sum their amounts as recoverable loss.','',
            '## Discovery links','',
            '- Trade policy section 5 defines windows, invoice fallback, supplied-quantity ceiling and Finance approval.',
            '- Interviews/inbox identify weak billing-history checks, resubmissions and late settlement; these diagnostics test signals, not causes.',
            '- QBR claim totals, statuses and turnaround still need period-specific reconciliation. Raw counts can be inflated by exact repeats.', '',
            '## Run','', '```powershell','python discovery/profile_expiry_claims.py','```','',
            'Optional: `--data-dir PATH --output-dir PATH --as-of YYYY-MM-DD` (default 2026-09-30). '
            'Standard library only; keep the existing helpers in this folder. JSON retains candidate groups and source hashes; CSV contains row-level flags.','']
    return '\n'.join(lines)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data-dir',type=Path,default=ROOT/'data-pack/data')
    p.add_argument('--output-dir',type=Path,default=ROOT/'discovery')
    p.add_argument('--as-of',type=date.fromisoformat,default=date(2026,9,30))
    args=p.parse_args();r=inspect(args.data_dir,args.as_of);args.output_dir.mkdir(parents=True,exist_ok=True)
    (args.output_dir/'expiry_claims_profile.json').write_text(json.dumps(r,indent=2)+'\n',encoding='utf-8')
    (args.output_dir/'expiry_claims_profile.md').write_text(render(r),encoding='utf-8')
    with (args.output_dir/'expiry_claims_issues.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['source_row','field','raw_value','check','level','detail']);w.writeheader();w.writerows(r['issues'])
    print('Raw/diagnostic rows:',r['raw_rows'],r['diagnostic_rows'])
    print('Statuses:',r['status_counts_diagnostic']);print('Checks:',r['check_event_counts'])
    print('Repeat candidates:',len(r['same_quantity_multi_credit_candidates']))
    print('Timing:',r['completed_timing']);print('Pending aging:',r['pending_aging'])


if __name__=='__main__':main()
