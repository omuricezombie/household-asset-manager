"""Native Chromium fault audit of unchanged r5 worker; synthetic payloads only."""
import hashlib,json,pathlib,threading,http.server,time,os
from playwright.sync_api import sync_playwright
src=(pathlib.Path(__file__).resolve().parents[1]/'pwa_pool_r5/pool.js').read_text()
assert hashlib.sha1(b'blob '+str(len(src.encode())).encode()+b'\0'+src.encode()).hexdigest()=='fe1926806dbc55a3b3dba44546d83357cf2a6ebf'
shell=b'<!doctype html><title>synthetic lab</title><p>shell</p>'
state={'release':'a','body':'A','fault':False,'nonce':0}
def entry(url,b):return {'url':url,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
class H(http.server.BaseHTTPRequestHandler):
 def log_message(self,*a):pass
 def do_GET(self):
  s=state.copy()
  if self.path=='/lab/service-worker.js':
   m={'core':[entry('index.html',shell)],'assets':[entry('image.webp?v=lab',s['body'].encode())]}
   code='const RELEASE='+json.dumps(s['release'])+';const LEGACY_CACHE="unused-legacy";const MANIFEST='+json.dumps(m)+';\n'
   if s['fault']:code+='const originalPut=Cache.prototype.put;Cache.prototype.put=function(k,r){if(String(k.url||k).endsWith("__pool_complete__"))return Promise.reject(new DOMException("injected quota","QuotaExceededError"));return originalPut.call(this,k,r)};\n'
   code+=src+'\nself.addEventListener("message",e=>e.ports[0]?.postMessage(RELEASE));\n// nonce '+str(s['nonce'])
   b=code.encode();typ='application/javascript'
  elif self.path=='/lab/image.webp?v=lab':b=s['body'].encode();typ='image/webp'
  else:b=shell;typ='text/html'
  self.send_response(200);self.send_header('Content-Type',typ);self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(b)
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),H);threading.Thread(target=server.serve_forever,daemon=True).start()
origin=f'http://localhost:{server.server_port}';url=origin+'/lab/';prefix='household-pool-lab-%2Flab%2F-';pool=prefix+'objects';complete=url+'__pool_complete__'
def gen(r):return prefix+'gen-'+r
def obj(b):return url+'__pool_object__/'+hashlib.sha256(b.encode()).hexdigest()+'-image-webp'
def change(release='a',body='A',fault=False):state.update(release=release,body=body,fault=fault,nonce=state['nonce']+1)
def poll(f,ok,label):
 end=time.monotonic()+45
 while time.monotonic()<end:
  v=f()
  if ok(v):return v
  time.sleep(.15)
 raise AssertionError(f'{label}: {v}')
def snap(p):
 return p.evaluate("""async ([pool,base])=>{let r=await navigator.serviceWorker.getRegistration(base),ns=await caches.keys(),keys=ns.includes(pool)?(await(await caches.open(pool)).keys()).map(x=>x.url):[];return {names:ns,keys,waiting:r?.waiting?.state??null,active:r?.active?.state??null,installing:r?.installing?.state??null,controller:navigator.serviceWorker.controller?.state??null}}""",[pool,url])
def boot(c):
 p=c.new_page();p.goto(url);p.evaluate("navigator.serviceWorker.register('service-worker.js',{updateViaCache:'none'})");p.evaluate('navigator.serviceWorker.ready');p.reload();poll(lambda:snap(p),lambda x:x['controller']=='activated','first control');return p
def read(p,path='image.webp?v=lab'):
 return p.evaluate("""async u=>{try{let r=await fetch(u,{cache:'no-store'});return r.ok?await r.text():null}catch(_){return null}}""",url+path)
def mutate(p,release,mode):
 p.evaluate("""async ([n,k,mode])=>{if(mode==='cache'){await caches.delete(n);return}let c=await caches.open(n);if(mode==='missing'){await c.delete(k);return}if(mode==='malformed'){await c.put(k,new Response('{'));return}let m=await(await c.match(k)).json();m.objects=[];await c.put(k,new Response(JSON.stringify(m)))}""",[gen(release),complete,mode])
def marker(p,r):return p.evaluate("async ([n,k])=>{let c=await caches.open(n);return !!(await c.match(k))}",[gen(r),complete])
def update(p):
 return p.evaluate("""async()=>{let r=await navigator.serviceWorker.getRegistration();return new Promise((resolve,reject)=>{let timer=setTimeout(()=>reject(Error('update timeout')),40000);function done(v){clearTimeout(timer);resolve(v)}function watch(){let w=r.installing||r.waiting;if(!w)return;function check(){if(['installed','redundant','activated'].includes(w.state))done(w.state)}w.addEventListener('statechange',check);check()}r.addEventListener('updatefound',watch,{once:true});r.update().then(watch).catch(e=>{if(!r.installing)done('update-rejected')})})}""")
def activate(c,p):
 p.close();p=c.new_page();p.goto(origin+'/outside');poll(lambda:snap(p),lambda x:x['active']=='activated' and x['waiting'] is None and x['installing'] is None,'activation');p.goto(url);poll(lambda:snap(p),lambda x:x['controller']=='activated','new controller');return p
def offline(c,p,path='image.webp?v=lab'):
 c.set_offline(True)
 try:return read(p,path)
 finally:c.set_offline(False)
results=[]
def case(name,fn):
 change();c=b.new_context()
 try:
  p=boot(c);r=fn(c,p);results.append({'name':name,**r});print('OBSERVATION',name,json.dumps(r),flush=True)
 except Exception as e:results.append({'name':name,'error':str(e)});print('ERROR',name,repr(e),flush=True)
 finally:c.close()
def repeats(c,p):
 initial=snap(p)
 states=[]
 for i in range(5):
  change('bad'+str(i),'B'+str(i),True);states.append(update(p));poll(lambda:snap(p),lambda x:x['installing'] is None and x['waiting'] is None,'failed install')
 s=snap(p);return {'initial':len(initial['keys']),'after':len(s['keys']),'states':states,'oldOffline':offline(c,p),'orphanCount':len(s['keys'])-len(initial['keys'])}
def missing_cache(c,p):
 mutate(p,'a','cache');r=read(p,'index.html');return {'coreRecovered':r==shell.decode(),'markerRecovered':marker(p,'a')}
def advance(c,p,mode):
 mutate(p,'a',mode);change('b','B');status=update(p);assert status=='installed',status
 p=activate(c,p);s=snap(p);return {'priorGenerationRetained':gen('a') in s['names'],'priorObjectRetained':obj('A') in s['keys'],'newOffline':offline(c,p),'active':s['active']}
def same(c,p,missing):
 if missing:mutate(p,'a','missing')
 change('a','B',True);status=update(p);poll(lambda:snap(p),lambda x:x['installing'] is None and x['waiting'] is None,'same release failed')
 s=snap(p);return {'state':status,'generationRetained':gen('a') in s['names'],'oldOfflineCore':offline(c,p,'index.html')==shell.decode(),'oldOfflineImage':offline(c,p)}
def parallel(c,p):
 change('b','B')
 r=p.evaluate("""async()=>{let r=await navigator.serviceWorker.getRegistration();let a=fetch('image.webp?v=lab',{cache:'no-store'}).then(x=>x.text());await Promise.all([r.update(),a]);return await a}""")
 poll(lambda:snap(p),lambda x:x['waiting']=='installed','waiting parallel');return {'oldRead':r,'oldOffline':offline(c,p),'objectCount':len(snap(p)['keys'])}
try:
 with sync_playwright() as pw:
  b=pw.chromium.launch(args=['--no-sandbox'],executable_path=os.environ.get('CHROMIUM_BIN') or None)
  case('repeated injected quota at marker',repeats)
  case('active cache missing online repair',missing_cache)
  for mode in ['missing','omitted','malformed']:case('prior marker '+mode,lambda c,p,m=mode:advance(c,p,m))
  case('same release intact',lambda c,p:same(c,p,False))
  case('same release missing marker',lambda c,p:same(c,p,True))
  case('parallel active read and update',parallel)
  b.close()
finally:
 server.shutdown();server.server_close();pathlib.Path(__file__).with_name('native_result.json').write_text(json.dumps({'mode':'real Chromium service worker and CacheStorage; marker quota fault injected, not physical quota','results':results},indent=2))
assert len(results)==8 and not any('error' in r for r in results),results
