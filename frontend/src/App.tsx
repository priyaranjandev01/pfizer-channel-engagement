import { useEffect, useState } from 'react';
import { Shell, navigation, type Page } from './components/Shell';
import { EvidenceDialog, type Evidence } from './components/ui';
import Overview from './pages/Overview';
import Claims from './pages/Claims';
import Mailbox from './pages/Mailbox';
import Batches from './pages/Batches';
import Stock from './pages/Stock';
import Schemes from './pages/Schemes';
import Savings from './pages/Savings';
import Chat from './pages/Chat';

function currentPage():Page {
  const value=window.location.hash.slice(1);
  return navigation.some(n=>n.id===value)?value as Page:'overview';
}
export default function App() {
  const [page,setPage]=useState<Page>(currentPage);const [evidence,setEvidence]=useState<Evidence|null>(null);
  useEffect(()=>{const change=()=>{setPage(currentPage());setEvidence(null);window.scrollTo(0,0);};window.addEventListener('hashchange',change);return()=>window.removeEventListener('hashchange',change);},[]);
  useEffect(()=>{document.title=`${navigation.find(n=>n.id===page)?.label} · Sankalp`;},[page]);
  const navigate=(target:Page)=>{window.location.hash=target;setPage(target);window.scrollTo(0,0);};
  return <><Shell page={page} navigate={navigate}>{page==='overview'?<Overview onOpen={setEvidence} navigate={navigate}/>:page==='claims'?<Claims onOpen={setEvidence}/>:page==='mailbox'?<Mailbox onOpen={setEvidence}/>:page==='batches'?<Batches onOpen={setEvidence}/>:page==='stock'?<Stock onOpen={setEvidence}/>:page==='savings'?<Savings onOpen={setEvidence} navigate={navigate}/>:page==='chat'?<Chat onOpen={setEvidence} navigate={navigate}/>:<Schemes onOpen={setEvidence}/>}</Shell><EvidenceDialog evidence={evidence} close={()=>setEvidence(null)}/></>;
}
