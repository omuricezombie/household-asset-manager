"""Native direct-skip test. Uses actual official legacy worker, synthetic data only."""
from pathlib import Path
import http.server,threading,json,os,sys,time,urllib.parse
from playwright.sync_api import sync_playwright
root=Path(sys.argv[1]).resolve();mount='/household-asset-manager/';state={'version':'legacy','fail':False};lock=threading.Lock();hits=[];checks=[];evidence={}
legacy='household-asset-manager-v0.2.80'; target='household-pwa-lab-'+urllib.parse.quote(mount,safe='')+'-skip'
class Handler(http.server.SimpleHTTPRequestHandler):
 def log_message(self,*_):pass
 def do_GET(self):
  with lock: ver=state['version']; fail=state['fail'];hits.append((ver,self.path))
  if not self.path.startswith(mount):self.send_error(404);return
  self.path='/'+self.path[len(mount):];self.directory=str(root/ver)
  if fail and urllib.parse.urlsplit(self.path).path=='/__pwa_0281_app.js':self.send_error(503);return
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
 raise AssertionError(f'{label} timed out: {v}')
def snapshot(p):return p.evaluate('''async n=>{const r=await navigator.serviceWorker.getRegistration(),names=await caches.keys();let marker=null,activated=false;if(names.includes(n)){const c=await caches.open(n),m=await c.match(new URL('__pwa_lab_complete__',r.scope));if(m)marker=await m.json();activated=!!(await c.match(new URL('__pwa_lab_activated__',r.scope)))}return {active:r?.active?.state??null,waiting:r?.waiting?.state??null,installing:r?.installing?.state??null,ctrl:navigator.serviceWorker.controller?.state??null,names,marker,activated,version:window.HAM?.DB?.APP_VERSION??null,booting:document.body.classList.contains('app-booting')}}''',target)
def boot(p,v):poll(lambda:snapshot(p),lambda s:s['version']==v and not s['booting'],f'boot {v}')
def controlled(c,v):
 p=c.new_page();p.goto(url);boot(p,v);p.evaluate('navigator.serviceWorker.ready');p.reload();boot(p,v);poll(lambda:snapshot(p),lambda s:s['ctrl']=='activated','control');return p
def update(p):p.evaluate('async()=>{const r=await navigator.serviceWorker.ready;try{await r.update()}catch(_){}}')
def sentinel(p):return p.evaluate('''async()=>{let d=HAM.DB;return {setting:(await d.get('settings','pwaLabSentinel'))?.value,account:(await d.get('accounts','pwa-lab-account'))?.name,stores:d.STORES.length,schema:d.SCHEMA_VERSION,db:d.DB_NAME}}''')
def seed(p):p.evaluate('''async()=>{const d=HAM.DB;await d.put('settings',{key:'pwaLabSentinel',value:{amount:12345,label:'synthetic'}});await d.put('accounts',{id:'pwa-lab-account',name:'synthetic bank',category:'bank',active:true});}''');return sentinel(p)
def img(rows):return [path for _,path in rows if urllib.parse.urlsplit(path).path.endswith(('.webp','.png','.svg','.jpg','.jpeg','.gif'))]
try:
 with sync_playwright() as pw:
  b=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_BIN') or None,args=['--no-sandbox']);c=b.new_context();p=controlled(c,'0.2.80');data=seed(p);ck('actual legacy controller and synthetic IDB',legacy in snapshot(p)['names'] and data['stores']==11 and data['schema']==3);p.evaluate("caches.open('unrelated-cache')")
  change(version='skip',fail=True);update(p);poll(lambda:snapshot(p),lambda s:s['installing'] is None and s['waiting'] is None and target not in s['names'],'failed skip install');ck('skip install failure preserves legacy and data',legacy in snapshot(p)['names'] and sentinel(p)==data)
  q=c.new_page();q.goto(url+'?skipfail=1');boot(q,'0.2.80');ck('old network-first navigation gets coherent fallback HTML and scripts',sentinel(q)==data)
  c.set_offline(True);q.reload();boot(q,'0.2.80');ck('failed direct update leaves old offline boot usable',sentinel(q)==data);c.set_offline(False)
  change(fail=False)
  with lock:hits.clear()
  update(p);s=poll(lambda:snapshot(p),lambda s:s['waiting']=='installed' and s['installing'] is None and isinstance(s['marker'],dict) and s['marker'].get('release')=='skip','direct install complete');stats=s['marker']['stats'];evidence['warm']=stats
  with lock:rows=list(hits)
  evidence['warm_http_images']=img(rows);evidence['warm_http_count']=len(rows);print('SKIP_STATS',stats,'HTTP',len(rows),'IMAGES',img(rows),flush=True)
  ck('direct skip reuses all 263 legacy image URLs',stats['reused']==263 and stats['assetNetwork']==0 and not img(rows));ck('mapped core fetched and hashed',stats['coreNetwork']==40 and any('__pwa_0281_app.js' in path for _,path in rows))
  q.reload();boot(q,'0.2.80');ck('old tab online remains legacy during direct waiting',sentinel(q)==data);c.set_offline(True);q.reload();boot(q,'0.2.80');ck('old tab offline remains legacy during direct waiting',sentinel(q)==data);c.set_offline(False)
  q.close();p.close();time.sleep(1);p=controlled(c,'0.2.81-lab');ck('direct activation switches to actual versioned app',snapshot(p)['activated'] and sentinel(p)==data);ck('legacy rollback and unrelated cache retained',legacy in snapshot(p)['names'] and 'unrelated-cache' in snapshot(p)['names'])
  c.set_offline(True);p.reload();boot(p,'0.2.81-lab');ck('direct versioned offline restart preserves data',sentinel(p)==data)
  a=next(x['url'] for x in json.loads((root/'skip'/'lab-manifest.json').read_text())['assets'] if 'hq-adult-four/' in x['url']);ck('direct versioned image decodes offline',p.evaluate('''async u=>{let i=new Image();i.src=u;await i.decode();return i.naturalWidth>0}''',a));c.set_offline(False);c.close()
  # Fresh browser sees old compatibility entry first, then current app after native activation/reload.
  c=b.new_context();p=c.new_page();p.goto(url);boot(p,'0.2.80');ck('fresh browser initially loads compatibility runtime',snapshot(p)['version']=='0.2.80');poll(lambda:snapshot(p),lambda s:s['active']=='activated' and s['activated'],'fresh activation');p.reload();boot(p,'0.2.81-lab');ck('fresh browser reload enters new version',snapshot(p)['ctrl']=='activated');c.close();b.close()
finally:
 server.shutdown();server.server_close();Path(__file__).with_name('skip_result.json').write_text(json.dumps({'checks':checks,'evidence':evidence},indent=2))
print('SKIP QA',len(checks),flush=True)
