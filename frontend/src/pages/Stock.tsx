import { useEffect, useRef, useState } from 'react';
import { LoaderCircle, ArrowRight } from 'lucide-react';
import { day, number } from '../lib/format';
import { getStockAllocation, type StockResult, type StockGroup, type StockExposure, type StockSuggestion } from '../lib/api';
import { Header, Panel, Badge, Source, Notice, type Evidence } from '../components/ui';
import FefoReview from '../components/FefoReview';

const count=(value:string|null)=>value===null?'Unresolved':number(value);
const money=(value:string|null)=>value===null?'Not established':new Intl.NumberFormat('en-IN',{style:'currency',currency:'INR',minimumFractionDigits:2,maximumFractionDigits:2}).format(Number(value));

function Pager({page,total,size,change,label}:{page:number;total:number;size:number;change:(page:number)=>void;label:string}) {
  const pages=Math.max(1,Math.ceil(total/size));
  return <div className="lookup-actions" aria-label={label}><button className="secondary-button" disabled={page<=1} onClick={()=>change(page-1)}>Previous</button><span className="small muted">Page {page} of {pages} · {total} records</span><button className="secondary-button" disabled={page>=pages} onClick={()=>change(page+1)}>Next</button></div>;
}

export default function Stock({onOpen}:{onOpen:(e:Evidence)=>void}) {
  const [snapshot,setSnapshot]=useState('');
  const [dates,setDates]=useState<string[]>([]);
  const [cover,setCover]=useState('2');
  const [nearDays,setNearDays]=useState('180');
  const [result,setResult]=useState<StockResult|null>(null);
  const [pending,setPending]=useState(false);
  const [error,setError]=useState('');
  const [location,setLocation]=useState('all');
  const [filter,setFilter]=useState('stockouts');
  const [page,setPage]=useState(1);
  const [planPage,setPlanPage]=useState(1);
  const active=useRef<AbortController|null>(null);
  const review=result?.stock_review;
  async function load(selected=snapshot,trigger=cover,window=nearDays) {
    active.current?.abort();const controller=new AbortController();active.current=controller;
    setPending(true);setResult(null);setError('');setPage(1);setPlanPage(1);
    try {const response=await getStockAllocation({snapshot_date:selected||null,excess_cover_months:trigger,near_expiry_days:Number(window)},controller.signal);
      if(!controller.signal.aborted){setResult(response);setDates(response.stock_review.available_dates);}}
    catch(err){if(!controller.signal.aborted)setError(err instanceof Error?err.message:'Stock review failed.');}
    finally{if(active.current===controller){active.current=null;setPending(false);}}
  }
  useEffect(()=>{void load('','2','180');return()=>active.current?.abort();},[]);
  function invalidate(){active.current?.abort();active.current=null;setResult(null);setError('');setPending(false);setPage(1);setPlanPage(1);}
  function inspect(item:StockGroup|StockExposure|StockSuggestion) {
    const sourceRows='source_rows' in item?item.source_rows:'inventory_source_row' in item?(item.related_batch_source_rows||[item.inventory_source_row]):[...item.donor_source_rows,...item.recipient_source_rows];
    const inventory=(result?.evidence.inventory_records||[]).filter(row=>sourceRows.includes(row.source_row));
    const batches=new Set(inventory.map(row=>row.values.batch_no));
    return {screen:item,inventory_records:inventory,
      batch_master_records:(result?.evidence.batch_records||[]).filter(row=>batches.has(row.values.batch_no)),
      sku_master_records:(result?.evidence.sku_records||[]).filter(row=>row.values.sku_code===item.sku_code),
      parameters:review?.parameters,assumptions:review?.assumptions,policy_reference:review?.policy_reference};
  }
  const groups=(review?.groups||[]).filter(group=>(location==='all'||group.cnf_code===location)&&
    (filter==='all'||filter==='stockouts'&&group.stockout||filter==='excess'&&group.excess||filter==='expiry'&&group.near_expiry||filter==='review'&&(group.issues.length>0||!group.quantity_usable)));
  const plans=(review?.suggestions||[]).filter(plan=>location==='all'||plan.from_cnf===location||plan.to_cnf===location);
  const exposures=(review?.near_expiry||[]).filter(row=>location==='all'||row.cnf_code===location);
  const ready=result?.status==='stock_review_ready';
  return <><Header eyebrow="Supply chain · dated inventory review" title="Stock & Allocation">Review stockouts, excess-cover signals and expiry exposure. CDC reallocation scenarios support human planning; they do not authorize movement.</Header>
    <Panel><form onSubmit={event=>{event.preventDefault();void load();}}><div className="stock-controls">
      <label className="field">Inventory snapshot<select aria-label="Inventory snapshot" value={snapshot} onChange={event=>{invalidate();setSnapshot(event.target.value);}}><option value="">Latest available snapshot</option>{dates.map(value=><option key={value} value={value}>{day(value)}</option>)}</select></label>
      <label className="field">High-cover trigger (months)<input aria-label="High-cover trigger (months)" type="number" required min="2" max="24" step="0.5" value={cover} onChange={event=>{invalidate();setCover(event.target.value);}}/></label>
      <label className="field">Expiry review window (days)<input aria-label="Expiry review window (days)" type="number" required min="30" max="730" step="1" value={nearDays} onChange={event=>{invalidate();setNearDays(event.target.value);}}/></label>
      <button className="primary-button" disabled={pending}>{pending?<LoaderCircle size={16} className="spin"/>:<ArrowRight size={16}/>} {pending?'Reviewing…':'Review snapshot'}</button>
    </div><p className="small muted">Cover uses outward as a planning proxy. Suggestions retain two months at the donor and cap the recipient at 1.2 months of outward, pending actual allocation and demand confirmation.</p></form></Panel>
    {pending&&<p role="status">Checking the validated inventory and batch records…</p>}
    {error&&<div className="review-error" role="alert">{error}</div>}
    {result?.status==='stock_snapshot_not_found'&&<Notice>{result.message}</Notice>}
    {ready&&review&&<>
      <div className="section-heading"><h2>Snapshot: {day(review.snapshot_date)}</h2><Badge>Historical observation · no LLM calls</Badge></div>
      <div className="metric-grid stock-metrics">
        <Panel className="metric-card"><div className="metric-label">Stockout SKU / location groups</div><div className="metric-number">{review.summary.stockout_groups}</div><p>Explicit zero stock; missing coverage is separate.</p></Panel>
        <Panel className="metric-card"><div className="metric-label">High cover · outward proxy</div><div className="metric-number">{review.summary.excess_groups}</div><p>Above {review.parameters.excess_cover_months} months; excess is provisional.</p></Panel>
        <Panel className="metric-card"><div className="metric-label">Expiry exposure groups</div><div className="metric-number">{review.summary.near_expiry_groups}</div><p>At/past expiry or within {review.parameters.near_expiry_days} days of this snapshot.</p></Panel>
        <Panel className="metric-card"><div className="metric-label">Unresolved quantity groups</div><div className="metric-number">{review.summary.uncertain_quantity_groups}</div><p>Excluded from cover and transfer quantities.</p></Panel>
      </div>
      <div className="location-grid">{review.locations.map(site=><Panel key={site.cnf_code} className="location-card"><div className="panel-top"><h2>{site.city}</h2><span className="mono small muted">{site.cnf_code}</span></div>
        <div className="location-main"><span>Stockout SKUs</span><strong className={site.stockout_skus>10?'red-text':''}>{site.stockout_skus}<small> / {site.observed_skus} observed</small></strong></div>
        <div className="location-facts"><div><span>High-cover signals</span><strong>{site.excess_skus}</strong></div><div><span>Uncertain quantities</span><strong>{site.uncertain_skus}</strong></div></div>
        {site.missing_skus>0&&<p className="small red-text">{site.missing_skus} SKU snapshots missing; not counted as zero.</p>}</Panel>)}</div>
      <Panel><div className="panel-top"><h2>SKU availability and cover</h2><Badge>{review.summary.observed_groups} observed · {review.summary.missing_groups} missing</Badge></div>
        <div className="stock-filters"><label className="field">Location<select aria-label="Stock location" value={location} onChange={event=>{setLocation(event.target.value);setPage(1);setPlanPage(1);}}><option value="all">All locations</option>{review.locations.map(site=><option key={site.cnf_code} value={site.cnf_code}>{site.city} · {site.cnf_code}</option>)}</select></label>
          <label className="field">Show<select aria-label="Stock group filter" value={filter} onChange={event=>{setFilter(event.target.value);setPage(1);}}><option value="stockouts">Stockouts</option><option value="excess">High cover</option><option value="expiry">Expiry exposure</option><option value="review">Needs evidence</option><option value="all">All SKU groups</option></select></label></div>
        <div className="table-wrap batch-history-table"><table><thead><tr><th>Location / SKU</th><th>Observed packs</th><th>Monthly outward · once</th><th>Cover · months</th><th>Screen</th><th>Evidence</th></tr></thead><tbody>{groups.slice((page-1)*25,page*25).map(group=><tr key={`${group.cnf_code}-${group.sku_code}`}><td>{group.city}<small>{group.sku_code} · {group.product}</small></td><td>{count(group.quantity_packs)}</td><td>{count(group.outward_once_packs)}</td><td>{group.cover_months||'Not established'}</td><td>{group.status.replaceAll('_',' ')}{group.near_expiry&&<small>Expiry review</small>}</td><td><Source label="Inspect stock evidence" content={inspect(group)} onOpen={onOpen}/></td></tr>)}</tbody></table>{!groups.length&&<div className="no-results">No groups match this view. This does not establish complete stock or demand coverage.</div>}</div>
        <Pager page={page} total={groups.length} size={25} change={setPage} label="Stock group pagination"/>
      </Panel>
      <Panel><div className="panel-top"><h2>Expiry exposure</h2><Badge>{exposures.length} observed batch rows</Badge></div><p className="muted">Known exposure from independently usable batch rows: {money(review.summary.near_expiry_known_value_inr)}. {review.summary.near_expiry_unvalued_rows} rows cannot be valued reliably. This uses master PTS, not a loss or savings estimate; the value is across all locations. A unique batch can be valued even when repeated sibling batches leave the overall SKU total unresolved.</p>
        <div className="table-wrap batch-history-table"><table><thead><tr><th>Location / SKU / batch</th><th>Expiry</th><th>Days left</th><th>Row packs / quantity check</th><th>Master PTS exposure</th><th>Evidence</th></tr></thead><tbody>{exposures.map(row=><tr key={row.inventory_source_row}><td>{row.city} · {row.sku_code}<small>{row.batch_no} · {row.screen.replaceAll('_',' ')}</small></td><td>{day(row.expiry_date)}</td><td>{row.days_to_expiry}</td><td>{count(row.packs_observed)}<div className="expiry-row-status"><Badge tone={row.batch_repeated?'warning':row.quantity_usable?'ready':'warning'}>{row.batch_repeated?'Repeated batch rows':row.quantity_usable?'Unique batch row':'Quantity needs review'}</Badge></div><small>{row.note}</small>{row.group_quantity_usable===false&&row.quantity_usable&&<small>SKU/location total remains unresolved.</small>}</td><td>{money(row.master_pts_exposure_inr)}</td><td><Source label={`Inventory row ${row.inventory_source_row}`} content={inspect(row)} onOpen={onOpen}/></td></tr>)}</tbody></table>
          {!exposures.length&&<div className="no-results">No positive stock observed at/past expiry or within this review window in the selected view. Increase the window to inspect longer-term exposure.</div>}</div>
      </Panel>
      <Panel><div className="panel-top"><h2>CDC reallocation scenarios</h2><Badge tone="warning">{plans.length} batch suggestions · human review</Badge></div>
        <Notice>No direct C&F-to-C&F transfers. Regional Distribution Manager requests the return to CDC; Head of Supply Chain approves. Actual allocations, availability, onward lead time and freight still need confirmation.</Notice>
        {plans.slice((planPage-1)*10,planPage*10).map((plan,index)=><div className="claim-candidate stock-plan" key={`${plan.from_cnf}-${plan.to_cnf}-${plan.sku_code}-${plan.batch_no}-${index}`}>
          <h3>{plan.from_city} → CDC → {plan.to_city}</h3><p><strong>{number(plan.scenario_packs)} scenario packs</strong> · {plan.sku_code} · {plan.batch_no}</p><p>{plan.product} · Expiry {day(plan.expiry_date)}</p>
          <p className="small muted">At snapshot +14 days: {plan.remaining_days_at_cdc_plan} days and {plan.remaining_shelf_life_pct}% shelf life remain. CDC onward transit is not included; recheck on the actual outbound date.</p>
          <Source label="Inspect quantity calculation and source rows" content={inspect(plan)} onOpen={onOpen}/>
        </div>)}
        {!plans.length&&<div className="no-results">No quantified scenario can be supported for this view under the current assumptions. Resolve evidence or allocation gaps before planning a move.</div>}
        <Pager page={planPage} total={plans.length} size={10} change={setPlanPage} label="CDC scenario pagination"/>
      </Panel>
      <details className="evidence-details"><summary>Planning assumptions, coverage and policy references</summary>{review.assumptions.map(value=><p key={value}>{value}</p>)}<p>{review.policy_reference}</p><Source label="Review dataset hashes, parameters and complete stock evidence" content={result} onOpen={onOpen}/></details>
    </>}
    <FefoReview onOpen={onOpen}/>
  </>;
}
