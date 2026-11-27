"""Stage 1: reproducible, read-only profiling of the three source masters.

Run from any directory: python path/to/discovery/profile_masters.py
Python standard library only. No model, network access or extra installation.
Outputs are reports, NOT cleaned datasets. Source CSVs are never modified.
"""
import argparse
import calendar
from collections import Counter, defaultdict
import csv
from datetime import datetime
from decimal import Decimal, InvalidOperation
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CNFS = {'CF-N01', 'CF-N02', 'CF-E01', 'CF-W01', 'CF-S01', 'CF-S02'}
SCHEMA = {
    'sku_master': {
        'sku_code': 'Product identifier and join key',
        'product_description': 'Generic product description',
        'pack': 'Pack definition; quantities in other files need compatible units',
        'therapy_area': 'Therapy grouping',
        'shelf_life_months': 'Labelled shelf life in months',
        'storage': 'Labelled storage condition',
        'nlem_scheduled': 'Scheduled flag Y/N; not independent regulatory verification',
        'pts_inr': 'Price to stockist, INR per pack; project valuation input',
        'mrp_inr': 'Maximum retail price, INR per pack; current master value',
    },
    'batch_master': {
        'batch_no': 'Batch identifier and join key', 'sku_code': 'Foreign key to SKU master',
        'mfg_site': 'Manufacturing-site identifier; may be missing',
        'mfg_date': 'Manufacturing date', 'expiry_date': 'Month-end expiry date',
        'batch_qty_packs': 'Manufactured batch quantity in packs; not current inventory',
    },
    'stockist_master': {
        'stockist_code': 'Stockist identifier and join key',
        'stockist_name': 'Display name; not a reliable unique join key',
        'cnf_code': 'Assigned C&F identifier in current master',
        'city': 'City', 'state': 'State',
        'appointed_on': 'Appointment date; legacy dates may not have migrated',
        'drug_licence_no': 'Recorded licence reference; does not prove validity or both licences',
        'gstin': 'Recorded GST identifier; not independently validated',
    },
}
KEYS = {'sku_master': 'sku_code', 'batch_master': 'batch_no', 'stockist_master': 'stockist_code'}
CODE_FIELDS = {'sku_code', 'batch_no', 'stockist_code', 'cnf_code', 'mfg_site', 'gstin', 'nlem_scheduled'}
DATE_FIELDS = {'mfg_date', 'expiry_date', 'appointed_on'}
NUMBER_FIELDS = {'shelf_life_months', 'pts_inr', 'mrp_inr', 'batch_qty_packs'}


def code(value):
    return value.strip().upper()


def date_value(value):
    for fmt in ('%d-%m-%Y', '%Y-%m-%d'):
        try:
            return datetime.strptime(value.strip(), fmt).date(), fmt
        except ValueError:
            pass
    raise ValueError('Expected DD-MM-YYYY or YYYY-MM-DD')


def number_value(value):
    # Both plain numbers and conventional comma-grouped thousands are supported.
    import re
    value = value.strip()
    if ',' in value and not re.fullmatch(r'[+-]?\d{1,3}(,\d{3})+(\.\d+)?', value):
        raise ValueError('Invalid thousands grouping')
    number = Decimal(value.replace(',', ''))
    if not number.is_finite():
        raise ValueError('Non-finite number')
    return number


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def profile(data_dir):
    report = {'scope': 'Three masters only; no transaction cleaning or policy approval',
              'source_row_definition': 'Header is row 1; source_row is logical CSV record number, not physical text line.',
              'normalization': 'Diagnostic only: trim whitespace; uppercase identifier fields. No source changes.',
              'files': {}, 'issues': [], 'relationships': {}}
    rows_by_file = {}

    def issue(name, row, field, value, check, level, detail):
        report['issues'].append(dict(source_file=name + '.csv', source_row=row, field=field,
                                     raw_value=value, check=check, level=level, detail=detail))

    for name, schema in SCHEMA.items():
        path = data_dir / (name + '.csv')
        before = digest(path)
        with path.open(encoding='utf-8-sig', newline='') as stream:
            reader = csv.DictReader(stream)
            fields = reader.fieldnames or []
            if len(fields) != len(set(fields)) or set(fields) != set(schema):
                raise ValueError(f'{path.name}: unexpected/duplicate columns; expected {list(schema)}, got {fields}')
            rows = list(reader)
        if any(None in r or any(v is None for v in r.values()) for r in rows):
            raise ValueError(f'{path.name}: malformed CSV row; check field counts')
        rows_by_file[name] = rows
        keys, exact = defaultdict(list), defaultdict(list)
        dates, formats = defaultdict(list), defaultdict(Counter)
        numbers = defaultdict(list)
        for row_no, row in enumerate(rows, 2):
            keys[code(row[KEYS[name]])].append(row_no)
            exact[tuple(row[f] for f in fields)].append(row_no)
            for field, raw in row.items():
                value = raw.strip()
                if not value:
                    optional = field in {'appointed_on', 'mfg_site', 'city'}
                    detail = ('Legacy appointment dates may not have migrated; do not impute.'
                              if field == 'appointed_on' else 'Missing value; retain as unknown.')
                    issue(name, row_no, field, raw, 'blank', 'context' if optional else 'review', detail)
                    continue
                candidate = code(raw) if field in CODE_FIELDS else value
                if candidate != raw:
                    issue(name, row_no, field, raw, 'normalization_candidate', 'review',
                          'Candidate normalized value: ' + candidate)
                if field in DATE_FIELDS:
                    try:
                        parsed, fmt = date_value(value)
                        dates[field].append(parsed)
                        formats[field][fmt] += 1
                    except ValueError:
                        issue(name, row_no, field, raw, 'invalid_date', 'error', 'Unsupported or impossible date.')
                if field in NUMBER_FIELDS:
                    try:
                        num = number_value(raw)
                        numbers[field].append(num)
                        if num <= 0 or (field in {'shelf_life_months', 'batch_qty_packs'} and num != num.to_integral_value()):
                            issue(name, row_no, field, raw, 'numeric_domain', 'error', 'Expected positive value; counts/months must be integers.')
                    except (InvalidOperation, ValueError):
                        issue(name, row_no, field, raw, 'invalid_number', 'error', 'Could not parse a finite number.')
            if name == 'sku_master':
                if code(row['nlem_scheduled']) not in {'Y', 'N'}:
                    issue(name, row_no, 'nlem_scheduled', row['nlem_scheduled'], 'invalid_flag', 'error', 'Expected Y or N.')
                try:
                    if number_value(row['pts_inr']) > number_value(row['mrp_inr']):
                        issue(name, row_no, 'pts_inr', row['pts_inr'], 'price_order', 'review', 'PTS exceeds MRP; investigate, not a legal pricing judgment.')
                except (InvalidOperation, ValueError):
                    pass
            if name == 'batch_master':
                try:
                    mfg, _ = date_value(row['mfg_date'])
                    expiry, _ = date_value(row['expiry_date'])
                    if mfg >= expiry:
                        issue(name, row_no, 'expiry_date', row['expiry_date'], 'date_order', 'error', 'Expiry is not after manufacturing date.')
                    if expiry.day != calendar.monthrange(expiry.year, expiry.month)[1]:
                        issue(name, row_no, 'expiry_date', row['expiry_date'], 'expiry_month_end', 'review', 'Overview says expiry is month-end.')
                except ValueError:
                    pass
            if name == 'stockist_master' and code(row['cnf_code']) not in CNFS:
                issue(name, row_no, 'cnf_code', row['cnf_code'], 'unknown_cnf', 'error', 'Not one of the six in-scope C&Fs.')
        duplicate_keys = {k: v for k, v in keys.items() if k and len(v) > 1}
        for key, positions in duplicate_keys.items():
            for position in positions:
                issue(name, position, KEYS[name], rows[position-2][KEYS[name]], 'duplicate_key', 'error',
                      f'Normalized key {key} occurs at source rows {positions}; do not silently overwrite.')
        categories = [f for f in ['therapy_area', 'pack', 'storage', 'nlem_scheduled', 'mfg_site', 'cnf_code', 'state'] if f in fields]
        report['files'][name] = {
            'source_path': path.name, 'sha256': before, 'rows': len(rows), 'primary_key': KEYS[name],
            'columns': schema, 'blank_counts': {f: sum(not r[f].strip() for r in rows) for f in fields},
            'distinct_nonblank_primary_keys_after_normalization': sum(bool(k) for k in keys),
            'duplicate_primary_key_groups': duplicate_keys,
            'exact_duplicate_extra_rows': sum(len(v)-1 for v in exact.values()),
            'date_ranges': {f: {'min': min(v).isoformat(), 'max': max(v).isoformat(), 'format_counts': dict(formats[f])} for f, v in dates.items()},
            'numeric_ranges': {f: {'min': str(min(v)), 'max': str(max(v)), 'valid_numeric_rows': len(v)} for f, v in numbers.items()},
            'distributions': {f: dict(sorted(Counter(r[f].strip() or '[blank]' for r in rows).items())) for f in categories},
        }
        if digest(path) != before:
            raise RuntimeError(f'{path.name} changed during profiling; rerun after source edits finish.')

    sku_keys = {code(r['sku_code']) for r in rows_by_file['sku_master'] if code(r['sku_code'])}
    unmatched = []
    for row_no, row in enumerate(rows_by_file['batch_master'], 2):
        if code(row['sku_code']) not in sku_keys:
            unmatched.append(row_no)
            issue('batch_master', row_no, 'sku_code', row['sku_code'], 'unmatched_sku', 'error', 'No normalized SKU match.')
    batch_skus = {code(r['sku_code']) for r in rows_by_file['batch_master']}
    report['relationships'] = {'batch_rows_without_sku_match': unmatched,
                               'sku_codes_without_batches': sorted(sku_keys - batch_skus)}
    names = defaultdict(list)
    for row_no, row in enumerate(rows_by_file['stockist_master'], 2):
        names[code(row['stockist_name'])].append({'source_row': row_no, 'stockist_code': row['stockist_code']})
    report['relationships']['repeated_stockist_names'] = {k: v for k, v in names.items() if k and len(v) > 1}
    report['relationships']['dated_appointments'] = [
        {'source_row': n, 'stockist_code': r['stockist_code'], 'cnf_code': r['cnf_code'],
         'appointed_on': r['appointed_on']}
        for n, r in enumerate(rows_by_file['stockist_master'], 2) if r['appointed_on'].strip()]
    report['issue_counts_by_check'] = dict(sorted(Counter(i['check'] for i in report['issues']).items()))
    report['issue_counts_by_level'] = dict(sorted(Counter(i['level'] for i in report['issues']).items()))
    return report


def markdown(report):
    lines = ['# Stage 1: master-data profile', '',
             'Generated by `profile_masters.py`. Read-only checks; no source values were changed.', '',
             'Source: the three masters under `data-pack/data/`. Each source SHA-256 is stored in the JSON report. '
             'Source rows below are logical CSV record numbers (header = 1).', '']
    for name, data in report['files'].items():
        lines += [f'## {name}.csv', '', f"Rows: **{data['rows']}**. Primary key: `{data['primary_key']}`.",
                  f"Exact duplicate extra rows: {data['exact_duplicate_extra_rows']}. Duplicate normalized key groups: {len(data['duplicate_primary_key_groups'])}.", '', '### Column meanings', '']
        lines += [f'- `{f}`: {meaning}.' for f, meaning in data['columns'].items()]
        lines += ['', '### Missing values', '']
        blanks = [f'- `{f}`: {n} / {data["rows"]} rows.' for f, n in data['blank_counts'].items() if n]
        lines += blanks or ['No blank cells found.']
        if data['date_ranges']:
            lines += ['', '### Dates', '']
            for f, d in data['date_ranges'].items():
                lines.append(f'- `{f}`: {d["min"]} to {d["max"]}; formats and row counts: {d["format_counts"]}.')
        lines += ['', '### Numeric ranges', ''] if data['numeric_ranges'] else []
        lines += [f'- `{f}`: {d["min"]} to {d["max"]}.' for f, d in data['numeric_ranges'].items()]
        lines += ['', '### Category counts', '']
        for f, counts in data['distributions'].items():
            lines.append(f'- `{f}`: ' + '; '.join(f'{k}: {v}' for k, v in counts.items()) + '.')
        lines.append('')
    lines += ['## Relationship and check results', '',
              f'- Batch rows without SKU match: {len(report["relationships"]["batch_rows_without_sku_match"])}.',
              f'- SKUs without batches: {len(report["relationships"]["sku_codes_without_batches"])}.',
              f'- Repeated stockist-name groups: {len(report["relationships"]["repeated_stockist_names"])}; join by stockist code, not name.',
              '- Check-event counts: ' + json.dumps(report['issue_counts_by_check']) + '.',
              '- Severity counts: ' + json.dumps(report['issue_counts_by_level']) + '.', '',
              'An issue is a check event, not a count of distinct bad rows. Context blanks are not classified as errors. '
              'Detailed original values and source rows appear in `master_profile_issues.csv`.', '',
              '## Recorded stockist appointments', '',
              'These are the populated dates only; blank dates do not establish that other stockists are old.', '']
    lines += [f'- Source row {r["source_row"]}: `{r["stockist_code"]}`, `{r["cnf_code"]}`, {r["appointed_on"]}.'
              for r in report['relationships']['dated_appointments']]
    lines += ['',
              '## Interpretation and limits', '',
              '- Blank appointment dates may reflect the documented migration gap. Do not infer appointment dates or prove stockist age from blanks.',
              '- Missing manufacturing site/city is retained as unknown; no automatic imputation.',
              '- Normalize dates/codes in a later derived dataset only, retaining original values and source rows.',
              '- Current master prices are not a historical price series. Batch production quantity is not current stock.',
              '- Expiry dates may extend beyond the transaction extract period; expired historical batches are not automatically invalid records.',
              '- No checks here prove licence validity, GST validity, legal pricing compliance, historical C&F assignment, or receipt/claim eligibility.',
              '- SKU-to-batch joins are checked; transactions and the starter/data copies have not been profiled.',
              '- Manufacture-to-expiry chronology and expiry month-end are checked; the policy denominator for 60% shelf life remains to be agreed.', '',
              '## Reproduce', '', 'From the repository root:', '', '```powershell',
              'python discovery/profile_masters.py', '```', '',
              'Optional: `--data-dir PATH --output-dir PATH`. Uses Python standard library only. '
              'Rerunning overwrites the three generated reports; it does not change the masters.', '']
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir', type=Path, default=ROOT / 'data-pack' / 'data')
    parser.add_argument('--output-dir', type=Path, default=ROOT / 'discovery')
    args = parser.parse_args()
    # Resolve all outputs before writing; never overwrite a source with a report.
    outputs = [args.output_dir / f'master_profile{suffix}' for suffix in ('.json', '.md', '_issues.csv')]
    inputs = {(args.data_dir / (n + '.csv')).resolve() for n in SCHEMA}
    if any(p.resolve() in inputs for p in outputs):
        raise ValueError('Report path overlaps a source file')
    report = profile(args.data_dir)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    outputs[0].write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    outputs[1].write_text(markdown(report), encoding='utf-8')
    with outputs[2].open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=['source_file', 'source_row', 'field', 'raw_value', 'check', 'level', 'detail'])
        writer.writeheader()
        writer.writerows(report['issues'])
    for name, data in report['files'].items():
        print(f'{name}: {data["rows"]} rows; {len(data["duplicate_primary_key_groups"])} duplicate key groups')
    print('Check events:', report['issue_counts_by_check'])
    print('Reports saved to:', args.output_dir.resolve())


if __name__ == '__main__':
    main()
