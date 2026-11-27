"""Build a traceable claims casebook and a supplemental identifier-alias audit.

Run: python discovery/review_claim_cases.py
No network/models/dependencies. Raw files and the first-pass profile are unchanged.
Alias rules are diagnostic candidates only, accepted here only when the resulting
identifier exists uniquely in the supplied reference. This is NOT an approval engine.
"""
from collections import Counter, defaultdict
from datetime import date
import json
from pathlib import Path
import re

from profile_masters import ROOT, code, digest, number_value
from profile_primary_sales import read_rows, sales_date

DATA=ROOT/'data-pack/data'
OUT=ROOT/'discovery'


def sku_candidate(value, known):
    normalized=code(value)
    candidate=re.sub(r'^PFL-(\d{4})$',r'PFL\1',normalized)
    return candidate if candidate in known else normalized


def invoice_candidate(value, known):
    normalized=code(value)
    candidate=re.sub(r'^INV-([NESW]\d{2})/',r'INV/\1/',normalized)
    return candidate if candidate in known else normalized


def run():
    paths=[DATA/(n+'.csv') for n in ['expiry_claims','primary_sales','sku_master','batch_master','stockist_master']]
    hashes={p.name:digest(p) for p in paths}
    def records(path):
        _,rows=read_rows(path)
        return [(i,r) for i,r in enumerate(rows,2)]
    def unique_rows(rows):
        seen=set();out=[]
        for n,r in rows:
            key=tuple(r.values())
            if key not in seen:out.append((n,r));seen.add(key)
        return out
    claims=unique_rows(records(paths[0]));sales=unique_rows(records(paths[1]))
    masters={}
    for path,key in [(paths[2],'sku_code'),(paths[3],'batch_no'),(paths[4],'stockist_code')]:
        values=records(path)
        if len({code(r[key]) for _,r in values})!=len(values):raise ValueError('Ambiguous reference keys')
        masters[key]={code(r[key]):{'source_row':n,'record':r} for n,r in values}
    invs=defaultdict(list);supplies=defaultdict(list)
    for n,r in sales:
        invs[code(r['invoice_no'])].append((n,r))
        supplies[(code(r['stockist_code']),code(r['sku_code']),code(r['batch_no']))].append((n,r))
    profile_path=OUT/'expiry_claims_profile.json'
    profile=json.loads(profile_path.read_text(encoding='utf-8'))
    for name,h in profile['source_sha256'].items():
        if hashes[name]!=h:raise ValueError('Profile is stale; rerun profile_expiry_claims.py first')
    flags=defaultdict(list)
    for flag in profile['issues']:flags[flag['source_row']].append(flag)
    counts=Counter();alias_rows=[];resolved={}
    for n,r in claims:
        sku=sku_candidate(r['sku_code'],masters['sku_code'])
        invoice=invoice_candidate(r['original_invoice_ref'],invs)
        if sku!=code(r['sku_code']):
            counts['sku_alias_candidate_rows']+=1
            alias_rows.append({'source_row':n,'field':'sku_code','raw':r['sku_code'],'candidate':sku})
        if invoice!=code(r['original_invoice_ref']):
            counts['invoice_alias_candidate_rows']+=1
            alias_rows.append({'source_row':n,'field':'original_invoice_ref','raw':r['original_invoice_ref'],'candidate':invoice})
        batch=masters['batch_no'].get(code(r['batch_no']))
        if sku not in masters['sku_code']:counts['sku_unmatched_after_candidate_alias']+=1
        if batch and code(batch['record']['sku_code'])!=sku:counts['batch_sku_mismatch_after_candidate_alias']+=1
        if invoice:
            if invoice not in invs:counts['invoice_not_found_after_candidate_alias']+=1
            elif not any(code(s['stockist_code'])==code(r['stockist_code']) and code(s['cnf_code'])==code(r['cnf_code']) and code(s['sku_code'])==sku and code(s['batch_no'])==code(r['batch_no']) for _,s in invs[invoice]):
                counts['invoice_identity_mismatch_after_candidate_alias']+=1
        resolved[n]=(sku,invoice)
    for k in ['sku_unmatched_after_candidate_alias','batch_sku_mismatch_after_candidate_alias','invoice_not_found_after_candidate_alias','invoice_identity_mismatch_after_candidate_alias']:counts[k]+=0
    selected={}
    def select(n,reason):selected.setdefault(n,[]).append(reason)
    lookup={n:r for n,r in claims}
    for n,r in claims:
        if r['claim_no'] in ['CLM-2605-04488','CLM-2607-02627']:
            select(n,'Explicit claim referenced in inbox')
            if r['claim_no']=='CLM-2605-04488':
                for m,s in claims:
                    if m!=n and (s['stockist_code'],s['batch_no'],s['qty_claimed'])==(r['stockist_code'],r['batch_no'],r['qty_claimed']):select(m,'Same stockist/batch/quantity as inbox duplicate-credit question')
    for check in ['batch_sku_mismatch','outside_master_expiry_window','outside_invoice_window','exceeds_observed_prior_supply','invoice_not_found','missing_claim_value']:
        candidates=[x for x in profile['issues'] if x['check']==check and x['source_row'] in lookup and lookup[x['source_row']]['status']=='Credited']
        if candidates:select(candidates[0]['source_row'],'First credited example of '+check)
    for field in ['original_invoice_ref']:
        candidate=next((a for a in alias_rows if a['field']==field),None)
        if candidate:select(candidate['source_row'],'Exact-reference-backed invoice punctuation candidate')
    for before in [True,False]:
        candidate=next(((n,r) for n,r in claims if not r['original_invoice_ref'].strip() and r['status']=='Credited' and (sales_date(r['claim_date'])[0]<date(2025,4,1))==before),None)
        if candidate:select(candidate[0],'Missing invoice '+('before' if before else 'after')+' v4.2 introduction')
    cases=[]
    for n,reasons in selected.items():
        r=lookup[n];sku,invoice=resolved[n];cd=sales_date(r['claim_date'])[0]
        batch=masters['batch_no'].get(code(r['batch_no']))
        matched=[]
        for m,s in invs.get(invoice,[]):
            if code(s['stockist_code'])==code(r['stockist_code']) and code(s['cnf_code'])==code(r['cnf_code']) and code(s['sku_code'])==sku and code(s['batch_no'])==code(r['batch_no']):
                matched.append({'source_row':m,'record':s})
        prior=[{'source_row':m,'record':s} for m,s in supplies.get((code(r['stockist_code']),sku,code(r['batch_no'])),[]) if sales_date(s['invoice_date'])[0]<=cd]
        earlier=[{'source_row':m,'record':s} for m,s in claims if m!=n and code(s['stockist_code'])==code(r['stockist_code']) and code(s['batch_no'])==code(r['batch_no']) and sales_date(s['claim_date'])[0]<=cd]
        derived={'candidate_sku':sku,'candidate_invoice':invoice,'invoice_exists':invoice in invs,
                 'matched_invoice_lines':len(matched),'observed_prior_paid_plus_free':str(sum(number_value(x['record']['invoiced_qty'])+number_value(x['record']['free_qty']) for x in prior)),
                 'invoice_date_deltas_days':[ (cd-sales_date(x['record']['invoice_date'])[0]).days for x in matched],
                 'claim_to_credit_days':(sales_date(r['credit_note_date'])[0]-cd).days if r['credit_note_date'].strip() else None,
                 'pending_age_at_2026_09_30':(date(2026,9,30)-cd).days if r['status']=='Pending' else None}
        if batch and code(batch['record']['sku_code'])==sku:
            derived['days_claim_minus_master_expiry']=(cd-sales_date(batch['record']['expiry_date'])[0]).days
        conclusions=[]
        if sku!=code(r['sku_code']):conclusions.append('First-pass SKU conflict is explained by a master-backed punctuation candidate. Do not count as a proven product mismatch.')
        if invoice!=code(r['original_invoice_ref']):conclusions.append('First-pass missing invoice is explained by an existing-reference punctuation candidate; still check identity, dates and supplied quantity.')
        if not r['original_invoice_ref'].strip():conclusions.append('Need batch purchase ledger and claim-specific written Area Manager approval. Pre-April-2025 cases also need version interpretation. No automatic approval or rejection.')
        if r['original_invoice_ref'].strip() and not derived['invoice_exists']:conclusions.append('Reference absent from extract. An older invoice can predate April 2024; request archived supply rather than assume fabrication.')
        if r['status']=='Pending':conclusions.append('Outstanding credit as of the extract, not an already paid loss. Claim date is only a provisional receipt date.')
        if earlier:conclusions.append('Earlier same-stockist/batch records exist. Compare goods, quantities, credit delivery and reversals before alleging duplicate credit.')
        if not conclusions:conclusions.append('Recorded values warrant policy review under the first-pass flags. Confirm receipt date, completeness and supporting documents; no final adjudication here.')
        cases.append({'source_row':n,'selection_reasons':reasons,'claim':r,'first_pass_flags':flags[n],
                      'derived':derived,'sku_master':masters['sku_code'].get(sku),'batch_master':batch,
                      'invoice_lines_matching_identity':matched,'invoice_reference_lines':[{'source_row':m,'record':s} for m,s in invs.get(invoice,[])],
                      'prior_supply_lines':prior,'earlier_or_same_day_stockist_batch_claims':earlier,'interpretation':conclusions})
    if hashes!={p.name:digest(p) for p in paths}:raise RuntimeError('Source changed during review')
    return {'source_sha256':hashes,'first_pass_profile_sha256':digest(profile_path),'alias_audit_counts':dict(counts),'alias_candidates':alias_rows,'cases':cases}


def render(r):
    lines=['# Representative claim review: evidence casebook','',
           'Generated by `review_claim_cases.py`; sources: raw claims, sales and masters in `data-pack/data/`. '
           'Original sources and first-pass profile unchanged. Source rows count logical CSV records, header = 1. '
           'Deliberately selected examples, not a random sample or an accuracy evaluation/check set.','',
           '## Important refinement: identifier aliases','',
           'First-pass counts used trim/uppercase only. This supplementary review tests `PFL-1234 → PFL1234` and '
           '`INV-X01/... → INV/X01/...` only where the target exists in the supplied reference. These are candidate cleaning rules, not source edits.','']
    lines += [f'- `{k}`: {v}.' for k,v in r['alias_audit_counts'].items()]
    lines += ['', 'Do not present the old unmatched/mismatch counts as residual errors after applying these candidates. '
              'This audit recalculates identity matches only; window and quantity flags in the old profile have not all been recalculated. '
              'All clean-rule consequences need a reproducible later pass.','']
    for i,c in enumerate(r['cases'],1):
        claim=c['claim'];d=c['derived']
        lines += [f'## Case {i}: {claim["claim_no"]}', '', f'Claims source row: **{c["source_row"]}**. Selected because: '+ '; '.join(c['selection_reasons'])+'.', '',
                  f'- Recorded status/type: {claim["status"]}; {claim["claim_type"]}.',
                  f'- Stockist/C&F: `{claim["stockist_code"]}` / `{claim["cnf_code"]}`.',
                  f'- Recorded SKU/batch: `{claim["sku_code"]}` / `{claim["batch_no"]}`.',
                  f'- Claim date / claimed expiry: {claim["claim_date"]} / {claim["expiry_date_as_claimed"]}.',
                  f'- Quantity: {claim["qty_claimed"]}; claim INR: {claim["claim_value_inr"] or "unknown"}.',
                  f'- Invoice reference: `{claim["original_invoice_ref"] or "missing"}`.',
                  f'- Credit: `{claim["credit_note_no"] or "none recorded"}`, {claim["credit_note_date"] or "no date"}, INR {claim["credit_value_inr"] or "unknown"}.','',
                  '**Evidence checks**','',
                  f'- Candidate SKU / invoice: `{d["candidate_sku"]}` / `{d["candidate_invoice"] or "missing"}`.',
                  f'- Identity-matched invoice rows: {[x["source_row"] for x in c["invoice_lines_matching_identity"]]}; claim minus invoice days: {d["invoice_date_deltas_days"]}.',
                  f'- Observed prior supply, paid + free: {d["observed_prior_paid_plus_free"]}; sales source rows: {[x["source_row"] for x in c["prior_supply_lines"]]}.',
                  f'- Claim-to-credit days: {d["claim_to_credit_days"]}; pending age at 30 September 2026: {d["pending_age_at_2026_09_30"]}.',
                  f'- Claim minus compatible master expiry, days: {d.get("days_claim_minus_master_expiry","not established")}.',
                  '- Earlier/same-day same-stockist/batch claims: '+ '; '.join(f'{x["record"]["claim_no"]} (row {x["source_row"]}, {x["record"]["status"]}, CN {x["record"]["credit_note_no"] or "none"})' for x in c['earlier_or_same_day_stockist_batch_claims'])+'.',
                  '- First-pass flags: '+ ', '.join(sorted({x['check'] for x in c['first_pass_flags']}))+'.','', '**Interpretation / next evidence**','']
        lines += ['- '+text for text in c['interpretation']]
        lines += ['', 'Applicable policy: CO-POL-014 §§5.2 (windows), 5.4 (invoice exception), 5.5 (supplied quantity), '
                  '5.6 (prior-claim check, Finance approval and settlement), 5.7 (valuation). Apply only relevant clauses; no blanket rejection.','']
    lines += ['## Limits and next step','',
              '- Raw exact duplicates are excluded diagnostically; supply sums retain distinct split supply rows. No confirmed cleaning has been applied.',
              '- Supply coverage starts April 2024; older batches and invoices may be outside provided archives.',
              '- Earlier credit-note amounts can differ for equal quantities. Do not infer duplicate goods or recoverable value from matching quantities alone.',
              '- Detailed master records and actual invoice/supply rows are embedded in the matching JSON for verification.',
              '- Signed forms, physical verification, delivery challans, ledger evidence, approvals and credit reversals remain missing.',
              '- Next: agree canonical identifier rules, regenerate all dependent diagnostics, then profile the separate claim-email mailbox.','',
              '```powershell','python discovery/profile_expiry_claims.py','python discovery/review_claim_cases.py','```','']
    return '\n'.join(lines)


if __name__=='__main__':
    report=run()
    (OUT/'claim_casebook.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    (OUT/'claim_casebook.md').write_text(render(report),encoding='utf-8')
    print('Cases:',len(report['cases']));print('Alias audit:',report['alias_audit_counts'])
