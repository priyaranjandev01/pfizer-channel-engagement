import { useEffect, useRef, useState } from 'react';
import { ArrowRight, Warehouse, Clock3, PackageSearch, RefreshCw, LoaderCircle } from 'lucide-react';
import { getOverview, type OverviewResult } from '../lib/api';
import { day, number, inr } from '../lib/format';
import { Header, Panel, Source, Badge, Notice, type Evidence } from '../components/ui';
import OverviewDetails, { type SignalKind } from '../components/OverviewDetails';
import type { Page } from '../components/Shell';

export default function Overview({ onOpen, navigate }: { onOpen: (e: Evidence) => void; navigate: (p: Page) => void }) {
 const [result,setResult]=useState<OverviewResult|null>(null);const [pending,setPending]=useState(false);const [error,setError]=useState('');
 const [periodKind,setPeriodKind]=useState<'quarter'|'year'|'all'>('all');
 const [periodId,setPeriodId]=useState('');
 const [detail,setDetail]=useState<SignalKind|null>(null);
 const active=useRef<AbortController|null>(null);
 async function load(){active.current?.abort();const c=new AbortController();active.current=c;setPending(true);setDetail(null);setResult(null);setError('');
  try{const response=await getOverview(c.signal);if(!c.signal.aborted)setResult(response);}
  catch(err){if(!c.signal.aborted)setError(err instanceof Error?err.message:'Overview could not be loaded.');}
  finally{if(active.current===c){active.current=null;setPending(false);}}}
 useEffect(()=>{void load();return()=>active.current?.abort();},[]);
 const stock=result?.stock.stock_review;const claims=result?.claims;const schemes=result?.schemes;
 function stockEvidence(kind:'stockout'|'excess'|'near_expiry'|'uncertain'){
  const groups=(stock?.groups||[]).filter(g=>kind==='uncertain'?!g.quantity_usable:g[kind]);const rows=new Set(groups.flatMap(g=>g.source_rows));
  return {summary:stock?.summary,groups,parameters:stock?.parameters,assumptions:stock?.assumptions,policy_reference:stock?.policy_reference,
   inventory_records:result?.stock.evidence.inventory_records.filter(r=>rows.has(r.source_row)),
   ...(kind==='near_expiry'?{exposures:stock?.near_expiry,batch_records:result?.stock.evidence.batch_records,sku_records:result?.stock.evidence.sku_records}:{}),data_snapshot:result?.stock.data_snapshot};
 }
 const rates=result?.return_rate.quarters||[];
 const periodChoices=(result?.reporting_periods||[]).filter(period=>period.kind===periodKind);
 const selectedPeriod=periodChoices.find(period=>period.id===periodId)||periodChoices.at(-1);
 const selectedEvidence={period:selectedPeriod,source_quarters:rates.filter(quarter=>selectedPeriod?.quarter_codes.includes(quarter.quarter)),formula:result?.return_rate.formula,assumptions:result?.return_rate.assumptions,data_snapshot:result?.return_rate.data_snapshot};
 const money=(value:string|null|undefined)=>value==null?'Not established':inr(Number(value));
 const moneyCards=stock&&claims&&result?[
  {label:`PRIMARY SALES VALUE · ${selectedPeriod?.label||'SELECTED PERIOD'}`,value:money(selectedPeriod?.paid_primary_value_inr),note:'Paid invoiced packs × master PTS; not cash collected.',tone:'teal',source:'Inspect primary-sales value',content:selectedEvidence},
  {label:`LOGGED NE / EXPIRY CLAIMS · ${selectedPeriod?.label||'SELECTED PERIOD'}`,value:money(selectedPeriod?.claim_value_inr),note:'Claimed packs × master PTS; all recorded statuses, not confirmed losses.',tone:'red',source:'Inspect logged expiry-claim value',content:selectedEvidence},
  {label:'PENDING CLAIM VALUE · ALL TYPES',value:money(claims.pending_valuation.known_value_inr),note:`${claims.pending_valuation.valued_entries} valued entries; ${claims.pending_valuation.unvalued_source_rows.length} unvalued. Known subtotal, not approved liability.`,tone:'amber',source:'Inspect pending-claim valuation',content:{valuation:claims.pending_valuation,over_30_valuation:claims.over_30_valuation,data_snapshot:claims.data_snapshot,assumptions:claims.assumptions}},
  {label:'PENDING VALUE · OLDER THAN 30 DAYS',value:money(claims.over_30_valuation.known_value_inr),note:`${claims.pending_over_30_entries} pending entries at the claim-date cutoff. A subset of total pending value; not a proven SLA breach.`,tone:'ink',source:'Inspect aged pending-claim value',content:{valuation:claims.over_30_valuation,cutoff:claims.pending_age_cutoff,unknown_age_entries:claims.pending_unknown_age_entries,data_snapshot:claims.data_snapshot,assumptions:claims.assumptions}},
 ]:[];
 const chartWidth=760,chartHeight=240,chartTop=20,chartBottom=195;
 const maxRate=Math.max(1,Math.ceil(Math.max(0,...rates.map(q=>Number(q.rate_pct)||0))));
 const plotX=(i:number)=>48+i*(chartWidth-80)/Math.max(1,rates.length-1);
 const plotY=(value:number)=>chartBottom-value/maxRate*(chartBottom-chartTop);
 const plotPath=rates.map((q,i)=>q.rate_pct===null?'':`${i===0||rates[i-1].rate_pct===null?'M':'L'}${plotX(i)},${plotY(Number(q.rate_pct))}`).join(' ');
 const cards=stock&&claims?[
  {kind:'stockout' as SignalKind,label:'STOCKOUT SKU / LOCATION GROUPS',value:number(stock.summary.stockout_groups),note:'Explicit zero quantities; missing coverage is separate.',tone:'red',icon:Warehouse,source:'Same stockout screen and source rows',content:stockEvidence('stockout')},
  {kind:'excess' as SignalKind,label:'HIGH COVER · OUTWARD PROXY',value:number(stock.summary.excess_groups),note:`Above ${stock.parameters.excess_cover_months} months; excess remains provisional.`,tone:'amber',icon:PackageSearch,source:'Same stock-cover calculation',content:stockEvidence('excess')},
  {kind:'uncertain' as SignalKind,label:'UNRESOLVED STOCK QUANTITY GROUPS',value:number(stock.summary.uncertain_quantity_groups),note:'Resolve repeated batch rows or missing identity before relying on stock totals.',tone:'amber',icon:PackageSearch,source:'Inspect unresolved stock evidence',content:stockEvidence('uncertain')},
  {kind:'pending' as SignalKind,label:'RECORDED PENDING ENTRIES',value:number(claims.pending_entries),note:`${claims.pending_over_30_entries} older than 30 days at the claim-date cutoff.`,tone:'ink',icon:Clock3,source:'Same claims register used by status lookup',content:{...claims,oldest_pending_records:undefined}},
 ]:[];
 return <div className="overview-page"><Header eyebrow="Steering group · shared workflow evidence" title="See the risk. Follow the evidence.">A shared view of availability, recorded claims and registered schemes. Figures come from the connected backend workflows and retain their evidence limits.</Header>
 <div className="section-heading"><h2>At a glance</h2><button className="secondary-button" onClick={()=>void load()} disabled={pending}>{pending?<LoaderCircle size={15} className="spin"/>:<RefreshCw size={15}/>} {pending?'Loading…':'Refresh overview'}</button></div>
 {pending&&<p role="status" className="review-loading">Loading shared stock calculations, claim records and scheme terms…</p>}
 {error&&<div className="review-error" role="alert">{error}</div>}
 {result&&stock&&claims&&schemes&&<>
 <div className="overview-basis"><Badge>Stock snapshot: {day(stock.snapshot_date)}</Badge><Badge>Claims dated through: {day(claims.pending_age_cutoff||'')}</Badge><Badge>Zero LLM calls</Badge></div>
 <div className="savings-overview-link"><div><strong>Savings & Opportunities</strong><p className="small muted">Explore expiry prevention, credit-review candidates and scheme efficiency, with evidence and assumptions.</p></div><button className="secondary-button" onClick={()=>navigate('savings')}>Explore opportunities <ArrowRight size={15}/></button></div>
 <div className="section-heading"><h2>Money in focus</h2><Badge>Case-master PTS basis</Badge></div>
 <div className="overview-period" role="group" aria-label="Money reporting period"><label className="field">Reporting view<select aria-label="Reporting view" value={periodKind} onChange={event=>{setPeriodKind(event.target.value as typeof periodKind);setPeriodId('');}}><option value="all">All available data</option><option value="quarter">Quarter</option><option value="year">Financial year</option></select></label>
 {periodKind!=='all'&&<label className="field">{periodKind==='quarter'?'Quarter':'Financial year'}<select aria-label="Selected reporting period" value={selectedPeriod?.id||''} onChange={event=>setPeriodId(event.target.value)}>{periodChoices.map(period=><option key={period.id} value={period.id}>{period.label}</option>)}</select></label>}
 {selectedPeriod&&<div className="overview-period-dates"><strong>{day(selectedPeriod.start_date)} – {day(selectedPeriod.end_date)}</strong><span className="small muted">{selectedPeriod.is_partial?'Available portion only; not annualised.':'Available records in the selected period.'}</span></div>}</div>
 <div className="metric-grid overview-money">{moneyCards.map(c=><article className={`metric-card ${c.tone}`} key={c.label}><div className="metric-label">{c.label}</div><div className="metric-number">{c.value}</div><p>{c.note}</p><Source label={c.source} content={c.content} onOpen={onOpen}/></article>)}</div>
 <p className="small muted overview-caption">The reporting selection changes the first two money cards. Pending claims still cover all included pending entries through {day(claims.pending_age_cutoff||'')}; stock and the full quarterly trend below retain their own dates. Values overlap and must not be added together. Confirmed recovery or savings is not established by these extracts.</p>
 <div className="section-heading"><h2>Operational signals</h2><Badge>Same workflow calculations</Badge></div>
 <div className="metric-grid">{cards.map(c=><article className={`metric-card ${c.tone}`} key={c.label}><div className="metric-label">{c.label}<c.icon size={17}/></div><div className="metric-number">{c.value}</div><p>{c.note}</p><button className="secondary-button overview-view-details" onClick={()=>setDetail(c.kind)}>View {c.value} {c.kind==='pending'?'claims':'groups'} <ArrowRight size={14}/></button></article>)}</div>
 <p className="small muted overview-caption">Stock figures use the latest available snapshot and the same default {stock.parameters.excess_cover_months}-month cover trigger as Stock & Allocation. Detailed expiry exposure remains available on that screen with its selected review window.</p>
 <Panel className="overview-return-chart"><div className="panel-top"><div><span className="eyebrow">Returns trend</span><h2>NE / expiry claim rate</h2></div><Badge>{rates.at(-1)?.rate_pct!=null?`${Number(rates.at(-1)!.rate_pct).toFixed(2)}% · ${rates.at(-1)!.quarter}`:'Latest rate not established'}</Badge></div>
 <p className="muted">Logged near-expiry and expired claim value as a share of paid primary sales, both valued at case-master PTS. This is separate from stock expiry exposure.</p>
 <div className="line-chart"><svg viewBox={`0 0 ${chartWidth} ${chartHeight}`} role="img" aria-label="Logged near-expiry and expired claim rate by financial quarter">{[0,1,2,3,4].map(i=>{const value=maxRate*i/4;return <g key={i}><line x1="48" x2={chartWidth-25} y1={plotY(value)} y2={plotY(value)} stroke="var(--border)" strokeDasharray="3 5"/><text x="5" y={plotY(value)+4}>{value.toFixed(1)}%</text></g>;})}<path d={plotPath} fill="none" stroke="var(--red)" strokeWidth="3"/>{rates.map((q,i)=><g key={q.quarter}>{q.rate_pct!==null&&<circle cx={plotX(i)} cy={plotY(Number(q.rate_pct))} r="4" fill="var(--red)"><title>{q.quarter}: {Number(q.rate_pct).toFixed(2)}%</title></circle>}<text x={plotX(i)} y="219" textAnchor="middle">{q.quarter}</text></g>)}</svg></div>
 <p className="small muted">These are logged claims across recorded statuses, not confirmed losses or credits paid. Unknown rates are left as gaps.</p>
 <details className="evidence-details"><summary>Quarterly values and calculation evidence</summary><p className="small muted">{result.return_rate.formula}</p><div className="table-wrap"><table><thead><tr><th>Quarter</th><th>NE / expired claim value</th><th>Paid primary value</th><th>Rate</th><th>Evidence</th></tr></thead><tbody>{rates.map(q=><tr key={q.quarter}><td>{q.quarter}</td><td>{inr(Number(q.claim_value_inr))}</td><td>{inr(Number(q.paid_primary_value_inr))}</td><td>{q.rate_pct===null?'Not established':`${Number(q.rate_pct).toFixed(2)}%`}</td><td><Source label={`Inspect ${q.quarter} calculation`} content={{quarter:q,formula:result.return_rate.formula,assumptions:result.return_rate.assumptions,data_snapshot:result.return_rate.data_snapshot,source_files:{claims:'expiry_claims.csv',sales:'primary_sales.csv',prices:'sku_master.csv'}}} onOpen={onOpen}/></td></tr>)}</tbody></table></div>{result.return_rate.assumptions.map(a=><p className="small muted" key={a}>{a}</p>)}</details>
 </Panel>
 <div className="overview-charts"><Panel><div className="panel-top"><div><span className="eyebrow">Supply availability</span><h2>Stockouts by location</h2></div><Badge>{stock.summary.observed_groups} observed groups</Badge></div><div className="bar-list">{stock.locations.map(site=><div className="bar-row" key={site.cnf_code}><span>{site.city}</span><div className="bar-track"><i style={{width:`${site.observed_skus?100*site.stockout_skus/site.observed_skus:0}%`,background:site.stockout_skus>10?'var(--red)':'var(--teal)'}}/></div><strong>{site.stockout_skus}/{site.observed_skus}</strong></div>)}</div>
 <p className="muted">{stock.summary.uncertain_quantity_groups} groups have unresolved quantities and are excluded from cover and transfer amounts. {stock.summary.missing_groups} groups have missing snapshot coverage.</p>
 <Source label="Inspect location counts and stock evidence" content={{locations:stock.locations,groups:stock.groups,inventory_records:result.stock.evidence.inventory_records,data_snapshot:result.stock.data_snapshot,assumptions:stock.assumptions}} onOpen={onOpen}/>
 <button className="secondary-button" onClick={()=>navigate('stock')}>Open Stock & Allocation <ArrowRight size={14}/></button></Panel>
 <Panel><div className="panel-top"><div><span className="eyebrow">Claims register</span><h2>Recorded status</h2></div><Badge>{number(claims.included_entries)} included entries</Badge></div>
 <div className="overview-statuses">{claims.statuses.map(status=><div key={status.status}><span>{status.status}</span><strong>{number(status.count)}</strong><Source label={`Inspect ${status.status} count`} content={{...status,data_snapshot:claims.data_snapshot,assumptions:claims.assumptions}} onOpen={onOpen}/></div>)}</div>
 <p className="muted">{claims.excluded_repeat_entries} flagged repeat entries are excluded. {claims.ambiguous_or_missing_id_entries} entries have ambiguous or missing claim IDs. Recorded status is separate from an audit finding.</p>
 <Notice>Pending age uses claim_date, not verified receipt dates. Over 30 days is a review signal; it does not establish a policy breach.</Notice></Panel></div>
 <Panel><div className="panel-top"><h2>Oldest recorded pending entries</h2><Badge>Showing {claims.oldest_pending_records.length} of {claims.pending_entries}</Badge></div><p className="muted">Counts above cover the complete included register. This table shows up to 25 entries for follow-up, using the same source records as claim lookup.</p>
 <div className="table-wrap batch-history-table"><table><thead><tr><th>Claim / stockist</th><th>Claim date</th><th>SKU / batch</th><th>Recorded status</th><th>Evidence</th></tr></thead><tbody>{claims.oldest_pending_records.map(row=><tr key={row.source_row}><td className="mono">{row.values.claim_no||'Not recorded'}<small>{row.values.stockist_code}</small></td><td>{day(row.values.claim_date)}</td><td>{row.values.sku_code}<small>{row.values.batch_no}</small></td><td>{row.values.status}</td><td><Source label={`expiry_claims.csv · row ${row.source_row}`} content={row} onOpen={onOpen}/></td></tr>)}</tbody></table>{!claims.oldest_pending_records.length&&<div className="no-results">No pending entries are recorded in the available view.</div>}</div></Panel>
 <div className="section-heading"><h2>Registered schemes</h2><Badge>{schemes.registered_count} registered entries</Badge></div><Panel><p className="muted">{schemes.valid_on_stock_date.length} registered scheme codes have a validity window covering the stock snapshot date, {day(stock.snapshot_date)}. This does not describe schemes available today.</p>
 <div className="overview-schemes">{schemes.valid_on_stock_date.map(s=><div className="claim-candidate" key={s.scheme_code}><h3>{s.scheme_code}</h3><p>{s.circular} · {day(s.valid_from)} – {day(s.valid_to)}</p><p>{s.paid_ratio} paid + {s.free_ratio} free · Tier {s.tier}</p><Source label="Inspect the same registered terms" content={{terms:s,policy_source:schemes.policy_source}} onOpen={onOpen}/></div>)}</div>
 {!schemes.valid_on_stock_date.length&&<p>No registered window covers this snapshot date. No offer is inferred.</p>}<p className="small muted">{schemes.note}</p><button className="secondary-button" onClick={()=>navigate('schemes')}>Open Scheme Review <ArrowRight size={14}/></button></Panel>
 <div className="section-heading"><h2>Where to start</h2><span className="muted">One evidence base.</span></div><div className="action-grid">{[
 ['claims','01','Review a claim','Check supply, prior credits and missing evidence before Finance decides.'],
 ['stock','02','Investigate stock risk','Review stockouts, expiry exposure and approval-dependent CDC scenarios.'],
 ['schemes','03','Review a scheme','Check registered terms, purchase minimums and conditional free packs.'],
 ].map(([id,n,title,desc])=><button className="action-card" key={id} onClick={()=>navigate(id as Page)}><span className="action-number">{n}</span><h3>{title}</h3><p>{desc}</p><ArrowRight size={19}/></button>)}</div>
 <details className="evidence-details"><summary>Shared evidence, parameters and coverage</summary><p className="small muted">The overview does not aggregate approval decisions or estimate savings. Stock and claim dates are labelled separately. Refresh repeats local calculations against the packaged extracts; it does not synchronize an ERP.</p><Source label="Inspect shared datasets, assumptions and parameters" content={{stock_data_snapshot:result.stock.data_snapshot,stock_parameters:stock.parameters,stock_assumptions:stock.assumptions,claim_data_snapshot:claims.data_snapshot,claim_assumptions:claims.assumptions,scheme_source:schemes.policy_source}} onOpen={onOpen}/></details>
 </>}
 {detail&&result&&<OverviewDetails key={detail} kind={detail} result={result} close={()=>setDetail(null)} onOpen={onOpen}/>}
 </div>;
}
