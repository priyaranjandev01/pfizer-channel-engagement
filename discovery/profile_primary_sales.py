"""Read-only stage 2a: profile primary sales; no final fill rate or cleaning.

Run: python discovery/profile_primary_sales.py
Standard library only. Source CSVs unchanged. Source row means logical CSV
record number with header = 1. Exact duplicate removal is a diagnostic view,
not a decision that the original business events were duplicates.
"""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime
from decimal import InvalidOperation
import json
from pathlib import Path

from profile_masters import ROOT, CNFS, code, digest, number_value

FIELDS = ['invoice_no', 'invoice_date', 'cnf_code', 'stockist_code', 'sku_code',
          'batch_no', 'ordered_qty', 'invoiced_qty', 'free_qty', 'pts_inr',
          'net_value_inr', 'scheme_code']
NUMBERS = ['ordered_qty', 'invoiced_qty', 'free_qty', 'pts_inr', 'net_value_inr']
CODES = ['invoice_no', 'cnf_code', 'stockist_code', 'sku_code', 'batch_no']


def sales_date(value):
    for fmt in ('%d-%m-%Y', '%Y-%m-%d', '%d-%b-%Y'):
        try:
            return datetime.strptime(value.strip(), fmt).date(), fmt
        except ValueError:
            pass
    raise ValueError('Unsupported or impossible invoice date')


def read_rows(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        if reader.fieldnames and len(reader.fieldnames) != len(set(reader.fieldnames)):
            raise ValueError(f'{path.name}: duplicate columns')
        rows = list(reader)
        if any(None in r or any(v is None for v in r.values()) for r in rows):
            raise ValueError(f'{path.name}: malformed row')
        return reader.fieldnames, rows


def profile(data_dir):
    paths = [data_dir / (n + '.csv') for n in ['primary_sales', 'sku_master', 'batch_master', 'stockist_master']]
    hashes = {p.name: digest(p) for p in paths}
    fields, raw = read_rows(paths[0])
    if fields != FIELDS:
        raise ValueError(f'Unexpected sales schema: {fields}')
    masters = {}
    for path, key in zip(paths[1:], ['sku_code', 'batch_no', 'stockist_code']):
        _, rows = read_rows(path)
        grouped = defaultdict(list)
        for r in rows:
            grouped[code(r[key])].append(r)
        if '' in grouped or any(len(v) != 1 for v in grouped.values()):
            raise ValueError(f'{path.name}: missing or duplicate normalized primary key; resolve before joining')
        masters[key] = {k: v[0] for k, v in grouped.items()}
    issues, exact_seen, unique = [], {}, []
    raw_blanks = {f: sum(not r[f].strip() for r in raw) for f in FIELDS}

    def issue(row, field, check, detail, level='review'):
        issues.append({'source_row': row['_row'], 'field': field, 'raw_value': row.get(field, ''),
                       'check': check, 'level': level, 'detail': detail})

    for n, original in enumerate(raw, 2):
        row = {**original, '_row': n}
        signature = tuple(original[f] for f in FIELDS)
        if signature in exact_seen:
            issue(row, '', 'exact_duplicate_candidate', f'Identical to source row {exact_seen[signature]}; excluded only in diagnostic view.', 'candidate')
            continue
        exact_seen[signature] = n
        unique.append(row)
    groups, normalized_seen = defaultdict(list), {}
    formats, months = Counter(), Counter()
    joins = Counter({k: 0 for k in ['sku_code_unmatched', 'stockist_code_unmatched',
                                   'stockist_cnf_mismatch', 'batch_unmatched',
                                   'batch_sku_mismatch', 'blank_batch_rows']})
    for row in unique:
        normalized = {f: code(row[f]) for f in CODES}
        for f in CODES:
            if normalized[f] != row[f]:
                issue(row, f, 'code_normalization', 'Diagnostic normalized value: ' + normalized[f])
            if not normalized[f] and f != 'batch_no':
                issue(row, f, 'required_identifier_blank', 'Required identifier missing.', 'error')
        try:
            date, fmt = sales_date(row['invoice_date'])
            formats[fmt] += 1
            months[date.strftime('%Y-%m')] += 1
            normalized['invoice_date'] = date.isoformat()
            if not datetime(2024, 4, 1).date() <= date <= datetime(2026, 9, 30).date():
                issue(row, 'invoice_date', 'outside_extract_period', 'Outside documented April 2024–September 2026 period.')
        except ValueError:
            issue(row, 'invoice_date', 'invalid_date', 'Unsupported or impossible date.', 'error')
            normalized['invoice_date'] = row['invoice_date']
        nums = {}
        for f in NUMBERS:
            if not row[f].strip():
                nums[f] = None
                if f != 'ordered_qty':
                    issue(row, f, 'required_number_blank', 'Numeric value missing; do not replace with zero.', 'error')
                normalized[f] = None
                continue
            try:
                num = number_value(row[f]); nums[f] = num
                normalized[f] = str(num.normalize())
                if num < 0 or (f.endswith('_qty') and num != num.to_integral_value()):
                    issue(row, f, 'numeric_domain', 'Negative value or fractional pack count.', 'error')
            except (InvalidOperation, ValueError):
                nums[f] = None; normalized[f] = row[f]
                issue(row, f, 'invalid_number', 'Could not parse finite numeric value.', 'error')
        scheme = code(row['scheme_code'])
        normalized['scheme_code'] = '' if scheme in {'', 'NA', '-'} else scheme
        signature = tuple(normalized[f] for f in FIELDS)
        if signature in normalized_seen:
            issue(row, '', 'normalized_duplicate_candidate', f'Matches source row {normalized_seen[signature]} after diagnostic normalization; retained.')
        else:
            normalized_seen[signature] = row['_row']
        for f, key in [('sku_code', 'sku_code'), ('stockist_code', 'stockist_code')]:
            if normalized[f] not in masters[key]:
                joins[f + '_unmatched'] += 1
                issue(row, f, 'unmatched_' + f, 'No normalized master match; unresolved, not proof of fabrication.')
        stockist = masters['stockist_code'].get(normalized['stockist_code'])
        if stockist and normalized['cnf_code'] != code(stockist['cnf_code']):
            joins['stockist_cnf_mismatch'] += 1
            issue(row, 'cnf_code', 'stockist_cnf_mismatch', 'Different from current master; historical assignment may differ.')
        if normalized['cnf_code'] not in CNFS:
            issue(row, 'cnf_code', 'unknown_cnf', 'Outside six in-scope C&Fs.', 'error')
        if normalized['batch_no']:
            batch = masters['batch_no'].get(normalized['batch_no'])
            if not batch:
                joins['batch_unmatched'] += 1
                issue(row, 'batch_no', 'unmatched_batch', 'Absent from supplied batch master; older records may have been archived.')
            elif code(batch['sku_code']) != normalized['sku_code']:
                joins['batch_sku_mismatch'] += 1
                issue(row, 'batch_no', 'batch_sku_mismatch', 'Batch belongs to a different SKU in master.', 'error')
        if not normalized['batch_no']:
            joins['blank_batch_rows'] += 1
            if any(nums[f] is not None and nums[f] != 0 for f in ['invoiced_qty', 'free_qty']):
                issue(row, 'batch_no', 'blank_batch_with_supply', 'Blank batch but nonzero paid/free supply.', 'error')
        if all(nums[f] is not None for f in ['invoiced_qty', 'pts_inr', 'net_value_inr']):
            difference = abs(nums['invoiced_qty'] * nums['pts_inr'] - nums['net_value_inr'])
            if difference > number_value('0.01'):
                issue(row, 'net_value_inr', 'line_value_mismatch', 'Differs from invoiced_qty × line PTS by more than INR 0.01.')
        if nums['free_qty'] is not None and nums['free_qty'] > 0 and not normalized['scheme_code']:
            issue(row, 'scheme_code', 'free_without_scheme', 'Positive free quantity without a named scheme code.')
        key = tuple(normalized[f] for f in ['invoice_no', 'cnf_code', 'stockist_code', 'sku_code'])
        groups[key].append({'source_row': row['_row'], 'ordered_qty': str(nums['ordered_qty']) if nums['ordered_qty'] is not None else None,
                            'invoiced_qty': str(nums['invoiced_qty']) if nums['invoiced_qty'] is not None else None,
                            'free_qty': str(nums['free_qty']) if nums['free_qty'] is not None else None,
                            'batch_no': normalized['batch_no'], 'invoice_date': normalized['invoice_date']})
    split_counts = Counter()
    samples = []
    for key, rows in groups.items():
        populated = sum(r['ordered_qty'] is not None for r in rows)
        if len(rows) > 1:
            category = 'multiple_rows_one_order_quantity' if populated == 1 else 'multiple_rows_ambiguous_order_quantity'
            split_counts[category] += 1
            if sum(s['category'] == category for s in samples) < 4:
                samples.append({'category': category, 'candidate_group': list(key), 'rows': rows})
            if populated != 1:
                order_values = {r['ordered_qty'] for r in rows if r['ordered_qty'] is not None}
                subtype = 'repeated_equal_order_quantity' if populated == len(rows) and len(order_values) == 1 else 'other_ambiguous_order_quantity'
                split_counts[subtype] += 1
                for r in rows:
                    original = raw[r['source_row']-2]
                    issue({**original, '_row': r['source_row']}, 'ordered_qty', 'ambiguous_order_group',
                          f'{subtype}; candidate group {key}; source rows {[x["source_row"] for x in rows]}. Do not sum repeated orders automatically.')
        if populated == 0:
            split_counts['groups_without_order_quantity'] += 1
        if len({r['invoice_date'] for r in rows}) > 1:
            split_counts['groups_with_conflicting_dates'] += 1
    if hashes != {p.name: digest(p) for p in paths}:
        raise RuntimeError('A source changed during profiling; rerun with stable inputs.')
    return {'scope': 'Read-only primary-sales profile; exact-dedup view is provisional',
            'source_sha256': hashes, 'raw_rows': len(raw), 'diagnostic_rows': len(unique),
            'exact_duplicate_extra_rows': len(raw)-len(unique), 'raw_blank_counts': raw_blanks,
            'date_format_counts_diagnostic': dict(formats), 'monthly_row_counts_diagnostic': dict(sorted(months.items())),
            'scheme_values_raw': dict(Counter(r['scheme_code'] for r in raw)),
            'join_check_counts_diagnostic': dict(joins), 'candidate_invoice_sku_groups': len(groups),
            'split_group_checks': dict(split_counts), 'split_examples': samples,
            'check_event_counts': dict(Counter(i['check'] for i in issues)), 'issues': issues}


def render(report):
    lines = ['# Primary sales: data-quality and grain profile', '',
             'Source: `data-pack/data/primary_sales.csv`; joins use the three supplied masters. '
             'Generated by `profile_primary_sales.py`. Sources unchanged; no cleaned dataset or final business metrics produced.', '',
             f'Raw rows: **{report["raw_rows"]}**. Exact repeated extra rows: **{report["exact_duplicate_extra_rows"]}**. '
             f'Provisional exact-dedup diagnostic view: **{report["diagnostic_rows"]}** rows.', '',
             'Exact repeats are export-duplicate candidates, not proven duplicate business events. '
             'All subsequent checks use the provisional view unless labelled raw. Normalized duplicate candidates remain in that view.', '',
             '## Source grain and column meanings', '',
             '- `invoice_no`, `invoice_date`: invoice reference/date; rows include unsupplied lines as described by the case.',
             '- `cnf_code`, `stockist_code`, `sku_code`, `batch_no`: supply location, customer, product and batch identifiers.',
             '- `ordered_qty`: requested pack quantity on first split row only; do not forward-fill and sum.',
             '- `invoiced_qty`, `free_qty`: paid and free packs, respectively; keep separate.',
             '- `pts_inr`, `net_value_inr`: line price and line value; compare arithmetic, not legal price validity.',
             '- `scheme_code`: scheme reference; blank, NA and dash are diagnostic no-scheme markers, originals preserved.', '',
             '## Missing cells (raw file)', '']
    lines += [f'- `{f}`: {n}.' for f, n in report['raw_blank_counts'].items() if n]
    for heading, key in [('Date format counts', 'date_format_counts_diagnostic'),
                         ('Master join and blank-batch checks', 'join_check_counts_diagnostic'),
                         ('Candidate invoice/SKU group checks', 'split_group_checks'),
                         ('Quality check-event counts', 'check_event_counts')]:
        lines += ['', '## ' + heading, '']
        lines += [f'- `{k}`: {v}.' for k, v in report[key].items()] or ['No events counted.']
    lines += ['', '## Interpretation and limitations', '',
              '- Candidate line group = invoice + C&F + stockist + SKU. There is no explicit order-line ID; multiple same-SKU order lines could be merged by this grouping. Confirm before using it for final fill-rate calculation.',
              '- Group examples with source rows and all monthly/date counts are in the JSON. Source rows are logical CSV record numbers (header = 1).',
              '- Some ordered quantities may include expected free packs: compare paid-only and paid-plus-free supply with orders before choosing the fill-rate definition. No final fill rate is calculated here.',
              '- A blank batch with zero supply can represent an unfulfilled line. Do not remove it just because the batch is blank.',
              '- Missing ordered quantities can represent split continuations; inspect group-level completeness before treating them as errors.',
              '- Repeated equal ordered quantities also occur across apparent split rows. This differs from the documented first-row-only convention; retain evidence and confirm denominator treatment before cleaning.',
              '- Missing master matches are evidence gaps; current stockist assignments and archived batches limit historical conclusions.',
              '- No final scheme validity, minimum-order, free-ratio, pricing or shelf-life eligibility decision is made here.',
              '- Reconcile QBR and policy meanings before publishing monetary totals or fill rates.', '',
              '## Reproduce', '', '```powershell', 'python discovery/profile_primary_sales.py', '```', '',
              'Optional: `--data-dir PATH --output-dir PATH`. Standard library only; no network/model. '
              'Rerun overwrites the three generated reports. SHA-256 values in JSON identify the exact inputs.', '']
    return '\n'.join(lines)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data-dir', type=Path, default=ROOT / 'data-pack/data')
    p.add_argument('--output-dir', type=Path, default=ROOT / 'discovery')
    args = p.parse_args()
    report = profile(args.data_dir)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir/'primary_sales_profile.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    (args.output_dir/'primary_sales_profile.md').write_text(render(report), encoding='utf-8')
    with (args.output_dir/'primary_sales_profile_issues.csv').open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['source_row','field','raw_value','check','level','detail'])
        w.writeheader(); w.writerows(report['issues'])
    print('Rows raw/diagnostic:', report['raw_rows'], report['diagnostic_rows'])
    print('Check events:', report['check_event_counts'])
    print('Group checks:', report['split_group_checks'])
    print('Reports:', args.output_dir.resolve())


if __name__ == '__main__':
    main()
