/* r2 isolated prototype: generated immutable release manifest and cache id. */
const scope=self.registration.scope, base=new URL(scope), prefix='household-pwa-lab-'+encodeURIComponent(base.pathname)+'-';
const target=prefix+RELEASE, complete=new URL('__pwa_lab_complete__',scope).href, activated=new URL('__pwa_lab_activated__',scope).href;
const entries=[...MANIFEST.core,...MANIFEST.assets];
const urls=new Map(entries.map(a=>[new URL(a.url,scope).href,a]));
const paths=new Set([...urls.keys()].map(u=>new URL(u).pathname));
const index=new URL('index.html',scope).href;
const digest=async b=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',b)),x=>x.toString(16).padStart(2,'0')).join('');
const matches=async(r,a)=>{if(!r||r.status!==200||r.type==='opaque'||r.type==='opaqueredirect')return false;const b=await r.arrayBuffer();return b.byteLength===a.bytes&&await digest(b)===a.sha256;};
async function install(){
 const names=await caches.keys();
 if(names.includes(target)){
  const c=await caches.open(target);
  if(await c.match(complete)){
   // Same immutable build re-registered: never overwrite a completed cache.
   for(const [u,a] of urls)if(!await matches(await c.match(u),a))throw Error('completed cache damaged: '+u);
   return;
  }
  // A previous interrupted install of this unique generation never became active.
  await caches.delete(target);
 }
 const stats=await installRelease({cacheStorage:caches,fetcher:r=>fetch(r),RequestClass:Request,digest,scope,target,prefix,core:MANIFEST.core,assets:MANIFEST.assets});
 try{const c=await caches.open(target);await c.put(complete,new Response(JSON.stringify({release:RELEASE,stats})));}
 catch(e){await caches.delete(target);throw e;}
}
async function activate(){
 const c=await caches.open(target);if(!await c.match(complete))throw Error('incomplete release');
 await c.put(activated,new Response(String(Date.now())));
 // Natural activation: no clients of the previous worker remain. Keep one previous
 // activated generation for rollback/reuse. Do not touch unrelated cache namespaces.
 const previous=[];for(const n of await caches.keys()){
  if(n===target||!n.startsWith(prefix))continue;
  const old=await caches.open(n);const a=await old.match(activated);
  if(a&&await old.match(complete))previous.push([n,Number(await a.text())]);
 }
 previous.sort((a,b)=>b[1]-a[1]);
 const keep=new Set([target,...previous.slice(0,1).map(a=>a[0])]);
 for(const [n] of previous)if(!keep.has(n))await caches.delete(n);
 // No claim: an uncontrolled page may have loaded a different server version.
}
async function serve(request){
 const u=new URL(request.url);const c=await caches.open(target);
 // Always serve this worker's coherent shell, even while an update is waiting.
 if(request.mode==='navigate'&&(u.pathname===base.pathname||u.pathname===new URL(index).pathname))return (await c.match(index))||Response.error();
 if(urls.has(u.href))return (await c.match(request))||Response.error();
 // A known file with a different version query must not leak new server bytes.
 if(paths.has(u.pathname))return Response.error();
 return fetch(request);
}
self.addEventListener('install',e=>e.waitUntil(install()));
self.addEventListener('activate',e=>e.waitUntil(activate()));
self.addEventListener('fetch',e=>{const u=new URL(e.request.url);if(e.request.method==='GET'&&u.origin===base.origin&&u.pathname.startsWith(base.pathname))e.respondWith(serve(e.request));});
