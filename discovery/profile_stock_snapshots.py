"""Read-only stock-snapshot profile. Run: python discovery/profile_stock_snapshots.py

Standard library only; uses profiling helpers in this folder. No cleaned source,
stock-cover metric, loss estimate or transfer recommendation is produced.
"""
import argparse
import calendar
from collections import Counter, defaultdict
import csv
from datetime import date
from decimal import InvalidOperation
import json
from pathlib import Path

from profile_masters import ROOT, CNFS, code, date_value, number_value, digest
from profile_primary_sales import read_rows

FIELDS = ['snapshot_date', 'cnf_code', 'cnf_city', 'sku_code', 'batch_no',
          'expiry_date', 'qty_on_hand_packs', 'avg_monthly_outward_packs']
CITIES = dict(zip(['CF-N01','CF-N02','CF-E01','CF-W01','CF-S01','CF-S02'],
                 ['Gurugram','Lucknow','Kolkata','Bhiwandi','Chennai','Hyderabad']))
EXPECTED_DATES = [date(y,m,calendar.monthrange(y,m)[1])
                  for y in [2024,2025,2026] for m in range(1,13)
                  if date(2024,6,1) <= date(y,m,1) <= date(2026,9,1)
                  and (m in [3,6,9,12] or (y == 2026 and m >= 4))]


def canonical_cnf(value):
    value = code(value)
    aliases = {c.replace('-', ''): c for c in CNFS}
    return aliases.get(value, value)


def inspect(data_dir):
    paths = [data_dir/(n+'.csv') for n in ['cnf_stock_snapshot','sku_master','batch_master']]
    hashes = {p.name:digest(p) for p in paths}
    fields, raw = read_rows(paths[0])
    if fields != FIELDS: raise ValueError('Unexpected snapshot schema')
    masters = {}
    for p,key in zip(paths[1:], ['sku_code','batch_no']):
        _, rows = read_rows(p)
        counts = Counter(code(r[key]) for r in rows)
        if '' in counts or any(n != 1 for n in counts.values()):
            raise ValueError(f'{p.name}: primary keys missing or duplicated')
        masters[key] = {code(r[key]):r for r in rows}
    issues, groups, seen, grain = [], defaultdict(list), {}, defaultdict(list)
    stats = Counter({k:0 for k in ['exact_duplicate_extra_rows','positive_stock_rows_below_60_days',
                                 'positive_stock_rows_past_expiry','duplicate_grain_groups']})
    formats, dates = defaultdict(Counter), set()

    def flag(n, field, raw_value, check, detail, level='review'):
        issues.append(dict(source_row=n,field=field,raw_value=raw_value,check=check,level=level,detail=detail))

    for n,r in enumerate(raw,2):
        sig = tuple(r[f] for f in fields)
        if sig in seen:
            flag(n,'','', 'exact_duplicate_candidate',f'Identical to row {seen[sig]}; diagnostic view excludes this extra row.')
            stats['exact_duplicate_extra_rows'] += 1
            continue
        seen[sig] = n
        cnf,sku,batch = canonical_cnf(r['cnf_code']),code(r['sku_code']),code(r['batch_no'])
        for f,new in [('cnf_code',cnf),('sku_code',sku),('batch_no',batch)]:
            if new != r[f]: flag(n,f,r[f],'identifier_normalization','Candidate value: '+new,'format')
        if cnf not in CNFS: flag(n,'cnf_code',r['cnf_code'],'unknown_cnf','Not a recognized in-scope code.','error')
        elif code(r['cnf_city']) != code(CITIES[cnf]): flag(n,'cnf_city',r['cnf_city'],'city_mismatch','Does not match expected C&F city.')
        if sku not in masters['sku_code']: flag(n,'sku_code',r['sku_code'],'unmatched_sku','No master match.','error')
        parsed = {}
        for f in ['snapshot_date','expiry_date']:
            if not r[f].strip():
                parsed[f] = None
                if f == 'snapshot_date': flag(n,f,r[f],'missing_snapshot_date','Required for grouping.','error')
                continue
            try:
                parsed[f],fmt = date_value(r[f]); formats[f][fmt] += 1
            except ValueError:
                parsed[f] = None
                flag(n,f,r[f],'invalid_date','Unsupported or impossible date.','error')
        nums = {}
        for f in ['qty_on_hand_packs','avg_monthly_outward_packs']:
            try:
                nums[f] = number_value(r[f])
                if nums[f] < 0 or nums[f] != nums[f].to_integral_value():
                    flag(n,f,r[f],'numeric_domain','Expected nonnegative integer pack count.','error')
                    nums[f] = None
            except (ValueError,InvalidOperation):
                nums[f] = None
                flag(n,f,r[f],'invalid_number','Required finite numeric value.','error')
        qty,outward = nums['qty_on_hand_packs'],nums['avg_monthly_outward_packs']
        snapshot,expiry = parsed['snapshot_date'],parsed['expiry_date']
        if snapshot:
            dates.add(snapshot)
            if snapshot not in EXPECTED_DATES: flag(n,'snapshot_date',r['snapshot_date'],'unexpected_snapshot_date','Outside expected quarter/month-end schedule.')
        if batch:
            master = masters['batch_no'].get(batch)
            if not master: flag(n,'batch_no',r['batch_no'],'unmatched_batch','Missing master; historical archive limitation applies.')
            else:
                if code(master['sku_code']) != sku: flag(n,'batch_no',r['batch_no'],'batch_sku_mismatch','Batch belongs to another SKU.','error')
                if expiry and expiry != date_value(master['expiry_date'])[0]: flag(n,'expiry_date',r['expiry_date'],'expiry_master_mismatch','Snapshot expiry differs from master.','error')
            if expiry is None: flag(n,'expiry_date',r['expiry_date'],'missing_batch_expiry','Populated batch requires usable expiry.','error')
        elif qty is not None and qty == 0 and expiry is None:
            stats['zero_stock_marker_rows'] += 1
        else:
            flag(n,'batch_no',r['batch_no'],'invalid_blank_batch_marker','Expected zero stock and no expiry when batch is blank.','error')
        if snapshot and expiry and qty is not None and qty > 0:
            if (expiry-snapshot).days < 60:
                stats['positive_stock_rows_below_60_days'] += 1
                flag(n,'expiry_date',r['expiry_date'],'stock_below_60_days','Positive inventory below blocking threshold; snapshot has no blocked/available status.','exposure')
            if expiry < snapshot: stats['positive_stock_rows_past_expiry'] += 1
        if snapshot:
            group_key = (snapshot.isoformat(),cnf,sku)
            grain[(*group_key,batch)].append(n)
            groups[group_key].append({'source_row':n,'batch':batch,'qty':qty,'outward':outward})
    summaries = []
    for key,rows in sorted(groups.items()):
        quantity_valid = all(r['qty'] is not None for r in rows)
        total = sum(r['qty'] for r in rows) if quantity_valid else None
        outward_values = sorted({r['outward'] for r in rows if r['outward'] is not None})
        stocked = sum(bool(r['batch']) for r in rows)
        if stocked > 1:
            stats['multiple_stocked_rows_groups'] += 1
            if len(outward_values) == 1 and all(r['outward'] is not None for r in rows): stats['multiple_stocked_rows_groups_equal_outward'] += 1
            else: stats['multiple_stocked_rows_groups_different_or_missing_outward'] += 1
        if any(not r['batch'] for r in rows) and any(r['batch'] for r in rows):
            flag(rows[0]['source_row'],'batch_no','','mixed_marker_and_batch','Zero-stock marker and batch rows coexist in group.','error')
        summaries.append(dict(zip(['snapshot_date','cnf_code','sku_code'],key),source_rows=[r['source_row'] for r in rows],
                              rows=len(rows),stocked_batch_rows=stocked,
                              distinct_nonblank_batches=len({r['batch'] for r in rows if r['batch']}),
                              repeated_batch_grain=len({r['batch'] for r in rows})<len(rows),
                              provisional_total_packs=str(total) if total is not None else None,
                              distinct_outward_values=[str(x) for x in outward_values],
                              has_zero_stock_marker=any(not r['batch'] for r in rows),
                              zero_total_quantity=total == 0 if total is not None else None))
    for key,positions in grain.items():
        if len(positions)>1:
            stats['duplicate_grain_groups'] += 1
            for n in positions: flag(n,'batch_no',key[-1],'duplicate_snapshot_grain',f'Canonical date/C&F/SKU/batch repeats at {positions}; do not sum blindly.','error')
    missing = [dict(snapshot_date=d.isoformat(),cnf_code=c,sku_code=s)
               for d in EXPECTED_DATES for c in sorted(CNFS) for s in sorted(masters['sku_code'])
               if (d.isoformat(),c,s) not in groups]
    if hashes != {p.name:digest(p) for p in paths}: raise RuntimeError('Input changed during profiling')
    return {'source_sha256':hashes,'raw_rows':len(raw),'diagnostic_rows':len(seen),
            'raw_blank_counts':{f:sum(not r[f].strip() for r in raw) for f in FIELDS},
            'date_format_counts':{f:dict(v) for f,v in formats.items()},
            'observed_dates':[d.isoformat() for d in sorted(dates)],
            'expected_groups':len(EXPECTED_DATES)*len(CNFS)*len(masters['sku_code']),
            'observed_groups':len(groups),'missing_groups':missing,
            'counts':dict(stats),'check_event_counts':dict(Counter(i['check'] for i in issues)),
            'issues':issues,'group_summaries':summaries}


def render(r):
    lines=['# C&F stock snapshots: profile and interpretation','',
           'Source: `data-pack/data/cnf_stock_snapshot.csv`; joins use SKU and batch masters. Generated by `profile_stock_snapshots.py`. '
           'Read-only diagnostic view, not cleaned stock or a stock-cover calculation. Source rows are logical CSV record numbers, header = 1.','',
           f'Raw rows: **{r["raw_rows"]}**. Diagnostic rows: **{r["diagnostic_rows"]}**.',
           f'Expected date/C&F/SKU groups: {r["expected_groups"]}; observed: {r["observed_groups"]}; missing: {len(r["missing_groups"])}.','',
           '## Column meanings','',
           '- `snapshot_date`: observation date; quarterly through March 2026, monthly thereafter.',
           '- `cnf_code`, `cnf_city`: C&F location; known missing-hyphen aliases mapped diagnostically and checked against city.',
           '- `sku_code`, `batch_no`, `expiry_date`: product and batch identity/expiry. Blank batch with zero stock is an explicit stock-out marker.',
           '- `qty_on_hand_packs`: inventory at that date, not transaction flow. Do not sum across snapshot dates as if it were sales.',
           '- `avg_monthly_outward_packs`: documented rolling-three-month outward measure. Batch versus SKU grain must be understood before stock-cover calculations.',
           '- `provisional_total_packs` in the group export is a raw diagnostic row sum, not validated stock. Repeated batch-grain rows require resolution before using that total.', '',
           '## Observed dates','', ', '.join(r['observed_dates']), '', '## Missing cells','']
    lines += [f'- `{k}`: {v}.' for k,v in r['raw_blank_counts'].items() if v]
    for title,key in [('Diagnostic counts','counts'),('Check events','check_event_counts')]:
        lines += ['', '## '+title,'']+[f'- `{k}`: {v}.' for k,v in r[key].items()]
    lines += ['', '## Stock-out observations by date and C&F','',
              'Each count is the number of observed SKU groups with zero total quantity; 36 SKUs expected per location/date. '
              'Missing groups are separate from zero stock. Counts across dates are repeated observations, not distinct shortages.','']
    for d in r['observed_dates']:
        parts=[]
        for c in sorted(CNFS):
            g=[x for x in r['group_summaries'] if x['snapshot_date']==d and x['cnf_code']==c]
            parts.append(f'{c}: {sum(x["zero_total_quantity"] is True for x in g)}/{len(g)} observed')
        lines.append('- '+d+': '+'; '.join(parts)+'.')
    lines += ['', '## Proposed handling and discovery connections','',
              '- Preserve raw codes and row numbers. Map only known six-C&F hyphen aliases; unknown codes need review.',
              '- Retain zero-stock markers. Company overview identifies their meaning; they can test Lucknow shortage reports.',
              '- Do not treat missing location/SKU groups as zero inventory.',
              '- Outward is equal across every observed multi-row stocked group. This supports treating it as a repeated date/C&F/SKU measure, not adding it for every row. Confirm definition with the client before cover calculations.',
              '- Repeated date/C&F/SKU/batch combinations have different quantities. They may represent omitted sublocations/status or an export issue. Do not delete them as exact duplicates or assume their sum is authoritative without clarification.',
              '- Do not infer an FEFO breach from old stock alone. Need receipts, dispatch availability, picking records and written exceptions.',
              '- Positive stock below 60 days is a review signal under the policy; the extract has no blocked/quarantine status, so it does not establish that the stock was available for sale or wrongly dispatched.',
              '- Quarter-end observations cannot reveal every intervening stock-out. Compare quarterly dates across the full history, or limit monthly analysis to April–September 2026.',
              '- Prioritise same-SKU, same-date regional comparisons; excess and shortage of different products do not establish a transferable solution.',
              '- Return-to-CDC approvals and 10–14-day return lead time still apply; do not suggest direct inter-C&F transfers.',
              '- No stock cover, rupee exposure, recoverable savings, or QBR reconciliation is asserted here.', '',
              '## Run','', '```powershell','python discovery/profile_stock_snapshots.py','```','',
              'Standard library only; keep existing helper scripts in this folder. JSON contains source hashes, missing groups and every group summary. '
              'CSV files hold row-level checks and date/C&F/SKU summaries. Reports are overwritten on rerun; inputs are unchanged.','']
    return '\n'.join(lines)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data-dir',type=Path,default=ROOT/'data-pack/data')
    p.add_argument('--output-dir',type=Path,default=ROOT/'discovery')
    args=p.parse_args();r=inspect(args.data_dir);args.output_dir.mkdir(parents=True,exist_ok=True)
    (args.output_dir/'stock_snapshot_profile.json').write_text(json.dumps(r,indent=2)+'\n',encoding='utf-8')
    (args.output_dir/'stock_snapshot_profile.md').write_text(render(r),encoding='utf-8')
    for suffix,records,fields in [('issues',r['issues'],['source_row','field','raw_value','check','level','detail']),
                                  ('groups',r['group_summaries'],['snapshot_date','cnf_code','sku_code','source_rows','rows','stocked_batch_rows','distinct_nonblank_batches','repeated_batch_grain','provisional_total_packs','distinct_outward_values','has_zero_stock_marker','zero_total_quantity'])]:
        with (args.output_dir/('stock_snapshot_'+suffix+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
            w.writerows({k:json.dumps(v) if isinstance(v,list) else v for k,v in row.items()} for row in records)
    print('Rows:',r['raw_rows'],'Groups:',r['observed_groups'],'Missing groups:',len(r['missing_groups']))
    print('Counts:',r['counts']);print('Checks:',r['check_event_counts'])


if __name__=='__main__': main()
