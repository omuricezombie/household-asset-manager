"""Actual CacheStorage/browser QA, synthetic data only. Quota failure not simulated as native eviction."""
import pathlib,sys,json,time,threading,http.server,urllib.parse,os
from playwright.sync_api import sync_playwright
root=pathlib.Path(sys.argv[1]).resolve();mount='/household-asset-manager/';prefix='household-pool-lab-'+urllib.parse.quote(mount,safe='')+'-';pool=prefix+'objects';legacy='household-asset-manager-v0.2.80';state={'ver':'legacy','fail':False};hits=[];lock=threading.Lock();checks=[];evidence={}
class Handler(http.server.SimpleHTTPRequestHandler):
 def log_message(self,*_):pass
 def do_GET(self):
  with lock:ver=state['ver'];fail=state['fail'];hits.append((ver,self.path))
  if not self.path.startswith(mount):self.send_error(404);return
  self.path='/'+self.path[len(mount):];self.directory=str(root/ver)
  if fail and self.path.startswith('/__pwa_pool_b_image.webp'):self.send_error(503);return
  try:super().do_GET()
  except (BrokenPipeError,ConnectionResetError):pass
 def end_headers(self):self.send_header('Cache-Control','no-store');super().end_headers()
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler);threading.Thread(target=server.serve_forever,daemon=True).start();url=f'http://localhost:{server.server_port}{mount}'
def ck(n,ok):assert ok,n;checks.append(n);print('PASS',n,flush=True)
def change(**kw):
 with lock:state.update(kw)
def poll(fn,accept,label,timeout=90):
 end=time.monotonic()+timeout;v=None
 while time.monotonic()<end:
  v=fn()
  if accept(v):return v
  time.sleep(.15)
 raise AssertionError(f'{label}: {v}')
def snap(p,ver='pool-a'):
 return p.evaluate('''async ([n,pool])=>{let r=await navigator.serviceWorker.getRegistration(),names=await caches.keys(),m=null,act=false,keys=[];if(names.includes(n)){let c=await caches.open(n),x=await c.match(new URL('__pool_complete__',r.scope));if(x)m=await x.json();act=!!(await c.match(new URL('__pool_activated__',r.scope)))}if(names.includes(pool))keys=(await (await caches.open(pool)).keys()).map(x=>x.url);return {names,active:r?.active?.state??null,waiting:r?.waiting?.state??null,installing:r?.installing?.state??null,controller:navigator.serviceWorker.controller?.state??null,m,act,count:keys.length,version:window.HAM?.DB?.APP_VERSION??null,booting:document.body.classList.contains('app-booting')}}''',[prefix+'gen-'+ver,pool])
def boot(p,v):poll(lambda:snap(p),lambda s:s['version']==v and not s['booting'],f'boot {v}')
def controlled(c,v):
 p=c.new_page();p.goto(url);boot(p,v);p.evaluate('navigator.serviceWorker.ready');p.reload();boot(p,v);poll(lambda:snap(p),lambda s:s['controller']=='activated','control');return p
def update(p):p.evaluate('async()=>{let r=await navigator.serviceWorker.ready;try{await r.update()}catch(_){}}')
def pending(p,v):return poll(lambda:snap(p,v),lambda s:s['waiting']=='installed' and s['m'] and s['m']['release']==v,'pending '+v)
def activate(c,p,v):
 p.close();time.sleep(1);p=controlled(c,'0.2.81-lab');poll(lambda:snap(p,v),lambda s:s['act'] and s['active']=='activated','activated '+v);return p
def sentinel(p):return p.evaluate("async()=>({data:(await HAM.DB.get('settings','poolSentinel'))?.value,stores:HAM.DB.STORES.length,schema:HAM.DB.SCHEMA_VERSION,db:HAM.DB.DB_NAME})")
def img(p,u):return p.evaluate('''async u=>{try{let i=new Image();i.src=u;await i.decode();return i.naturalWidth>0}catch(_){return false}}''',u)
def read(p,u):return p.evaluate('''async u=>{try{let r=await fetch(u,{cache:'no-store'});if(!r.ok)return null;let b=await r.arrayBuffer();return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',b)),x=>x.toString(16).padStart(2,'0')).join('')}catch(_){return null}}''',u)
def mutate(p,k,corrupt):p.evaluate('''async ([pool,k,bad])=>{let c=await caches.open(pool);if(bad)await c.put(k,new Response('bad',{headers:{'content-type':'image/webp'}}));else await c.delete(k)}''',[pool,k,corrupt])
a=next(x for x in json.loads((root/'pool-a/lab-manifest.json').read_text())['assets'] if 'hq-adult-four/' in x['url']);bb=next(x for x in json.loads((root/'pool-b/lab-manifest.json').read_text())['assets'] if x['url']==a['url']);ak=url+'__pool_object__/'+a['sha256']+'-image-webp';bk=url+'__pool_object__/'+bb['sha256']+'-image-webp';u=url+a['url'].removeprefix('./')
try:
 with sync_playwright() as pw:
  b=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_BIN') or None,args=['--no-sandbox']);c=b.new_context();p=controlled(c,'0.2.80');p.evaluate("async()=>{await HAM.DB.put('settings',{key:'poolSentinel',value:12345});await caches.open('unrelated-cache')}");data=sentinel(p);ck('legacy synthetic data',data['data']==12345 and data['stores']==11 and data['schema']==3)
  change(ver='pool-a');update(p);s=pending(p,'pool-a');print('A',s['m']['stats'],flush=True);ck('legacy to shared pool 248 unique zero image network',s['m']['stats']['legacyReuse']==248 and s['m']['stats']['assetNetwork']==0 and s['count']==248);p=activate(c,p,'pool-a');ck('legacy retained first activation',legacy in snap(p)['names'] and sentinel(p)==data)
  c.set_offline(True);p.reload();boot(p,'0.2.81-lab');ck('shared image offline',img(p,u) and read(p,u)==a['sha256']);c.set_offline(False)
  mutate(p,ak,True);c.set_offline(True);ck('corrupt object fails closed offline',read(p,u) is None);c.set_offline(False);ck('corrupt object online repair verified',read(p,u)==a['sha256'] and snap(p)['count']==248)
  mutate(p,ak,False);c.set_offline(True);ck('missing object fails closed offline',read(p,u) is None);c.set_offline(False);ck('missing object online repair verified',read(p,u)==a['sha256'] and snap(p)['count']==248)
  # Failed changed image download leaves active pool and core generation intact.
  change(ver='pool-b',fail=True);update(p);poll(lambda:snap(p,'pool-b'),lambda s:s['installing'] is None and s['waiting'] is None and prefix+'gen-pool-b' not in s['names'],'failure cleanup');ck('failed B leaves A and data intact',read(p,u)==a['sha256'] and sentinel(p)==data)
  change(fail=False);update(p);s=pending(p,'pool-b');print('B',s['m']['stats'],flush=True);ck('changed object only fetches one image',s['m']['stats']['assetNetwork']==1 and s['m']['stats']['poolReuse']==247 and s['count']==249);ck('waiting B keeps A exact',read(p,u)==a['sha256']);c.set_offline(True);ck('waiting B retains offline A',read(p,u)==a['sha256']);c.set_offline(False);p=activate(c,p,'pool-b');s=snap(p,'pool-b');ck('B active changed image and data',read(p,u)==bb['sha256'] and img(p,u) and sentinel(p)==data);ck('B keeps A generation and drops legacy',prefix+'gen-pool-a' in s['names'] and legacy not in s['names'] and s['count']==249)
  # Simulate abandoned incomplete generation and unreferenced object in same lab namespace.
  p.evaluate('''async ([n,pool,k])=>{let c=await caches.open(n);await c.put(k,new Response('staging'));await (await caches.open(pool)).put(k,new Response('orphan'))}''',[prefix+'gen-orphan',pool,url+'__pool_object__/orphan']);change(ver='pool-c');update(p);poll(lambda:snap(p,'pool-c'),lambda s:s['installing'] is None and s['waiting'] is None and prefix+'gen-pool-c' not in s['names'],'unknown gen rejection');ck('unknown generation preserved and update rejected',prefix+'gen-orphan' in snap(p)['names'] and read(p,u)==bb['sha256'] and sentinel(p)==data)
  # Only remove the exact fixture deliberately inserted by the test, not arbitrary caches.
  p.evaluate('''async n=>{await caches.delete(n)}''',prefix+'gen-orphan');update(p);s=pending(p,'pool-c');ck('C rollback reuses all objects',s['m']['stats']['poolReuse']==248 and s['m']['stats']['assetNetwork']==0);p=activate(c,p,'pool-c');s=snap(p,'pool-c');ck('C retains B, removes A and abandoned generation',prefix+'gen-pool-b' in s['names'] and prefix+'gen-pool-a' not in s['names'] and prefix+'gen-orphan' not in s['names'] and s['count']==249);ck('C rollback exact image and data',read(p,u)==a['sha256'] and sentinel(p)==data)
  change(ver='pool-d');update(p);s=pending(p,'pool-d');ck('D reuses all objects',s['m']['stats']['poolReuse']==248 and s['m']['stats']['assetNetwork']==0);p=activate(c,p,'pool-d');s=snap(p,'pool-d');ck('D drops unreferenced B object only',s['count']==248 and prefix+'gen-pool-b' not in s['names'] and prefix+'gen-pool-c' in s['names'] and 'unrelated-cache' in s['names']);c.set_offline(True);p.reload();boot(p,'0.2.81-lab');ck('final offline restart and data',sentinel(p)==data and read(p,u)==a['sha256']);c.set_offline(False)
  evidence['storageEstimate']=p.evaluate('navigator.storage.estimate()');evidence['final']=s;print('ESTIMATE',evidence['storageEstimate'],flush=True);c.close();b.close()
finally:
 server.shutdown();server.server_close();pathlib.Path(__file__).with_name('pool_result.json').write_text(json.dumps({'checks':checks,'evidence':evidence},indent=2))
print('POOL QA',len(checks),flush=True)
