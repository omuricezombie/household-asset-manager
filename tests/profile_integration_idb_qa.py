"""Actual app / IndexedDB, isolated origin, synthetic data only. Requires live loopback navigation. Verifies old clients fail closed after the database upgrade."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import json,http.server,threading,os,subprocess,tempfile,tarfile,io
from urllib.parse import urlparse
root=Path(__file__).resolve().parents[1]; checks=[]; errors=[]
old=tempfile.TemporaryDirectory()
if os.environ.get('QA_STABLE_DIR'):
 old_root=Path(os.environ['QA_STABLE_DIR']).resolve()
else:
 tarfile.open(fileobj=io.BytesIO(subprocess.check_output(['git','archive','29b3fdfc304ef22b68e16fa06c5986563a5574ee'],cwd=root)),mode='r:').extractall(old.name,filter='data')
 old_root=Path(old.name)
def ck(name,v):
 assert v,name
 checks.append(name);print('PASS',name,flush=True)
class Handler(http.server.SimpleHTTPRequestHandler):
 def log_message(self,*args):pass
 def translate_path(self,path):
  parts=urlparse(path).path.lstrip('/').split('/',1)
  return str((old_root if parts[0]=='old' else root)/(parts[1] if len(parts)>1 else 'index.html'))
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler)
threading.Thread(target=server.serve_forever,daemon=True).start()
url=f'http://localhost:{server.server_port}'
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_BIN'),args=['--no-sandbox']); c=b.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,service_workers='block')
 p=c.new_page();p.set_default_timeout(12000);p.on('pageerror',lambda e:errors.append(str(e)));p.on('dialog',lambda d:d.accept())
 def ready(pg,where):
  pg.goto(url+'/'+where+'/index.html');pg.wait_for_function('window.HAM?.DB&&!document.body.classList.contains("app-booting")');ck(where+' startup',pg.locator('#homeAssetSummary').count()==1)
 ready(p,'old')
 p.evaluate("async()=>{await HAM.DB.put('transactions',{id:'old-row',month:HAM.DB.currentMonth(),date:HAM.DB.ymd(),kind:'expense',amount:321,paymentMethod:'cash',category:'日用品',sourceType:'manual'});await HAM.DB.put('settings',{key:'cashPresets',value:[{label:'旧版QA',category:'日用品'}]});}")
 orig=p.evaluate("()=>HAM.DB.getAll('transactions')"); legacy_backup=p.evaluate('HAM.DB.buildBackup()')
 # Old open tab blocks upgrade; the candidate must not erase or migrate anything behind it.
 q=c.new_page();ready(q,'old');p.goto(url+'/new/index.html');p.wait_for_function('!document.body.classList.contains("app-booting")');ck('blocked upgrade message', '旧バージョンの画面が開いています' in p.locator('body').inner_text());ck('old tab data unchanged while blocked',q.evaluate("()=>HAM.DB.getAll('transactions')")==orig);q.close()
 ready(p,'new');ck('migration metadata',p.evaluate("async()=>{const m=await HAM.DB.get('meta','app');return m.schemaVersion===3&&m.appVersion===HAM.DB.APP_VERSION}"));ck('legacy data unchanged',p.evaluate("()=>HAM.DB.getAll('transactions')")==orig);ck('legacy profile absent',p.evaluate("async()=>!(await HAM.DB.get('settings','householdProfileV1'))"));ck('legacy presets retained',p.evaluate("async()=>(await HAM.DB.get('settings','cashPresets')).value[0].label")=='旧版QA')
 ck('candidate version',p.evaluate('HAM.DB.APP_VERSION')=='0.2.68-candidate.1');ck('real DB identity',p.evaluate("()=>HAM.DB.DB_NAME")=='householdAssetManagerDB_v2');ck('no test APIs',p.evaluate("()=>!HAM.R10Trial&&!HAM.ProfileCloseTrial&&!document.querySelector('.qa-note')"))
 ck('legacy profile model null',p.evaluate("async()=>await HAM.ProfileClose.model(HAM.DB.currentMonth())===null"));
 ck('guard success and stale rejection',p.evaluate("""async()=>{const d=HAM.DB,s=await d.householdEvidence();await d.atomicChanges({transactions:[{...s.transactions[0],amount:654}]},{},null,s);try{await d.atomicChanges({transactions:[{...s.transactions[0],amount:999}],settings:[{key:'unexpected',value:true}]},{},null,s);return false}catch(e){return (await d.get('transactions','old-row')).amount===654&&!(await d.get('settings','unexpected'));}}"""))
 # Atomic conflict between two tabs, plus unique-index error rollback.
 q=c.new_page();ready(q,'new');snapshot=p.evaluate('()=>HAM.DB.householdEvidence()');q.evaluate("()=>HAM.DB.put('monthStatus',{month:HAM.DB.prevMonth(HAM.DB.currentMonth()),completionItems:{dcard:true}})");ck('cross-tab monthStatus guard rejects',p.evaluate("async s=>{try{await HAM.DB.atomicChanges({transactions:[{...s.transactions[0],amount:777}]},{},null,s);return false}catch(e){return (await HAM.DB.get('transactions','old-row')).amount===654}}",snapshot));q.close()
 ck('unique index rollback',p.evaluate("""async()=>{const d=HAM.DB,s=await d.householdEvidence();let row={...s.transactions[0],sourceRowKey:'duplicate-key'};try{await d.atomicChanges({transactions:[{...row,id:'a'},{...row,id:'b'}],settings:[{key:'rollback-test',value:true}]},{},null,s);return false}catch(e){return !(await d.get('transactions','a'))&&!(await d.get('settings','rollback-test'));}}"""))
 backup=p.evaluate('()=>HAM.DB.buildBackup()');p.reload();p.wait_for_function('window.HAM?.DB&&!document.body.classList.contains("app-booting")');ck('persistence after reload',p.evaluate("async()=>(await HAM.DB.get('transactions','old-row')).amount") ==654)
 # The old client must not open newer data or import newer JSON.
 p.goto(url+'/old/index.html');p.wait_for_function('!document.body.classList.contains("app-booting")');ck('old live DB fails closed',p.evaluate("()=>HAM.DB.open().then(()=>false,e=>e.name==='VersionError')"));ck('old rejects new JSON',p.evaluate('v=>HAM.DB.validateBackup(v).then(()=>false,()=>true)',backup))
 ready(p,'new');ck('reopen retains post-upgrade data',p.evaluate("async()=>(await HAM.DB.get('transactions','old-row')).amount")==654);p.evaluate('b=>HAM.DB.restoreBackup(b)',legacy_backup);ck('old backup restores intact',p.evaluate("()=>HAM.DB.getAll('transactions')")==orig);ck('old restored metadata upgraded',p.evaluate("async()=>(await HAM.DB.get('meta','app')).schemaVersion===3"));p.evaluate('b=>HAM.DB.restoreBackup(b)',backup);ck('new backup restores intact',p.evaluate("async()=>(await HAM.DB.get('transactions','old-row')).amount")==654)
 c.close()
 c=b.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,service_workers='block');p=c.new_page();p.on('pageerror',lambda e:errors.append(str(e)));p.on('dialog',lambda d:d.accept());ready(p,'new');ck('new manual default',p.evaluate("async()=>(await HAM.DB.get('settings','householdProfileV1')).value.policies[0].mode")=='manual');ck('new empty transactions',p.evaluate("async()=>(await HAM.DB.getAll('transactions')).length") ==0);ck('fresh only cash wallet',p.evaluate("async()=>(await HAM.DB.getAll('accounts')).map(x=>x.id)")==['cash-wallet']);ck('fresh no point seed',p.evaluate("async()=>(await HAM.DB.getAll('pointAccounts')).length") ==0);p.reload();p.wait_for_function('window.HAM?.DB&&!document.body.classList.contains("app-booting")');ck('fresh point omission survives reload',p.evaluate("async()=>(await HAM.DB.getAll('pointAccounts')).length") ==0)
 ck('manual current month unqualified',p.evaluate("async()=>!(await HAM.ProfileClose.model(HAM.DB.currentMonth())).qualified"))
 # The new-mode month must remain unqualified until explicitly confirmed.
 month=p.evaluate("""async()=>{const d=HAM.DB,m=d.prevMonth(d.currentMonth()),r=await d.get('settings','householdProfileV1');r.value.policies=[{from:m,mode:'manual',required:[]}];await d.put('settings',r);await d.put('transactions',{id:'qa-profile-expense',date:m+'-03',month:m,kind:'expense',amount:3200,category:'日用品',paymentMethod:'cash',sourceType:'manual'});return m;}""")
 ck('unconfirmed historical manual month',p.evaluate("async m=>{const x=await HAM.ProfileClose.model(m);return !x.qualified&&!x.completed}",month))
 p.locator('#globalMonth').fill(month);p.locator('#globalMonth').dispatch_event('change');p.locator('#manageNav').click();p.locator('#manageMenu [data-nav=monthend]').click();p.locator('#r7ConfirmRecords').wait_for(state='visible');p.locator('#r7ConfirmRecords').click()
 # Evaluate and await each asynchronous predicate before deciding whether to stop polling.
 def wait_model(pg,m,field):
  for _ in range(120):
   if pg.evaluate("async ([m,f])=>Boolean((await HAM.ProfileClose.model(m))[f])",[m,field]):return
   pg.wait_for_timeout(100)
  print('MODEL TIMEOUT',field,pg.evaluate('m=>HAM.ProfileClose.model(m)',m),flush=True)
  print('MONTH STATUS',pg.evaluate('m=>HAM.DB.getMonthStatus(m)',m),flush=True)
  raise AssertionError('month-end model did not reach '+field)
 wait_model(p,month,'qualified')
 p.locator('#completeMonthButton').click();wait_model(p,month,'completed')
 ck('actual month-end confirmation and completion',p.evaluate("async m=>{const x=await HAM.ProfileClose.model(m);return x.proof&&x.completed&&x.qualified}",month))
 saved=p.evaluate('m=>HAM.DB.getMonthStatus(m)',month)
 p.reload();p.wait_for_function('window.HAM?.DB&&!document.body.classList.contains("app-booting")');ck('proof survives real reload',p.evaluate('async m=>(await HAM.ProfileClose.model(m)).completed',month))
 p.evaluate("async()=>{const d=HAM.DB,r=await d.get('transactions','qa-profile-expense');await d.put('transactions',{...r,amount:3300})}")
 ck('transaction edit invalidates proof and close',p.evaluate('async m=>{const x=await HAM.ProfileClose.model(m);return !x.qualified&&!x.completed&&x.changed}',month))
 ck('original completion timestamp retained',p.evaluate('m=>HAM.DB.getMonthStatus(m)',month)['completedAt']==saved['completedAt'])
 backup=p.evaluate('HAM.DB.buildBackup()');p.evaluate('b=>HAM.DB.restoreBackup(b)',backup)
 ck('new JSON restores stale proof without qualifying',p.evaluate('async m=>{const x=await HAM.ProfileClose.model(m);return !x.qualified&&!x.completed}',month))
 p.goto(url+'/old/index.html');p.wait_for_function('!document.body.classList.contains("app-booting")');ck('old cannot access profile DB',p.evaluate("()=>HAM.DB.open().then(()=>false,e=>e.name==='VersionError')"));ck('old cannot import profile JSON',p.evaluate('v=>HAM.DB.validateBackup(v).then(()=>false,()=>true)',backup))
 ready(p,'new');ck('reopen still requires new evidence',p.evaluate('async m=>{const x=await HAM.ProfileClose.model(m);return !x.qualified&&!x.completed}',month));ck('profile evidence retained',p.evaluate('m=>HAM.DB.getMonthStatus(m)',month)['profileCloseV1']==saved['profileCloseV1'])
 ck('no JS page errors',not errors);b.close()
server.shutdown();server.server_close()
(root/'qa_profile_integration_idb.json').write_text(json.dumps({'checks':checks,'errors':errors},ensure_ascii=False,indent=2));print('TOTAL',len(checks))
