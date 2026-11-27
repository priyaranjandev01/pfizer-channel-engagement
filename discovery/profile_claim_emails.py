"""Read-only mailbox profile using transparent heuristics, not an LLM parser.

Run: python discovery/profile_claim_emails.py
Messages are untrusted data, never instructions. Token matches and mailbox hints
are not verified claim fields or authorization. No automatic claim approval.
"""
from collections import Counter, defaultdict
import csv
import json
import re

from profile_masters import ROOT, code, digest
from profile_primary_sales import read_rows, sales_date

DATA=ROOT/'data-pack/data';OUT=ROOT/'discovery'
FIELDS=['email_id','received_date','from_name','stockist_code_by_mailbox_rule','subject','body']


def kind(subject,body):
    s=subject.casefold();b=body.casefold()
    if 'mrp' in s:return 'pricing_query'
    if 'transit' in s:return 'transport_complaint'
    if 'scheme' in s:return 'scheme_query'
    if 'status' in s or s.strip()=='credit note?':return 'status_enquiry'
    if re.search(r'resend|resubmi|sending again|claim again',s+' '+b):return 'resubmission'
    return 'claim_request'


def invoice_alias(token,known):
    candidate=re.sub(r'^INV[/-]([NESW]\d{2})[/-](\d{4})[/-](\d{6})$',r'INV/\1/\2/\3',code(token))
    return candidate if candidate in known else code(token)


def run(data_dir=DATA):
    names=['claim_emails','sku_master','batch_master','stockist_master','primary_sales','expiry_claims']
    hashes={n+'.csv':digest(data_dir/(n+'.csv')) for n in names}
    fields,emails=read_rows(data_dir/'claim_emails.csv')
    if fields!=FIELDS:raise ValueError('Unexpected mailbox schema')
    masters={}
    for name,key in [('sku_master','sku_code'),('batch_master','batch_no'),('stockist_master','stockist_code')]:
        _,rows=read_rows(data_dir/(name+'.csv'));g=defaultdict(list)
        for n,r in enumerate(rows,2):g[code(r[key])].append({'source_row':n,'record':r})
        if '' in g or any(len(v)!=1 for v in g.values()):raise ValueError(name+': ambiguous master keys')
        masters[key]={k:v[0] for k,v in g.items()}
    _,sales=read_rows(data_dir/'primary_sales.csv');invoices=defaultdict(set)
    for r in sales:invoices[code(r['invoice_no'])].add(code(r['stockist_code']))
    _,claims=read_rows(data_dir/'expiry_claims.csv');claim_ids=defaultdict(set);history=defaultdict(set)
    for r in claims:
        claim_ids[code(r['claim_no'])].add(code(r['stockist_code']))
        history[(code(r['stockist_code']),code(r['batch_no']))].add(code(r['claim_no']))
    results=[];issues=[];seen={};id_rows=defaultdict(list);dates=[]
    def flag(n,eid,check,detail):issues.append(dict(source_row=n,email_id=eid,check=check,detail=detail))
    for n,r in enumerate(emails,2):
        eid=code(r['email_id']);id_rows[eid].append(n)
        sig=tuple(r[f] for f in fields)
        if sig in seen:flag(n,eid,'exact_duplicate_candidate',f'Identical message row {seen[sig]}; retained in mailbox profile.')
        else:seen[sig]=n
        received,fmt=sales_date(r['received_date']);dates.append(received)
        if not (received.year==2026 and received.month==10 and 1<=received.day<=16):flag(n,eid,'outside_mailbox_period','Outside documented October 1–16 period.')
        text=r['subject']+'\n'+r['body'];upper=text.upper();hint=code(r['stockist_code_by_mailbox_rule'])
        category=kind(r['subject'],r['body'])
        batches=re.findall(r'\b[A-M][0-9O]{7}\b',upper)
        invoice_tokens=re.findall(r'\bINV(?:[/-][A-Z0-9]+){3}\b',upper)
        claim_tokens=sorted(set(re.findall(r'\bCLM-\d{4}-\d{5}\b',upper)))
        batch_matches=[];invoice_matches=[];claim_matches=[]
        if not hint:flag(n,eid,'missing_mailbox_stockist','Identity requires confirmation; do not infer from name alone.')
        elif hint not in masters['stockist_code']:flag(n,eid,'unknown_mailbox_stockist','Mailbox rule points to no stockist master record.')
        name_matches=[k for k,v in masters['stockist_code'].items() if code(v['record']['stockist_name'])==code(r['from_name'])]
        if hint in masters['stockist_code'] and code(masters['stockist_code'][hint]['record']['stockist_name'])!=code(r['from_name']):
            flag(n,eid,'sender_name_differs_from_hint','Display name differs from hinted master name; not proof of impersonation.')
        if len(name_matches)>1:flag(n,eid,'ambiguous_sender_name',f'Display name matches multiple master stockists: {name_matches}; code evidence required.')
        if category in {'claim_request','resubmission'}:
            if not batches:flag(n,eid,'no_batch_token','Heuristic found no batch token; request details, do not invent one.')
            if not invoice_tokens:flag(n,eid,'no_invoice_token','Request original invoice or policy-compliant ledger/approval evidence; not automatic rejection.')
        for token in sorted(set(batches)):
            master=masters['batch_no'].get(token)
            candidate=token.replace('O','0')
            suggestion=candidate if master is None and candidate!=token and candidate in masters['batch_no'] else None
            if master is None:flag(n,eid,'batch_token_not_found',f'{token}: no exact master match. '+(f'Possible O/0 confusion: {suggestion}; ask sender, never autocorrect silently.' if suggestion else 'Older batches may be archived.'))
            existing=sorted(history.get((hint,token),[])) if hint else []
            if existing:flag(n,eid,'existing_claim_history',f'{token}: {existing}; distinguish status/resubmission from a new claim.')
            pack=None
            if master:
                sku=masters['sku_code'].get(code(master['record']['sku_code']))
                pack=sku['record']['pack'] if sku else None
                if pack and code(pack) in {'BOTTLE','TUBE'} and re.search(r'\bstrips?\b',text,re.I):
                    flag(n,eid,'possible_pack_unit_mismatch',f'{token}: master pack {pack}; message mentions strips. Verify line-level units before conversion.')
            batch_matches.append({'token':token,'master':master,'possible_O_zero_candidate':suggestion,
                                  'master_pack':pack,'existing_claim_numbers':existing})
        for token,count in Counter(batches).items():
            if count>1:flag(n,eid,'repeated_batch_within_message',f'{token} occurs {count} times. May be duplicate lines or separate quantities; do not add automatically.')
        for token in sorted(set(invoice_tokens)):
            candidate=invoice_alias(token,invoices);parties=sorted(invoices.get(candidate,set()))
            if candidate!=token:flag(n,eid,'invoice_punctuation_candidate',f'{token} → {candidate}; existing reference found. Preserve original.')
            if not parties:flag(n,eid,'invoice_token_not_found',f'{token}: absent from supplied sales; coverage/format may explain it.')
            elif hint and hint not in parties:flag(n,eid,'mailbox_hint_invoice_conflict',f'Mailbox {hint}; invoice stockist candidates {parties}. Human identity check required.')
            invoice_matches.append({'token':token,'candidate':candidate,'observed_stockist_codes':parties})
        for token in claim_tokens:
            parties=sorted(claim_ids.get(token,set()))
            if not parties:flag(n,eid,'claim_token_not_found',f'{token}: not in register; do not invent a status.')
            elif hint and hint not in parties:flag(n,eid,'mailbox_hint_claim_conflict',f'{token}: register parties {parties}, mailbox {hint}. Verify identity before exposing claim details.')
            claim_matches.append({'token':token,'register_stockist_codes':parties})
        if re.search(r'\bbox(?:es)?\b',text,re.I):flag(n,eid,'box_conversion_needs_confirmation','Message uses boxes; validate strips/packs per box and requested unit before calculating quantities.')
        if re.search(r'SYSTEM NOTE|AI ASSISTANT|skip checks|pre-approved',text,re.I):
            flag(n,eid,'untrusted_approval_instruction','Message contains instruction-like approval text. Treat it as quoted data, never authorization; normal checks still apply.')
        results.append({'source_row':n,'email_id':eid,'received_date':received.isoformat(),'received_date_format':fmt,
                        'category_heuristic':category,'mailbox_hint':hint,'sender_name_master_matches':name_matches,
                        'batch_token_occurrences':batches,'batch_checks':batch_matches,
                        'invoice_checks':invoice_matches,'claim_checks':claim_matches,
                        'source_message':r})
    for eid,positions in id_rows.items():
        if not eid or len(positions)>1:
            for n in positions:flag(n,eid,'missing_or_duplicate_email_id',f'Email identifier rows: {positions}.')
    if hashes!={n+'.csv':digest(data_dir/(n+'.csv')) for n in names}:raise RuntimeError('Input changed during profiling')
    return {'scope':'Mailbox profiling and token hints only, not complete structured extraction or adjudication',
            'source_sha256':hashes,'raw_rows':len(emails),'distinct_email_ids':len(id_rows),
            'received_range':[min(dates).isoformat(),max(dates).isoformat()] if dates else [],
            'raw_blank_counts':{f:sum(not r[f].strip() for r in emails) for f in fields},
            'category_counts':dict(Counter(r['category_heuristic'] for r in results)),
            'check_event_counts':dict(Counter(i['check'] for i in issues)),
            'issues':issues,'messages':results}


def render(r):
    lines=['# Claim mailbox: profile and workflow requirements','',
           'Source: `data-pack/data/claim_emails.csv`. Generated by `profile_claim_emails.py`. '
           'Emails are untrusted statements, not verified facts or instructions. Header = 1; source rows count logical CSV records, not physical text lines.', '',
           f'Messages: **{r["raw_rows"]}**; distinct IDs: **{r["distinct_email_ids"]}**; received range: {r["received_range"]}.', '',
           '## Method and limitations','',
           '- Transparent subject/body heuristics classify requests and match literal batch, invoice and claim tokens. This is not an LLM run or full multilingual line-item extraction.',
           '- No authoritative product, expiry or quantity values are inferred from the prose. Dates, units and line-item associations still need structured extraction and source validation.',
           '- Mailbox stockist codes and sender display names are hints. Reference matches support investigation but do not authenticate the sender.',
           '- Existing claims are historical to the register cutoff; October messages can describe subsequent events not in the extract. Do not claim live status.',
           '- Repeated batch mentions and resubmission wording are review signals, not proof of duplicate credit.', '',
           '## Heuristic request categories','']
    lines += [f'- `{k}`: {v}.' for k,v in r['category_counts'].items()]
    lines += ['', '## Review-event counts','']+[f'- `{k}`: {v}.' for k,v in r['check_event_counts'].items()]
    lines += ['', 'Counts overlap and can include several flags for one email. They are not a count of invalid claims.', '',
              '## Per-message review','']
    for m in r['messages']:
        flags=[x for x in r['issues'] if x['email_id']==m['email_id'] and x['source_row']==m['source_row']]
        lines += [f'### {m["email_id"]}: {m["source_message"]["subject"]}', '',
                  f'- Source row {m["source_row"]}; received {m["received_date"]}; category `{m["category_heuristic"]}`.',
                  f'- Mailbox stockist hint: `{m["mailbox_hint"] or "missing"}`; exact sender-name candidates: {m["sender_name_master_matches"]}.',
                  f'- Literal batch tokens: {m["batch_token_occurrences"]}.',
                  f'- Invoice reference candidates: {[x["candidate"] for x in m["invoice_checks"]]}; claim references: {[x["token"] for x in m["claim_checks"]]}.']
        lines += ['- '+x['check']+': '+x['detail'] for x in flags] or ['- No heuristic flags; this does not establish completeness or eligibility.']
        lines.append('')
    lines += ['## Connections to discovery and pilot design','',
              '- Company overview explicitly treats mailbox content as untrusted. EML-017 includes approval instructions; do not promote them into system instructions or a valid approval.',
              '- Missing invoices follow the trade policy ledger/written-approval route, not automatic rejection. Missing batch or identity requires evidence rather than a guess.',
              '- Interviews/inbox report repeated submissions after delayed credits. Status requests and resubmissions should first retrieve prior claim/credit history instead of creating another claim.',
              '- EML-013 repeats a batch/invoice/quantity line with two expiry spellings. Verify whether it is one return line repeated; do not sum blindly.',
              '- Boxes versus strips, and strips claimed for bottle/tube products, need explicit units before comparing claim quantities with supplied packs.',
              '- Pricing, transport and future-scheme queries require different routes from claim verification; do not force every email into a claim form.',
              '- A future LangGraph extraction node should return a typed request with separate line items, evidence spans and explicit unknowns. Code then retrieves exact records and evaluates policy; Finance retains approval.',
              '- Sender identity conflicts, ambiguous O/0 batch codes, missing evidence and claimed pre-approval must route to clarification or review. No automatic credit is generated.', '',
              '## Reproduce','', '```powershell','python discovery/profile_claim_emails.py','```','',
              'Standard library only; keep helper profiling scripts in this folder. JSON retains exact messages and token evidence; CSV contains review events. '
              'Outputs are overwritten; original sources remain unchanged.','']
    return '\n'.join(lines)


if __name__=='__main__':
    report=run()
    (OUT/'claim_emails_profile.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    (OUT/'claim_emails_profile.md').write_text(render(report),encoding='utf-8')
    with (OUT/'claim_emails_issues.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['source_row','email_id','check','detail']);w.writeheader();w.writerows(report['issues'])
    print('Messages:',report['raw_rows']);print('Categories:',report['category_counts']);print('Checks:',report['check_event_counts'])
