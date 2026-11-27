"""Verify source integrity, complete row provenance and reversible cleaning.

Run after build_cleaned_views.py: python discovery/verify_cleaned_views.py
Raises an error on mismatched hashes, dropped rows, unlogged changes, altered
quantities, wrongly mapped exact duplicates or incorrect claim issue row mapping.
"""
from collections import defaultdict
import json

from build_cleaned_views import ROOT,NAMES,NUMBERS,read_rows,digest,number_value


def verify():
    data=ROOT/'data-pack/data';out=ROOT/'discovery/cleaned'
    manifest=json.loads((out/'manifest.json').read_text())
    _,log=read_rows(out/'change_log.csv')
    changes={}
    for item in log:
        key=(item['source_file'],int(item['source_row']),item['field'])
        assert key not in changes, ('Repeated change-log key',key)
        changes[key]=item
    cleaned_by_name={};count=0
    for name in NAMES:
        filename=name+'.csv'
        assert digest(data/filename)==manifest['original_sha256'][filename],('Original source changed',name)
        assert digest(out/filename)==manifest['files'][name]['cleaned_sha256'],('Cleaned copy changed',name)
        fields,raw=read_rows(data/filename);_,clean=read_rows(out/filename)
        assert len(raw)==len(clean)==manifest['files'][name]['rows_retained'],('Row loss',name)
        included=0
        for n,(before,after) in enumerate(zip(raw,clean),2):
            assert after['source_file']==filename and int(after['source_row'])==n
            for field in fields:
                entry=changes.get((filename,n,field))
                if entry:
                    assert entry['original_value']==before[field] and entry['cleaned_value']==after[field],('Change log mismatch',name,n,field)
                else:assert before[field]==after[field],('Unlogged change',name,n,field)
                if field in NUMBERS and before[field].strip():
                    assert number_value(before[field])==number_value(after[field]),('Numeric value altered',name,n,field)
            duplicate=after['exact_duplicate_of_source_row']
            if duplicate:
                assert 2<=int(duplicate)<n and before==raw[int(duplicate)-2],('False exact duplicate',name,n)
                assert after['provisional_analysis_included']=='false'
            else:
                assert after['provisional_analysis_included']=='true';included+=1
        assert included==manifest['files'][name]['provisional_rows']
        cleaned_by_name[name]=clean;count+=len(clean)
    assert len(log)==sum(v['changed_cells'] for v in manifest['files'].values())
    recheck=json.loads((out/'claims_recheck.json').read_text())
    for item in recheck['issues']:
        claim=cleaned_by_name['expiry_claims'][item['source_row']-2]
        assert claim['provisional_analysis_included']=='true'
        if item['field']:
            assert claim[item['field']]==item['raw_value'],('Wrong original-row issue mapping',item)
    _,orders=read_rows(out/'sales_order_candidates.csv')
    mapped=[n for row in orders for n in json.loads(row['source_rows'])]
    assert len(mapped)==len(set(mapped))==manifest['files']['primary_sales']['provisional_rows']
    assert set(mapped)=={int(r['source_row']) for r in cleaned_by_name['primary_sales'] if r['provisional_analysis_included']=='true'}
    assert sum(recheck['status_counts_diagnostic'].values())==manifest['files']['expiry_claims']['provisional_rows']
    print(f'PASS: {count:,} source rows retained, every change logged, numerical values preserved, raw exact-repeat mappings valid.')
    print('PASS: all original/cleaned hashes, candidate-order coverage and claim issue row mappings verified.')


if __name__=='__main__':verify()
