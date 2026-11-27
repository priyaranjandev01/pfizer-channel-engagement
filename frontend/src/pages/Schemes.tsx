import { useEffect, useRef, useState } from 'react';
import { ClipboardCheck, LoaderCircle } from 'lucide-react';
import { getSchemeCatalog, reviewScheme, type SchemeCatalog, type SchemeResult, type RuleCheck } from '../lib/api';
import { day, number } from '../lib/format';
import { Header, Panel, Notice, Badge, Source, type Evidence } from '../components/ui';

const labels:Record<string,string>={scheme_code:'Registered scheme code',stockist_identity:'Stockist identity',eligible_sku:'Eligible product',validity_window:'Invoice date',minimum_purchase:'Minimum purchase',free_quantity:'Free-pack entitlement',stock_norm:'Stockist stock confirmation',approvals_and_cap:'Approvals and quarterly cap'};
const outcomes={pass:'Record check passed',conflict:'Potential conflict',needs_review:'Needs clarification'};
export default function Schemes({onOpen}:{onOpen:(e:Evidence)=>void}) {
 const [catalog,setCatalog]=useState<SchemeCatalog|null>(null);
 const [code,setCode]=useState('QS-FY27Q2-A');const [sku,setSku]=useState('PFL1001');const [stockist,setStockist]=useState('');
 const [invoiceDate,setInvoiceDate]=useState('2026-09-24');const [paid,setPaid]=useState('');const [free,setFree]=useState('');
 const [result,setResult]=useState<SchemeResult|null>(null);const [error,setError]=useState('');const [pending,setPending]=useState(false);const [catalogPending,setCatalogPending]=useState(true);
 const active=useRef<AbortController|null>(null);const catalogActive=useRef<AbortController|null>(null);
 async function loadCatalog(){catalogActive.current?.abort();const c=new AbortController();catalogActive.current=c;setCatalogPending(true);setError('');
  try{const value=await getSchemeCatalog(c.signal);if(!c.signal.aborted)setCatalog(value);}catch(err){if(!c.signal.aborted)setError(err instanceof Error?err.message:'Could not load registered terms.');}
  finally{if(catalogActive.current===c){catalogActive.current=null;setCatalogPending(false);}}}
 useEffect(()=>{void loadCatalog();return()=>{active.current?.abort();catalogActive.current?.abort();};},[]);
 function clear(){active.current?.abort();active.current=null;setPending(false);setResult(null);setError('');}
 async function submit(){active.current?.abort();const c=new AbortController();active.current=c;setPending(true);setResult(null);setError('');
  try{const value=await reviewScheme({scheme_code:code,stockist_code:stockist,sku_code:sku,invoice_date:invoiceDate,paid_packs:Number(paid),...(free!==''?{proposed_free_packs:Number(free)}:{})},c.signal);if(!c.signal.aborted)setResult(value);}
  catch(err){if(!c.signal.aborted)setError(err instanceof Error?err.message:'Scheme review failed.');}
  finally{if(active.current===c){active.current=null;setPending(false);}}}
 const terms=catalog?.schemes.find(s=>s.scheme_code===code.trim().toUpperCase());
 const reviewed=result?.scheme_review;
 function inspect(rule:RuleCheck){const refs=new Set(rule.sources.filter(s=>s.source_kind==='csv').map(s=>`${s.source_file}:${s.source_row}`));return {check:rule,submitted_order:reviewed?.submitted_order,policy_source:reviewed?.policy_source,registered_terms:reviewed?.registered_terms,source_records:Object.fromEntries(Object.entries(result?.evidence||{}).map(([key,rows])=>[key,rows.filter(r=>refs.has(`${r.source_file}:${r.source_row}`))])),data_snapshot:result?.data_snapshot};}
 return <div className="scheme-page"><Header eyebrow="Commercial planning · registered offers" title="Scheme Review">Check a proposed order against its circular and purchase history. Findings support Sales and Finance review; they do not approve free goods.</Header>
 {catalogPending&&<p role="status">Loading registered schemes and master records…</p>}
 {error&&<div role="alert" className="review-error">{error}{!catalog&&<button className="secondary-button" onClick={()=>void loadCatalog()}>Retry loading terms</button>}</div>}
 {catalog&&<><div className="workspace-grid"><Panel><div className="panel-top"><h2>Proposed order</h2><Badge>Whole packs</Badge></div>
 <form onSubmit={e=>{e.preventDefault();void submit();}} onChange={clear}>
 <label className="field">Scheme code<input aria-label="Scheme code" list="scheme-codes" value={code} onChange={e=>setCode(e.target.value)} required maxLength={200}/><datalist id="scheme-codes">{catalog.schemes.map(s=><option key={s.scheme_code} value={s.scheme_code}>{s.circular}</option>)}</datalist></label>
 <label className="field">Product<select aria-label="Scheme product" value={sku} onChange={e=>setSku(e.target.value)}>{catalog.skus.map(s=><option key={s.source_row} value={s.values.sku_code}>{s.values.sku_code} · {s.values.product_description}</option>)}</select></label>
 <label className="field">Stockist<select aria-label="Scheme stockist" value={stockist} onChange={e=>setStockist(e.target.value)} required><option value="">Choose the invoiced stockist</option>{catalog.stockists.map(s=><option key={s.source_row} value={s.values.stockist_code}>{s.values.stockist_code} · {s.values.stockist_name}</option>)}</select></label>
 <div className="form-grid"><label className="field">Proposed paid packs<input aria-label="Proposed paid packs" type="number" min="1" max="1000000000" step="1" value={paid} onChange={e=>setPaid(e.target.value)} required/></label>
 <label className="field">Proposed free packs (optional)<input aria-label="Proposed free packs" type="number" min="0" max="1000000000" step="1" value={free} onChange={e=>setFree(e.target.value)} placeholder="Leave blank to calculate"/></label></div>
 <label className="field">Proposed invoice date<input aria-label="Proposed invoice date" type="date" value={invoiceDate} onChange={e=>setInvoiceDate(e.target.value)} required/></label>
 <button className="primary-button full" disabled={pending}>{pending?<LoaderCircle size={17} className="spin"/>:<ClipboardCheck size={17}/>} {pending?'Checking order…':'Review scheme order'}</button>
 </form><p className="small muted">Proposed values are user assertions. Purchase searches run locally; no hosted model is called.</p></Panel>
 <Panel><div className="panel-top"><h2>Registered terms</h2><Badge>{terms?.circular||'Circular needed'}</Badge></div>
 {terms?<><div className="terms-grid"><div><span>Invoice window · inclusive</span><strong>{day(terms.valid_from)} – {day(terms.valid_to)}</strong><p>Quarter-end only</p></div><div><span>Tier {terms.tier}</span><strong>{terms.paid_ratio} paid + {terms.free_ratio} free</strong><p>Listed SKUs only</p></div><div><span>Minimum order</span><strong>1.5 × monthly average</strong><p>Previous three months; paid/total basis needs confirmation</p></div><div><span>Product list</span><strong>{terms.eligible_skus.includes(sku)?'Selected SKU is listed':'Selected SKU is not listed'}</strong><p>{terms.eligible_skus.join(', ')}</p></div></div><Source label="Inspect registered circular and policy source" content={{terms,source:catalog.policy_source}} onOpen={onOpen}/></>:<Notice>This code is absent from the supplied register. You can review it, but eligibility requires its original circular.</Notice>}
 <div className="divider"/><h3>Confirm before approval</h3><ul className="plain-list"><li>Purchase basis, complete history and the three-month date interpretation.</li><li>Complete-block versus proportional entitlement and free-pack rounding.</li><li>Stockist closing stock, secondary sales and RSM confirmation.</li><li>Sales / Finance / NSM approval and CFO approval when above the quarterly cap.</li></ul></Panel></div>
 {pending&&<p role="status">Checking registered terms and observed purchases…</p>}
 {result&&reviewed&&<div className="scheme-results" aria-live="polite"><Panel><div className="panel-top"><h2>Order review findings</h2><Badge tone="warning">{reviewed.assessment==='potential_conflict'?'Potential conflicts':'Needs evidence / clarification'}</Badge></div><p className="muted">{result.message}</p>
 <div className="scheme-entitlement"><span>Conditional free-pack calculation</span><strong>{reviewed.conditional_free_packs===null?'Not established':`${number(reviewed.conditional_free_packs)} packs`}</strong><p className="small muted">A ratio result is not approved entitlement. Check the minimum-purchase and approval findings below.</p></div>
 {result.checks.map(rule=><details className="scheme-check" key={rule.rule_id} open={rule.outcome!=='pass'}><summary><strong>{labels[rule.rule_id]||rule.rule_id}</strong><Badge tone={rule.outcome==='pass'?'success':'warning'}>{outcomes[rule.outcome]}</Badge></summary><div><p>{rule.message}</p><p className="small muted">{rule.policy_reference}</p>{Object.keys(rule.calculations).length>0&&<dl className="scheme-calculations">{Object.entries(rule.calculations).map(([key,value])=><div key={key}><dt>{key.replaceAll('_',' ')}</dt><dd>{value}</dd></div>)}</dl>}{rule.assumptions.map(a=><p className="small muted" key={a}>{a}</p>)}<Source label="Inspect check and original records" content={inspect(rule)} onOpen={onOpen}/></div></details>)}
 </Panel><Panel><div className="panel-top"><h2>Observed purchase history</h2><Badge>Same stockist / SKU · all C&Fs</Badge></div><p className="muted">Three complete calendar months before the proposed invoice month. This is a provisional interpretation. Missing months do not prove zero purchases.</p>
 <div className="table-wrap"><table><thead><tr><th>Month</th><th>Paid packs observed</th><th>Paid + free observed</th><th>Included / raw rows</th></tr></thead><tbody>{reviewed.months.map(m=><tr key={m.month}><td>{m.month}</td><td>{m.paid_packs_observed??'Unknown'}</td><td>{m.paid_plus_free_observed??'Unknown'}</td><td>{m.included_rows} / {m.raw_rows}</td></tr>)}</tbody></table></div>
 {reviewed.history_issues.map(issue=><p className="small red-text" key={issue}>{issue}</p>)}<Source label="Inspect purchase history and coverage" content={{months:reviewed.months,purchase_records:result.evidence.purchase_records,invalid_date_records:result.evidence.invalid_date_records,data_snapshot:result.data_snapshot}} onOpen={onOpen}/>
 </Panel></div>}
 <Notice>Review only. No order or free goods are issued. Stockist sell-through, documentary approval and portfolio-wide quarterly spend require separate evidence.</Notice></>}
 </div>;
}
