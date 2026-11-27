import { useEffect, useState } from 'react';
import { Download, RefreshCw, WifiOff, X } from 'lucide-react';

type InstallEvent=Event&{prompt:()=>Promise<void>;userChoice:Promise<{outcome:string}>};
export default function AppStatus(){
 const [offline,setOffline]=useState(!navigator.onLine);
 const [install,setInstall]=useState<InstallEvent|null>(null);
 const [update,setUpdate]=useState<ServiceWorkerRegistration|null>(null);
 const [dismissed,setDismissed]=useState(false);
 useEffect(()=>{
  const online=()=>setOffline(false), offline=()=>setOffline(true);
  const ready=(event:Event)=>setUpdate((event as CustomEvent<ServiceWorkerRegistration>).detail);
  const available=(event:Event)=>{event.preventDefault();setInstall(event as InstallEvent);};
  const installed=()=>setInstall(null);
  window.addEventListener('online',online);window.addEventListener('offline',offline);
  window.addEventListener('beforeinstallprompt',available);window.addEventListener('appinstalled',installed);
  window.addEventListener('sankalp:update',ready);
  return()=>{window.removeEventListener('online',online);window.removeEventListener('offline',offline);window.removeEventListener('beforeinstallprompt',available);window.removeEventListener('appinstalled',installed);window.removeEventListener('sankalp:update',ready);};
 },[]);
 async function installApp(){if(!install)return;await install.prompt();await install.userChoice;setInstall(null);}
 function refresh(){if(!update?.waiting)return;let reloading=false;navigator.serviceWorker.addEventListener('controllerchange',()=>{if(!reloading){reloading=true;window.location.reload();}},{once:true});update.waiting.postMessage('ACTIVATE_UPDATE');}
 return <>{offline&&<div className="app-offline" role="status"><WifiOff size={16}/> You’re offline. Reconnect to check records or use chat.</div>}
 {(update||(!dismissed&&install))&&!offline&&<div className="app-install" role="status">{update?<><RefreshCw size={17}/><span>An update is ready. Save your work before reloading.</span><button onClick={refresh}>Reload</button></>:<><Download size={17}/><span>Keep Sankalp handy.</span><button onClick={()=>void installApp()}>Install app</button><button aria-label="Dismiss install suggestion" onClick={()=>setDismissed(true)}><X size={15}/></button></>}</div>}</>;
}
