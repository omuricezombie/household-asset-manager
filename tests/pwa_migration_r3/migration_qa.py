"""Native migration experiments, synthetic IDB only; deliberate negative test first."""
from pathlib import Path
import hashlib,http.server,threading,json,os,sys,time,urllib.parse
from playwright.sync_api import sync_playwright
root=Path(sys.argv[1]).resolve(); mount='/household-asset-manager/'; state={'version':'legacy','fail':False}; lock=threading.Lock(); checks=[]; hits=[]; evidence={}
legacy='household-asset-manager-v0.2.80'; prefix='household-pwa-lab-'+urllib.parse.quote(mount,safe='')+'-'
class Handler(http.server.SimpleHTTPRequestHandler):
 def log_message(self,*_):pass
 def do_GET(self):
  with lock: ver=state['version']; fail=state['fail']; hits.append((ver,self.path))
  if not self.path.startswith(mount):self.send_error(404);return
  self.path='/'+self.path[len(mount):];self.directory=str(root/ver)
  if fail and urllib.parse.urlsplit(self.path).path=='/app.js':self.send_error(503);return
  try:super().do_GET()
  except (BrokenPipeError,ConnectionResetError):pass
 def end_headers(self):self.send_header('Cache-Control','no-store');super().end_headers()
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler);threading.Thread(target=server.serve_forever,daemon=True).start();url=f'http://localhost:{server.server_port}{mount}'
def ck(name,ok):
 assert ok,name;checks.append(name);print('PASS',name,flush=True)
def change(**kw):
 with lock:state.update(kw)
def boot(p,version):
 p.wait_for_function('v=>window.HAM?.DB?.APP_VERSION===v&&!document.body.classList.contains("app-booting")',arg=version,timeout=90000)
def controlled(c,version):
 p=c.new_page();p.goto(url);boot(p,version);p.evaluate('navigator.serviceWorker.ready');p.reload();boot(p,version);p.wait_for_function('!!navigator.serviceWorker.controller',timeout=90000);return p
def update(p):p.evaluate('async()=>{const r=await navigator.serviceWorker.ready;try{await r.update()}catch(_){}}')
def poll(p,ver,phase,timeout=90):
 deadline=time.monotonic()+timeout; name=prefix+ver
 while time.monotonic()<deadline:
  result=p.evaluate('''async n=>{const r=await navigator.serviceWorker.getRegistration();const k=await caches.keys();let marker=null;if(k.includes(n)){const res=await (await caches.open(n)).match(new URL('__pwa_lab_complete__',location.href.split('?')[0]).href);if(res)marker=await res.json()}return {active:r?.active?.state??null,waiting:r?.waiting?.state??null,installing:r?.installing?.state??null,exists:k.includes(n),marker}}''',name)
  if phase=='waiting' and result['waiting']=='installed' and result['installing'] is None and isinstance(result['marker'],dict) and result['marker'].get('release')==ver:return result['marker']['stats']
  if phase=='failed' and result['installing'] is None and result['waiting'] is None and not result['exists']:return result
  p.wait_for_timeout(100)
 raise AssertionError(f'{phase} {ver} timed out: {result}')
def sentinel(p):return p.evaluate('''async()=>{let d=HAM.DB;return {setting:(await d.get('settings','pwaLabSentinel'))?.value,account:(await d.get('accounts','pwa-lab-account'))?.name,stores:d.STORES.length,schema:d.SCHEMA_VERSION,db:d.DB_NAME}}''')
def seed(p):
 p.evaluate('''async()=>{const d=HAM.DB;await d.put('settings',{key:'pwaLabSentinel',value:{amount:12345,label:'synthetic'}});await d.put('accounts',{id:'pwa-lab-account',name:'synthetic bank',category:'bank',active:true});}''');return sentinel(p)
def image_hits(rows):return [path for _,path in rows if urllib.parse.urlsplit(path).path.endswith(('.webp','.png','.svg','.jpg','.jpeg','.gif'))]
try:
 with sync_playwright() as pw:
  b=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_BIN') or None,args=['--no-sandbox'])
  # Counterexample: direct versioned deployment while old worker still controls.
  c=b.new_context();p=controlled(c,'0.2.80');ck('legacy real worker installed',p.evaluate('async n=>(await caches.keys()).includes(n)',legacy));data=seed(p)
  change(version='next',fail=True);update(p);poll(p,'next','failed')
  q=c.new_page();q.goto(url+'?direct=1');ck('negative test: legacy navigation returns new HTML',q.locator('header .sub').first.text_content().strip()=='v0.2.81-lab' if q.locator('header .sub').count() else q.locator('.sub').first.text_content().strip()=='v0.2.81-lab')
  ck('negative test: new core URL absent in old cache',q.evaluate('''async n=>!(await (await caches.open(n)).match(new URL('app.js?v=0281',location.href).href))''',legacy))
  c.set_offline(True);q.reload();ck('negative test: cached new shell cannot boot offline under legacy worker',q.evaluate('''()=>document.querySelector('.sub')?.textContent.trim()==='v0.2.81-lab'&&!window.HAM?.DB'''))
  ck('direct failure leaves original open tab data intact',sentinel(p)==data);c.close()
  # Compatibility bridge retains exact legacy runtime. One broken asset tests fallback.
  change(version='legacy',fail=False);c=b.new_context();p=controlled(c,'0.2.80');data=seed(p);p.evaluate("caches.open('unrelated-cache')")
  ck('synthetic IDB seeded',data=={'setting':{'amount':12345,'label':'synthetic'},'account':'synthetic bank','stores':11,'schema':3,'db':'householdAssetManagerDB_v2'})
  asset=next(x['url'] for x in json.loads((root/'legacy'/'lab-manifest.json').read_text())['assets'] if 'hq-adult-four/' in x['url'])
  p.evaluate('''async ([n,u])=>{const cache=await caches.open(n);await cache.put(new URL(u,location.href).href,new Response('corrupted image'))}''',[legacy,asset])
  change(version='bridge',fail=True);update(p);poll(p,'bridge','failed');ck('bridge failure preserves old cache and IDB',p.evaluate('async n=>(await caches.keys()).includes(n)',legacy) and sentinel(p)==data)
  change(fail=False)
  with lock:hits.clear()
  update(p);s=poll(p,'bridge','waiting');evidence['bridge']=s
  with lock:rows=list(hits)
  evidence['bridge_http_images']=image_hits(rows);print('BRIDGE_STATS',s,'HTTP_IMAGE',image_hits(rows),flush=True)
  ck('legacy image reuse and corrupt image refetch',s['reused']==262 and s['assetNetwork']==1 and len(image_hits(rows))==1)
  ck('legacy cached corrupt image not overwritten',p.evaluate('''async ([n,u])=> (await (await (await caches.open(n)).match(new URL(u,location.href).href)).text())==='corrupted image' ''',[legacy,asset]))
  q=c.new_page();q.goto(url+'?bridge=1');boot(q,'0.2.80');ck('bridge waiting: new navigation still coherent legacy runtime',sentinel(q)==data)
  c.set_offline(True);q.reload();boot(q,'0.2.80');ck('bridge waiting: offline legacy boot and data',sentinel(q)==data);c.set_offline(False)
  q.close();p.close();time.sleep(1);p=controlled(c,'0.2.80');ck('bridge activated after closing old tabs',p.evaluate('''async n=>{const c=await caches.open(n);return !!(await c.match(new URL('__pwa_lab_activated__',location.href).href))}''',prefix+'bridge'))
  ck('bridge retains legacy rollback cache and IDB',p.evaluate('async n=>(await caches.keys()).includes(n)',legacy) and sentinel(p)==data)
  c.set_offline(True);p.reload();boot(p,'0.2.80');ck('bridge offline repaired image decodes',p.evaluate('''async u=>{let i=new Image();i.src=u;await i.decode();return i.naturalWidth>0}''',asset));c.set_offline(False)
  change(version='next');with_dummy=None
  with lock:hits.clear()
  update(p);s=poll(p,'next','waiting');evidence['next']=s
  with lock:rows=list(hits)
  evidence['next_http_images']=image_hits(rows);print('NEXT_STATS',s,'HTTP_IMAGE',image_hits(rows),flush=True)
  ck('bridge to versioned next reuses every image',s['reused']==263 and s['assetNetwork']==0 and not image_hits(rows))
  q=c.new_page();q.goto(url+'?new=1');boot(q,'0.2.80');ck('bridge pins old app while new worker waits',sentinel(q)==data)
  c.set_offline(True);q.reload();boot(q,'0.2.80');ck('bridge still offline while next waits',sentinel(q)==data);c.set_offline(False)
  q.close();p.close();time.sleep(1);p=controlled(c,'0.2.81-lab');ck('new version active and synthetic IDB preserved',sentinel(p)==data)
  ck('legacy cache removed only after bridge is prior generation',p.evaluate('''async ([l,p])=>{let k=await caches.keys();return !k.includes(l)&&k.includes(p+'bridge')&&k.includes(p+'next')&&k.includes('unrelated-cache')}''',[legacy,prefix]))
  c.set_offline(True);p.reload();boot(p,'0.2.81-lab');ck('new version offline with changed image URL',p.evaluate('''async u=>{let i=new Image();i.src=u.replace('0280','0281');await i.decode();return i.naturalWidth>0}''',asset) and sentinel(p)==data);c.set_offline(False)
  # Actual stable rollback is tested for online reload + offline boot; legacy claim
  # cannot guarantee old tabs remain coherent. Do not treat this as safe hot rollback.
  # Use the actual old worker, not an activation-state truthiness shortcut.
  p.evaluate("window.__beforeRollbackController=navigator.serviceWorker.controller;window.__rollbackChanges=0;navigator.serviceWorker.addEventListener('controllerchange',()=>window.__rollbackChanges++)")
  change(version='rollback')
  with lock:hits.clear()
  update(p)
  deadline=time.monotonic()+90; last=None
  expected=[x['url'] for x in json.loads((root/'rollback'/'lab-manifest.json').read_text())['core']+json.loads((root/'rollback'/'lab-manifest.json').read_text())['assets']]
  while time.monotonic()<deadline:
   result=p.evaluate('''async ([n,expected])=>{const r=await navigator.serviceWorker.getRegistration(),ctrl=navigator.serviceWorker.controller,names=await caches.keys();let count=0,missing=[];if(names.includes(n)){const cache=await caches.open(n),keys=new Set((await cache.keys()).map(k=>k.url));count=keys.size;missing=expected.filter(u=>!keys.has(new URL(u,r.scope).href))}else missing=expected;return {active:r?.active?.state??null,waiting:r?.waiting?.state??null,installing:r?.installing?.state??null,controller:ctrl?.state??null,controllerChanged:ctrl!==window.__beforeRollbackController,controllerIsActive:ctrl===r?.active,changes:window.__rollbackChanges,cachePresent:names.includes(n),count,missingCount:missing.length,missingSample:missing.slice(0,3),appVersion:window.HAM?.DB?.APP_VERSION??null,cacheNames:names}}''',[legacy,expected])
   if result!=last:print('ROLLBACK_STATE',json.dumps(result),flush=True);last=result
   if result['active']=='activated' and result['controller']=='activated' and result['controllerChanged'] and result['controllerIsActive'] and result['installing'] is None and result['waiting'] is None and result['cachePresent'] and result['missingCount']==0:break
   p.wait_for_timeout(150)
  else:raise AssertionError(f'rollback activation not confirmed: {last}')
  with lock:rows=list(hits)
  evidence['rollback']={'state':result,'http_count':len(rows),'http_images':len(image_hits(rows))};print('ROLLBACK_HTTP',len(rows),'images',len(image_hits(rows)),flush=True)
  p.close();p=c.new_page();errors=[];p.on('pageerror',lambda e:errors.append(str(e)));p.goto(url)
  try:boot(p,'0.2.80')
  except Exception:
   print('ROLLBACK_BOOT_DIAG',p.evaluate('''async()=>{let r=await navigator.serviceWorker.getRegistration();return {version:window.HAM?.DB?.APP_VERSION??null,html:document.querySelector('.sub')?.textContent,booting:document.body.classList.contains('app-booting'),scripts:[...document.scripts].map(s=>s.src),controller:navigator.serviceWorker.controller?.state??null,active:r?.active?.state??null,cacheNames:await caches.keys()}}'''),errors,flush=True);raise
  assert p.evaluate('navigator.serviceWorker.controller!==null')
  ck('actual stable rollback reload preserves synthetic IDB',sentinel(p)==data)
  c.set_offline(True);p.reload();boot(p,'0.2.80');ck('actual stable rollback offline boot',sentinel(p)==data);c.close();b.close()
finally:
 server.shutdown();server.server_close();Path(__file__).with_name('migration_result.json').write_text(json.dumps({'checks':checks,'evidence':evidence},indent=2))
print('MIGRATION QA',len(checks),flush=True)
