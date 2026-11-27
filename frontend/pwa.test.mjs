import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';

function worker({online=true}={}){
 const events={},writes=[],removed=[];
 const context={URL,Response,fetch:async()=>{if(!online)throw Error('offline');return new Response('online');},
  caches:{open:async name=>({add:async path=>writes.push([name,path])}),
   keys:async()=>['another-app','sankalp-offline-v0','sankalp-offline-v1'],
   delete:async name=>removed.push(name),match:async()=>new Response('offline fallback')},
  self:{location:{origin:'https://sankalp.example'},clients:{claim:async()=>{}},
   skipWaiting:()=>{},addEventListener:(name,handler)=>events[name]=handler}};
 vm.runInNewContext(readFileSync(new URL('./public/sw.js',import.meta.url),'utf8'),context);
 return {events,writes,removed};
}
test('PWA caches only its generic offline page',async()=>{
 const w=worker();let done;w.events.install({waitUntil:p=>done=p});await done;
 assert.deepEqual(w.writes,[['sankalp-offline-v1','/offline.html']]);
});
test('API, writes, cross-origin and assets bypass service worker handling',()=>{
 const w=worker();
 for(const request of [
  {url:'https://sankalp.example/api/chat',method:'POST',mode:'navigate'},
  {url:'https://sankalp.example/api/overview',method:'GET',mode:'navigate'},
  {url:'https://sankalp.example/manifest.webmanifest',method:'GET',mode:'cors'},
  {url:'https://other.example/',method:'GET',mode:'navigate'}]){
  w.events.fetch({request,respondWith:()=>assert.fail('Must not intercept this request')});
 }
});
test('Offline navigation shows the generic reconnect page',async()=>{
 const w=worker({online:false});let response;
 w.events.fetch({request:{url:'https://sankalp.example/',method:'GET',mode:'navigate'},respondWith:p=>response=p});
 assert.equal(await (await response).text(),'offline fallback');assert.deepEqual(w.writes,[]);
});
test('Online navigation fetches fresh content without storing data',async()=>{
 const w=worker();let response;
 w.events.fetch({request:{url:'https://sankalp.example/',method:'GET',mode:'navigate'},respondWith:p=>response=p});
 assert.equal(await (await response).text(),'online');assert.deepEqual(w.writes,[]);
});
test('Activation removes only obsolete Sankalp offline caches',async()=>{
 const w=worker();let done;w.events.activate({waitUntil:p=>done=p});await done;
 assert.deepEqual(w.removed,['sankalp-offline-v0']);
});
test('Manifest references correctly sized install icons and a scoped start URL',()=>{
 const manifest=JSON.parse(readFileSync(new URL('./public/manifest.webmanifest',import.meta.url),'utf8'));
 assert.equal(manifest.display,'standalone');assert.equal(manifest.start_url,'/#overview');
 for(const size of [192,512]){
  const icon=manifest.icons.find(icon=>icon.sizes===`${size}x${size}`);assert.ok(icon);
  const png=readFileSync(new URL(`./public${icon.src}`,import.meta.url));
  assert.equal(png.readUInt32BE(16),size);assert.equal(png.readUInt32BE(20),size);
 }
});
