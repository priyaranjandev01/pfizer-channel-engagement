import { useEffect, useRef, useState, type FormEvent } from 'react';
import { CheckCircle2, CircleHelp, ShieldCheck, AlertTriangle, FileSearch, LoaderCircle, ChevronDown, Pencil } from 'lucide-react';
import data from '../lib/snapshot.json';
import { ApiError, reviewClaim, type ClaimFields, type ClaimType, type ReviewRequest, type ReviewResult, type RuleCheck } from '../lib/api';
import { Header, Panel, Notice, Source, Badge, type Evidence } from '../components/ui';
import ClaimAssessment from '../components/ClaimAssessment';

type SavedCase = typeof data.cases[number];
type Draft = Record<'claim_no' | 'stockist_code' | 'cnf_code' | 'sku_code' | 'batch_no' | 'qty_claimed' | 'original_invoice_ref' | 'claim_date' | 'expiry_date_as_claimed' | 'claim_value_inr', string> & { claim_type: ClaimType };
const initial = data.cases.find(c => c.claim.claim_no === 'CLM-2605-04488') || data.cases[0];
const isoDate = (value: string) => {
  if (/^\d{4}-\d{2}-\d{2}$/.test(value)) return value;
  const match = /^(\d{2})[-/](\d{2})[-/](\d{4})$/.exec(value);
  if (match) return `${match[3]}-${match[2]}-${match[1]}`;
  const named = /^(\d{2})-([a-z]{3})-(\d{4})$/i.exec(value);
  const month = named ? ['jan','feb','mar','apr','may','jun','jul','aug','sep','oct','nov','dec'].indexOf(named[2].toLowerCase()) + 1 : 0;
  return named && month ? `${named[3]}-${String(month).padStart(2, '0')}-${named[1]}` : '';
};
function draftFrom(row: SavedCase): Draft {
  const c = row.claim;
  return { claim_no: c.claim_no, stockist_code: c.stockist_code, cnf_code: c.cnf_code,
    sku_code: c.sku_code, batch_no: c.batch_no, qty_claimed: c.qty_claimed,
    original_invoice_ref: c.original_invoice_ref, claim_date: row.normalized_claim_date,
    expiry_date_as_claimed: isoDate(c.expiry_date_as_claimed), claim_value_inr: c.claim_value_inr,
    claim_type: c.claim_type as ClaimType };
}
const titles: Record<string, string> = {
  invoice_identity: 'Invoice and original supply identity', claim_number_search: 'Existing claim number',
  stockist_identity: 'Stockist identity', batch_identity: 'Batch and SKU identity', expiry_identity: 'Claimed expiry',
  invoice_chronology: 'Invoice chronology', claim_window: 'Claim window', quantity_ceiling: 'Observed supply quantity',
  prior_claim_search: 'Earlier claims and credits', pts_valuation: 'PTS valuation', required_evidence: 'Required documents and approval',
};
const labels: Record<string, string> = {
  days_from_anchor: 'Days from expiry / invoice anchor', claimed_packs: 'Claimed packs',
  observed_paid_plus_free_packs: 'Observed prior paid + free packs', excess_over_observed_packs: 'Packs above observed supply',
  earlier_or_same_day_records: 'Earlier / same-day claim records', case_master_pts_inr: 'Case-master PTS',
  reconstructed_claim_value_inr: 'Reconstructed claim value', recorded_claim_value_inr: 'Entered / recorded claim value',
  recorded_minus_reconstructed_inr: 'Entered / recorded minus reconstructed value',
};
const money = (value: string) => new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(Number(value));

export default function Claims({ onOpen }: { onOpen: (e: Evidence) => void }) {
  const [row, setRow] = useState(initial.source_row);
  const [draft, setDraft] = useState<Draft>(() => draftFrom(initial));
  const [reviewMode, setReviewMode] = useState<'record' | 'form'>('record');
  const [draftKind, setDraftKind] = useState<'edited' | 'new'>('edited');
  const [result, setResult] = useState<ReviewResult | null>(null);
  const [resultKind, setResultKind] = useState<'form' | 'record'>('record');
  const [resultDraftKind, setResultDraftKind] = useState<'edited' | 'new'>('edited');
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [formExpanded, setFormExpanded] = useState(true);
  const [filter, setFilter] = useState<'attention' | 'all' | 'passed'>('attention');
  const [expandedCheck, setExpandedCheck] = useState<string | null>(null);
  const findingsHeading = useRef<HTMLHeadingElement | null>(null);
  const active = useRef<AbortController | null>(null);
  const selected = data.cases.find(c => c.source_row === row)!;
  useEffect(() => () => { active.current?.abort(); }, []);
  useEffect(() => { if (result) findingsHeading.current?.focus(); }, [result]);

  function invalidate() {
    active.current?.abort(); active.current = null;
    setPending(false); setResult(null); setError(null); setExpandedCheck(null);
  }
  function choose(value: number) {
    invalidate(); setRow(value); setDraft(draftFrom(data.cases.find(c => c.source_row === value)!));
    setReviewMode('record'); setDraftKind('edited');
  }
  function update<K extends keyof Draft>(name: K, value: Draft[K]) {
    invalidate(); setDraft(previous => ({ ...previous, [name]: value })); setReviewMode('form');
  }
  function switchMode(mode: 'record' | 'form') {
    invalidate(); setReviewMode(mode); setFormExpanded(true);
    if (mode === 'record') { setDraft(draftFrom(selected)); setDraftKind('edited'); }
  }
  function startNew() {
    invalidate(); setReviewMode('form'); setDraftKind('new'); setFormExpanded(true);
    setDraft({ claim_no: '', stockist_code: '', cnf_code: '', sku_code: '', batch_no: '',
      qty_claimed: '', original_invoice_ref: '', claim_date: '', expiry_date_as_claimed: '',
      claim_value_inr: '', claim_type: 'Near expiry' });
  }
  async function review(request: Extract<ReviewRequest, { input_kind: 'form' | 'record' }>) {
    invalidate();
    const controller = new AbortController(); active.current = controller;
    setPending(true); setResultKind(request.input_kind); setResultDraftKind(draftKind);
    try {
      const response = await reviewClaim(request, controller.signal);
      if (!controller.signal.aborted) {
        setResult(response); setFormExpanded(false); setFilter('attention');
        setExpandedCheck(null);
      }
    } catch (err) {
      if (!controller.signal.aborted) { setError(err instanceof ApiError ? err : new ApiError('The review could not be completed. Please retry.')); setFormExpanded(true); }
    } finally {
      if (active.current === controller) { setPending(false); active.current = null; }
    }
  }
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (reviewMode === 'record') {
      void review({ mode: 'claims', input_kind: 'record', record_id: selected.claim.claim_no });
      return;
    }
    const fields: ClaimFields = {
      stockist_code: draft.stockist_code, cnf_code: draft.cnf_code, sku_code: draft.sku_code,
      batch_no: draft.batch_no, claim_date: draft.claim_date, claim_type: draft.claim_type,
      qty_claimed: Number(draft.qty_claimed), quantity_unit: 'packs',
      ...(draft.claim_no.trim() ? { claim_no: draft.claim_no } : {}),
      ...(draft.original_invoice_ref.trim() ? { original_invoice_ref: draft.original_invoice_ref } : {}),
      ...(draft.expiry_date_as_claimed ? { expiry_date_as_claimed: draft.expiry_date_as_claimed } : {}),
      ...(draft.claim_value_inr.trim() ? { claim_value_inr: draft.claim_value_inr } : {}),
    };
    void review({ mode: 'claims', input_kind: 'form', fields });
  }
  function field(name: keyof Draft, label: string, options: { required?: boolean; type?: string; span?: boolean; hint?: string } = {}) {
    const issue = error?.fields[name];
    return <label className={`field ${options.span ? 'span-two' : ''}`} key={name}>{label}
      <input name={name} value={draft[name]} onChange={e => update(name, e.target.value)}
        type={options.type || 'text'} required={options.required} maxLength={options.type ? undefined : 200}
        min={options.type === 'number' ? name === 'qty_claimed' ? '1' : '0' : undefined}
        step={options.type === 'number' ? name === 'qty_claimed' ? '1' : '0.01' : undefined}
        aria-label={label} aria-invalid={Boolean(issue)} aria-describedby={issue ? `${name}-error` : undefined} />
      {options.hint && <small className="field-hint">{options.hint}</small>}
      {issue && <small className="field-error" id={`${name}-error`}>{issue}</small>}
    </label>;
  }
  const recordChecks = result?.checks.filter(check => !result.claim_assessment || check.rule_id !== 'required_evidence') || [];
  const attention = recordChecks.filter(check => check.outcome !== 'pass').length;
  const passed = recordChecks.filter(check => check.outcome === 'pass').length;
  const visibleChecks = recordChecks.filter(check => filter === 'all' || (filter === 'passed' ? check.outcome === 'pass' : check.outcome !== 'pass'));
  const summaryValues = !formExpanded && resultKind === 'record' && result
    ? result.evidence.claim_records?.find(record => record.provisional_analysis_included)?.values || draft : draft;

  function checkEvidence(check: RuleCheck) {
    const records = Object.values(result!.evidence).flat();
    return { check, submitted_values: check.sources.some(s => s.source_kind === 'user_form') ? result!.submitted_claim : undefined,
      records: records.filter(r => check.sources.some(s => s.source_kind === 'csv' && s.source_file === r.source_file && s.source_row === r.source_row)) };
  }

  return <div className="claims-page"><Header eyebrow="Finance workspace · claim review" title="Claims Auditor">Check an existing claim or edited form against the supplied records. Findings support Finance review; they do not issue a credit.</Header>
    <div className="workspace-grid claims-workspace"><Panel className="claim-form-panel">
      <div className="panel-top"><h2>Claim details</h2><button className="claim-toggle" aria-expanded={formExpanded} aria-controls="claim-form-body" onClick={() => setFormExpanded(!formExpanded)}>{formExpanded ? 'Hide details' : <><Pencil size={14} />Show details</>}<ChevronDown className={formExpanded ? 'rotated' : ''} size={17} /></button></div>
      <div className="claim-mode-switch" role="group" aria-label="Choose claim review mode"><button aria-pressed={reviewMode === 'record'} onClick={() => switchMode('record')}>Review existing claim</button><button aria-pressed={reviewMode === 'form'} onClick={() => switchMode('form')}>Check new or edited claim</button></div>
      <div className={`claim-mode-note ${reviewMode}`} role="status"><strong>{reviewMode === 'record' ? 'Existing claim review' : draftKind === 'new' ? 'New claim screening' : 'Edited claim screening'}</strong><p>{reviewMode === 'record' ? 'Reviews the selected saved record. Editing a field switches to checking an edited submission.' : 'Checks the entered details as a submission. An existing claim number triggers resubmission and earlier-credit checks.'}</p>{reviewMode === 'form' && draftKind !== 'new' && <button className="claim-new-button" onClick={startNew}>Start a blank new claim</button>}</div>
      <div className="claim-overview"><span><small>Claim</small><strong>{summaryValues.claim_no || 'Not assigned'}</strong></span><span><small>Stockist</small><strong>{summaryValues.stockist_code || 'Not entered'}</strong></span><span><small>Batch</small><strong>{summaryValues.batch_no || 'Not entered'}</strong></span><span><small>Quantity</small><strong>{summaryValues.qty_claimed || '—'} packs</strong></span><span><small>Type</small><strong>{summaryValues.claim_type}</strong></span></div>
      <div id="claim-form-body" hidden={!formExpanded}>
      {(reviewMode === 'record' || draftKind !== 'new') && <div className="claim-case-picker">
      <label className="field">Choose an existing claim<select aria-label="Choose an existing claim" value={row} onChange={e => choose(Number(e.target.value))}>{data.cases.map(c => <option value={c.source_row} key={c.source_row}>{c.claim.claim_no} · {c.claim.status}</option>)}</select></label>
      <p className="small muted">Choosing a saved claim switches to reviewing its original record.</p>
      </div>}
      <form onSubmit={submit} noValidate={reviewMode === 'record'}>
        <fieldset className="claim-fields" disabled={pending}>
          <div className="form-grid">
            {field('claim_no', 'Claim number (optional)')}
            {field('stockist_code', 'Stockist code', { required: true })}
            {field('cnf_code', 'Original billing C&F code', { required: true })}
            {field('sku_code', 'SKU code', { required: true })}
            {field('batch_no', 'Batch number', { required: true })}
            {field('qty_claimed', 'Quantity (packs)', { required: true, type: 'number' })}
            <label className="field">Claim type<select aria-label="Claim type" name="claim_type" value={draft.claim_type} onChange={e => update('claim_type', e.target.value as ClaimType)}>
              {(['Near expiry', 'Expired', 'Breakage in transit', 'Short supply'] as const).map(type => <option key={type}>{type}</option>)}
            </select></label>
            {field('claim_date', 'Claim date', { required: true, type: 'date' })}
            {field('expiry_date_as_claimed', 'Claimed expiry (optional)', { type: 'date' })}
            {field('claim_value_inr', 'Claim value INR (optional)', { type: 'number' })}
            {field('original_invoice_ref', 'Original invoice reference (optional)', { span: true, hint: 'If missing, batch-ledger evidence and written Area Manager approval must be established.' })}
          </div>
          <div className="claim-submit-row"><p className="small muted">{reviewMode === 'record' ? `Reviewing saved claim ${selected.claim.claim_no}.` : 'Edited/new details do not replace the saved record.'}</p><button type="submit" className="primary-button">{pending ? <LoaderCircle className="spin" size={17} /> : <FileSearch size={17} />}{pending ? 'Checking records…' : reviewMode === 'record' ? 'Review existing claim' : draftKind === 'new' ? 'Check new claim' : 'Check edited claim'}</button></div>
        </fieldset>
      </form>
      {error && <div className="review-error" role="alert"><strong>Review unavailable</strong><p>{error.message}</p>{Object.entries(error.fields).map(([name, message]) => <p key={name}>{name}: {message}</p>)}</div>}
      </div>
      {(reviewMode === 'record' || draftKind !== 'new') && <div className="claim-saved-row"><div><span className="small muted">Saved reference: {selected.claim.claim_no} · {selected.claim.status}</span><Source label={`expiry_claims.csv · row ${row}`} content={selected.claim} onOpen={onOpen} /></div></div>}
    </Panel>
    <Panel className="audit-panel"><div className="panel-top"><h2 ref={findingsHeading} tabIndex={-1}>Review findings</h2><ShieldCheck className="teal-text" size={23} /></div>
      <div aria-live="polite" aria-atomic="true">{pending && <p className="review-loading" role="status">Retrieving source records and running Python checks…</p>}</div>
      {!result && !pending && <div className="review-intro"><FileSearch size={42} /><h3>Follow the record.</h3><p>{error ? 'No result is available. Resolve the error and submit again.' : 'Submit the form to retrieve source evidence and run the backend checks.'}</p></div>}
      {result && <>
        <div className="claim-result-mode"><Badge tone={resultKind === 'record' ? 'success' : 'warning'}>{resultKind === 'record' ? 'Existing claim review' : resultDraftKind === 'new' ? 'New claim screening' : 'Edited claim screening'}</Badge><span>{resultKind === 'record' ? 'Saved register record' : 'Submitted details, including resubmission checks'}</span></div>
        <ClaimAssessment result={result} />
        <p className="small muted claim-review-context">{resultKind === 'form' ? resultDraftKind === 'new' ? 'New claim form' : 'Edited claim form' : 'Original register record'} · Next owner: {result.next_owner}</p>
        <div className="check-filters" role="group" aria-label="Filter review checks"><button aria-pressed={filter === 'attention'} onClick={() => { setFilter('attention'); setExpandedCheck(null); }}>Needs attention <span>{attention}</span></button><button aria-pressed={filter === 'all'} onClick={() => { setFilter('all'); setExpandedCheck(null); }}>Record checks <span>{recordChecks.length}</span></button><button aria-pressed={filter === 'passed'} onClick={() => { setFilter('passed'); setExpandedCheck(null); }}>Passed screens <span>{passed}</span></button></div>
        <div className="audit-list live-checks">{visibleChecks.map(check => <details className={`audit-item compact-check ${check.outcome}`} key={check.rule_id} open={expandedCheck === check.rule_id}>
          <summary onClick={event => { event.preventDefault(); setExpandedCheck(expandedCheck === check.rule_id ? null : check.rule_id); }}>
          <span className={`check-icon ${check.outcome === 'pass' ? 'record' : check.outcome === 'conflict' ? 'conflict' : 'review'}`}>{check.outcome === 'pass' ? <CheckCircle2 size={18} /> : check.outcome === 'conflict' ? <AlertTriangle size={18} /> : <CircleHelp size={18} />}</span>
          <span className="check-summary-text"><strong>{titles[check.rule_id] || check.rule_id}</strong><span>{check.message}</span></span><Badge tone={check.outcome === 'conflict' ? 'danger' : check.outcome === 'pass' ? 'success' : 'warning'}>{check.outcome === 'pass' ? 'Passed screen' : check.outcome === 'conflict' ? 'Potential conflict' : 'Needs review'}</Badge><ChevronDown className="check-chevron" size={17} /></summary>
          <div className="check-content">
            <p>{check.message}</p><p className="policy-ref">{check.policy_reference}</p>
            {Object.keys(check.calculations).length > 0 && <dl className="check-calculations">{Object.entries(check.calculations).map(([key, value]) => <div key={key}><dt>{labels[key] || key}</dt><dd>{key.endsWith('_inr') ? money(value) : value}</dd></div>)}</dl>}
            <Source label={`Inspect evidence (${check.sources.length})`} content={checkEvidence(check)} onOpen={onOpen} />
            {check.assumptions.length > 0 && <details className="check-assumptions"><summary>Assumptions and limits</summary><ul>{check.assumptions.map(a => <li key={a}>{a}</li>)}</ul></details>}
          </div>
        </details>)}</div>
        {visibleChecks.length === 0 && <p className="small muted">No checks in this view.</p>}
        <div className="review-supporting">
        <details className="evidence-details"><summary>Source records and dataset coverage</summary>
          {Object.entries(result.evidence).map(([key, records]) => <div className="evidence-group" key={key}><Source label={`${key.replaceAll('_', ' ')} · ${records.length} record(s)`} content={records} onOpen={onOpen} /></div>)}
          <Source label="Dataset hashes and observed dates" content={result.data_snapshot} onOpen={onOpen} />
        </details>
        <details className="evidence-details"><summary>Warnings and request details</summary>{result.warnings.map(w => <p key={w}>{w}</p>)}
          <p>Request ID: <span className="mono">{result.request_id}</span></p><p>Model calls: {result.model_calls}</p>
          <Source label="Request execution and complete response" content={result} onOpen={onOpen} />
        </details>
        </div>
      </>}
    </Panel></div>
    <Notice>Missing invoices can use the dated batch-ledger and written Area Manager approval route. Claims, documents and final approval still require the responsible owners’ review.</Notice>
  </div>;
}
