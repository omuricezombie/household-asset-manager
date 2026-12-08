"""Native legacy direct migration, first start and real stable rollback. Synthetic IDB only."""
import pathlib,sys,time,threading,http.server,urllib.parse,json,os
from playwright.sync_api import sync_playwright
root=pathlib.Path(sys.argv[1]).resolve();mount='/household-asset-manager/';state={'ver':'old80','fail':False};hits=[];checks=[];evidence={};delay_seen=threading.Event();release_delay=threading.Event()
prefix='household-pool-lab-'+urllib.parse.quote(mount,safe='')+'-'
class H(http.server.SimpleHTTPRequestHandler):
 def log_message(self,*a):pass
 def do_GET(self):
  s=state.copy();hits.append((s['ver'],self.path))
  if not self.path.startswith(mount):self.send_error(404);return
  self.directory=str(root/s['ver']);self.path='/'+self.path[len(mount):]
  if s['fail'] and urllib.parse.urlsplit(self.path).path=='/__pwa_v0.2.81-candidate.3_app.js':
   if s['fail']=='wrong200':
    b=b'<!doctype html>wrong CDN response';self.send_response(200);self.send_header('Content-Type','text/html');self.end_headers();self.wfile.write(b);return
   self.send_error(503);return
  if s.get('slow') and '__pwa_v0.2.81-candidate.3-qa-next_app.js' in self.path:
   delay_seen.set();release_delay.wait(8)
  try:super().do_GET()
  except (BrokenPipeError,ConnectionResetError):pass
 def end_headers(self):self.send_header('Cache-Control','no-store');super().end_headers()
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),H);threading.Thread(target=server.serve_forever,daemon=True).start();url=f'http://localhost:{server.server_port}{mount}'
def ck(n,v):assert v,n;checks.append(n);print('PASS',n,flush=True)
def poll(fn,pred,label):
 end=time.monotonic()+90
 while time.monotonic()<end:
  try:v=fn()
  except Exception as e:
   if 'Execution context was destroyed' not in str(e) and 'Cannot find context' not in str(e):raise
   v={'navigation_retry':str(e)};time.sleep(.15);continue
  if pred(v):return v
  time.sleep(.15)
 raise AssertionError(f'{label}: {v}')
def snap(p,release='v0.2.81-candidate.3'):
 return p.evaluate("""async n=>{let r=await navigator.serviceWorker.getRegistration(),names=await caches.keys(),m=null,act=false;if(names.includes(n)){let c=await caches.open(n),x=await c.match(new URL('__pool_complete__',r.scope));if(x)m=await x.json();act=!!await c.match(new URL('__pool_activated__',r.scope))}return {names,version:window.HAM?.DB?.APP_VERSION??null,booting:document.body.classList.contains('app-booting'),active:r?.active?.state??null,waiting:r?.waiting?.state??null,installing:r?.installing?.state??null,ctrl:navigator.serviceWorker.controller?.state??null,m,act,status:document.getElementById('status')?.textContent??null}}""",prefix+'gen-'+release)
def ledger_payload(p):
 return p.evaluate("""async ([n,u])=>{const r=await(await caches.open(n)).match(u);return await r.text()}""",[prefix+'ledger',url+'__pool_ledger__'])
def boot(p,v):return poll(lambda:snap(p),lambda s:s['version']==v and not s['booting'],'boot '+v)
def control(c,v):
 p=c.new_page();p.goto(url);boot(p,v);p.evaluate('navigator.serviceWorker.ready');p.reload();boot(p,v);poll(lambda:snap(p),lambda s:s['ctrl']=='activated','control');return p
def data(p):return p.evaluate("""async()=>({value:(await HAM.DB.get('settings','gateSentinel'))?.value,account:(await HAM.DB.get('accounts','v0.2.81-candidate.3ccount'))?.name,stores:HAM.DB.STORES.length,schema:HAM.DB.SCHEMA_VERSION,db:HAM.DB.DB_NAME})""")
def seed(p):
 p.evaluate("""async()=>{await HAM.DB.put('settings',{key:'gateSentinel',value:12345});await HAM.DB.put('accounts',{id:'v0.2.81-candidate.3ccount',name:'synthetic bank',category:'bank',active:true});await caches.open('unrelated-cache')}""");return data(p)
def update(p):p.evaluate('async()=>{const r=await navigator.serviceWorker.ready;try{await r.update()}catch(_){}}')
def wait(p,release):return poll(lambda:snap(p,release),lambda s:s['waiting']=='installed' and s['m'] and s['m']['release']==release,'waiting '+release)
def verify_assets(p,c):
 entries=json.loads((root/'v0.2.81-candidate.3'/'pwa-release-manifest.json').read_text())['manifest']['assets'];c.set_offline(True)
 try:
  return p.evaluate("""async entries=>{const failures=[];let count=0;for(const a of entries){try{const r=await fetch(a.url,{cache:'no-store'});if(!r.ok)throw Error('HTTP '+r.status);const b=await r.arrayBuffer(),h=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',b)),x=>x.toString(16).padStart(2,'0')).join('');if(b.byteLength!==a.bytes||h!==a.sha256)throw Error('hash');const i=new Image();i.src=a.url;await i.decode();if(!i.naturalWidth)throw Error('decode');count++;}catch(e){failures.push([a.url,String(e)]);}}return {count,failures}}""",entries)
 finally:c.set_offline(False)
def activation(c,p,release):
 p.close();time.sleep(1);p=control(c,'0.2.81-candidate.3');poll(lambda:snap(p,release),lambda s:s['act'] and s['active']=='activated','activation '+release);return p
try:
 with sync_playwright() as pw:
  b=pw.chromium.launch(args=['--no-sandbox'],executable_path=os.environ.get('CHROMIUM_BIN') or None)
  for old,v in [('old79','0.2.79'),('old80','0.2.80')]:
   state.update(ver=old,fail=False);c=b.new_context();p=control(c,v);d=seed(p);oldcache='household-asset-manager-v'+v;ck(old+' actual stable control and IDB',d['stores']==11 and d['schema']==3 and oldcache in snap(p)['names'])
   state.update(ver='v0.2.81-candidate.3',fail=True);update(p);poll(lambda:snap(p),lambda s:s['installing'] is None and s['waiting'] is None and prefix+'gen-v0.2.81-candidate.3' not in s['names'],'failed install')
   q=c.new_page();q.goto(url);boot(q,v);ck(old+' gate restores exact old app online after failed install',data(q)==d)
   # Both canonical navigation entries are overwritten by the legacy SW; embedded
   # shell can still restore the old application, not just another cache entry.
   q.goto(url+'index.html');boot(q,v);ck(old+' explicit index entry coherent',data(q)==d)
   c.set_offline(True);q.reload();boot(q,v);ck(old+' cached gate restores old app offline',data(q)==d);c.set_offline(False)
   state['fail']='wrong200';update(p);poll(lambda:snap(p),lambda s:s['installing'] is None and s['waiting'] is None and prefix+'gen-v0.2.81-candidate.3' not in s['names'],'wrong body rejected');q.reload();boot(q,v);ck(old+' HTTP200 wrong core hash rejects update and preserves old',data(q)==d)
   # Browser without Web Locks must retain verified legacy app.
   q.add_init_script("Object.defineProperty(navigator,'locks',{value:undefined})");q.reload();boot(q,v);ck(old+' lockless gate retains legacy app',data(q)==d)
   q.close();q=c.new_page();q.goto(url);boot(q,v)
   state['fail']=False;hits.clear();update(p);s=wait(p,'v0.2.81-candidate.3');stats=s['m']['stats'];evidence[old]=stats;print('MIGRATION',old,stats,flush=True);ck(old+' verified legacy image reuse',stats['legacyReuse']>=248 and stats['assetNetwork']+stats['legacyReuse']==252)
   q.reload();boot(q,v);ck(old+' waiting keeps legacy app',data(q)==d);q.close();p=activation(c,p,'v0.2.81-candidate.3');ck(old+' direct activation preserves IDB and old rollback',data(p)==d and oldcache in snap(p)['names'] and 'unrelated-cache' in snap(p)['names'])
   c.set_offline(True);p.reload();boot(p,'0.2.81-candidate.3');ck(old+' new offline boot',data(p)==d);c.set_offline(False)
   evidence[old+'_offline_assets']=verify_assets(p,c);ck(old+' all 268 exact URLs hash decode offline',evidence[old+'_offline_assets']['count']==268 and not evidence[old+'_offline_assets']['failures'])
   # Roll back to the actual legacy worker and re-enter the exact same candidate.
   # The ledger is a cache record, not proof of the currently active worker.
   before=ledger_payload(p)
   state['ver']=old;update(p);poll(lambda:snap(p),lambda s:s['active']=='activated' and s['waiting'] is None and s['installing'] is None and oldcache in s['names'],'first rollback stable active')
   p.close();p=control(c,v);ck(old+' first rollback preserves actual legacy data and ledger',data(p)==d and ledger_payload(p)==before)
   state['ver']='v0.2.81-candidate.3';hits.clear();update(p);wait(p,'v0.2.81-candidate.3')
   ck(old+' same candidate reentry has no immutable source downloads',not any('__pwa_v0.2.81-candidate.3_' in path or '__pwa_objects/' in path for _,path in hits))
   p=activation(c,p,'v0.2.81-candidate.3');ck(old+' same candidate reentry preserves IDB and exact ledger',data(p)==d and ledger_payload(p)==before and oldcache in snap(p)['names'])
   c.set_offline(True);p.reload();boot(p,'0.2.81-candidate.3');ck(old+' reentry offline boot and data',data(p)==d);c.set_offline(False)
   evidence[old+'_reentry_assets']=verify_assets(p,c);ck(old+' reentry all 268 assets offline hash decode',evidence[old+'_reentry_assets']['count']==268 and not evidence[old+'_reentry_assets']['failures'])
   state.update(ver='v0.2.81-candidate.3-qa-next',slow=True);delay_seen.clear();release_delay.clear();update(p)
   try:
    assert delay_seen.wait(10),'slow immutable core request was not observed'
    q=c.new_page();t=time.perf_counter();q.goto(url,timeout=4000);boot(q,'0.2.81-candidate.3');elapsed=round((time.perf_counter()-t)*1000,2)
    evidence[old+'_during_install_navigation_ms']=elapsed
    ck(old+' navigation while installer blocked',elapsed<4000 and not release_delay.is_set() and data(q)==d and snap(q)['installing']=='installing')
    q.close()
   finally:release_delay.set();state['slow']=False
   s=wait(p,'v0.2.81-candidate.3-qa-next');ck(old+' subsequent warm update zero image download',s['m']['stats']['assetNetwork']==0 and s['m']['stats']['poolReuse']==252);p=activation(c,p,'v0.2.81-candidate.3-qa-next');ck(old+' drops only known legacy cache after second activation',oldcache not in snap(p,'v0.2.81-candidate.3-qa-next')['names'] and data(p)==d and 'unrelated-cache' in snap(p,'v0.2.81-candidate.3-qa-next')['names'])
   # actual rollback to prior stable, old SW skipWaiting/claim needs restart
   state['ver']=old;update(p);poll(lambda:snap(p),lambda s:s['active']=='activated' and s['waiting'] is None and s['installing'] is None and oldcache in s['names'],'rollback stable active');p.close();p=control(c,v);ck(old+' stable rollback after restart preserves data',data(p)==d);c.set_offline(True);p.reload();boot(p,v);ck(old+' rollback offline',data(p)==d);c.close()
  # Reproduce the user's existing state: candidate.2 previously activated, then legacy rollback.
  state.update(ver='old80',fail=False);c=b.new_context();p=control(c,'0.2.80');d=seed(p)
  state['ver']='v0.2.81-candidate.2';update(p);wait(p,'v0.2.81-candidate.2');p.close();p=control(c,'0.2.81-candidate.2')
  poll(lambda:snap(p,'v0.2.81-candidate.2'),lambda s:s['act'] and s['active']=='activated','candidate.2 active')
  ck('candidate.2 actual activation preserves data',data(p)==d)
  before=ledger_payload(p);state['ver']='old80';update(p);poll(lambda:snap(p),lambda s:s['active']=='activated' and s['waiting'] is None and s['installing'] is None and 'household-asset-manager-v0.2.80' in s['names'],'candidate.2 rollback')
  p.close();p=control(c,'0.2.80');ck('candidate.2 rollback to legacy retains ledger',data(p)==d and ledger_payload(p)==before)
  state['ver']='v0.2.81-candidate.3';update(p);wait(p,'v0.2.81-candidate.3');p=activation(c,p,'v0.2.81-candidate.3')
  lp=json.loads(json.loads(ledger_payload(p))['payload'])
  ck('candidate.3 supersedes retained candidate.2 safely',lp['active']['release']=='v0.2.81-candidate.3' and lp['prior']['release']=='v0.2.81-candidate.2' and data(p)==d)
  c.set_offline(True);p.reload();boot(p,'0.2.81-candidate.3');ck('candidate.2 rollback to candidate.3 offline',data(p)==d);c.set_offline(False)
  state['ver']='old80';update(p);poll(lambda:snap(p),lambda s:s['active']=='activated' and s['waiting'] is None and s['installing'] is None and 'household-asset-manager-v0.2.80' in s['names'],'candidate.3 rollback from prior candidate')
  p.close();p=control(c,'0.2.80');before=ledger_payload(p);ck('candidate.3 rollback with prior generation preserves data',data(p)==d)
  state['ver']='v0.2.81-candidate.3';update(p);wait(p,'v0.2.81-candidate.3');p=activation(c,p,'v0.2.81-candidate.3')
  ck('candidate.3 reentry preserves both recorded generations',ledger_payload(p)==before and data(p)==d and prefix+'gen-v0.2.81-candidate.2' in snap(p)['names'])
  c.set_offline(True);p.reload();boot(p,'0.2.81-candidate.3');ck('candidate.3 repeated migration offline preserves data',data(p)==d);c.set_offline(False);c.close()
  state.update(ver='v0.2.81-candidate.3',fail=False);c=b.new_context();p=c.new_page();p.goto(url);boot(p,'0.2.81-candidate.3');ck('fresh gate automatically enters new version without old app',snap(p)['ctrl']=='activated');evidence['fresh_offline_assets']=verify_assets(p,c);ck('fresh all 268 exact URLs hash decode offline',evidence['fresh_offline_assets']['count']==268 and not evidence['fresh_offline_assets']['failures']);c.set_offline(True);p.reload();boot(p,'0.2.81-candidate.3');ck('fresh offline restart',snap(p)['ctrl']=='activated');c.close();b.close()
finally:
 server.shutdown();server.server_close();pathlib.Path(__file__).with_name('migration_result.json').write_text(json.dumps({'checks':checks,'evidence':evidence},indent=2))
print('R12_MIGRATION_QA',len(checks),flush=True)
