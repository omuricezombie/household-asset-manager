"""Native legacy direct migration, first start and real stable rollback. Synthetic IDB only."""
import pathlib,sys,time,threading,http.server,urllib.parse,json,os
from playwright.sync_api import sync_playwright
RELEASE='v0.2.83-candidate.1'
VERSION=RELEASE[1:]
NEXT_RELEASE=RELEASE+'-qa-next'
PREVIOUS_RELEASE='v0.2.81-candidate.3'
root=pathlib.Path(sys.argv[1]).resolve();mount='/household-asset-manager/';state={'ver':'old80','fail':False};hits=[];checks=[];evidence={};delay_seen=threading.Event();release_delay=threading.Event()
prefix='household-pool-lab-'+urllib.parse.quote(mount,safe='')+'-'
class H(http.server.SimpleHTTPRequestHandler):
 def log_message(self,*a):pass
 def do_GET(self):
  s=state.copy();hits.append((s['ver'],self.path))
  if not self.path.startswith(mount):self.send_error(404);return
  self.directory=str(root/s['ver']);self.path='/'+self.path[len(mount):]
  if s['fail'] and urllib.parse.urlsplit(self.path).path==f'/__pwa_{RELEASE}_app.js':
   if s['fail']=='wrong200':
    b=b'<!doctype html>wrong CDN response';self.send_response(200);self.send_header('Content-Type','text/html');self.end_headers();self.wfile.write(b);return
   self.send_error(503);return
  if s.get('slow') and f'__pwa_{NEXT_RELEASE}_app.js' in self.path:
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
def snap(p,release=RELEASE):
 return p.evaluate("""async n=>{let r=await navigator.serviceWorker.getRegistration(),names=await caches.keys(),m=null,act=false;if(names.includes(n)){let c=await caches.open(n),x=await c.match(new URL('__pool_complete__',r.scope));if(x)m=await x.json();act=!!await c.match(new URL('__pool_activated__',r.scope))}return {names,version:window.HAM?.DB?.APP_VERSION??null,booting:document.body.classList.contains('app-booting'),active:r?.active?.state??null,waiting:r?.waiting?.state??null,installing:r?.installing?.state??null,ctrl:navigator.serviceWorker.controller?.state??null,m,act,status:document.getElementById('status')?.textContent??null}}""",prefix+'gen-'+release)
def ledger_payload(p):
 return p.evaluate("""async ([n,u])=>{const r=await(await caches.open(n)).match(u);return await r.text()}""",[prefix+'ledger',url+'__pool_ledger__'])
def boot(p,v):return poll(lambda:snap(p),lambda s:s.get('version')==v and not s['booting'],'boot '+v)
def control(c,v):
 p=c.new_page();p.set_default_timeout(10000);p.goto(url);boot(p,v);p.evaluate('navigator.serviceWorker.ready');p.reload();boot(p,v);poll(lambda:snap(p),lambda s:s['ctrl']=='activated','control');return p
def data(p):
 return p.evaluate("""async()=>{const db=HAM.DB;
 const value=async(store,key)=>await db.get(store,key)??null;
 return {value:(await value('settings','gateSentinel'))?.value,account:await value('accounts','qa-bank'),
 transaction:await value('transactions','qa-expense'),transfer:await value('settings','internalTransferV1'),
 stores:db.STORES.length,schema:db.SCHEMA_VERSION,db:db.DB_NAME,version:(await db.open()).version}}""")
def seed(p):
 p.evaluate("""async()=>{const db=HAM.DB,month=db.currentMonth();
 await db.put('settings',{key:'gateSentinel',value:12345});
 await db.put('accounts',{id:'qa-bank',name:'synthetic bank',category:'bank',active:true});
 await db.put('transactions',{id:'qa-expense',month,date:month+'-01',kind:'expense',amount:123,category:'日用品',
 merchantRaw:'synthetic shop',merchantNormalized:'synthetic shop',paymentMethod:'cash',sourceType:'manual'});
 if(window.TransferStorageR2){
   const transfers=TransferStorageR2.create(db);
   await transfers.savePlan(await transfers.read(),'qa-transfer',{from:'qa-bank',to:'cash-wallet',
     amount:200,sent:db.ymd(),memo:'synthetic transfer'});
 }
 await caches.open('unrelated-cache')}""")
 return data(p)
def backup(p):
 return p.evaluate('HAM.DB.buildBackup()')
def restore(p,payload):
 return p.evaluate("""async b=>{
 const db=HAM.DB,roundtrip=JSON.parse(JSON.stringify(b));
 if(!await db.validateBackup(roundtrip))throw Error('backup validation');
 await db.restoreBackup(roundtrip);
 const result=await db.buildBackup();
 return db.STORES.filter(name=>name!=='meta').every(name=>
   db.stableStringify(result.stores[name])===db.stableStringify(b.stores[name]));
 }""",payload)
def cache_image_bodies(p):
 return p.evaluate(r"""async()=>{const results={};
 for(const name of await caches.keys()){
   const cache=await caches.open(name);let bytes=0,count=0;
   for(const request of await cache.keys()){
     const pathname=new URL(request.url).pathname;
     if(!/\.(webp|png|svg|jpe?g|gif)$/i.test(pathname) && !pathname.includes('/__pool_object__/'))continue;
     const response=await cache.match(request);
     bytes+=(await response.arrayBuffer()).byteLength;count++;
   }
   if(count)results[name]={bytes,count};
 }
 return results;}""")
def r5_offline(p):
 def screen(name):
  p.locator(f'[data-screen={name}].active').wait_for()
 p.locator('#manageNav').click()
 p.locator('#manageMenu [data-nav=data]').wait_for()
 p.locator('#manageMenuClose').click()
 p.wait_for_function('!history.state?.manageMenu')
 p.locator('[data-screen=home] .transfer-entry').click()
 screen('transfer')
 p.locator('#trHistoryPanel > summary').click()
 p.locator('#trHistory [data-transfer-id=qa-transfer]').get_by_text('移動完了').wait_for()
 p.locator('#trRepairLink').click()
 p.wait_for_function(
  "document.querySelector('#trHeading').textContent.includes('修正')")
 p.locator('#trPending [data-transfer-id=qa-transfer] summary').click()
 p.locator('#trPending').get_by_text('synthetic transfer',exact=True).wait_for()
 p.locator('#trBack').click()
 p.locator('#trPending .tr-detail[open]').wait_for(state='detached')
 p.locator('#trBack').click()
 screen('transfer')
 p.locator('#trBack').click()
 screen('home')
def update(p):p.evaluate('async()=>{const r=await navigator.serviceWorker.ready;try{await r.update()}catch(_){}}')
def wait(p,release):return poll(lambda:snap(p,release),lambda s:s['waiting']=='installed' and s['m'] and s['m']['release']==release,'waiting '+release)
def verify_assets(p,c):
 entries=json.loads((root/RELEASE/'pwa-release-manifest.json').read_text())['manifest']['assets'];c.set_offline(True)
 try:
  return p.evaluate("""async entries=>{const failures=[];let count=0;for(const a of entries){try{const r=await fetch(a.url,{cache:'no-store'});if(!r.ok)throw Error('HTTP '+r.status);const b=await r.arrayBuffer(),h=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',b)),x=>x.toString(16).padStart(2,'0')).join('');if(b.byteLength!==a.bytes||h!==a.sha256)throw Error('hash');const i=new Image();i.src=a.url;await i.decode();if(!i.naturalWidth)throw Error('decode');count++;}catch(e){failures.push([a.url,String(e)]);}}return {count,failures}}""",entries)
 finally:c.set_offline(False)
def activation(c,p,release):
 p.close();time.sleep(1);p=control(c,release[1:]);poll(lambda:snap(p,release),lambda s:s['act'] and s['active']=='activated','activation '+release);return p
try:
 with sync_playwright() as pw:
  b=pw.chromium.launch(args=['--no-sandbox'],executable_path=os.environ.get('CHROMIUM_BIN') or None)
  for old,v in [('old82','0.2.82'),('old80','0.2.80'),('old79','0.2.79')]:
   state.update(ver=old,fail=False);c=b.new_context();p=control(c,v);d=seed(p);old_backup=backup(p);oldcache='household-asset-manager-v'+v;ck(old+' actual stable control and IDB',d['stores']==11 and d['schema']==3 and d['version']==2 and d['db']=='householdAssetManagerDB_v2' and d['transaction']['amount']==123 and oldcache in snap(p)['names'])
   if old=='old82': evidence['stable82_images']=cache_image_bodies(p)
   state.update(ver=RELEASE,fail=True);update(p);poll(lambda:snap(p),lambda s:s['installing'] is None and s['waiting'] is None and prefix+'gen-'+RELEASE not in s['names'],'failed install')
   q=c.new_page();q.goto(url);boot(q,v);ck(old+' gate restores exact old app online after failed install',data(q)==d)
   # Both canonical navigation entries are overwritten by the legacy SW; embedded
   # shell can still restore the old application, not just another cache entry.
   q.goto(url+'index.html');boot(q,v);ck(old+' explicit index entry coherent',data(q)==d)
   c.set_offline(True);q.reload();boot(q,v);ck(old+' cached gate restores old app offline',data(q)==d);c.set_offline(False)
   state['fail']='wrong200';update(p);poll(lambda:snap(p),lambda s:s['installing'] is None and s['waiting'] is None and prefix+'gen-'+RELEASE not in s['names'],'wrong body rejected');q.reload();boot(q,v);ck(old+' HTTP200 wrong core hash rejects update and preserves old',data(q)==d)
   # Browser without Web Locks must retain verified legacy app.
   q.add_init_script("Object.defineProperty(navigator,'locks',{value:undefined})");q.reload();boot(q,v);ck(old+' lockless gate retains legacy app',data(q)==d)
   q.close();q=c.new_page();q.goto(url);boot(q,v)
   state['fail']=False;hits.clear();started=time.perf_counter();update(p);s=wait(p,RELEASE);evidence[old+'_install_ms']=round((time.perf_counter()-started)*1000,2);stats=s['m']['stats'];evidence[old]=stats;print('MIGRATION',old,stats,flush=True);ck(old+' verified legacy image reuse',stats['legacyReuse']>=248 and stats['assetNetwork']+stats['legacyReuse']==252)
   q.reload();boot(q,v);ck(old+' waiting keeps legacy app',data(q)==d);q.close();p=activation(c,p,RELEASE);evidence[old+'_update_to_control_ms']=round((time.perf_counter()-started)*1000,2);ck(old+' direct activation preserves IDB and old rollback',data(p)==d and oldcache in snap(p)['names'] and 'unrelated-cache' in snap(p)['names'])
   c.set_offline(True);p.reload();boot(p,VERSION);ck(old+' new offline boot',data(p)==d)
   if old=='old82':
    ck('old82 scheduled transfer retained offline',d['transfer']['value']['rows'][0]['amount']==200)
    r5_offline(p);ck('candidate offline r5 transfer history and back navigation',data(p)==d)
    evidence['candidate_with_legacy_images']=cache_image_bodies(p)
   c.set_offline(False)
   ck(old+' old JSON restored by candidate',restore(p,old_backup) and data(p)==d)
   candidate_backup=backup(p)
   evidence[old+'_offline_assets']=verify_assets(p,c);ck(old+' all 268 exact URLs hash decode offline',evidence[old+'_offline_assets']['count']==268 and not evidence[old+'_offline_assets']['failures'])
   # Roll back to the actual legacy worker and re-enter the exact same candidate.
   # The ledger is a cache record, not proof of the currently active worker.
   before=ledger_payload(p)
   state['ver']=old;update(p);poll(lambda:snap(p),lambda s:s['active']=='activated' and s['waiting'] is None and s['installing'] is None and oldcache in s['names'],'first rollback stable active')
   p.close();p=control(c,v);ck(old+' first rollback preserves actual legacy data and ledger',data(p)==d and ledger_payload(p)==before)
   ck(old+' candidate JSON restored by stable',restore(p,candidate_backup) and data(p)==d)
   state['ver']=RELEASE;hits.clear();started=time.perf_counter();update(p);wait(p,RELEASE);evidence[old+'_same_release_reentry_ms']=round((time.perf_counter()-started)*1000,2)
   ck(old+' same candidate reentry has no immutable source downloads',not any(f'__pwa_{RELEASE}_' in path or '__pwa_objects/' in path for _,path in hits))
   p=activation(c,p,RELEASE);ck(old+' same candidate reentry preserves IDB and exact ledger',data(p)==d and ledger_payload(p)==before and oldcache in snap(p)['names'])
   c.set_offline(True);p.reload();boot(p,VERSION);ck(old+' reentry offline boot and data',data(p)==d);c.set_offline(False)
   evidence[old+'_reentry_assets']=verify_assets(p,c);ck(old+' reentry all 268 assets offline hash decode',evidence[old+'_reentry_assets']['count']==268 and not evidence[old+'_reentry_assets']['failures'])
   state.update(ver=NEXT_RELEASE,slow=True);delay_seen.clear();release_delay.clear();started=time.perf_counter();update(p)
   try:
    assert delay_seen.wait(10),'slow immutable core request was not observed'
    q=c.new_page();t=time.perf_counter();q.goto(url,timeout=4000);boot(q,VERSION);elapsed=round((time.perf_counter()-t)*1000,2)
    evidence[old+'_during_install_navigation_ms']=elapsed
    ck(old+' navigation while installer blocked',elapsed<4000 and not release_delay.is_set() and data(q)==d and snap(q)['installing']=='installing')
    q.close()
   finally:release_delay.set();state['slow']=False
   s=wait(p,NEXT_RELEASE);evidence[old+'_warm_install_with_injected_delay_ms']=round((time.perf_counter()-started)*1000,2);ck(old+' subsequent warm update zero image download',s['m']['stats']['assetNetwork']==0 and s['m']['stats']['poolReuse']==252);p=activation(c,p,NEXT_RELEASE);ck(old+' drops only known legacy cache after second activation',oldcache not in snap(p,NEXT_RELEASE)['names'] and data(p)==d and 'unrelated-cache' in snap(p,NEXT_RELEASE)['names'])
   if old=='old82':
    evidence['two_candidate_generations_images']=cache_image_bodies(p)
    owned=evidence['two_candidate_generations_images']
    ck('one image pool for two generations',list(owned)==[prefix+'objects'] and owned[prefix+'objects']['count']==252)
   # actual rollback to prior stable, old SW skipWaiting/claim needs restart
   state['ver']=old;update(p);poll(lambda:snap(p),lambda s:s['active']=='activated' and s['waiting'] is None and s['installing'] is None and oldcache in s['names'],'rollback stable active');p.close();p=control(c,v);ck(old+' stable rollback after restart preserves data',data(p)==d);c.set_offline(True);p.reload();boot(p,v);ck(old+' rollback offline',data(p)==d);c.close()
  # Check the previous lightweight generation after actual stable rollback.
  state.update(ver='old80',fail=False);c=b.new_context();p=control(c,'0.2.80');d=seed(p)
  state['ver']=PREVIOUS_RELEASE;update(p);wait(p,PREVIOUS_RELEASE);p.close();p=control(c,PREVIOUS_RELEASE[1:])
  poll(lambda:snap(p,PREVIOUS_RELEASE),lambda s:s['act'] and s['active']=='activated','previous lightweight active')
  ck('previous lightweight actual activation preserves data',data(p)==d)
  before=ledger_payload(p);state['ver']='old80';update(p);poll(lambda:snap(p),lambda s:s['active']=='activated' and s['waiting'] is None and s['installing'] is None and 'household-asset-manager-v0.2.80' in s['names'],'previous lightweight rollback')
  p.close();p=control(c,'0.2.80');ck('previous lightweight rollback to legacy retains ledger',data(p)==d and ledger_payload(p)==before)
  state['ver']=RELEASE;update(p);wait(p,RELEASE);p=activation(c,p,RELEASE)
  lp=json.loads(json.loads(ledger_payload(p))['payload'])
  ck('new candidate supersedes retained previous lightweight safely',lp['active']['release']==RELEASE and lp['prior']['release']==PREVIOUS_RELEASE and data(p)==d)
  c.set_offline(True);p.reload();boot(p,VERSION);ck('previous lightweight rollback to new candidate offline',data(p)==d);c.set_offline(False)
  state['ver']='old80';update(p);poll(lambda:snap(p),lambda s:s['active']=='activated' and s['waiting'] is None and s['installing'] is None and 'household-asset-manager-v0.2.80' in s['names'],'new candidate rollback from prior candidate')
  p.close();p=control(c,'0.2.80');before=ledger_payload(p);ck('new candidate rollback with prior generation preserves data',data(p)==d)
  state['ver']=RELEASE;update(p);wait(p,RELEASE);p=activation(c,p,RELEASE)
  ck('new candidate reentry preserves both recorded generations',ledger_payload(p)==before and data(p)==d and prefix+'gen-'+PREVIOUS_RELEASE in snap(p)['names'])
  c.set_offline(True);p.reload();boot(p,VERSION);ck('new candidate repeated migration offline preserves data',data(p)==d);c.set_offline(False);c.close()
  # Same origin and browser, a real full-cache .80 to .82 stable update for comparison.
  state.update(ver='old80',fail=False);c=b.new_context();p=control(c,'0.2.80')
  evidence['stable80_images']=cache_image_bodies(p)
  state['ver']='old82';started=time.perf_counter();update(p);p.close();p=control(c,'0.2.82')
  evidence['full_stable_update_to_control_ms']=round((time.perf_counter()-started)*1000,2)
  c.close()
  state.update(ver=RELEASE,fail=False);c=b.new_context();p=c.new_page();started=time.perf_counter();p.goto(url);boot(p,VERSION);evidence['fresh_boot_ms']=round((time.perf_counter()-started)*1000,2);ck('fresh gate automatically enters new version without old app',snap(p)['ctrl']=='activated');evidence['fresh_candidate_images']=cache_image_bodies(p);evidence['fresh_offline_assets']=verify_assets(p,c);ck('fresh all 268 exact URLs hash decode offline',evidence['fresh_offline_assets']['count']==268 and not evidence['fresh_offline_assets']['failures']);c.set_offline(True);p.reload();boot(p,VERSION);ck('fresh offline restart',snap(p)['ctrl']=='activated');c.close();b.close()
finally:
 server.shutdown();server.server_close();pathlib.Path(__file__).with_name('migration_result.json').write_text(json.dumps({'checks':checks,'evidence':evidence},indent=2))
print('PWA_REBASE_MIGRATION_QA',len(checks),flush=True)
