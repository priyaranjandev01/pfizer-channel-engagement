import { useEffect, useRef, useState } from 'react';
import { Send, LoaderCircle, MessageSquare, RotateCcw, Eye } from 'lucide-react';
import { askChat, type ChatMessage, type ChatResult } from '../lib/api';
import { Header, Panel, Badge, Source, type Evidence } from '../components/ui';
import type { Page } from '../components/Shell';

type Turn=ChatMessage&{id:number;result?:ChatResult;error?:boolean};
const starters=['What is the status of CLM-2608-02345?','Audit claim CLM-2605-04488. What evidence is missing?',
 'Trace batch A2530386 and explain its expiry and claim history.','Show stockouts by location in the latest snapshot.',
 'Explain the savings opportunities and their assumptions.','Which scheme codes are registered for September 2026?'];

function Answer({text}:{text:string}) {
 return <>{text.split(/(\*\*[^*\n]+\*\*)/g).map((part,index)=>part.startsWith('**')&&part.endsWith('**')?<strong key={index}>{part.slice(2,-2)}</strong>:part)}</>;
}

const labels:Record<string,string>={claim_no:'Claim',claim_date:'Claim date',stockist_code:'Stockist',claim_type:'Type',qty_claimed:'Claimed packs',status:'Recorded status',credit_note_no:'Credit note',credit_note_date:'Credit date',invoice_no:'Invoice',invoice_date:'Invoice date',sku_code:'SKU',invoiced_qty:'Paid packs',free_qty:'Free packs',included:'Included in analysis',source_file:'Source',source_row:'Original row'};
function HistorySection({section}:{section:NonNullable<ChatResult['structured']>['sections'][number]}) {
 const [page,setPage]=useState(0);const size=6;const pages=Math.max(1,Math.ceil(section.rows.length/size));
 return <details className="chat-result-section" open={section.title==='Recorded claim history'}><summary>{section.title} · {section.rows.length} source rows <span>{section.evidence_ids.map(id=>`[${id}]`).join(' ')}</span></summary>
 <p className="small muted">{section.text}</p>{section.rows.length>0&&<><div className="chat-history-scroll"><table><thead><tr>{section.columns.map(c=><th key={c}>{labels[c]||c}</th>)}</tr></thead><tbody>{section.rows.slice(page*size,(page+1)*size).map((row,index)=><tr key={`${row.source_file}-${row.source_row}-${index}`}>{section.columns.map(c=><td key={c}>{c==='included'?(row[c]?'Yes':'Flagged repeat'):String(row[c]??'')||'—'}</td>)}</tr>)}</tbody></table></div><div className="chat-history-pagination"><button className="secondary-button" disabled={page===0} onClick={()=>setPage(p=>p-1)}>Previous</button><span className="small muted">Page {page+1} of {pages} · {section.rows.length} rows</span><button className="secondary-button" disabled={page+1>=pages} onClick={()=>setPage(p=>p+1)}>Next</button></div></>}</details>;
}
function StructuredResponse({result}:{result:ChatResult}) {
 const output=result.structured;
 if(!output)return <Answer text={result.answer}/>;
 return <><Answer text={output.summary}/><div className="chat-coverage"><Badge tone={output.lookup_completed?'success':'warning'}>{output.lookup_completed?'Records checked':'Lookup incomplete'}</Badge><Badge tone={output.coverage==='partial'?'warning':'neutral'}>{output.coverage==='partial'?'Evidence gaps remain':output.coverage==='no_records_checked'?'More details needed':'Returned records shown'}</Badge></div>
 {output.sections.map((section,index)=>section.kind==='history'?<HistorySection section={section} key={index}/>:<details className="chat-result-section" key={index} open><summary>{section.title} <span>{section.evidence_ids.map(id=>`[${id}]`).join(' ')}</span></summary><div className="chat-answer"><Answer text={section.text}/></div></details>)}
 {!!output.missing_information.length&&<details className="chat-result-section"><summary>Missing evidence and next steps · {output.missing_information.length}</summary><ul>{output.missing_information.map((item,index)=><li key={index}>{item}</li>)}</ul></details>}</>;
}

export default function Chat({onOpen,navigate}:{onOpen:(e:Evidence)=>void;navigate:(p:Page)=>void}) {
 const [turns,setTurns]=useState<Turn[]>([]);const [draft,setDraft]=useState('');const [pending,setPending]=useState(false);
 const active=useRef<AbortController|null>(null);const sequence=useRef(0);const conversation=useRef<HTMLDivElement|null>(null);
 useEffect(()=>()=>active.current?.abort(),[]);
 // The document is the only vertical scroll area. Start at the latest reply
 // instead of jumping past the beginning of a long findings/history section.
 useEffect(()=>{conversation.current?.querySelector('article:last-of-type')?.scrollIntoView({block:'start'});},[turns]);
 function clear(){active.current?.abort();active.current=null;setPending(false);setTurns([]);setDraft('');}
 async function send(text=draft){const question=text.trim();if(!question||pending||question.length>4000)return;
  const controller=new AbortController();active.current=controller;
  const history=turns.filter(t=>!t.error&&t.result?.state!=='unavailable').slice(-8).map(t=>({role:t.role,content:t.content.slice(0,6000)}));
  // Keep total context within the server boundary without changing the new question.
  while(history.reduce((n,t)=>n+t.content.length,0)>24000)history.shift();
  setTurns(value=>[...value,{id:++sequence.current,role:'user',content:question}]);setDraft('');setPending(true);
  try{const result=await askChat(question,history,controller.signal,true);if(!controller.signal.aborted)setTurns(value=>[...value,{id:++sequence.current,role:'assistant',content:result.answer,result}]);}
  catch(error){if(!controller.signal.aborted)setTurns(value=>[...value,{id:++sequence.current,role:'assistant',content:error instanceof Error?error.message:'Chat failed. Please try again.',error:true}]);}
  finally{if(active.current===controller){active.current=null;setPending(false);}}}
 return <div className="chat-page"><Header eyebrow="Ask Sankalp · hosted explanation" title="Ask Sankalp">Ask about claims, batches, stock, schemes or savings. Python checks the records; the hosted model chooses tools and explains their results.</Header>
 <Panel className="chat-workspace"><div className="panel-top"><div className="chat-heading"><MessageSquare size={20}/><h2>Conversation</h2><Badge>Read-only tools</Badge></div><button className="secondary-button" onClick={clear}><RotateCcw size={14}/> New chat</button></div>
 {!turns.length&&<div className="chat-starters"><h3>Start with a question</h3>{starters.map(question=><button className="chat-starter" key={question} onClick={()=>void send(question)} disabled={pending}>{question}</button>)}</div>}
 <div className="chat-conversation" ref={conversation} role="log" aria-label="Conversation" aria-live="polite">{turns.map(turn=><article className={`chat-turn ${turn.role} ${turn.error?'chat-failed':''}`} key={turn.id}><div className="chat-speaker">{turn.role==='user'?'You':'Sankalp'}</div><div className="chat-answer">{turn.result?<StructuredResponse result={turn.result}/>:turn.role==='assistant'?<Answer text={turn.content}/>:turn.content}</div>
 {turn.result&&<><div className="chat-usage"><Badge tone={turn.result.state==='ready'?'success':'warning'}>{turn.result.state.replaceAll('_',' ')}</Badge><span>{turn.result.tool_calls.length} tool {turn.result.tool_calls.length===1?'call':'calls'} · {turn.result.model_calls} model {turn.result.model_calls===1?'call':'calls'}</span><button className="chat-inspect-calls" aria-label="View model and tool calls" title="View model and tool calls" onClick={()=>onOpen({title:'Model and tool calls',content:{provider:turn.result?.provider||'Not reported',model_calls:turn.result?.model_call_details?.length?turn.result.model_call_details:'Not reported for this response. Ask again after restarting the updated backend.',tool_calls:turn.result?.tool_calls,totals:{model_calls:turn.result?.model_calls,tool_calls:turn.result?.tool_calls.length,input_tokens:turn.result?.input_tokens,output_tokens:turn.result?.output_tokens}}})}><Eye size={15}/><span>View calls</span></button></div>
 <div className="chat-sources">{turn.result.tool_calls.map(tool=><div className="chat-tool" key={tool.id}><Source label={`[${tool.id}] ${tool.name.replaceAll('_',' ')}`} content={tool} onOpen={onOpen}/>{tool.status==='error'&&<Badge tone="warning">Lookup needs attention</Badge>}</div>)}</div>
 <details className="chat-details"><summary>Model usage and explanation limits</summary><p className="small muted">Input tokens: {turn.result.input_tokens} · Output tokens: {turn.result.output_tokens}</p>{turn.result.warnings.map(w=><p className="small muted" key={w}>{w}</p>)}</details></>}
 </article>)}{pending&&<div className="chat-pending" role="status"><LoaderCircle size={18} className="spin"/> Checking available records and preparing an explanation…</div>}</div>
 <form className="chat-composer" onSubmit={e=>{e.preventDefault();void send();}}><label htmlFor="chat-question" className="chat-input-label">Your question</label><textarea id="chat-question" aria-label="Your question" aria-describedby="chat-keyboard-hint" placeholder="Ask about a claim, batch, stock location, scheme or savings opportunity…" value={draft} onChange={e=>setDraft(e.target.value)} onKeyDown={e=>{
  if(e.key==='Enter'&&!e.shiftKey&&!e.nativeEvent.isComposing&&e.nativeEvent.keyCode!==229){
   e.preventDefault();
   if(!e.repeat)e.currentTarget.form?.requestSubmit();
  }
 }} maxLength={4000} rows={2} disabled={pending}/><button className="primary-button" disabled={pending||!draft.trim()}>{pending?<LoaderCircle size={17} className="spin"/>:<Send size={17}/>} {pending?'Checking…':'Ask Sankalp'}</button></form>
 <p id="chat-keyboard-hint" className="small muted">Enter to send · Shift+Enter for a new line.</p>
 <p className="small muted">Provide exact references where possible. Conversation history stays in this page and clears when you leave or start a new chat.</p></Panel>
 <div className="chat-workflow-links"><span className="small muted">For structured review:</span>{([['claims','Claims Auditor'],['mailbox','Claims Mailbox'],['stock','Stock & Allocation'],['schemes','Scheme Review'],['savings','Savings & Opportunities']] as [Page,string][]).map(([page,label])=><button className="secondary-button" key={page} onClick={()=>navigate(page)}>{label}</button>)}</div>
 </div>;
}
