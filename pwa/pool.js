/* r12 independent final audit prototype. Not production code. */
const scope=self.registration.scope, base=new URL(scope), basePrefix='household-pool-lab-'+encodeURIComponent(base.pathname)+'-', prefix=basePrefix+(typeof POOL_EPOCH==='undefined'?'':POOL_EPOCH+'-'), target=prefix+'gen-'+RELEASE, poolName=prefix+'objects';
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
// A small, checksummed control record is independent of the disposable core cache.
// One registration per scope. All mutations (including read repair) use the same Web Lock.
const ledgerName=prefix+'ledger',ledgerURL=absolute('__pool_ledger__'),genPrefix=prefix+'gen-';
const bytes=s=>new TextEncoder().encode(s), hashText=s=>digest(bytes(s));
const releaseOK=r=>typeof r==='string'&&/^[A-Za-z0-9._-]{1,80}$/.test(r);
const objectOK=k=>typeof k==='string'&&k.startsWith(absolute('__pool_object__/'))&&/^[a-f0-9]{64}-image-(webp|png|svg\+xml|jpeg|gif)$/.test(k.slice(absolute('__pool_object__/').length));
const ownObjects=[...new Set([...assets.values()].map(key))].sort();
const identity=()=>hashText(JSON.stringify(MANIFEST));
const blank=()=>({version:1,active:null,prior:null,pending:null,retired:null});
const records=s=>[s.active,s.prior,s.pending,s.retired].filter(Boolean);
function validate(s){
 if(!s||s.version!==1||!['active','prior','pending','retired'].every(k=>Object.hasOwn(s,k)))throw Error('ledger shape');
 const ids=new Set();for(const r of records(s)){
  if(!releaseOK(r.release)||ids.has(r.release)||! /^[a-f0-9]{64}$/.test(r.identity)||!Array.isArray(r.objects)||r.objects.some(k=>!objectOK(k))||new Set(r.objects).size!==r.objects.length)throw Error('ledger reference');ids.add(r.release);
 }
 if(s.pending&&!['writing','ready'].includes(s.pending.phase))throw Error('ledger phase');
 if(s.prior&&!s.active||s.retired&&!s.prior)throw Error('ledger ordering');return s;
}
async function readLedger(allowFresh=false){
 const names=await caches.keys();let r=names.includes(ledgerName)?await(await caches.open(ledgerName)).match(ledgerURL):null;
 if(!r){if(allowFresh&&!names.some(n=>n.startsWith(genPrefix)||n===poolName))return blank();throw Error('ledger missing: preserve caches');}
 const envelope=await r.json();if(typeof envelope.payload!=='string'||await hashText(envelope.payload)!==envelope.sha256)throw Error('ledger checksum');
 const s=validate(JSON.parse(envelope.payload)),known=new Set(records(s).map(r=>genPrefix+r.release));
 if(names.some(n=>n.startsWith(genPrefix)&&!known.has(n)))throw Error('unknown generation: preserve caches');return s;
}
async function writeLedger(s){validate(s);const payload=JSON.stringify(s);await(await caches.open(ledgerName)).put(ledgerURL,new Response(JSON.stringify({payload,sha256:await hashText(payload)})));}
function locked(fn){if(!self.navigator?.locks?.request)throw Error('Web Locks unavailable');return self.navigator.locks.request(prefix+'mutation',{mode:'exclusive'},fn);}
async function prune(s){const live=new Set(records(s).flatMap(r=>r.objects));if(!(await caches.keys()).includes(poolName))return;const p=await caches.open(poolName);for(const r of await p.keys())if(!live.has(r.url))await p.delete(r);}
async function collectRetired(s){if(s.retired){await caches.delete(genPrefix+s.retired.release);const next={...s,retired:null};await prune(next);await writeLedger(next);return next;}return s;}
async function abortPending(s){const pending=s.pending;if(!pending)return s;
 // Only the current install's reservation may be aborted here. A failure while
 // cleaning leaves the reservation in place and blocks further installs.
 await caches.delete(genPrefix+pending.release);const next={...s,pending:null};await prune(next);await writeLedger(next);return next;
}
function markerBody(stats){return JSON.stringify({release:RELEASE,objects:ownObjects,stats});}
async function markerValid(c){try{const r=await c.match(complete);if(!r)return false;const m=await r.json();return m.release===RELEASE&&Array.isArray(m.objects)&&JSON.stringify([...m.objects].sort())===JSON.stringify(ownObjects);}catch(_){return false;}}
function coreResponse(b,r){const headers=new Headers();for(const k of ['content-type','content-language']){const v=r.headers.get(k);if(v)headers.set(k,v);}return new Response(b,{headers});}
async function fill(c,p,legacy,repair=false,recoveryPool=null){const stats={coreNetwork:0,assetNetwork:0,legacyReuse:0,poolReuse:0,uniqueObjects:ownObjects.length};
 for(const [u,a] of core){if(repair&&await checked(await c.match(u),a)!==null)continue;const {b,r}=await network(a);await c.put(u,coreResponse(b,r));stats.coreNetwork++;}
 const seen=new Set();for(const [u,a] of assets){const k=key(a);if(seen.has(k))continue;seen.add(k);let b=await checked(await p.match(k),a);if(b!==null){stats.poolReuse++;continue;}if(recoveryPool)b=await checked(await recoveryPool.match(k),a);if(b===null&&legacy)b=await checked(await legacy.match(u,{ignoreSearch:true}),a);if(b!==null)stats.legacyReuse++;else{b=(await network(a)).b;stats.assetNetwork++;}await p.put(k,objResponse(b,a));}return stats;
}
// Only the actual active worker can attest its immutable release. Never use a
// time threshold or a cache marker to decide that a pending generation is abandoned.
async function attestActive(){
 const w=self.registration.active;if(!w)return null;
 return new Promise((resolve,reject)=>{const c=new MessageChannel();const done=(err,v)=>{clearTimeout(timer);c.port1.close();err?reject(err):resolve(v);};const timer=setTimeout(()=>done(Error('active attestation timeout')),3000);
 c.port1.onmessage=e=>{const a=e.data;if(!a||!releaseOK(a.release)||! /^[a-f0-9]{64}$/.test(a.identity))return done(Error('invalid active attestation'));if(self.registration.active!==w||w.state!=='activated'||self.registration.waiting)return done(Error('active changed during attestation'));done(null,a);};
 try{w.postMessage({kind:'pool-r9-attest'},[c.port2]);}catch(e){done(e);}
 });
}
function matches(a,r){return !!a&&!!r&&a.release===r.release&&a.identity===r.identity;}
async function recoverStale(s){
 if(!s.pending)return s;
 // A waiting worker may still activate. Never remove its reservation.
 if(self.registration.waiting)throw Error('waiting generation protected');
 const originalActive=self.registration.active;
 const a=await attestActive();
 // A failed activation can leave the new worker active but ledger pending.
 // Only that worker can complete its own transaction; this installer must stop.
 if(matches(a,s.pending))throw Error('active pending must self-finalize');
 if(s.active?!matches(a,s.active):a!==null)throw Error('active identity uncertain');
 if(self.registration.waiting||self.registration.active!==originalActive||originalActive&&originalActive.state!=='activated')throw Error('registration changed during recovery');
 return abortPending(s);
}
// A legacy rollback can leave the last pool generation in the ledger while
// the actual active worker is legacy. Exact active-generation re-entry is
// non-destructive: never rotate, retire, prune, or abort a reserved generation.
async function reuseActive(s){
 if(s.pending||s.active?.release!==RELEASE||s.active.identity!==await identity()||JSON.stringify(s.active.objects)!==JSON.stringify(ownObjects))throw Error('immutable generation already reserved');
 const c=await caches.open(target),p=await caches.open(poolName);
 const stats=await fill(c,p,null,true);
 for(const [u,a] of core)if(await checked(await c.match(u),a)===null)throw Error('reentry core verification '+u);
 for(const a of new Map([...assets.values()].map(a=>[key(a),a])).values())if(await checked(await p.match(key(a)),a)===null)throw Error('reentry object verification '+a.url);
 if(!await markerValid(c))await c.put(complete,new Response(markerBody(stats)));
 if(!await markerValid(c))throw Error('reentry marker verification');
 return c;
}
async function install(){return locked(async()=>{
 let s=await readLedger(true);
 if(s.active?.release===RELEASE){
  if(self.registration.waiting)throw Error('waiting generation protected');
  await reuseActive(s);return;
 }
 if(s.pending)s=await recoverStale(s);
 if(records(s).some(r=>r.release===RELEASE))throw Error('immutable generation already reserved');
 s=await collectRetired(s);
 const r={release:RELEASE,identity:await identity(),objects:ownObjects,phase:'writing'};s={...s,pending:r};await writeLedger(s); // reserve before any payload write
 try{const c=await caches.open(target),p=await caches.open(poolName);const names=await caches.keys();const oldName=LEGACY_CACHES.find(n=>names.includes(n));const legacy=oldName?await caches.open(oldName):null;const recoveryName=typeof POOL_RECOVERY_SOURCE==='undefined'?null:POOL_RECOVERY_SOURCE;const recoveryPool=recoveryName===basePrefix+'objects'&&recoveryName!==poolName&&names.includes(recoveryName)?await caches.open(recoveryName):null;const stats=await fill(c,p,legacy,false,recoveryPool);await c.put(complete,new Response(markerBody(stats)));await writeLedger({...s,pending:{...r,phase:'ready'}});}
 catch(e){try{await abortPending(s);}catch(cleanup){console.warn('pool cleanup deferred',String(cleanup));}throw e;}
 });}
async function finalizeOwn(s){
 if(s.active?.release===RELEASE){
  const c=await reuseActive(s);
  await c.put(activated,new Response(String(Date.now())));
  return; // ledger already committed; leave legacy and prior caches untouched
 }
 if(s.pending?.release!==RELEASE||s.pending.phase!=='ready'||s.pending.identity!==await identity())throw Error('unverified pending generation');
 const c=await caches.open(target),p=await caches.open(poolName);const stats=await fill(c,p,null,true);
 if(!await markerValid(c))await c.put(complete,new Response(markerBody(stats)));
 await c.put(activated,new Response(String(Date.now())));
 const {phase,...current}=s.pending;const next={...s,active:current,prior:s.active,pending:null,retired:s.prior};
 await writeLedger(next);
 await collectRetired(next);
 if(s.active){for(const n of LEGACY_CACHES)if((await caches.keys()).includes(n))await caches.delete(n);}
}
async function activate(){return locked(async()=>finalizeOwn(await readLedger()));}
// A browser can mark the worker activated despite a rejected activate event.
// On navigation, retry only its own ready transaction, never a foreign one.
async function recoverOwn(){
 // Normal navigation is read-only: the installing worker can hold the mutation
 // lock while fetching and hashing assets. Do not queue a healthy active shell
 // behind that work. Any necessary recovery is re-validated inside the lock.
 const observed=await readLedger();
 if(observed.active?.release===RELEASE&&observed.active.identity===await identity()&&(!observed.retired||observed.pending))return true;
 return locked(async()=>{
  let s=await readLedger();
  if(s.active?.release===RELEASE&&s.active.identity===await identity()){if(s.retired)s=await collectRetired(s);return true;}
  if(s.pending?.release===RELEASE&&s.pending.identity===await identity()&&s.pending.phase==='ready'){await finalizeOwn(s);return true;}
  return false;
 });
}
self.addEventListener('message',e=>{
 if(e.data?.kind==='pool-r9-attest'&&e.ports[0])e.waitUntil((async()=>e.ports[0].postMessage({release:RELEASE,identity:await identity()}))());
});
async function repairGeneration(){return locked(async()=>{
 const s=await readLedger();const own=records(s).find(r=>r.release===RELEASE);if(!own||own.identity!==await identity()||JSON.stringify(own.objects)!==JSON.stringify(ownObjects))throw Error('repair identity mismatch');
 const c=await caches.open(target);if(await markerValid(c))return;const p=await caches.open(poolName);const stats=await fill(c,p,null,true);await c.put(complete,new Response(markerBody(stats)));
 });}
async function saveRepair(cacheName,k,v){try{await locked(async()=>{const s=await readLedger();const r=records(s).find(r=>r.release===RELEASE);if(!r||r.identity!==await identity()||cacheName===poolName&&!r.objects.includes(k))return;await(await caches.open(cacheName)).put(k,v);});}catch(_){} }
async function serve(req){const u=new URL(req.url);const shell=req.mode==='navigate'&&(u.pathname===base.pathname||u.pathname===new URL('index.html',scope).pathname);const cu=shell?absolute('index.html'):u.href;const a=core.get(cu);if(a){if(shell){try{await recoverOwn();}catch(e){console.warn('pool recovery deferred',String(e));}}let c=await caches.open(target);if(!await markerValid(c)){try{await repairGeneration();}catch(_){}c=await caches.open(target);}let r=await c.match(cu);if(await checked(r?.clone(),a)!==null)return r;try{const {b,r:n}=await network(a);const v=coreResponse(b,n);await saveRepair(target,cu,v.clone());return v;}catch(_){return Response.error();}}
 const asset=assets.get(u.href);if(asset){const p=await caches.open(poolName),k=key(asset);let r=await p.match(k);if(await checked(r?.clone(),asset)!==null)return r;try{const {b}=await network(asset);const v=objResponse(b,asset);await saveRepair(poolName,k,v.clone());return v;}catch(_){return Response.error();}}
 if(paths.has(u.pathname))return Response.error();return fetch(req);}
self.addEventListener('install',e=>e.waitUntil(install()));self.addEventListener('activate',e=>e.waitUntil(activate()));self.addEventListener('fetch',e=>{const u=new URL(e.request.url);if(e.request.method==='GET'&&u.origin===base.origin&&u.pathname.startsWith(base.pathname))e.respondWith(serve(e.request));});
