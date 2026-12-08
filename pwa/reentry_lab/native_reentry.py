"""Native re-entry audit. Synthetic payloads and IDB only; no production origin."""
import pathlib, hashlib, json, os
p=pathlib.Path(__file__).resolve().parent
srcfile=p/'pool-reentry-r1.js'
assert hashlib.sha256(srcfile.read_bytes()).hexdigest()=='a0cc7211e2a7f27b05054aaba89a5d64aabd87e5b993b9b8d9678c036eaefd77'
original=(p.parent/'native_qa.py').read_text()
prefixcode=original.split('try:\n with sync_playwright() as pw:',1)[0]
prefixcode=prefixcode.replace("src=(pathlib.Path(__file__).resolve().parent/'pool.js').read_text()", "src=(pathlib.Path(__file__).resolve().parent/'pool-reentry-r1.js').read_text()")
prefixcode=prefixcode.replace("=='f1191e651b2d9947b584aaf7d47c52ea20fea955'", "==hashlib.sha1(b'blob '+str(len(src.encode())).encode()+b'\\0'+src.encode()).hexdigest()")
exec(compile(prefixcode,'native_qa_helpers','exec'))
oldget=H.do_GET
def get(self):
 if self.path=='/lab/service-worker.js' and state['release']=='legacy':
  body=b"self.addEventListener('install',e=>e.waitUntil(Promise.resolve()));self.addEventListener('activate',e=>e.waitUntil(Promise.resolve()));"
  self.send_response(200);self.send_header('Content-Type','application/javascript');self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(body);return
 return oldget(self)
H.do_GET=get
checks=[]
def ck(name,condition):
 assert condition,name
 checks.append(name);print('PASS',name,flush=True)
def seed_idb(p):
 return p.evaluate("""async()=>{const d=await new Promise((ok,bad)=>{let q=indexedDB.open('synthetic-reentry',1);q.onupgradeneeded=()=>q.result.createObjectStore('entries');q.onsuccess=()=>ok(q.result);q.onerror=()=>bad(q.error)});await new Promise((ok,bad)=>{let t=d.transaction('entries','readwrite');t.objectStore('entries').put(123,'expense');t.oncomplete=ok;t.onerror=bad});d.close();return true}""")
def read_idb(p):
 return p.evaluate("""async()=>{const d=await new Promise((ok,bad)=>{let q=indexedDB.open('synthetic-reentry',1);q.onsuccess=()=>ok(q.result);q.onerror=()=>bad(q.error)});const v=await new Promise((ok,bad)=>{let q=d.transaction('entries').objectStore('entries').get('expense');q.onsuccess=()=>ok(q.result);q.onerror=()=>bad(q.error)});d.close();return v}""")
try:
 with sync_playwright() as pw:
  b=pw.chromium.launch(args=['--no-sandbox'])
  c=b.new_context()
  change();p=boot(c)
  ck('initial worker activated and offline payload',offline(c,p)=='A')
  ck('seed actual IDB',seed_idb(p) and read_idb(p)==123)
  before=ledger(p)
  for i in range(2):
   change('legacy','L');ck(f'round {i+1} legacy waiting',update(p)=='installed')
   p=activate(c,p);ck(f'round {i+1} legacy active retains pool ledger and IDB',ledger(p)==before and read_idb(p)==123)
   change('a','A');ck(f'round {i+1} exact reentry waiting',update(p)=='installed')
   p=activate(c,p);ck(f'round {i+1} reentry active ledger unchanged and offline payload',ledger(p)==before and offline(c,p)=='A' and read_idb(p)==123)
  change('legacy','L');assert update(p)=='installed';p=activate(c,p)
  change('a','B');ck('changed manifest rejected',update(p) in ['redundant','update-rejected'])
  ck('negative case preserves ledger and IDB',ledger(p)==before and read_idb(p)==123)
  change('a','A');ck('retry after rejection waiting',update(p)=='installed')
  p=activate(c,p);ck('retry after rejection offline and IDB intact',offline(c,p)=='A' and read_idb(p)==123 and ledger(p)==before)
  c.close();b.close()
finally:
 server.shutdown();server.server_close()
 (pathlib.Path(__file__).parent/'reentry_native_result.json').write_text(json.dumps({'mode':'native Chromium synthetic legacy worker, real IDB and CacheStorage','checks':checks},indent=2))
assert len(checks)==14,checks
print('REENTRY_NATIVE_PASS',len(checks),flush=True)
