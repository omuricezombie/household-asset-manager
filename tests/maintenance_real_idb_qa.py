"""Run after applying overlay to repository; synthetic records, isolated browser context."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import tempfile, functools, http.server, threading, os, json, subprocess
ROOT=Path(__file__).resolve().parents[1]
if not (ROOT/'db.js').is_file(): ROOT=Path(__file__).resolve().parent
checks=[]
def ck(name,value):
 assert value,name
 checks.append(name);print('PASS',name,flush=True)
with tempfile.TemporaryDirectory() as td:
 root=Path(td);(root/'db.js').write_bytes((ROOT/'db.js').read_bytes());(root/'index.html').write_text('<!doctype html><meta charset=utf-8><script src="db.js"></script>')
 (root/'old_db.js').write_bytes(Path(os.environ['QA_MAINTENANCE_OLD_DB']).read_bytes() if os.environ.get('QA_MAINTENANCE_OLD_DB') else subprocess.check_output(['git','show','fb7c423b0e96e3fc98919021ea9b7b836d78d066:db.js'],cwd=ROOT));(root/'old.html').write_text('<!doctype html><meta charset=utf-8><script src="old_db.js"></script>')
 server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(http.server.SimpleHTTPRequestHandler,directory=td));threading.Thread(target=server.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as p:
   opts={'executable_path':os.environ['CHROMIUM_BIN']} if os.environ.get('CHROMIUM_BIN') else {}
   b=p.chromium.launch(**opts,args=['--no-sandbox']);ctx=b.new_context();page=ctx.new_page();url=f'http://127.0.0.1:{server.server_port}'
   def openp(path):
    page.goto(url+path,timeout=10000);page.evaluate('HAM.DB.open()');return page.evaluate('HAM.DB.APP_VERSION')
   ck('rollback stable opens',openp('/old.html')=='0.2.79')
   ev=page.evaluate
   ev('''async()=>{await HAM.DB.put('settings',{key:'sentinel',value:1});await HAM.DB.put('transactions',{id:'sentinel',kind:'expense',amount:123,month:'2026-01'});await HAM.DB.put('accounts',{id:'sentinel',name:'synthetic'});}''')
   old_backup=ev('HAM.DB.buildBackup()');old_state=ev('HAM.DB.readAllStores()');ck('candidate opens same DB',openp('/index.html')=='0.2.80-candidate.1');ck('existing records retained',ev('HAM.DB.readAllStores()')==old_state);ck('old backup accepted',ev('p=>HAM.DB.validateBackup(p)',old_backup));base=ev('HAM.DB.buildBackup()');before=ev('HAM.DB.readAllStores()');ck('normal backup validates',ev('p=>HAM.DB.validateBackup(p)',base))
   ck('schema 2 compatibility',ev('p=>HAM.DB.validateBackup({...p,schemaVersion:2})',base))
   for case in ['missing','duplicate','unique-index']:
    ck('reject '+case,ev('''async({p,kind})=>{const DB=HAM.DB;let rows=p.stores.transactions;if(kind==='missing')rows.push({amount:50});else if(kind==='duplicate')rows.push({...rows[0]});else rows.push({id:'x',sourceRowKey:'duplicate'},{id:'y',sourceRowKey:'duplicate'});p.counts.transactions=rows.length;p.integrity.dataHash=await DB.sha256Text(DB.stableStringify(p.stores));try{await DB.restoreBackup(p);return false}catch{return true}}''',{'p':base,'kind':case}));ck('original preserved '+case,ev('HAM.DB.readAllStores()')==before)
   ck('injected synchronous IDB write error rejects restore',ev('''async p=>{const orig=IDBObjectStore.prototype.put;IDBObjectStore.prototype.put=function(...a){if(this.name==='transactions')throw new DOMException('synthetic failure','DataError');return orig.apply(this,a)};try{await HAM.DB.restoreBackup(p);return false}catch{return true}finally{IDBObjectStore.prototype.put=orig}}''',base));ck('all stores preserved after synchronous error',ev('HAM.DB.readAllStores()')==before)
   ck('single write rejects when native transaction aborts',ev('''async()=>{const orig=IDBObjectStore.prototype.put;IDBObjectStore.prototype.put=function(...a){const r=orig.apply(this,a);if(this.name==='settings')r.addEventListener('success',()=>this.transaction.abort());return r};try{await HAM.DB.put('settings',{key:'not-committed',value:1});return false}catch{return true}finally{IDBObjectStore.prototype.put=orig}}'''));ck('aborted single write not persisted',ev('HAM.DB.readAllStores()')==before)
   ck('native bulk write rejects invalid key',ev('''async()=>{try{await HAM.DB.bulkPut('transactions',[{id:'queued'},{amount:1}]);return false}catch{return true}}'''));ck('queued row not persisted',ev('HAM.DB.readAllStores()')==before)
   ck('native bulk delete rejects invalid key',ev('''async()=>{try{await HAM.DB.bulkDelete('settings',['sentinel',null]);return false}catch{return true}}'''));ck('queued delete not persisted',ev('HAM.DB.readAllStores()')==before)
   ev('p=>HAM.DB.restoreBackup(p)',base);after=ev('HAM.DB.readAllStores()');ck('valid restore retains non-meta records',all(after[n]==before[n] for n in before if n!='meta'));ck('valid roundtrip backup',ev('async()=>HAM.DB.validateBackup(await HAM.DB.buildBackup())'))
   new_backup=ev('HAM.DB.buildBackup()');ck('rollback opens after candidate',openp('/old.html')=='0.2.79');ck('rollback validates candidate backup',ev('p=>HAM.DB.validateBackup(p)',new_backup));ev('p=>HAM.DB.restoreBackup(p)',new_backup);roundtrip=ev('HAM.DB.buildBackup()');ck('candidate reopens after rollback',openp('/index.html')=='0.2.80-candidate.1');ev('p=>HAM.DB.restoreBackup(p)',roundtrip);ck('rollback JSON roundtrip retains all non-meta stores',all(ev('HAM.DB.readAllStores()')[n]==before[n] for n in before if n!='meta'));ev('p=>HAM.DB.restoreBackup(p)',old_backup);ck('old JSON restore retains all non-meta stores',all(ev('HAM.DB.readAllStores()')[n]==old_state[n] for n in old_state if n!='meta'));ctx.close();b.close()
 finally:
  server.shutdown();server.server_close();(ROOT/'artifacts').mkdir(exist_ok=True);(ROOT/'artifacts/maintenance_real_idb_result.json').write_text(json.dumps({'checks':checks,'count':len(checks)},ensure_ascii=False,indent=2))
print('TOTAL',len(checks))
