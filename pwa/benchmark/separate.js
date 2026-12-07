/* Independent install-only prototype. Not a deployable SW.
 * Caller must select a new, inactive, release-specific staging cache.
 * Activation/fetch lifecycle and retry recovery must be validated before integration.
 */
async function installRelease({cacheStorage, fetcher, RequestClass, digest, scope, target, prefix, core, assets, concurrency=4}) {
  const startNames=await cacheStorage.keys();
  if(!target.startsWith(prefix)||startNames.includes(target))throw Error('target cache must be new and release-specific');
  const base=new URL(scope), known=new Set();
  const absolute=u=>{const x=new URL(u,base);if(x.origin!==base.origin||!x.pathname.startsWith(base.pathname))throw Error('outside scope');return x.href;};
  for(const a of [...core,...assets]){const u=absolute(a.url);if(known.has(u))throw Error('duplicate URL');known.add(u);if(!/^[0-9a-f]{64}$/.test(a.sha256)||!Number.isSafeInteger(a.bytes)||a.bytes<0)throw Error('invalid manifest');}
  for(const a of assets)if(!/\.(?:webp|png|svg|jpe?g|gif)$/i.test(new URL(a.url,scope).pathname))throw Error('invalid asset manifest');
  if(!Number.isInteger(concurrency)||concurrency<1||concurrency>8)throw Error('invalid concurrency');
  const sources=[];for(const n of startNames.filter(n=>n.startsWith(prefix)||LEGACY_CACHES.includes(n))){try{sources.push(await cacheStorage.open(n));}catch(_){/* old cache unavailable: fetch fresh */}}
  const stat={coreNetwork:0,coreNetworkBytes:0,assetNetwork:0,reused:0,assetNetworkBytes:0,reusedBytes:0};
  const verified=async(r,a)=>{if(!r||!r.ok||r.status!==200||r.type==='opaque'||r.type==='opaqueredirect')return false;try{const b=await r.clone().arrayBuffer();return b.byteLength===a.bytes&&(await digest(b))===a.sha256;}catch(_){return false;}};
  const targetCache=await cacheStorage.open(target);
  // Wait for every in-flight write before cleaning up an unsuccessful staging cache.
  async function bounded(list,fn){let i=0,error;async function worker(){while(!error&&i<list.length){const a=list[i++];try{await fn(a);}catch(e){error=e;}}}await Promise.all(Array.from({length:concurrency},worker));if(error)throw error;}
  try{
    await bounded(core,async a=>{const req=new RequestClass(absolute(a.url),{cache:'reload'});const src=a.source?new RequestClass(absolute(a.source),{cache:'reload'}):req;const r=await fetcher(src);if(!await verified(r,a))throw Error('core verification failed: '+a.url);const headers=new Headers();for(const k of ['content-type','content-language']){const v=r.headers.get(k);if(v)headers.set(k,v);}await targetCache.put(req,new Response(await r.arrayBuffer(),{status:200,headers}));stat.coreNetwork++;stat.coreNetworkBytes+=a.bytes;});
    await bounded(assets,async a=>{const req=new RequestClass(absolute(a.url),{cache:'reload'});let hit;for(const source of sources){let candidate;try{candidate=await source.match(req,{ignoreSearch:true});}catch(_){continue;}if(await verified(candidate,a)){hit=candidate;break;}}
      if(hit){await targetCache.put(req,hit);stat.reused++;stat.reusedBytes+=a.bytes;}
      else{const src=a.source?new RequestClass(absolute(a.source),{cache:'reload'}):req;const r=await fetcher(src);if(!await verified(r,a))throw Error('asset verification failed: '+a.url);await targetCache.put(req,r);stat.assetNetwork++;stat.assetNetworkBytes+=a.bytes;}
    });return stat;
  }catch(error){await cacheStorage.delete(target);throw error;}
}
if(typeof module!=='undefined')module.exports={installRelease};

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
 if(previous.length)for(const n of LEGACY_CACHES)if((await caches.keys()).includes(n))await caches.delete(n);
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
