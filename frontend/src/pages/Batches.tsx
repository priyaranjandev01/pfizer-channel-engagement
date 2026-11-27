import { useEffect, useRef, useState } from 'react';
import { Search, ArrowRight, PackageSearch, LoaderCircle } from 'lucide-react';
import { day, number } from '../lib/format';
import { getBatchIntelligence, type BatchResult, type SourceRecord } from '../lib/api';
import { Header, Panel, Badge, Source, Notice, type Evidence } from '../components/ui';

const PAGE_SIZE = 25;
const quantity = (value: string) => value && Number.isFinite(Number(value)) ? number(value) : value || 'Not recorded';
const price = (value: string) => value && Number.isFinite(Number(value))
  ? new Intl.NumberFormat('en-IN',{style:'currency',currency:'INR',minimumFractionDigits:2,maximumFractionDigits:2}).format(Number(value)) : 'Not recorded';

function History({kind,rows,rawCount,stockists,onOpen}:{kind:'sales'|'claims';rows:SourceRecord[];rawCount:number;stockists:SourceRecord[];onOpen:(e:Evidence)=>void}) {
  const [page,setPage] = useState(1);
  const pages = Math.max(1,Math.ceil(rows.length/PAGE_SIZE));
  const visible = rows.slice((page-1)*PAGE_SIZE,page*PAGE_SIZE);
  function stockist(code:string) {
    const matches = stockists.filter(row=>row.provisional_analysis_included && row.values.stockist_code===code);
    return <>{code}<small>{matches.length===1 ? matches[0].values.stockist_name : 'Name not established'}</small></>;
  }
  return <Panel><div className="panel-top"><h2>{kind==='sales'?'Observed primary supply':'Related claims'}</h2><Badge>{rows.length} visible / {rawCount} source rows</Badge></div>
    <div className="table-wrap batch-history-table"><table><thead><tr><th>{kind==='sales'?'Invoice':'Claim'}</th><th>Date</th><th>Stockist</th><th>Billing C&F / SKU</th><th>{kind==='sales'?'Paid + free packs':'Claimed packs'}</th>{kind==='claims'&&<><th>Recorded status</th><th>Credit note</th></>}<th>Evidence</th></tr></thead>
      <tbody>{visible.map(row=><tr key={`${row.source_file}-${row.source_row}`}><td className="mono">{kind==='sales'?row.values.invoice_no:row.values.claim_no}{!row.provisional_analysis_included&&<small>Flagged repeat · excluded from default view</small>}</td>
        <td>{day(kind==='sales'?row.values.invoice_date:row.values.claim_date)}</td><td>{stockist(row.values.stockist_code)}</td><td>{row.values.cnf_code}<small>{row.values.sku_code}</small></td>
        <td>{kind==='sales'?`${quantity(row.values.invoiced_qty)} + ${quantity(row.values.free_qty)} free`:quantity(row.values.qty_claimed)}</td>
        {kind==='claims'&&<><td>{row.values.status||'Not recorded'}</td><td>{row.values.credit_note_no||'Not recorded'}{row.values.credit_note_date&&<small>{day(row.values.credit_note_date)}</small>}</td></>}
        <td><Source label={`${row.source_file} · row ${row.source_row}`} content={row} onOpen={onOpen}/></td></tr>)}</tbody></table>
      {!rows.length&&<div className="no-results">No {kind==='sales'?'supply':'claim'} rows found in the available view.</div>}</div>
    <div className="lookup-actions" aria-label={`${kind} pagination`}><button className="secondary-button" disabled={page<=1} onClick={()=>setPage(value=>value-1)}>Previous</button><span className="small muted">Page {page} of {pages} · {rows.length?`${(page-1)*PAGE_SIZE+1}–${Math.min(page*PAGE_SIZE,rows.length)}`:'0'} of {rows.length} rows</span><button className="secondary-button" disabled={page>=pages} onClick={()=>setPage(value=>value+1)}>Next</button></div>
    <p className="small muted">{kind==='sales'?'Observed supply is not current stock, consumption or remaining return entitlement.':'A related claim is not proof of a duplicate credit. Credit-note issuance does not prove receipt.'}</p>
  </Panel>;
}

export default function Batches({onOpen}:{onOpen:(e:Evidence)=>void}) {
  const [query,setQuery]=useState('K2300101');
  const [result,setResult]=useState<BatchResult|null>(null);
  const [error,setError]=useState('');
  const [pending,setPending]=useState(false);
  const [showRepeats,setShowRepeats]=useState(false);
  const active=useRef<AbortController|null>(null);
  const heading=useRef<HTMLHeadingElement|null>(null);
  useEffect(()=>()=>active.current?.abort(),[]);
  useEffect(()=>{if(result) heading.current?.focus();},[result]);
  function edit(value:string) {
    active.current?.abort(); active.current=null; setPending(false); setQuery(value); setResult(null); setError(''); setShowRepeats(false);
  }
  async function find(value:string) {
    const batch=value.trim().toUpperCase();
    if(!batch) return;
    active.current?.abort(); const controller=new AbortController(); active.current=controller;
    setQuery(batch);setResult(null);setError('');setPending(true);setShowRepeats(false);
    try {const response=await getBatchIntelligence(batch,controller.signal);if(!controller.signal.aborted)setResult(response);}
    catch(err){if(!controller.signal.aborted)setError(err instanceof Error?err.message:'Batch lookup failed.');}
    finally{if(active.current===controller){active.current=null;setPending(false);}}
  }
  const master=result?.status==='batch_found'?result.evidence.batch_records.find(row=>row.provisional_analysis_included):undefined;
  const sku=result?.status==='batch_found'?result.evidence.sku_records.find(row=>row.provisional_analysis_included):undefined;
  const rows=(kind:'sales_records'|'claim_records')=>(result?.evidence[kind]||[]).filter(row=>showRepeats||row.provisional_analysis_included);
  return <><Header eyebrow="Traceability · source records" title="Batch Intelligence">Search an exact batch number to see its product, expiry, observed supply and related claims.</Header>
    <form className="batch-search" onSubmit={event=>{event.preventDefault();void find(query);}}><div className="search-field"><Search size={20}/><input aria-label="Batch number" required maxLength={200} value={query} onChange={event=>edit(event.target.value)} placeholder="Enter an exact batch number"/></div><button className="primary-button" disabled={pending}>{pending?<LoaderCircle size={16} className="spin"/>:<ArrowRight size={16}/>} {pending?'Finding batch…':'Find batch'}</button></form>
    <div className="sample-chips">{['K2300101','A2530386','J2440123'].map(code=><button className="chip" disabled={pending} key={code} onClick={()=>void find(code)}>{code}</button>)}</div>
    {pending&&<p role="status">Reading the validated master, sales and claims records…</p>}
    {error&&<div className="review-error" role="alert">{error}</div>}
    {!result&&!pending&&!error&&<Panel><div className="review-intro"><PackageSearch size={40}/><h3>Find a batch</h3><p>Choose an example above or enter a batch number. Results come from the backend, with original CSV row references.</p></div></Panel>}
    {result&&<><Panel className="batch-hero"><div><span className="mono small muted">{result.batch_summary.batch_no}{master?` · ${master.values.sku_code}`:''}</span>
      <h2 ref={heading} tabIndex={-1}>{result.status==='batch_not_found'?'Batch not found':sku?sku.values.product_description:'Batch identity needs review'}</h2>
      <p className="muted">{sku?sku.values.pack:result.message}</p>
      {result.evidence.batch_records.map(row=><Source key={row.source_row} label={`batch_master.csv · row ${row.source_row}`} content={row} onOpen={onOpen}/>)}
      {result.evidence.sku_records.map(row=><Source key={row.source_row} label={`sku_master.csv · row ${row.source_row}`} content={row} onOpen={onOpen}/>)}</div>
      {master&&sku&&<div className="batch-facts"><div><span>Manufactured</span><strong>{day(master.values.mfg_date)}</strong></div><div><span>Recorded expiry</span><strong>{day(master.values.expiry_date)}</strong></div><div><span>Master PTS / pack</span><strong>{price(sku.values.pts_inr)}</strong></div></div>}</Panel>
      {result.status!=='batch_not_found'&&<><label className="confirmation-check"><input type="checkbox" checked={showRepeats} onChange={event=>setShowRepeats(event.target.checked)}/>Include flagged repeat rows (excluded from the default view)</label>
        <History key={`sales-${result.request_id}-${showRepeats}`} kind="sales" rows={rows('sales_records')} rawCount={result.batch_summary.sales_rows} stockists={result.evidence.stockist_records} onOpen={onOpen}/>
        <History key={`claims-${result.request_id}-${showRepeats}`} kind="claims" rows={rows('claim_records')} rawCount={result.batch_summary.claim_rows} stockists={result.evidence.stockist_records} onOpen={onOpen}/></>}
      <Notice>{result.message} This is a static record lookup, not a stock balance or approval.</Notice>
      <details className="evidence-details"><summary>Data coverage, warnings and complete source evidence</summary>{result.warnings.map(warning=><p key={warning}>{warning}</p>)}<p>Latest invoice date in supplied sales: {day(result.data_snapshot.date_ranges?.['primary_sales.invoice_date']?.max||'')}. Latest claim date: {day(result.data_snapshot.date_ranges?.['expiry_claims.claim_date']?.max||'')}.</p><Source label="View complete lookup evidence and dataset hashes" content={result} onOpen={onOpen}/></details>
    </>}
  </>;
}
