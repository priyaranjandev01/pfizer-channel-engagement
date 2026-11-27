import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { LoaderCircle, Search } from 'lucide-react';
import { getFefo, type FefoResult, type FefoCase } from '../lib/api';
import { day, number } from '../lib/format';
import { Panel, Badge, Source, Notice, type Evidence } from './ui';

const initial={cnf_code:'',sku_code:'',batch_no:'',month:'',page:1};
export default function FefoReview({onOpen}:{onOpen:(e:Evidence)=>void}){
 const [filters,setFilters]=useState(initial),[applied,setApplied]=useState(initial);
 const [result,setResult]=useState<FefoResult|null>(null),[options,setOptions]=useState<FefoResult['options']|null>(null);
 const [pending,setPending]=useState(false),[error,setError]=useState('');
 const [selected,setSelected]=useState<FefoCase|null>(null);
 const details=useRef<HTMLDivElement|null>(null);
 const pager=useRef<HTMLDivElement|null>(null);
 const pagerPosition=useRef<number|null>(null);
 const active=useRef<AbortController|null>(null);
 async function load(next=filters,keepPosition=false){
  active.current?.abort();const controller=new AbortController();active.current=controller;
  pagerPosition.current=keepPosition?(pager.current?.getBoundingClientRect().top??null):null;
  setPending(true);setError('');setApplied(next);
  if(!keepPosition){setResult(null);setSelected(null);}
  try{const response=await getFefo(next,controller.signal);if(!controller.signal.aborted){setResult(response);setSelected(null);setOptions(response.options);}}
  catch(err){if(!controller.signal.aborted)setError(err instanceof Error?err.message:'FEFO review failed.');}
  finally{if(active.current===controller){setPending(false);active.current=null;}}
 }
 useEffect(()=>{void load(initial);return()=>active.current?.abort();},[]);
 useLayoutEffect(()=>{
  if(!pending&&pagerPosition.current!==null&&pager.current){
   // Keep the clicked controls at the same viewport position, even when the
   // next page has fewer rows or different product-description heights.
   window.scrollBy({top:pager.current.getBoundingClientRect().top-pagerPosition.current,behavior:'instant'});
   pagerPosition.current=null;
  }
 },[pending,result]);
 useEffect(()=>{if(selected)details.current?.scrollIntoView({block:'nearest'});},[selected]);
 const edited=Object.entries(filters).some(([key,value])=>key!=='page'&&value!==applied[key as keyof typeof applied]);
 function inspect(row:FefoCase){setSelected(row);}
 return <Panel className="fefo-review"><div className="panel-top"><div><span className="eyebrow">Historical dispatch review</span><h2>FEFO review</h2></div><Badge>Apr–Sep 2026</Badge></div>
 <p className="muted">First expiry, first out: review cases where a later-expiring batch was supplied while earlier-expiring stock appeared available. This review is separate from the stock snapshot and transfer suggestions above.</p>
 <form className="fefo-filters" onSubmit={event=>{event.preventDefault();void load({...filters,page:1});}}>
 <label className="field">Location<select aria-label="FEFO location" value={filters.cnf_code} onChange={e=>setFilters({...filters,cnf_code:e.target.value})}><option value="">All reviewed locations</option>{options?.locations.map(site=><option key={site.code} value={site.code}>{site.city} · {site.code}</option>)}</select></label>
 <label className="field">SKU<select aria-label="FEFO SKU" value={filters.sku_code} onChange={e=>setFilters({...filters,sku_code:e.target.value})}><option value="">All signal SKUs</option>{options?.skus.map(sku=><option key={sku.code} value={sku.code}>{sku.code} · {sku.product}</option>)}</select></label>
 <label className="field">Batch<input aria-label="FEFO batch" placeholder="Dispatched or earlier batch" value={filters.batch_no} onChange={e=>setFilters({...filters,batch_no:e.target.value})}/></label>
 <label className="field">Dispatch month<select aria-label="FEFO month" value={filters.month} onChange={e=>setFilters({...filters,month:e.target.value})}><option value="">All reviewed months</option>{options?.months.map(month=><option key={month} value={month}>{new Date(`${month}-01T00:00:00`).toLocaleDateString('en-IN',{month:'short',year:'numeric'})}</option>)}</select></label>
 <button className="primary-button" disabled={pending}>{pending?<LoaderCircle size={16} className="spin"/>:<Search size={16}/>} {pending?'Reviewing…':'Review cases'}</button></form>
 {edited&&<p className="small muted">Filters changed. Select Review cases to refresh the results.</p>}
 {error&&<div className="error-banner" role="alert">{error}<button className="secondary-button" onClick={()=>void load()}>Try again</button></div>}
 {pending&&!result&&<p className="small muted" role="status">Loading the historical screen and checking source references…</p>}
 {result&&<><div className="fefo-metrics"><div><strong>{number(result.summary.signal_pairs)}</strong><span>Potential exception pairs</span></div><div><strong>{number(result.summary.distinct_sales_rows)}</strong><span>Affected supply rows</span></div><div><strong>{number(result.summary.affected_locations)}</strong><span>Locations with signals</span></div></div>
 <Notice>One dispatch can match several earlier batches. These counts overlap and do not prove a policy breach, duplicate payment or financial loss.</Notice>
 <div className="table-wrap batch-history-table" role="region" aria-label="FEFO cases" tabIndex={0}><table><thead><tr><th>Invoice / dispatch</th><th>Location / SKU</th><th>Dispatched batch</th><th>Earlier-expiring batch</th><th>Observed earlier stock</th><th>Review</th></tr></thead><tbody>{result.cases.map(row=><tr key={`${row.sales_source_row}-${row.earlier_batch}`}><td>{row.invoice_no}<small>{day(row.invoice_date)} · {number(row.sold_paid_plus_free_packs)} paid + free packs</small></td><td>{row.city}<small>{row.sku_code} · {row.product}</small></td><td>{row.sold_batch}<small>Expiry {day(row.sold_expiry)}</small></td><td>{row.earlier_batch}<small>Expiry {day(row.earlier_expiry)}</small></td><td>{number(row.before_packs)} → {number(row.after_packs)} packs<small>{day(row.previous_snapshot)} → {day(row.following_snapshot)}</small></td><td><button className="secondary-button" onClick={()=>inspect(row)}>Review case</button></td></tr>)}</tbody></table></div>
 {!result.cases.length&&<div className="no-results">No potential FEFO exceptions match these filters in this historical screen. This does not establish that all dispatches followed FEFO.</div>}
 {selected&&<div className="claim-candidate fefo-case-details" ref={details} role="region" aria-label="FEFO case details"><div className="panel-top"><h3>{selected.invoice_no}</h3><button className="secondary-button" onClick={()=>setSelected(null)}>Close details</button></div><Badge tone="warning">Potential FEFO exception · needs review</Badge><p>{selected.why_flagged}</p><p><strong>{selected.sold_batch}</strong> was supplied on {day(selected.invoice_date)}, expiring {day(selected.sold_expiry)}. Earlier batch <strong>{selected.earlier_batch}</strong> expires {day(selected.earlier_expiry)}.</p><p>Earlier-batch stock was {number(selected.before_packs)} packs on {day(selected.previous_snapshot)} and {number(selected.after_packs)} on {day(selected.following_snapshot)}. Observed outward up to the dispatch date was {number(selected.observed_prior_outward_packs)} packs.</p><p>The previous stock less observed outward leaves {number(selected.scenario_remainder_packs)} packs in the screen’s scenario. This is not confirmed availability at picking time.</p><h3>What to verify</h3><ul>{selected.next_steps.map(step=><li key={step}>{step}</li>)}</ul><Source label="Inspect original supply, stock and batch records" content={{case:selected,policy_reference:result.policy_reference,limits:result.limits,data_snapshot:result.data_snapshot}} onOpen={onOpen}/></div>}
 <div className="lookup-actions" ref={pager} aria-label="FEFO pagination" aria-busy={pending}><button className="secondary-button" disabled={pending||edited||result.page<=1} onClick={()=>void load({...applied,page:result.page-1},true)}>Previous</button><span className="small muted" role="status">{pending?'Loading page…':`Page ${result.page} of ${Math.max(1,Math.ceil(result.summary.signal_pairs/result.page_size))} · ${number(result.summary.signal_pairs)} pairs`}</span><button className="secondary-button" disabled={pending||edited||result.page*result.page_size>=result.summary.signal_pairs} onClick={()=>void load({...applied,page:result.page+1},true)}>Next</button></div>
 <details className="evidence-details"><summary>Screening method, exclusions and evidence to request</summary><p>Across the full review period, {number(result.summary.aging_only_pairs)} aging-only pairs did not pass conservative dispatch eligibility, and {number(result.summary.excluded_repeated_grain_pairs)} pairs were excluded for ambiguous snapshot grain. They are not included in the table above.</p>{result.limits.map(limit=><p key={limit}>{limit}</p>)}<p>Request WMS pick/proposal logs, receipt/GRN records, holds, quarantine and transfer records, stock reconciliation, supervisor overrides and written batch exceptions.</p><p>{result.policy_reference}</p><Source label="Inspect review provenance" content={{summary:result.summary,period:result.period,data_snapshot:result.data_snapshot}} onOpen={onOpen}/></details></>}
 </Panel>;
}
