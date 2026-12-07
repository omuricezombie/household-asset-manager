"""Candidate.1 matched native benchmark: same generated runtime, exact same 268 URLs, same gate, separate fresh profiles. Only cache policy changes. Baseline is r4 lab, not current production SW."""
import pathlib,sys,json,time,threading,http.server,urllib.parse,os,tempfile,statistics,shutil
from playwright.sync_api import sync_playwright
root=pathlib.Path(sys.argv[1]).resolve();mount='/household-asset-manager/';state={'ver':'legacy','slow':False};hits=[]
for x in ('a','b','c'):
 d=root/('sep-'+x);shutil.copytree(root/('shared-'+x),d)
 m=json.loads((d/'pwa-release-manifest.json').read_text())['manifest']
 text='const LEGACY_CACHES=["household-asset-manager-v0.2.80","household-asset-manager-v0.2.79"];\nconst RELEASE='+json.dumps('sep-'+x)+';\nconst MANIFEST='+json.dumps(m,separators=(',',':'))+';\n'
 (d/'service-worker.js').write_text(text+(pathlib.Path(__file__).with_name('separate.js')).read_text())
class Handler(http.server.SimpleHTTPRequestHandler):
 def log_message(self,*_):pass
 def do_GET(self):
  ver=state['ver'];hits.append((ver,self.path));
  if state['slow'] and '__pwa_shared-c_app.js' in self.path:time.sleep(3)
  self.directory=str(root/ver);self.path='/'+self.path.removeprefix(mount);super().do_GET()
 def end_headers(self):self.send_header('Cache-Control','no-store');super().end_headers()
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler);threading.Thread(target=server.serve_forever,daemon=True).start();url=f'http://localhost:{server.server_port}{mount}'
manifest=json.loads((root/'shared-a/pwa-release-manifest.json').read_text())['manifest'];assert len(manifest['assets'])==268 and len({a['sha256'] for a in manifest['assets']})==252 and len(manifest['core'])==40;assets=[x['url'] for x in sorted(manifest['assets'],key=lambda a:a['bytes'])];sample=[assets[round(i*(len(assets)-1)/19)] for i in range(20)];results={};checks=[]
def ck(n,v):assert v,n;checks.append(n);print('PASS',n,flush=True)
def poll(fn,pred,label):
 end=time.monotonic()+90
 while time.monotonic()<end:
  v=fn()
  if pred(v):return v
  time.sleep(.1)
 raise AssertionError(f'{label}: {v}')
def snap(p,kind,ver):
 pref=('household-pwa-lab-' if kind=='sep' else 'household-pool-lab-')+urllib.parse.quote(mount,safe='')+'-';name=pref+('gen-' if kind=='shared' else '')+ver;mark='__pwa_lab_' if kind=='sep' else '__pool_'
 return p.evaluate('''async ([n,m])=>{let r=await navigator.serviceWorker.getRegistration(),names=await caches.keys(),done=false,act=false;if(names.includes(n)){let c=await caches.open(n);done=!!await c.match(new URL(m+'complete__',r.scope));act=!!await c.match(new URL(m+'activated__',r.scope))}return {active:r?.active?.state,waiting:r?.waiting?.state,installing:r?.installing?.state,controller:navigator.serviceWorker.controller?.state,names,done,act,version:window.HAM?.DB?.APP_VERSION,booting:document.body.classList.contains('app-booting')}}''',[name,mark])
def boot(p,version):p.wait_for_function('v=>window.HAM?.DB?.APP_VERSION===v&&!document.body.classList.contains("app-booting")',arg=version,timeout=90000)
def control(c,version):
 p=c.new_page();p.goto(url);boot(p,version);p.evaluate('navigator.serviceWorker.ready');p.reload();boot(p,version);p.wait_for_function('navigator.serviceWorker.controller?.state==="activated"',timeout=90000);return p
def inventory(p):return p.evaluate('''async()=>{let out={};for(const n of await caches.keys()){let c=await caches.open(n),keys=await c.keys(),bytes=0,images=0;for(const k of keys){let r=await c.match(k);let b=await r.arrayBuffer();bytes+=b.byteLength;if((r.headers.get('content-type')||'').startsWith('image/'))images++}out[n]={keys:keys.length,bytes,images}}return {caches:out,estimate:await navigator.storage.estimate()}}''')
def size(path):return sum(p.stat().st_size for p in pathlib.Path(path).rglob('*') if p.is_file())
def perf(p,c):
 c.set_offline(True);boots=[];reads=[];decodes=[]
 for _ in range(5):
  t=time.perf_counter();p.reload();boot(p,'0.2.81-candidate.1');boots.append(round((time.perf_counter()-t)*1000,2))
 for _ in range(3):
  r=p.evaluate('''async urls=>{let read=[],decode=[];for(const u of urls){let t=performance.now(),r=await fetch(u,{cache:'no-store'});if(!r.ok)throw Error(u);await r.arrayBuffer();read.push(performance.now()-t);t=performance.now();let i=new Image();i.src=u;await i.decode();decode.push(performance.now()-t)}return {read,decode}}''',sample);reads+=r['read'];decodes+=r['decode']
 c.set_offline(False);return {'boot_ms':boots,'read_ms':reads,'decode_ms':decodes,'median_boot_ms':statistics.median(boots),'median_read_ms':statistics.median(reads),'median_decode_ms':statistics.median(decodes)}
def full_assets(p,c):
 c.set_offline(True)
 try:
  r=p.evaluate("""async entries=>{let failures=[],decodeFailures=[],count=0,total=0;for(const a of entries){try{const r=await fetch(a.url,{cache:'no-store'});if(!r.ok)throw Error('status '+r.status);const b=await r.arrayBuffer();const h=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',b)),x=>x.toString(16).padStart(2,'0')).join('');if(h!==a.sha256||b.byteLength!==a.bytes)throw Error('hash/bytes');count++;total+=b.byteLength;}catch(e){failures.push([a.url,String(e)]);continue;}try{const i=new Image();i.src=a.url;await i.decode();if(!i.naturalWidth)throw Error('zero width');}catch(e){decodeFailures.push([a.url,String(e)]);}}return {count,total,failures,decodeFailures}}""",manifest['assets'])
  return r
 finally:c.set_offline(False)
def dbstate(p):
 return p.evaluate("""async()=>({data:(await HAM.DB.get('settings','compareSentinel'))?.value,stores:HAM.DB.STORES.length,schema:HAM.DB.SCHEMA_VERSION,db:HAM.DB.DB_NAME})""")
def ledger_state(p):
 return p.evaluate("""async()=>{const r=await navigator.serviceWorker.getRegistration(),n='household-pool-lab-'+encodeURIComponent(new URL(r.scope).pathname)+'-ledger',v=await(await caches.open(n)).match(new URL('__pool_ledger__',r.scope));if(!v)return null;const e=await v.json(),h=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(e.payload))),x=>x.toString(16).padStart(2,'0')).join('');return h===e.sha256?JSON.parse(e.payload):null}""")
try:
 with sync_playwright() as pw, tempfile.TemporaryDirectory() as tmp:
  for kind in ('sep','shared'):
   profile=pathlib.Path(tmp)/kind;state['ver']='legacy';launch=lambda:pw.chromium.launch_persistent_context(str(profile),headless=True,args=['--no-sandbox'],executable_path=os.environ.get('CHROMIUM_BIN') or None)
   c=launch();p=c.pages[0];p.goto(url);boot(p,'0.2.80');p.evaluate('navigator.serviceWorker.ready');p.reload();boot(p,'0.2.80');p.wait_for_function('!!navigator.serviceWorker.controller');p.evaluate("HAM.DB.put('settings',{key:'compareSentinel',value:12345})");initial_db=dbstate(p);ck(kind+' legacy IDB',initial_db['data']==12345 and initial_db['stores']==11 and initial_db['schema']==3);record={'legacy':inventory(p),'stages':[],'db':initial_db};results[kind]=record
   for x in ('a','b','c'):
    ver=kind+'-'+x;state['ver']=ver;hits.clear();state['slow']=(x=='c' and kind=='shared');t=time.perf_counter();p.evaluate('async()=>{await (await navigator.serviceWorker.ready).update()}');
    if state['slow']:
     poll(lambda:snap(p,kind,ver),lambda s:s.get('installing')=='installing','install started')
     q=c.new_page();tn=time.perf_counter();q.goto(url);boot(q,'0.2.81-candidate.1');record['concurrent_navigation_ms']=round((time.perf_counter()-tn)*1000,2);q.close();print('CONCURRENT_NAVIGATION_MS',record['concurrent_navigation_ms'],flush=True)
    state['slow']=False
    poll(lambda:snap(p,kind,ver),lambda s:s['done'] and s['waiting']=='installed' and not s.get('installing'),ver+' waiting');elapsed=round((time.perf_counter()-t)*1000,2);network=[u for _,u in hits if urllib.parse.urlsplit(u).path.endswith(('.webp','.png','.svg','.jpg','.jpeg','.gif'))];ck(ver+' expected image HTTP count',len(network)==(4 if x=='a' else 0));pending=inventory(p);t_active=time.perf_counter();p.close();time.sleep(1);p=control(c,'0.2.81-candidate.1');poll(lambda:snap(p,kind,ver),lambda s:s['act'] and s['active']=='activated',ver+' active');close_to_ready_ms=round((time.perf_counter()-t_active)*1000,2);ck(ver+' data',dbstate(p)==initial_db);active=inventory(p);record['stages'].append({'ver':ver,'injected_delay':kind=='shared' and x=='c','install_ms':elapsed,'image_http':len(network),'close_to_ready_ms':close_to_ready_ms,'pending':pending,'active':active});
    if kind=='shared':
     ledger=ledger_state(p);ck(ver+' ledger active',ledger and ledger['active']['release']==ver and ledger['pending'] is None and ledger['retired'] is None);record['stages'][-1]['ledger_counts']={k:(len(v['objects']) if v else 0) for k,v in ledger.items() if k in ('active','prior','pending','retired')};
    print('STAGE',kind,ver,json.dumps({'pending':pending,'active':active,'install_ms':elapsed}),flush=True)
   record['full_assets']=full_assets(p,c);ck(kind+' 268 offline hash bytes',record['full_assets']['count']==268 and not record['full_assets']['failures']);ck(kind+' 268 offline decode',not record['full_assets']['decodeFailures']);record['performance']=perf(p,c);record['preclose']=inventory(p);c.close();record['closed_profile_bytes']=size(profile);record['closed_cache_dir_bytes']=size(profile/'Default/Service Worker/CacheStorage');c=launch();p=c.pages[0];p.goto(url);boot(p,'0.2.81-candidate.1');p.wait_for_function('!!navigator.serviceWorker.controller');record['reopened']=inventory(p);ck(kind+' persistent data',dbstate(p)==initial_db);c.close();print('SUMMARY',kind,json.dumps({k:v for k,v in record.items() if k not in ('stages','legacy')}),flush=True)
  for kind in results:
   r=results[kind]['reopened']['caches'];print('FINAL',kind,sum(v['bytes'] for v in r.values()),results[kind]['closed_cache_dir_bytes'],results[kind]['performance']['median_boot_ms'],results[kind]['performance']['median_read_ms'],flush=True)
  ck('shared logical payload at least 40 percent smaller',sum(v['bytes'] for v in results['shared']['reopened']['caches'].values())<=0.60*sum(v['bytes'] for v in results['sep']['reopened']['caches'].values()));ck('shared logical cache smaller',sum(v['bytes'] for v in results['shared']['reopened']['caches'].values())<sum(v['bytes'] for v in results['sep']['reopened']['caches'].values()))
finally:
 server.shutdown();server.server_close();pathlib.Path(__file__).with_name('compare_result.json').write_text(json.dumps({'checks':checks,'results':results},indent=2))
print('CANDIDATE_COMPARE_QA',len(checks),flush=True)
