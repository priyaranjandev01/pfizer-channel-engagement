"""Create traceable formatting-cleaned views, not approved business facts.

Run: python discovery/build_cleaned_views.py
Standard library only. All original rows remain in cleaned copies. Raw exact
duplicates are flagged, not deleted; a separate provisional analysis basis
excludes them. Identifier aliases require exact reference support.
"""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import date
from decimal import InvalidOperation
import json
from pathlib import Path
import tempfile

from profile_masters import ROOT, code, digest, number_value
from profile_primary_sales import read_rows, sales_date
from profile_stock_snapshots import canonical_cnf
from profile_expiry_claims import inspect as inspect_claims
from profile_claim_emails import invoice_alias
from review_claim_cases import sku_candidate

NAMES=['sku_master','batch_master','stockist_master','primary_sales',
       'cnf_stock_snapshot','expiry_claims','claim_emails']
DATES={'mfg_date','expiry_date','appointed_on','invoice_date','snapshot_date',
       'claim_date','expiry_date_as_claimed','credit_note_date','received_date'}
NUMBERS={'shelf_life_months','pts_inr','mrp_inr','batch_qty_packs','ordered_qty',
         'invoiced_qty','free_qty','net_value_inr','qty_on_hand_packs',
         'avg_monthly_outward_packs','qty_claimed','claim_value_inr','credit_value_inr'}
CODES={'sku_code','batch_no','stockist_code','stockist_code_by_mailbox_rule','cnf_code',
       'mfg_site','nlem_scheduled','gstin','invoice_no','original_invoice_ref',
       'claim_no','credit_note_no','email_id','scheme_code'}
META=['source_file','source_row','exact_duplicate_of_source_row',
      'normalized_duplicate_of_source_row','provisional_analysis_included']


def save_csv(path,fields,rows):
    with path.open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields);writer.writeheader();writer.writerows(rows)


def build(data_dir,out):
    inputs={n:read_rows(data_dir/(n+'.csv')) for n in NAMES}
    hashes={n+'.csv':digest(data_dir/(n+'.csv')) for n in NAMES}
    sku_keys={code(r['sku_code']) for r in inputs['sku_master'][1]}
    invoice_keys={code(r['invoice_no']) for r in inputs['primary_sales'][1]}
    if len(sku_keys)!=len(inputs['sku_master'][1]):raise ValueError('Master SKU keys must be unique')
    out.mkdir(parents=True,exist_ok=True)
    changes=[];problems=[];cleaned={};manifest={'original_sha256':hashes,'files':{},
      'analysis_basis':'All source rows retained in cleaned files. Only raw exact repeats excluded from provisional analysis. Normalized-equal candidates retained.',
      'limitations':['Order grouping lacks an order-line ID.','Stock snapshot repeated batch grain remains unresolved.',
                     'Claim timing provisionally uses claim_date as receipt.','Mailbox identity hints are not authenticated.',
                     'Formatting aliases do not authorize claims or establish historical evidence.']}
    for name,(fields,rows) in inputs.items():
        if set(fields)&set(META):raise ValueError('Source columns overlap provenance metadata')
        exact_seen={};norm_seen={};result=[];rules=Counter()
        for n,r in enumerate(rows,2):
            original_sig=tuple(r[f] for f in fields)
            exact_of=exact_seen.get(original_sig)
            exact_seen.setdefault(original_sig,n)
            normalized={}
            for f,raw in r.items():
                value=raw;rule=''
                if name=='claim_emails' and f in {'body','subject','from_name'}:
                    pass  # Never rewrite untrusted prose as a side effect of cleaning.
                elif f in DATES and raw.strip():
                    try:value=sales_date(raw)[0].isoformat();rule='date_to_iso'
                    except ValueError:problems.append({'source_file':name+'.csv','source_row':n,'field':f,'raw_value':raw,'reason':'invalid_date_retained'})
                elif f in NUMBERS and raw.strip():
                    try:value=format(number_value(raw),'f');rule='number_to_decimal_text'
                    except (ValueError,InvalidOperation):problems.append({'source_file':name+'.csv','source_row':n,'field':f,'raw_value':raw,'reason':'invalid_number_retained'})
                elif f in CODES:
                    value=code(raw);rule='trim_upper_identifier'
                    if f=='sku_code':
                        candidate=sku_candidate(value,sku_keys)
                        if candidate!=value:value=candidate;rule='reference_backed_sku_alias'
                    elif f in {'original_invoice_ref','invoice_no'}:
                        candidate=invoice_alias(value,invoice_keys)
                        if candidate!=value:value=candidate;rule='reference_backed_invoice_alias'
                    elif f=='cnf_code':
                        candidate=canonical_cnf(value)
                        if candidate!=value:value=candidate;rule='known_cnf_alias'
                    elif f=='scheme_code' and value in {'NA','-'}:
                        value='';rule='no_scheme_marker'
                else:value=raw.strip();rule='trim_text'
                if value!=raw:
                    changes.append({'source_file':name+'.csv','source_row':n,'field':f,
                                    'original_value':raw,'cleaned_value':value,'rule':rule});rules[rule]+=1
                normalized[f]=value
            normalized_sig=tuple(normalized[f] for f in fields)
            norm_of=norm_seen.get(normalized_sig)
            norm_seen.setdefault(normalized_sig,n)
            normalized.update(source_file=name+'.csv',source_row=n,
                              exact_duplicate_of_source_row=exact_of or '',
                              normalized_duplicate_of_source_row=norm_of or '',
                              provisional_analysis_included='false' if exact_of else 'true')
            result.append(normalized)
        cleaned[name]=result
        target=out/(name+'.csv');save_csv(target,fields+META,result)
        manifest['files'][name]={'rows_retained':len(result),'provisional_rows':sum(r['provisional_analysis_included']=='true' for r in result),
                               'raw_exact_duplicate_candidates':sum(bool(r['exact_duplicate_of_source_row']) for r in result),
                               'additional_normalized_duplicate_candidates':sum(bool(r['normalized_duplicate_of_source_row']) and not r['exact_duplicate_of_source_row'] for r in result),
                               'changed_cells':sum(rules.values()),'changes_by_rule':dict(rules),'cleaned_sha256':digest(target)}
    save_csv(out/'change_log.csv',['source_file','source_row','field','original_value','cleaned_value','rule'],changes)
    save_csv(out/'parse_review.csv',['source_file','source_row','field','raw_value','reason'],problems)
    manifest['parse_review_count']=len(problems)
    if problems:raise ValueError('Parse problems recorded; dependent views not generated. Review parse_review.csv.')

    # Build separate grains; never overwrite supplied batch-level quantities with order totals.
    order_groups=defaultdict(list)
    for r in cleaned['primary_sales']:
        if r['provisional_analysis_included']=='true':order_groups[tuple(r[k] for k in ['invoice_no','cnf_code','stockist_code','sku_code'])].append(r)
    order_rows=[]
    for key,rows in order_groups.items():
        orders={number_value(r['ordered_qty']) for r in rows if r['ordered_qty']}
        context=all(len({r[k] for r in rows})==1 for k in ['invoice_date','scheme_code','pts_inr'])
        candidate=next(iter(orders)) if len(orders)==1 and context else None
        order_rows.append(dict(zip(['invoice_no','cnf_code','stockist_code','sku_code'],key),
                     invoice_date=rows[0]['invoice_date'],source_rows=json.dumps([r['source_row'] for r in rows]),
                     candidate_order_packs=str(candidate) if candidate is not None else '',
                     paid_packs=str(sum(number_value(r['invoiced_qty']) for r in rows)),
                     free_packs=str(sum(number_value(r['free_qty']) for r in rows)),
                     status='provisional_order_once_rule' if candidate is not None else 'needs_review'))
    save_csv(out/'sales_order_candidates.csv',list(order_rows[0]),order_rows)
    stock_groups=defaultdict(list)
    for r in cleaned['cnf_stock_snapshot']:
        if r['provisional_analysis_included']=='true':stock_groups[tuple(r[k] for k in ['snapshot_date','cnf_code','sku_code'])].append(r)
    stock_rows=[]
    for key,rows in sorted(stock_groups.items()):
        qty=sum(number_value(r['qty_on_hand_packs']) for r in rows)
        collision=len({r['batch_no'] for r in rows})<len(rows)
        outward={number_value(r['avg_monthly_outward_packs']) for r in rows}
        stock_rows.append(dict(zip(['snapshot_date','cnf_code','sku_code'],key),
                     source_rows=json.dumps([r['source_row'] for r in rows]),
                     provisional_row_sum_packs=str(qty),
                     quantity_usable_without_grain_conflict='false' if collision else 'true',
                     outward_once_candidate=str(next(iter(outward))) if len(outward)==1 else '',
                     outward_status='provisional_repeated_group_measure' if len(outward)==1 else 'needs_review',
                     zero_stock_observed='true' if all(number_value(r['qty_on_hand_packs'])==0 for r in rows) else 'false'))
    save_csv(out/'stock_sku_candidates.csv',list(stock_rows[0]),stock_rows)

    # Reuse the checked claim diagnostics on normalized, raw-exact-dedup input.
    # Disable the profiler's second dedup step so normalized-equal rows are NOT silently dropped.
    with tempfile.TemporaryDirectory() as tmp:
        stage=Path(tmp);row_maps={}
        for name in ['expiry_claims','primary_sales','sku_master','batch_master','stockist_master']:
            fields=inputs[name][0];basis=[r for r in cleaned[name] if r['provisional_analysis_included']=='true']
            row_maps[name]={i:r['source_row'] for i,r in enumerate(basis,2)}
            save_csv(stage/(name+'.csv'),fields,[{f:r[f] for f in fields} for r in basis])
        recheck=inspect_claims(stage,date(2026,9,30),deduplicate=False)
    def remap(value):
        if isinstance(value,list):return [remap(x) for x in value]
        if isinstance(value,dict):return {k:(row_maps['expiry_claims'][v] if k=='source_row' else remap(v)) for k,v in value.items()}
        return value
    recheck=remap(recheck)
    recheck['repeated_claim_ids']={k:[row_maps['expiry_claims'][n] for n in v] for k,v in recheck['repeated_claim_ids'].items()}
    recheck['staging_input_sha256']=recheck.pop('source_sha256')
    recheck['original_source_sha256']=hashes
    recheck['source_row_definition']='Original expiry_claims.csv logical row, header = 1. Values checked are normalized, not original raw values.'
    recheck['basis']='Formatting-cleaned, raw exact repeats excluded provisionally; normalized-equal sales rows retained. claim_date provisionally means receipt.'
    (out/'claims_recheck.json').write_text(json.dumps(recheck,indent=2)+'\n',encoding='utf-8')
    checked=[]
    for item in recheck['issues']:
        item=dict(item);item['checked_value']=item.pop('raw_value');checked.append(item)
    save_csv(out/'claims_recheck_issues.csv',['source_row','field','checked_value','check','level','detail'],checked)
    manifest['dependent_views']={'sales_order_candidates':len(order_rows),'order_groups_needing_review':sum(r['status']=='needs_review' for r in order_rows),
        'stock_sku_candidates':len(stock_rows),'stock_groups_with_unresolved_batch_grain':sum(r['quantity_usable_without_grain_conflict']=='false' for r in stock_rows),
        'claims_recheck_records':recheck['diagnostic_rows'],'claims_recheck_counts':recheck['check_event_counts'],
        'same_quantity_multi_credit_candidate_groups':len(recheck['same_quantity_multi_credit_candidates'])}
    if hashes!={n+'.csv':digest(data_dir/(n+'.csv')) for n in NAMES}:raise RuntimeError('Original sources changed during run')
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    lines=['# Cleaning rules and generated views','',
           'Generated by `build_cleaned_views.py`. No original source files modified. Outputs under `discovery/cleaned/`.', '',
           '## Applied formatting rules','',
           '- ISO dates; finite decimal text with thousands separators removed; trim/uppercase identifiers.',
           '- Exact-reference-backed PFL SKU hyphens and invoice separator aliases; known six-C&F code aliases.',
           '- Blank/NA/dash scheme markers become blank. Blank quantities, prices, dates and other missing evidence stay blank.',
           '- Claim-email body, subject and sender display name are preserved verbatim. No O/0 batch substitution, unit conversion, inferred claim field, or approval is applied.', '',
           '## Provisional analysis choices, not source deletion','',
           '- Every original row is retained with source filename and logical row number. Raw exact repeats are flagged and excluded only from dependent provisional analysis.',
           '- Additional normalized-equal rows stay included pending review. Duplicate mappings are columns on each cleaned record.',
           '- Candidate orders count a single distinct order quantity once within invoice/C&F/stockist/SKU, preserving paid/free supply rows. This requires client confirmation; no final fill-rate metric is asserted.',
           '- Candidate stock rows sum raw quantities for inspection only. Repeated date/C&F/SKU/batch grain is explicitly marked unusable without clarification. No stock-cover, monetary exposure or transfer recommendation is produced.',
           '- Outward is proposed once per date/C&F/SKU when repeated equally; no quantity correction is inferred.', '',
           '## Source row accounting','']
    for n,v in manifest['files'].items():lines.append(f'- `{n}`: {v["rows_retained"]} retained; {v["provisional_rows"]} provisional; {v["raw_exact_duplicate_candidates"]} raw-repeat candidates; {v["additional_normalized_duplicate_candidates"]} additional normalized-repeat candidates; {v["changed_cells"]} changed cells.')
    lines+=['','## Recalculated claim signals','',
            'These use normalized identifiers and original claim row references. Other evidence limitations remain; no approval, rejection or proven recovery is issued.','']
    lines += [f'- `{k}`: {v}.' for k,v in recheck['check_event_counts'].items()]
    lines += ['',f'Same-quantity multi-credit candidates: {len(recheck["same_quantity_multi_credit_candidates"])} groups. '
              'Identity normalization can expose additional candidate matches; it does not prove duplication.', '',
              '## Verification and audit','',
              '- `change_log.csv`: each changed field with original value, new value, source row and rule.',
              '- `manifest.json`: original and cleaned source hashes, row accounting, assumptions and dependent-view counts.',
              '- `claims_recheck.json`: all recomputed checks and repeat groups; `claims_recheck_issues.csv`: normalized checked values and original claim rows.',
              '- Existing first-pass profiles/casebook remain unchanged. Use this recomputed report for the normalized basis; do not mix counts from different bases.', '',
              '## Run','', '```powershell','python discovery/build_cleaned_views.py','```','',
              'Python standard library only. Keep profiling helpers together. Optional: `--data-dir PATH --output-dir PATH`. '
              'Reruns overwrite generated outputs. For user edits, keep a separate copy rather than editing generated files.', '',
              'Next: reconcile primary-sales/FOC/claims/fill-rate definitions with QBR. Inventory reconciliation needs a disclosed repeated-grain assumption or client clarification.','']
    (out.parent/'cleaning_rules_and_results.md').write_text('\n'.join(lines),encoding='utf-8')
    return manifest


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data-dir',type=Path,default=ROOT/'data-pack/data')
    p.add_argument('--output-dir',type=Path,default=ROOT/'discovery/cleaned')
    args=p.parse_args()
    # Never put generated outputs into the raw source directory.
    if args.output_dir.resolve()==args.data_dir.resolve():raise ValueError('Output directory must differ from source directory')
    result=build(args.data_dir,args.output_dir)
    print('Sources unchanged. Dependent views:',result['dependent_views'])
