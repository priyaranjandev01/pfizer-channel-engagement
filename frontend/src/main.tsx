import React from 'react';
import { createRoot } from 'react-dom/client';
import App from './App';
import AppStatus from './components/AppStatus';
import './styles.css';

createRoot(document.getElementById('root')!).render(<React.StrictMode><AppStatus/><App /></React.StrictMode>);

if(import.meta.env.PROD && 'serviceWorker' in navigator){
 window.addEventListener('load',()=>{
  void navigator.serviceWorker.register('/sw.js',{updateViaCache:'none'}).then(registration=>{
   const notify=()=>window.dispatchEvent(new CustomEvent('sankalp:update',{detail:registration}));
   if(registration.waiting)notify();
   registration.addEventListener('updatefound',()=>{
    const worker=registration.installing;
    worker?.addEventListener('statechange',()=>{if(worker.state==='installed'&&navigator.serviceWorker.controller)notify();});
   });
  }).catch(()=>{ /* The online application remains usable if installation is unavailable. */ });
 });
}
