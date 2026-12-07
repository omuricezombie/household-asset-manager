"""Matched native benchmark; actual official app, synthetic data, separate fresh profiles."""
import pathlib,sys,json,time,threading,http.server,urllib.parse,os,tempfile,statistics,shutil
from playwright.sync_api import sync_playwright
root=pathlib.Path(sys.argv[1]).resolve();mount='/household-asset-manager/';state={'ver':'legacy'};hits=[]
for x in ('a','b','c'):
 d=root/('sep-'+x);shutil.copytree(root/'skip',d,dirs_exist_ok=True);p=d/'service-worker.js';s=p.read_text();assert 'const RELEASE="skip";' in s;p.write_text(s.replace('const RELEASE="skip";',f'const RELEASE="sep-{x}";'))
for x in ('a','b','c'):
 d=root/('shared-'+x);shutil.copytree(root/'pool-a',d,dirs_exist_ok=True);p=d/'service-worker.js';s=p.read_text();assert 'const RELEASE="pool-a";' in s;p.write_text(s.replace('const RELEASE="pool-a";',f'const RELEASE="shared-{x}";'))
class Handler(http.server.SimpleHTTPRequestHandler):
 def log_message(self,*_):pass
 def do_GET(self):
  ver=state['ver'];hits.append((ver,self.path));self.directory=str(root/ver);self.path='/'+self.path.removeprefix(mount);super().do_GET()
 def end_headers(self):self.send_header('Cache-Control','no-store');super().end_headers()
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler);threading.Thread(target=server.serve_forever,daemon=True).start();url=f'http://localhost:{server.server_port}{mount}'
manifest=json.loads((root/'skip/lab-manifest.json').read_text());assets=[x['url'] for x in sorted(manifest['assets'],key=lambda a:a['bytes'])];sample=[assets[round(i*(len(assets)-1)/19)] for i in range(20)];results={};checks=[]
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
  t=time.perf_counter();p.reload();boot(p,'0.2.81-lab');boots.append(round((time.perf_counter()-t)*1000,2))
 for _ in range(3):
  r=p.evaluate('''async urls=>{let read=[],decode=[];for(const u of urls){let t=performance.now(),r=await fetch(u,{cache:'no-store'});if(!r.ok)throw Error(u);await r.arrayBuffer();read.push(performance.now()-t);t=performance.now();let i=new Image();i.src=u;await i.decode();decode.push(performance.now()-t)}return {read,decode}}''',sample);reads+=r['read'];decodes+=r['decode']
 c.set_offline(False);return {'boot_ms':boots,'read_ms':reads,'decode_ms':decodes,'median_boot_ms':statistics.median(boots),'median_read_ms':statistics.median(reads),'median_decode_ms':statistics.median(decodes)}
try:
 with sync_playwright() as pw, tempfile.TemporaryDirectory() as tmp:
  for kind in ('sep','shared'):
   profile=pathlib.Path(tmp)/kind;state['ver']='legacy';launch=lambda:pw.chromium.launch_persistent_context(str(profile),headless=True,args=['--no-sandbox'],executable_path=os.environ.get('CHROMIUM_BIN') or None)
   c=launch();p=c.pages[0];p.goto(url);boot(p,'0.2.80');p.evaluate('navigator.serviceWorker.ready');p.reload();boot(p,'0.2.80');p.wait_for_function('!!navigator.serviceWorker.controller');p.evaluate("HAM.DB.put('settings',{key:'compareSentinel',value:12345})");record={'legacy':inventory(p),'stages':[]};results[kind]=record
   for x in ('a','b','c'):
    ver=kind+'-'+x;state['ver']=ver;hits.clear();t=time.perf_counter();p.evaluate('async()=>{await (await navigator.serviceWorker.ready).update()}');poll(lambda:snap(p,kind,ver),lambda s:s['done'] and s['waiting']=='installed' and not s.get('installing'),ver+' waiting');elapsed=round((time.perf_counter()-t)*1000,2);network=[u for _,u in hits if urllib.parse.urlsplit(u).path.endswith(('.webp','.png','.svg','.jpg','.jpeg','.gif'))];ck(ver+' no image HTTP',not network);pending=inventory(p);p.close();time.sleep(1);p=control(c,'0.2.81-lab');poll(lambda:snap(p,kind,ver),lambda s:s['act'] and s['active']=='activated',ver+' active');ck(ver+' data',p.evaluate("async()=> (await HAM.DB.get('settings','compareSentinel')).value===12345"));active=inventory(p);record['stages'].append({'ver':ver,'install_ms':elapsed,'pending':pending,'active':active});print('STAGE',kind,ver,json.dumps({'pending':pending,'active':active,'install_ms':elapsed}),flush=True)
   record['performance']=perf(p,c);record['preclose']=inventory(p);c.close();record['closed_profile_bytes']=size(profile);record['closed_cache_dir_bytes']=size(profile/'Default/Service Worker/CacheStorage');c=launch();p=c.pages[0];p.goto(url);boot(p,'0.2.81-lab');p.wait_for_function('!!navigator.serviceWorker.controller');record['reopened']=inventory(p);ck(kind+' persistent data',p.evaluate("async()=> (await HAM.DB.get('settings','compareSentinel')).value===12345"));c.close();print('SUMMARY',kind,json.dumps({k:v for k,v in record.items() if k not in ('stages','legacy')}),flush=True)
  for kind in results:
   r=results[kind]['reopened']['caches'];print('FINAL',kind,sum(v['bytes'] for v in r.values()),results[kind]['closed_cache_dir_bytes'],results[kind]['performance']['median_boot_ms'],results[kind]['performance']['median_read_ms'],flush=True)
  ck('shared logical cache smaller',sum(v['bytes'] for v in results['shared']['reopened']['caches'].values())<sum(v['bytes'] for v in results['sep']['reopened']['caches'].values()))
finally:
 server.shutdown();server.server_close();pathlib.Path(__file__).with_name('compare_result.json').write_text(json.dumps({'checks':checks,'results':results},indent=2))
print('COMPARE QA',len(checks),flush=True)
