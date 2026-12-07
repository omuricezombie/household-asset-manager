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
  const sources=[];for(const n of startNames.filter(n=>n.startsWith(prefix))){try{sources.push(await cacheStorage.open(n));}catch(_){/* old cache unavailable: fetch fresh */}}
  const stat={coreNetwork:0,coreNetworkBytes:0,assetNetwork:0,reused:0,assetNetworkBytes:0,reusedBytes:0};
  const verified=async(r,a)=>{if(!r||!r.ok||r.status!==200||r.type==='opaque'||r.type==='opaqueredirect')return false;try{const b=await r.clone().arrayBuffer();return b.byteLength===a.bytes&&(await digest(b))===a.sha256;}catch(_){return false;}};
  const targetCache=await cacheStorage.open(target);
  // Wait for every in-flight write before cleaning up an unsuccessful staging cache.
  async function bounded(list,fn){let i=0,error;async function worker(){while(!error&&i<list.length){const a=list[i++];try{await fn(a);}catch(e){error=e;}}}await Promise.all(Array.from({length:concurrency},worker));if(error)throw error;}
  try{
    await bounded(core,async a=>{const req=new RequestClass(absolute(a.url),{cache:'reload'});const r=await fetcher(req);if(!await verified(r,a))throw Error('core verification failed: '+a.url);await targetCache.put(req,r);stat.coreNetwork++;stat.coreNetworkBytes+=a.bytes;});
    await bounded(assets,async a=>{const req=new RequestClass(absolute(a.url),{cache:'reload'});let hit;for(const source of sources){let candidate;try{candidate=await source.match(req,{ignoreSearch:true});}catch(_){continue;}if(await verified(candidate,a)){hit=candidate;break;}}
      if(hit){await targetCache.put(req,hit);stat.reused++;stat.reusedBytes+=a.bytes;}
      else{const r=await fetcher(req);if(!await verified(r,a))throw Error('asset verification failed: '+a.url);await targetCache.put(req,r);stat.assetNetwork++;stat.assetNetworkBytes+=a.bytes;}
    });return stat;
  }catch(error){await cacheStorage.delete(target);throw error;}
}
if(typeof module!=='undefined')module.exports={installRelease};
