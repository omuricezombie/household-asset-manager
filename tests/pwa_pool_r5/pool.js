/* Independent prototype. Single registration per scope; not production code. */
const scope=self.registration.scope, base=new URL(scope), prefix='household-pool-lab-'+encodeURIComponent(base.pathname)+'-', target=prefix+'gen-'+RELEASE, poolName=prefix+'objects';
const complete=new URL('__pool_complete__',scope).href, activated=new URL('__pool_activated__',scope).href;
const absolute=u=>{const x=new URL(u,scope);if(x.origin!==base.origin||!x.pathname.startsWith(base.pathname))throw Error('outside scope');return x.href;};
const type=a=>({webp:'image/webp',png:'image/png',svg:'image/svg+xml',jpg:'image/jpeg',jpeg:'image/jpeg',gif:'image/gif'})[new URL(a.url,scope).pathname.split('.').pop().toLowerCase()];
const key=a=>absolute('__pool_object__/'+a.sha256+'-'+type(a).replace('/','-'));
const core=new Map(MANIFEST.core.map(a=>[absolute(a.url),a])), assets=new Map(MANIFEST.assets.map(a=>[absolute(a.url),a]));
const paths=new Set([...core.keys(),...assets.keys()].map(u=>new URL(u).pathname));
const digest=async b=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',b)),x=>x.toString(16).padStart(2,'0')).join('');
async function checked(r,a){if(!r||r.status!==200||r.type==='opaque'||r.type==='opaqueredirect')return null;try{const b=await r.arrayBuffer();return b.byteLength===a.bytes&&await digest(b)===a.sha256?b:null;}catch(_){return null;}}
const objResponse=(b,a)=>new Response(b,{headers:{'content-type':type(a)}});
async function network(a){const r=await fetch(new Request(absolute(a.source||a.url),{cache:'reload'}));const b=await checked(r.clone(),a);if(b===null)throw Error('verification '+a.url);return {b,r};}
async function markers(){let out=[];for(const n of await caches.keys()){if(!n.startsWith(prefix+'gen-'))continue;const c=await caches.open(n),r=await c.match(complete),t=await c.match(activated);if(r){const m=await r.json();if(m.release!==n.slice((prefix+'gen-').length)||!Array.isArray(m.objects)||m.objects.some(k=>typeof k!=='string'||!k.startsWith(absolute('__pool_object__/'))))throw Error('invalid marker');out.push({name:n,objects:m.objects,time:t?Number(await t.text()):0});}}return out;}
async function pruneObjects(){const live=new Set((await markers()).flatMap(m=>m.objects));const p=await caches.open(poolName);for(const r of await p.keys())if(!live.has(r.url))await p.delete(r);}
async function install(){
 const names=await caches.keys();if(names.includes(target)){const c=await caches.open(target);if(await c.match(complete))throw Error('immutable generation already complete');await caches.delete(target);}
 const c=await caches.open(target),p=await caches.open(poolName);const stats={coreNetwork:0,assetNetwork:0,legacyReuse:0,poolReuse:0,uniqueObjects:0};
 try{
  for(const [u,a] of core){const {b,r}=await network(a);const headers=new Headers();for(const k of ['content-type','content-language']){let v=r.headers.get(k);if(v)headers.set(k,v);}await c.put(u,new Response(b,{headers}));stats.coreNetwork++;}
  const seen=new Set();const legacy=names.includes(LEGACY_CACHE)?await caches.open(LEGACY_CACHE):null;
  for(const [u,a] of assets){if(!type(a))throw Error('invalid image type');const k=key(a);if(seen.has(k))continue;seen.add(k);let b=await checked(await p.match(k),a);if(b!==null){stats.poolReuse++;continue;}
   if(legacy)b=await checked(await legacy.match(u,{ignoreSearch:true}),a);
   if(b!==null){stats.legacyReuse++;}else{b=(await network(a)).b;stats.assetNetwork++;}
   await p.put(k,objResponse(b,a));
  }
  stats.uniqueObjects=seen.size;await c.put(complete,new Response(JSON.stringify({release:RELEASE,objects:[...seen],stats})));
 }catch(e){await caches.delete(target);/* no destructive pool GC during install: old worker may still use it */throw e;}
}
async function activate(){const c=await caches.open(target);if(!await c.match(complete))throw Error('missing marker');await c.put(activated,new Response(String(Date.now())));const previous=(await markers()).filter(m=>m.name!==target&&m.time>0).sort((a,b)=>b.time-a.time);const keep=new Set([target,...previous.slice(0,1).map(m=>m.name)]);for(const n of await caches.keys())if(n.startsWith(prefix+'gen-')&&!keep.has(n))await caches.delete(n);if(previous.length&&(await caches.keys()).includes(LEGACY_CACHE))await caches.delete(LEGACY_CACHE);await pruneObjects();}
async function serve(req){const u=new URL(req.url);const shell=req.mode==='navigate'&&(u.pathname===base.pathname||u.pathname===new URL('index.html',scope).pathname);const cu=shell?absolute('index.html'):u.href;const a=core.get(cu);if(a){const c=await caches.open(target);let r=await c.match(cu);if(await checked(r?.clone(),a)!==null)return r;try{const {b,r:n}=await network(a);const v=new Response(b,{headers:{'content-type':n.headers.get('content-type')||'application/octet-stream'}});try{await c.put(cu,v.clone());}catch(_){}return v;}catch(_){return Response.error();}}
 const asset=assets.get(u.href);if(asset){const p=await caches.open(poolName),k=key(asset);let r=await p.match(k);if(await checked(r?.clone(),asset)!==null)return r;try{const {b}=await network(asset);const v=objResponse(b,asset);try{await p.put(k,v.clone());}catch(_){}return v;}catch(_){return Response.error();}}
 if(paths.has(u.pathname))return Response.error();return fetch(req);}
self.addEventListener('install',e=>e.waitUntil(install()));self.addEventListener('activate',e=>e.waitUntil(activate()));self.addEventListener('fetch',e=>{const u=new URL(e.request.url);if(e.request.method==='GET'&&u.origin===base.origin&&u.pathname.startsWith(base.pathname))e.respondWith(serve(e.request));});
