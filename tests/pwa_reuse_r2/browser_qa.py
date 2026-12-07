"""Native Chromium, isolated origin with actual v0.2.80 app and generated SWs."""
from pathlib import Path
import functools, http.server, threading, json, os, sys, time, urllib.parse
from playwright.sync_api import sync_playwright
root=Path(sys.argv[1]).resolve(); state={'version':'a','fail':False}; lock=threading.Lock(); checks=[];hits=[]
class Handler(http.server.SimpleHTTPRequestHandler):
 def log_message(self,*_):pass
 def do_GET(self):
  with lock: ver=state['version']; fail=state['fail']; hits.append((ver,self.path))
  if fail and urllib.parse.urlsplit(self.path).path=='/app.js':self.send_error(503);return
  self.directory=str(root/ver)
  try:super().do_GET()
  except (BrokenPipeError,ConnectionResetError):pass
 def end_headers(self):self.send_header('Cache-Control','no-store');super().end_headers()
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler);threading.Thread(target=server.serve_forever,daemon=True).start()
url=f'http://localhost:{server.server_port}/'; prefix='household-pwa-lab-%2F-'; errors=[]
def ck(name,ok):
 assert ok,name; checks.append(name);print('PASS',name,flush=True)
def boot(p,expected):
 p.wait_for_function('window.PWA_LAB_VERSION === '+json.dumps(expected)+' && window.HAM?.DB&&!document.body.classList.contains("app-booting")',timeout=90000)
def stats(p,ver):return p.evaluate('''async n=>(await (await (await caches.open(n)).match(new URL('__pwa_lab_complete__',location.origin+'/').href)).json()).stats''',prefix+ver)
def setstate(**kw):
 with lock:state.update(kw)
def update(p):p.evaluate('async()=>{const r=await navigator.serviceWorker.ready;await r.update()}')
def waiting(p,ver):
 try:
  return p.wait_for_function("""async n=>{const r=await navigator.serviceWorker.getRegistration();const k=await caches.keys();if(!k.includes(n)||r.waiting?.state!=='installed')return false;const marker=await (await caches.open(n)).match(new URL('__pwa_lab_complete__',location.origin+'/').href);return marker?await marker.json():false}""",arg=prefix+ver,timeout=30000).json_value()['stats']
 except Exception:
  print('WAIT_DIAGNOSTIC',p.evaluate("""async()=>{const r=await navigator.serviceWorker.getRegistration();let out={active:r.active?.state,waiting:r.waiting?.state,installing:r.installing?.state,keys:{}};for(const n of await caches.keys()){let c=await caches.open(n);out.keys[n]=(await c.keys()).map(x=>x.url)}return out}"""),flush=True)
  with lock:print('SERVER_HITS',hits[-400:],flush=True)
  raise
def open_controlled(c,expected):
 p=c.new_page();p.on('pageerror',lambda e:errors.append(str(e)));p.goto(url);boot(p,expected);p.evaluate('navigator.serviceWorker.ready');p.reload();boot(p,expected);p.wait_for_function('!!navigator.serviceWorker.controller',timeout=90000);return p
try:
 with sync_playwright() as pw:
  b=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_BIN') or None,args=['--no-sandbox']);c=b.new_context();p=open_controlled(c,'a')
  ck('cold actual SW controlling application',p.evaluate('!!navigator.serviceWorker.controller'))
  a=stats(p,'a');ck('cold 40 core plus 263 images',a['coreNetwork']==40 and a['assetNetwork']==263)
  ck('cold 303 resource keys plus metadata',p.evaluate('async n=>(await (await caches.open(n)).keys()).length===305',prefix+'a'))
  p.evaluate("caches.open('unrelated-cache')")
  c.set_offline(True);p.reload();boot(p,'a');ck('offline real app boots',p.evaluate('HAM.DB.APP_VERSION')=='0.2.80');c.set_offline(False)
  # Simulate an interrupted, uncommitted installation left in CacheStorage.
  p.evaluate('''async n=>{let c=await caches.open(n);await c.put('app.js?v=0280',new Response('partial'))}''',prefix+'b')
  setstate(version='b',fail=True)
  # Wait for redundant or failed update, not merely update() resolution.
  p.evaluate('''async()=>{const r=await navigator.serviceWorker.ready;try{await r.update()}catch(_){};let w=r.installing;if(w)await new Promise(resolve=>{if(w.state==='redundant')return resolve();w.addEventListener('statechange',()=>{if(w.state==='redundant')resolve()})})}''')
  p.wait_for_function('async n=>!(await caches.keys()).includes(n)',arg=prefix+'b',timeout=90000)
  ck('failed core removes incomplete staging only',p.evaluate('async n=>(await caches.keys()).includes(n)',prefix+'a'))
  ck('old tab still runs A after failed update',p.evaluate('PWA_LAB_VERSION')=='a')
  # Retry with an abandoned staging cache again.
  p.evaluate('''async n=>{let c=await caches.open(n);await c.put('app.js?v=0280',new Response('partial'))}''',prefix+'b')
  setstate(fail=False)
  with lock:hits.clear()
  update(p);w=waiting(p,'b')
  ck('retry verifies core and reuses 263 images',w['coreNetwork']==40 and w['assetNetwork']==0 and w['reused']==263)
  with lock: retry_hits=list(hits)
  print('RETRY_HTTP',len(retry_hits),retry_hits,flush=True)
  ck('retry does not request precached images over HTTP',not any(urllib.parse.urlsplit(path).path.endswith(('.png','.webp','.svg','.jpg','.jpeg','.gif')) for _,path in retry_hits))
  ck('old controller remains while update waits',p.evaluate('PWA_LAB_VERSION')=='a')
  q=c.new_page();q.goto(url+'?v=lab-b');boot(q,'a');ck('old worker pins new navigation to coherent A',q.evaluate('PWA_LAB_VERSION')=='a')
  ck('old worker serves A script during update',q.evaluate("async()=> (await (await fetch('app.js?v=0280')).text()).includes('PWA_LAB_VERSION=\"a\"')"))
  c.set_offline(True);q.reload();boot(q,'a');ck('waiting update does not break old offline tab',True);c.set_offline(False)
  q.close();p.close();time.sleep(1);p=open_controlled(c,'b');ck('natural activation switches to B after all old tabs close',p.evaluate('PWA_LAB_VERSION')=='b')
  ck('previous cache and unrelated cache retained',p.evaluate('async n=>{let k=await caches.keys();return k.includes(n)&&k.includes("unrelated-cache")}',prefix+'a'))
  c.set_offline(True);p.reload();boot(p,'b');ck('new release offline boot',True)
  ck('offline cached image decodes',p.evaluate('''async()=>{let i=new Image();i.src='assets/hq-baby/animal-base.webp?v=0280';await i.decode();return i.naturalWidth>0}'''))
  ck('wrong-version core fails closed',p.evaluate('''async()=>{try{await fetch('app.js?v=wrong');return false}catch(_){return true}}'''))
  c.set_offline(False);setstate(version='c');update(p);waiting(p,'c');p.close();time.sleep(1);p=open_controlled(c,'a')
  ck('rollback content activates as new generation',p.evaluate('PWA_LAB_VERSION')=='a')
  ck('rollback retains only current and prior activated lab caches',p.evaluate('async prefix=>{let k=await caches.keys();return k.includes(prefix+"c")&&k.includes(prefix+"b")&&!k.includes(prefix+"a")&&k.includes("unrelated-cache")}',prefix))
  ck('no app page errors',not errors);b.close()
finally:
 server.shutdown();server.server_close();Path(__file__).with_name('browser_result.json').write_text(json.dumps({'checks':checks,'errors':errors},indent=2))
print('NATIVE SW QA',len(checks),flush=True)
