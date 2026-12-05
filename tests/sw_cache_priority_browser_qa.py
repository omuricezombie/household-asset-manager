"""Isolated actual service worker; assert cache hits avoid an intentionally stalled server."""
from pathlib import Path
import functools, http.server, threading, json, os
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
image='./assets/hq-baby/animal-base.webp?v=0276c1'
image_path='/'+image.removeprefix('./')
slow=threading.Event(); release=threading.Event(); hits=[]; lock=threading.Lock()
class Handler(http.server.SimpleHTTPRequestHandler):
 def log_message(self,*_):pass
 def do_GET(self):
  if self.path==image_path:
   with lock:hits.append(self.path)
   if slow.is_set():release.wait(15)
  try:super().do_GET()
  except (BrokenPipeError,ConnectionResetError):pass
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(root)));threading.Thread(target=server.serve_forever,daemon=True).start()
checks=[]
def ck(name,ok):
 assert ok,name;checks.append(name);print('PASS',name,flush=True)
try:
 with sync_playwright() as pw:
  b=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_BIN') or None,args=['--no-sandbox']);c=b.new_context();p=c.new_page();errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
  # app.js intentionally registers only for HTTPS or localhost (not 127.0.0.1).
  p.goto(f'http://localhost:{server.server_port}/index.html');p.wait_for_function('window.HAM?.DB&&!document.body.classList.contains("app-booting")')
  try:p.wait_for_function('navigator.serviceWorker.controller!==null',timeout=90000)
  except Exception:
   print('SW_DIAGNOSTIC',p.evaluate('''async()=>({url:location.href,secure:isSecureContext,registrations:(await navigator.serviceWorker.getRegistrations()).map(r=>({scope:r.scope,installing:r.installing?.state,waiting:r.waiting?.state,active:r.active?.state})),caches:await caches.keys()})'''),flush=True);raise
  ck('actual service worker controls app',p.evaluate('navigator.serviceWorker.controller!==null'))
  ck('image in current cache',p.evaluate('''async u=>{let c=await caches.open('household-asset-manager-v0.2.76-candidate.1');let r=await c.match(u);return !!r&&r.ok&&r.headers.get('content-type').includes('image/')}''',image))
  # Explicit no-store fetch prevents HTTP-cache hits masking service worker behavior.
  decode='''async u=>{let r=await fetch(u,{cache:'no-store'});if(!r.ok||!r.headers.get('content-type')?.startsWith('image/'))throw Error('Not an image');let o=URL.createObjectURL(await r.blob());try{let i=new Image();i.src=o;await i.decode();return i.naturalWidth>0}catch(e){throw e}finally{URL.revokeObjectURL(o)}}'''
  ck('initial image decode',p.evaluate(decode,image))
  with lock:before=len(hits)
  slow.set()
  try:
   ck('cached image decodes while network would stall',p.evaluate('''async u=>{let controller=new AbortController(),timer=setTimeout(()=>controller.abort(),5000);try{let r=await fetch(u,{cache:'no-store',signal:controller.signal});if(!r.ok||!r.headers.get('content-type')?.startsWith('image/'))return false;let o=URL.createObjectURL(await r.blob());try{let i=new Image();i.src=o;await i.decode();return i.naturalWidth>0}finally{URL.revokeObjectURL(o)}}finally{clearTimeout(timer)}}''',image))
   with lock:after=len(hits)
   ck('no request reached stalled image server',after==before)
  finally:slow.clear();release.set()
  c.set_offline(True);ck('offline cached image decode',p.evaluate(decode,image))
  ck('missing offline image never returns HTML',p.evaluate("async()=>{try{let r=await fetch('./assets/qa-absent.webp',{cache:'no-store'});return !r.ok&&!r.headers.get('content-type')?.includes('text/html')}catch(_){return true}}"))
  p.reload();p.wait_for_function('window.HAM?.DB&&!document.body.classList.contains("app-booting")');ck('offline app reload',p.evaluate('HAM.DB.APP_VERSION')=='0.2.76-candidate.1');ck('offline pending scripts',p.evaluate('''async()=>{const c=await caches.open('household-asset-manager-v0.2.76-candidate.1');return (await Promise.all(['model','store','view','ui'].map(async k=>!!await c.match(new URL('dcard-pending-'+k+'.js?v=0276c1',location.href))))).every(Boolean)}'''));ck('no page errors',not errors);c.set_offline(False);b.close()
  print('CACHE BROWSER PASS',len(checks),flush=True)
finally:
 release.set();server.shutdown();server.server_close();out=root/'artifacts/sw_cache_priority_result.json';out.parent.mkdir(exist_ok=True);out.write_text(json.dumps({'checks':checks},indent=2))
