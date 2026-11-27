import { useEffect, useRef, useState, type FormEvent } from 'react';
import { FileSearch, LoaderCircle } from 'lucide-react';
import { ApiError, reviewClaim, type ClaimFields, type ClaimType, type RequestIntent, type ReviewResult } from '../lib/api';
import { Badge, Panel, Source, type Evidence } from './ui';

const intents: Record<RequestIntent, string> = { new_claim: 'New claim request', status_enquiry: 'Status enquiry', resubmission: 'Resubmission', other: 'Other request', unclear: 'Needs clarification' };
const inputs = [
  ['claim_no','Claim number','text',false], ['stockist_code','Stockist code','text',true],
  ['cnf_code','Billing C&F code','text',true], ['sku_code','SKU code','text',true],
  ['batch_no','Batch number','text',true], ['qty_claimed','Quantity (packs)','number',true],
  ['claim_date','Claim date','date',true], ['expiry_date_as_claimed','Claimed expiry','date',false],
  ['original_invoice_ref','Invoice reference','text',false], ['claim_value_inr','Claim value INR','number',false],
] as const;

export default function EmailExtraction({ email, senderName, onOpen }: { email: string; senderName?: string; onOpen: (e: Evidence) => void }) {
  const [text, setText] = useState(email);
  const [response, setResponse] = useState<ReviewResult | null>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [itemIntents, setItemIntents] = useState<Record<number, RequestIntent>>({});
  const [drafts, setDrafts] = useState<Record<string, string>[]>([]);
  const [confirmed, setConfirmed] = useState<Record<number, boolean>>({});
  const [confirmedStockists, setConfirmedStockists] = useState<Record<number, string>>({});
  const [audits, setAudits] = useState<Record<number, ReviewResult>>({});
  const [lineErrors, setLineErrors] = useState<Record<number, string>>({});
  const [workingLine, setWorkingLine] = useState<number | null>(null);
  const active = useRef<AbortController | null>(null);
  const resultTargets = useRef<Record<number, HTMLDivElement | null>>({});
  const pendingResultFocus = useRef<number | null>(null);
  useEffect(() => () => active.current?.abort(), []);
  useEffect(() => {
    const index = pendingResultFocus.current;
    const target = index === null ? null : resultTargets.current[index];
    if (target) {
      target.focus({ preventScroll: true });
      target.scrollIntoView({ behavior: 'smooth', block: 'start' });
      pendingResultFocus.current = null;
    }
  }, [audits, lineErrors]);
  const report = response?.email_extraction;
  function intentFor(index: number): RequestIntent {
    const overall = report?.extraction?.request_type;
    return itemIntents[index] || report?.prepared_lines[index]?.request_type || (overall === 'mixed' ? 'unclear' : overall) || 'unclear';
  }

  async function extract() {
    active.current?.abort(); const controller = new AbortController(); active.current = controller;
    setBusy(true); setError(''); setResponse(null); setAudits({}); setConfirmed({}); setConfirmedStockists({}); setLineErrors({});
    try {
      const result = await reviewClaim({ mode: 'claims', input_kind: 'email', email_text: text, ...(senderName ? {sender_name: senderName} : {}) }, controller.signal);
      if (controller.signal.aborted) return;
      setResponse(result); setItemIntents({});
      setDrafts(result.email_extraction?.prepared_lines.map(line => Object.fromEntries(Object.entries(line.fields).map(([k, v]) => [k, String(v)]))) || []);
    } catch (err) {
      if (!controller.signal.aborted) { setError(err instanceof Error ? err.message : 'Extraction unavailable. Use manual claim entry.'); if (err instanceof ApiError && err.result) setResponse(err.result); }
    } finally { if (active.current === controller) { setBusy(false); active.current = null; } }
  }
  function edit(index: number, name: string, value: string) {
    setDrafts(previous => previous.map((line, i) => i === index ? { ...line, [name]: value } : line));
    setConfirmed(previous => ({ ...previous, [index]: false }));
    setConfirmedStockists(previous => ({ ...previous, [index]: '' }));
    setAudits(previous => { const next = { ...previous }; delete next[index]; return next; });
    setLineErrors(previous => ({ ...previous, [index]: '' }));
  }
  async function findClaims(index: number) {
    const draft = drafts[index];
    const controller = new AbortController(); active.current = controller;
    setWorkingLine(index); setLineErrors(previous => ({ ...previous, [index]: '' }));
    setAudits(previous => { const next = { ...previous }; delete next[index]; return next; });
    try {
      const result = await reviewClaim({ mode: 'claims', input_kind: 'claim_search', fields: {
        batch_no: draft.batch_no || '',
        ...(draft.original_invoice_ref?.trim() ? { original_invoice_ref: draft.original_invoice_ref } : {}),
        ...(draft.stockist_code?.trim() ? { stockist_code: draft.stockist_code } : {}),
      } }, controller.signal);
      if (!controller.signal.aborted) { pendingResultFocus.current = index; setAudits(previous => ({ ...previous, [index]: result })); }
    } catch (err) {
      if (!controller.signal.aborted) setLineErrors(previous => ({ ...previous, [index]: err instanceof ApiError
        ? [err.message, ...Object.values(err.fields)].join(' ') : err instanceof Error ? err.message : 'Lookup failed.' }));
    } finally { if (active.current === controller) { setWorkingLine(null); active.current = null; } }
  }
  async function audit(index: number, event?: FormEvent, selectedClaimNo?: string) {
    event?.preventDefault(); const draft = drafts[index];
    const intent = intentFor(index);
    if (!selectedClaimNo && intent === 'new_claim' && !confirmed[index]) {
      setLineErrors(previous => ({ ...previous, [index]: 'Confirm identity, quoted values and pack interpretation before auditing.' })); return;
    }
    const controller = new AbortController(); active.current = controller;
    setAudits(previous => { const next = { ...previous }; delete next[index]; return next; });
    setWorkingLine(index); setLineErrors(previous => ({ ...previous, [index]: '' }));
    try {
      let result: ReviewResult;
      if (selectedClaimNo || intent === 'status_enquiry' || intent === 'resubmission') {
        const claimNo = selectedClaimNo || draft.claim_no;
        if (!claimNo) throw new Error('Enter a claim number, or use Find matching claims with invoice and batch.');
        result = await reviewClaim({ mode: 'claims', input_kind: 'record', record_id: claimNo }, controller.signal);
      } else {
        const fields: ClaimFields = { stockist_code: draft.stockist_code, cnf_code: draft.cnf_code, sku_code: draft.sku_code, batch_no: draft.batch_no,
          qty_claimed: Number(draft.qty_claimed), quantity_unit: 'packs', claim_date: draft.claim_date, claim_type: draft.claim_type as ClaimType,
          ...(draft.claim_no ? { claim_no: draft.claim_no } : {}), ...(draft.original_invoice_ref ? { original_invoice_ref: draft.original_invoice_ref } : {}),
          ...(draft.expiry_date_as_claimed ? { expiry_date_as_claimed: draft.expiry_date_as_claimed } : {}), ...(draft.claim_value_inr ? { claim_value_inr: draft.claim_value_inr } : {}) };
        result = await reviewClaim({ mode: 'claims', input_kind: 'form', fields }, controller.signal);
      }
      if (!controller.signal.aborted) { pendingResultFocus.current = index; setAudits(previous => ({ ...previous, [index]: result })); }
    } catch (err) {
      if (!controller.signal.aborted) { pendingResultFocus.current = index; setLineErrors(previous => ({ ...previous, [index]: err instanceof ApiError
        ? [err.message, ...Object.entries(err.fields).map(([key, value]) => `${key}: ${value}`)].join(' ') : err instanceof Error ? err.message : 'Review failed.' })); }
    } finally { if (active.current === controller) { setWorkingLine(null); active.current = null; } }
  }

  return <Panel className="email-extraction"><div className="panel-top"><h2>{report?.state === 'ready' ? 'Email review' : 'Analyse this email'}</h2><Badge>{report?.state === 'ready' ? 'Results ready' : 'Ready to analyse'}</Badge></div>
    <p className="small muted">We’ll read the email and search the invoice, batch and claim records together. Then choose a claim to review, or complete any missing details.</p>
    <details className="evidence-details"><summary>{report ? 'View or edit email text' : 'Edit email text (optional)'}</summary>
    <label className="field">Email text<textarea aria-label="Email text to extract" rows={5} maxLength={50000} value={text} disabled={busy || workingLine !== null} onChange={e => { setText(e.target.value); setResponse(null); setError(''); setAudits({}); }} /></label>
    </details>
    <button className="primary-button" disabled={busy || workingLine !== null || !text.trim()} onClick={() => void extract()}>{busy ? <LoaderCircle className="spin" size={16} /> : <FileSearch size={16} />}{busy ? 'Analysing email…' : report ? 'Analyse again' : 'Analyse email'}</button>
    <p className="small muted">Email text is sent to the hosted AI service. Record searches run locally.</p>
    {busy && <p role="status" className="small muted">Reading the email and checking the available records. Results will appear below automatically.</p>}
    {error && <div className="review-error" role="alert">{error}<p><a href="#claims">Open manual Claims Auditor</a></p></div>}
    {report && <>
      {report.partial && <p className="inline-message">Some details could not be read reliably. We’ve kept the references we could verify against the email; check the missing fields before an audit.</p>}
      {report.state === 'ready' && report.extraction && <>
        <p className="inline-message"><strong>{report.prepared_lines.length} request item(s) found.</strong> Each item has its own request type, records and review result. Review them separately.</p>
        {!report.prepared_lines.length && <p className="inline-message">No request items could be read. Enter a claim manually, or clarify the email.</p>}
        {report.prepared_lines.map((line, index) => {
          const intent = intentFor(index);
          const lookupMode = intent === 'status_enquiry' || intent === 'resubmission';
          return <section className="email-line" key={line.line_number} aria-label={`Item ${line.line_number} review`}>
          <div className="email-item-heading"><h3>Item {line.line_number} · {drafts[index]?.batch_no || drafts[index]?.claim_no || (intent === 'other' ? 'Other request' : 'Reference needed')}</h3><Badge tone={lookupMode || intent === 'other' ? 'neutral' : line.missing_fields.length || line.issues.length ? 'warning' : 'neutral'}>{intent === 'new_claim' ? `${(line.audit_missing_fields || line.missing_fields).filter(field => field !== 'quantity_unit').length} details to complete` : intents[intent]}</Badge></div>
          <div className="email-line-body">
            <label className="field intent-field">Request type — change if needed<select aria-label={`Item ${line.line_number} request type`} value={intent} disabled={workingLine !== null} onChange={e => {
              setItemIntents(previous => ({ ...previous, [index]: e.target.value as RequestIntent }));
              setAudits(previous => { const next = { ...previous }; delete next[index]; return next; });
              setConfirmed(previous => ({ ...previous, [index]: false }));
              setConfirmedStockists(previous => ({ ...previous, [index]: '' }));
              setLineErrors(previous => ({ ...previous, [index]: '' }));
            }}>{Object.entries(intents).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
            {(intent === 'other' || intent === 'unclear') && <><p>{report.extraction!.lines[index].line_evidence}</p><p className="inline-message">{intent === 'other' ? 'Separate request: this needs a response from the responsible team. No claim audit has run for this item.' : 'Clarify what is being requested, then choose the correct request type for this item.'}</p><Source label="View this request and its quoted evidence" content={report.extraction!.lines[index]} onOpen={onOpen}/></>}
            {intent !== 'other' && intent !== 'unclear' && line.tool_results && Object.keys(line.tool_results).length > 0 && <section className="claim-search-results" aria-label={`Line ${line.line_number} source lookups`}>
              <h3>What we found</h3>
              <p className="small muted">{line.tool_results.lookup_claim_status ? `Checked claim ${line.tool_results.lookup_claim_status.claim_no} automatically in the supplied claims file.` : `Checked automatically using invoice ${line.fields.original_invoice_ref || 'not provided'} and batch ${line.fields.batch_no || 'not provided'} from the email.`}</p>
              {line.tool_results.lookup_claim_status && <div className="email-next-step">
                {!line.tool_results.lookup_claim_status.found ? <><h3>Claim not found in this file</h3><p>Confirm the claim number or ask Finance for an updated claims file.</p></> : line.tool_results.lookup_claim_status.ambiguous ? <><h3>Conflicting records need review</h3><p>More than one or no usable record exists for this number. Check the source records before reporting a status.</p></> : line.tool_results.lookup_claim_status.records.filter(record => record.provisional_analysis_included).map(record => <div key={record.source_row}>
                  <h3>Recorded status: {record.values.status || 'Not recorded'}</h3>
                  <p><strong>{record.values.claim_no}</strong> · Claim date: {record.values.claim_date || 'Not recorded'}</p>
                  <p>Stockist: {record.values.stockist_code} · Quantity: {record.values.qty_claimed} packs</p>
                  <p>{record.values.credit_note_no ? `Credit note: ${record.values.credit_note_no} · Date: ${record.values.credit_note_date || 'Not recorded'}` : 'No credit note is recorded in this file.'}</p>
                  <Source label={`${record.source_file} · row ${record.source_row}`} content={record} onOpen={onOpen}/>
                  <button className="secondary-button" disabled={workingLine !== null} onClick={() => void audit(index,undefined,record.values.claim_no)}>{workingLine === index ? 'Opening review…' : `Review ${record.values.claim_no}`}</button>
                </div>)}
                <p className="small muted">This is the recorded status in the supplied file, not a live update. The sender’s message does not determine the status.</p>
              </div>}
              {line.tool_results.error && <p className="red-text">{line.tool_results.error}</p>}
              {line.tool_results.find_claims_by_name && <div className="email-next-step"><h3>Confirm the stockist to review a matching claim</h3>
                <p>We searched batch {line.tool_results.find_claims_by_name.batch_no} for stockists named {line.tool_results.find_claims_by_name.stockist_name}. The sender name is a hint, so choose the correct stockist below.</p>
                {!line.tool_results.find_claims_by_name.stockist_candidates.length && <p>No exact stockist name found. Enter the stockist code in the search details below.</p>}
                {line.tool_results.find_claims_by_name.stockist_candidates.map(group => <div className="claim-candidate" key={group.stockist.values.stockist_code}>
                  <label className="confirmation-check"><input type="radio" name={`item-${line.line_number}-stockist`} value={group.stockist.values.stockist_code} checked={confirmedStockists[index] === group.stockist.values.stockist_code} disabled={workingLine !== null} onChange={() => { setConfirmedStockists(previous => ({ ...previous, [index]: group.stockist.values.stockist_code })); setAudits(previous => { const next = {...previous}; delete next[index]; return next; }); }}/>
                    Confirm stockist: {group.stockist.values.stockist_name} · {group.stockist.values.city} ({group.stockist.values.stockist_code})</label>
                  {!group.candidates.length && <p>No matching claim for this stockist and batch in the supplied file.</p>}
                  {group.candidates.map(candidate => <div className="claim-candidate" key={candidate.source_row}>
                    <strong>{candidate.values.claim_no}</strong><p>Claim date: {candidate.values.claim_date} · Recorded status: {candidate.values.status} · Quantity: {candidate.values.qty_claimed} packs</p>
                    {candidate.values.credit_note_no && <p>Recorded credit note: {candidate.values.credit_note_no} · Issued: {candidate.values.credit_note_date || 'Date not recorded'}. If the sender has not received it, check delivery and reconciliation before any further credit.</p>}
                    <Source label={`${candidate.source_file} · row ${candidate.source_row}`} content={{candidate,stockist:group.stockist}} onOpen={onOpen}/>
                    <button className="primary-button" disabled={workingLine !== null || confirmedStockists[index] !== group.stockist.values.stockist_code} onClick={() => void audit(index,undefined,candidate.values.claim_no)}>{workingLine === index ? 'Opening review…' : `Review ${candidate.values.claim_no}`}</button>
                  </div>)}
                </div>)}
                <p className="small muted">A matching claim is a candidate, not proof of sender identity, unit equivalence or duplicate credit.</p>
              </div>}
              {line.tool_results.lookup_invoice && <p><strong>Invoice:</strong> {line.tool_results.lookup_invoice.found ? 'Matches this batch in the sales records.' : 'No matching supply record found for this invoice and batch.'}</p>}
              {line.tool_results.lookup_batch && <p><strong>Batch:</strong> {line.tool_results.lookup_batch.found ? 'Found in the batch register.' : 'Not found in the supplied batch register.'}</p>}
              {line.tool_results.expiry_comparison && <p><strong>Expiry:</strong> {line.tool_results.expiry_comparison.claimed_text} · {line.tool_results.expiry_comparison.outcome === 'match' ? 'Matches the batch register.' : line.tool_results.expiry_comparison.outcome === 'conflict' ? 'Differs from the batch register. Please check.' : 'Needs confirmation against the batch register.'}</p>}
              <details className="evidence-details"><summary>{line.tool_results.lookup_claim_status ? 'View claim source details' : 'View invoice, batch and source details'}</summary>
              <p className="small muted">These are recorded facts, not claim approval. Confirm the sender and pack conversion separately. If you edit the search references below, run the search again.</p>
              {line.tool_results.lookup_invoice && <>
                {line.tool_results.lookup_invoice.matching_invoice_records.map(record => <p key={record.source_row}>{record.values.invoice_no} · Invoice date: {record.values.invoice_date} · {record.values.stockist_code} · {record.values.cnf_code} · {record.values.sku_code}<br/>Paid quantity: {record.values.invoiced_qty} · Free quantity: {record.values.free_qty}<br/><Source label={`${record.source_file} · row ${record.source_row}`} content={record} onOpen={onOpen}/></p>)}
              </>}
              {line.tool_results.lookup_batch && <>
                {line.tool_results.lookup_batch.batch_records.map(record => <p key={record.source_row}>{record.values.batch_no} · {record.values.sku_code} · Recorded expiry: {record.values.expiry_date}</p>)}
                {line.tool_results.lookup_batch.sku_records.map(record => <p key={record.source_row}>{record.values.product_description} · Master pack: {record.values.pack}</p>)}
              </>}
              {line.tool_results.expiry_comparison && <p><strong>Expiry comparison ({line.tool_results.expiry_comparison.outcome}):</strong> {line.tool_results.expiry_comparison.claimed_text} · {line.tool_results.expiry_comparison.message}</p>}
              <Source label="View supporting records" content={line.tool_results} onOpen={onOpen}/>
              </details>
              {!audits[index] && line.tool_results.find_existing_claims && <div className="email-next-step"><h3>{line.tool_results.find_existing_claims.claim_search.candidates.length ? 'Matching claims — choose one to review' : 'No earlier claim found in this file'}</h3>
                {!line.tool_results.find_existing_claims.claim_search.candidates.length && <p>Ask the sender for their previous claim number, or ask Finance for an updated claims file. You can also change the search details below.</p>}
                {line.tool_results.find_existing_claims.claim_search.candidates.map(candidate => <div className="claim-candidate" key={candidate.source_row}><strong>{candidate.values.claim_no}</strong><p>Claim date: {candidate.values.claim_date} · Recorded status: {candidate.values.status}</p><button className="primary-button" disabled={workingLine !== null} onClick={() => void audit(index, undefined, candidate.values.claim_no)}>Review {candidate.values.claim_no}</button></div>)}
                <p className="small muted">Data coverage: latest claim date in the supplied file is {line.tool_results.find_existing_claims.data_snapshot?.date_ranges?.['expiry_claims.claim_date']?.max || 'not established'}. This is not a matching claim date.</p>
              </div>}
            </section>}
            {intent === 'new_claim' && <><h3>Complete claim details</h3><p className="small muted">Check the filled values, add missing details and confirm the quantity in packs before running the audit.</p>
              {line.issues.length > 0 && <details className="evidence-details"><summary>Details to confirm ({line.issues.length})</summary>{line.issues.map(issue => <p className="small" key={issue}>{issue}</p>)}</details>}
            </>}
            {intent === 'new_claim' && <form onSubmit={event => void audit(index, event)}><fieldset className="claim-fields" disabled={workingLine !== null}>
              <div className="form-grid">{inputs.map(([name, label, type, required]) => <label className="field" key={name}>{label}{!required && ' (optional)'}<input aria-label={`Line ${line.line_number} ${label}`} type={type} required={required} value={drafts[index]?.[name] || ''} min={type === 'number' ? name === 'qty_claimed' ? 1 : 0 : undefined} step={type === 'number' ? name === 'qty_claimed' ? 1 : '.01' : undefined} onChange={e => edit(index, name, e.target.value)} /></label>)}
              <p className="small muted">Original email quantity: {report.extraction!.lines[index].qty_claimed?.text || 'not stated'} {report.extraction!.lines[index].quantity_unit?.text || ''}. Enter the quantity above in SKU packs; no automatic conversion is applied.</p>
              <label className="field">Claim type<select aria-label={`Line ${line.line_number} Claim type`} required value={drafts[index]?.claim_type || ''} onChange={e => edit(index, 'claim_type', e.target.value)}><option value="">Confirm category</option>{['Near expiry','Expired','Breakage in transit','Short supply'].map(type => <option key={type}>{type}</option>)}</select></label></div>
              <label className="confirmation-check"><input type="checkbox" required checked={Boolean(confirmed[index])} onChange={e => setConfirmed(previous => ({ ...previous, [index]: e.target.checked }))} />I checked the claim details and confirm the quantity is in SKU packs. This confirms the draft, not claim approval.</label>
              <button className="primary-button" type="submit" disabled={!confirmed[index]}>{workingLine === index ? 'Checking…' : 'Audit confirmed line'}</button>
            </fieldset></form>}
            {lookupMode && <details className="evidence-details" open={!line.tool_results?.find_existing_claims && !line.tool_results?.lookup_claim_status}><summary>Change search details or enter a claim number</summary><p className="small muted">{line.tool_results?.find_existing_claims || line.tool_results?.lookup_claim_status ? 'The search above has already run. Only search again if you change a reference.' : 'Enter an invoice and batch, or a stockist code and batch, to search the claims file.'} To open a known claim, enter its number.</p>
              <div className="form-grid">{[['claim_no','Existing claim number (optional)'],['original_invoice_ref','Invoice reference'],['batch_no','Batch number'],['stockist_code','Stockist code (optional)']].map(([name,label]) => <label className="field" key={name}>{label}<input aria-label={`Line ${line.line_number} ${label}`} disabled={workingLine !== null} value={drafts[index]?.[name] || ''} onChange={e => edit(index,name,e.target.value)} /></label>)}</div>
              <div className="lookup-actions"><button className="primary-button" disabled={workingLine !== null || !drafts[index]?.batch_no?.trim() || !(drafts[index]?.original_invoice_ref?.trim() || drafts[index]?.stockist_code?.trim())} onClick={() => void findClaims(index)}>Find matching claims</button><button className="secondary-button" disabled={workingLine !== null || !drafts[index]?.claim_no?.trim()} onClick={() => void audit(index)}>Look up recorded claim</button></div>
            </details>}
            <div ref={element => { resultTargets.current[index] = element; }} tabIndex={-1} className="email-review-target">
            {workingLine === index && <p role="status">Loading the claim review and checking its supporting records…</p>}
            {lineErrors[index] && <div role="alert" className="review-error">{lineErrors[index]}</div>}
            {audits[index] && <div className="email-audit-result" role="status"><h3>Claim review{audits[index].evidence.claim_records?.[0] ? ` · ${audits[index].evidence.claim_records[0].values.claim_no}` : ''}</h3><Badge tone="warning">{intents[intent]}</Badge><p>{audits[index].message}</p>
              {audits[index].claim_search && <div className="claim-search-results">
                {audits[index].claim_search!.invoice_identities.map(identity => <p key={JSON.stringify(identity)}><strong>Invoice-linked identity:</strong> {identity.stockist_code} · {identity.cnf_code} · {identity.sku_code} · {identity.batch_no}</p>)}
                {audits[index].evidence.stockist_records?.map(record => <p key={record.source_row}>Billed stockist record: {record.values.stockist_name} ({record.values.stockist_code})</p>)}
                <p className="small muted">Data coverage: latest claim date in the supplied file is {audits[index].data_snapshot.date_ranges?.['expiry_claims.claim_date']?.max || 'not established'}. This is not a matching claim date.</p>
                {audits[index].claim_search!.candidates.map(candidate => <div className="claim-candidate" key={candidate.source_row}><strong>{candidate.values.claim_no}</strong><p>Claim date: {candidate.values.claim_date || 'Not recorded'}</p><p>Recorded status: {candidate.values.status} · {candidate.values.stockist_code} · {candidate.values.qty_claimed} recorded packs</p><p className="small muted">Match basis: {candidate.match_basis.replaceAll('_',' ')}</p><Source label={`${candidate.source_file} · row ${candidate.source_row}`} content={candidate} onOpen={onOpen}/><button className="secondary-button" disabled={workingLine !== null} onClick={() => void audit(index,undefined,candidate.values.claim_no)}>Review {candidate.values.claim_no}</button></div>)}
              </div>}
              {audits[index].evidence.claim_records?.map(record => <p key={record.source_row}>Claim <strong>{record.values.claim_no}</strong> · Claim date: {record.values.claim_date || 'Not recorded'} · Last recorded status: <strong>{record.values.status}</strong></p>)}<p>Next owner: {audits[index].next_owner}. Static extract; no credit or new claim issued.</p>
              {audits[index].checks.length > 0 && <details className="evidence-details" open><summary>Audit checks ({audits[index].checks.length})</summary>{audits[index].checks.map(check => <div className="email-rule" key={check.rule_id}><strong>{check.rule_id.replaceAll('_',' ')}</strong><Badge tone={check.outcome === 'pass' ? 'success' : 'warning'}>{check.outcome.replaceAll('_',' ')}</Badge><p>{check.message}</p><Source label="Rule calculations, assumptions and references" content={check} onOpen={onOpen}/></div>)}</details>}
              <Source label="Lookup / audit findings and original CSV evidence" content={audits[index]} onOpen={onOpen} />
            </div>}
            </div>
          </div>
        </section>;})}
      </>}
      <details className="evidence-details"><summary>AI extraction notes and usage</summary><div className="extraction-warnings">{report.warnings.map(warning => <p key={warning}>{warning}</p>)}</div><p>{report.provider} · {report.model} · {report.model_calls} model call(s)</p><p>Input tokens: {report.input_tokens ?? 'Not reported'} · Output tokens: {report.output_tokens ?? 'Not reported'}</p><Source label="View extraction quotes and usage" content={report} onOpen={onOpen} /></details>
    </>}
  </Panel>;
}
