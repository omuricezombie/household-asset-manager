"""Real IndexedDB QA, same origin old/new/old/new. Run in GitHub Actions after integration.
The standalone preview is not used. All records are synthetic. Local container blocks navigation.
"""
from pathlib import Path
from datetime import datetime, timezone
from playwright.sync_api import sync_playwright
from urllib.parse import urlsplit
import tempfile, tarfile, io, subprocess, http.server, threading, functools, os, json

def open_provisional_inputs(page):
    details = page.locator('#yariEntryDetails')
    if details.count() and not details.evaluate('element => element.open'):
        details.locator(':scope > summary').click()

ROOT=Path(__file__).resolve().parents[1]
BASE='c352c688dabaece75702f7b25fd387ba92ea490c'
checks=[]; errors=[]
def ck(name,v):
 assert v,name
 checks.append(name);print('PASS',name,flush=True)
with tempfile.TemporaryDirectory() as tmp:
 old=Path(tmp)/'old';old.mkdir()
 if os.environ.get('QA_YARI_BASE_DIR'):old=Path(os.environ['QA_YARI_BASE_DIR']).resolve()
 else:
  with tarfile.open(fileobj=io.BytesIO(subprocess.check_output(['git','archive',BASE],cwd=ROOT))) as tar:tar.extractall(old,filter='data')
 class Handler(http.server.SimpleHTTPRequestHandler):
  def log_message(self,*args):pass
  def translate_path(self,path):
   p=urlsplit(path).path
   if p.startswith('/old/'):return str(old/p.removeprefix('/old/'))
   return super().translate_path(path)
 server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(ROOT)))
 threading.Thread(target=server.serve_forever,daemon=True).start();url=f'http://127.0.0.1:{server.server_port}'
 try:
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_BIN') or None,args=['--no-sandbox']);ctx=browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,service_workers='block',timezone_id='Asia/Tokyo');p=ctx.new_page();p.on('pageerror',lambda e:errors.append(str(e)));p.clock.set_fixed_time(datetime(2026,12,4,3,tzinfo=timezone.utc));p.set_default_timeout(15000)
   def ready(page,path):
    page.goto(url+path,wait_until='domcontentloaded');page.wait_for_function('window.HAM?.DB&&!document.body.classList.contains("app-booting")');assert page.locator('#globalMonth').count()==1, page.locator('body').inner_text()[:500]
   state='async()=> (await HAM.DB.get("settings","yarikuriV1"))?.value??null'
   finance='async()=>Object.fromEntries(await Promise.all(HAM.DB.STORES.filter(k=>k!=="meta"&&k!=="settings").map(async k=>[k,await HAM.DB.getAll(k)])))'
   ready(p,'/old/index.html');ck('old version',p.evaluate('HAM.DB.APP_VERSION')=='0.2.73');p.evaluate('''async()=>{let d=HAM.DB;await d.put('settings',{key:'householdProfileV1',value:{version:1,policies:[{from:'2026-10',mode:'dcard',required:[]}],display:{priority:['食費','日用品'],exclude:[]}}});await d.put('transactions',{id:'yari-finance',month:'2026-12',date:'2026-12-01',kind:'expense',amount:500,category:'食費',sourceType:'manual',paymentMethod:'cash'});await d.put('settings',{key:'petGameStateV1',value:{version:2,enabled:false}});}''');oldBackup=p.evaluate('HAM.DB.buildBackup()');initial=p.evaluate(finance);ck('old no yari',p.evaluate(state) is None);ck('dcard fixture configured',p.evaluate('async()=> (await HAM.DB.get("settings","householdProfileV1")).value.policies[0].mode')=='dcard')
   ready(p,'/index.html');ck('candidate version',p.evaluate('HAM.DB.APP_VERSION')=='0.2.82-candidate.1');ck('same schema and DB',p.evaluate('HAM.DB.DB_NAME')=='householdAssetManagerDB_v2' and p.evaluate('HAM.DB.SCHEMA_VERSION')==3);ck('dcard card visible',p.locator('#yariCard').is_visible());p.wait_for_function('document.querySelector("#yariCoverage").textContent.includes("現金の自分負担支出 500円")');ck('cash included without provisional entry','500円' in p.locator('#yariMetrics').inner_text() and p.evaluate(state)['rows']==[]);ck('first month initialized',p.evaluate(state)['firstMonth']=='2026-12');ck('finance preserved',p.evaluate(finance)==initial);open_provisional_inputs(p);p.locator('#yariManual').click();ck('panel history marker',p.evaluate('history.state?.yariPanel===true'));p.evaluate('history.back()');p.wait_for_function('document.querySelector("#yariManualPanel").classList.contains("hidden")');ck('back closes only panel',p.locator('[data-screen=home].active').count()==1);open_provisional_inputs(p);p.locator('#yariManual').click();p.locator('#yariAmount').fill('1234');p.locator('#yariCategory').select_option('食費');p.locator('#yariManualPanel button[type=submit]').click();p.wait_for_function('document.querySelector("#yariMetrics").textContent.includes("1,234円")');ck('committed actual IDB',p.evaluate(state)['rows'][0]['amount']==1234);ck('cash plus provisional total','1,734円' in p.locator('#yariMetrics').inner_text());p.reload(wait_until='domcontentloaded');p.wait_for_function('!document.body.classList.contains("app-booting")&&document.querySelector("#yariMetrics").textContent.includes("1,234円")');ck('reload persisted',p.evaluate(state)['rows'][0]['amount']==1234);ck('finance unaffected',p.evaluate(finance)==initial)
   # Two tabs updating same row through independent read/write transactions.
   q=ctx.new_page();q.clock.set_fixed_time(datetime(2026,12,4,3,tzinfo=timezone.utc));ready(q,'/index.html');p.evaluate('''()=>{window.qaConcurrent=Promise.all(Array.from({length:12},(_,i)=>HAM.DB.updateYarikuri(r=>YariStore.add(r,{id:'p-'+i,date:'2026-12-04',amount:10},'2026-12-04',()=> '未分類'))));}''');q.evaluate('''()=>Promise.all(Array.from({length:12},(_,i)=>HAM.DB.updateYarikuri(r=>YariStore.add(r,{id:'q-'+i,date:'2026-12-04',amount:20},'2026-12-04',()=> '未分類'))))''');p.evaluate('window.qaConcurrent');q.close();saved=p.evaluate(state);ck('no lost simultaneous records',len(saved['rows'])==25 and sum(r['amount'] for r in saved['rows'])==1594);ck('duplicate rollback',p.evaluate('''async()=>{try{await HAM.DB.updateYarikuri(r=>YariStore.add(r,{id:'p-0',date:'2026-12-04',amount:2},'2026-12-04',()=> '未分類'));return false;}catch(e){return true;}}'''));ck('rejection unchanged',p.evaluate(state)==saved);newBackup=p.evaluate('HAM.DB.buildBackup()');ck('new backup valid',p.evaluate('b=>HAM.DB.validateBackup(b)',newBackup));ck('real SHA256',len(newBackup['integrity']['dataHash'])==64)
   ready(p,'/old/index.html');ck('old version ignores independent key',p.evaluate(state)==saved);ck('old finance intact',p.evaluate(finance)==initial);ck('old validates new JSON',p.evaluate('b=>HAM.DB.validateBackup(b)',newBackup));p.evaluate('b=>HAM.DB.restoreBackup(b)',newBackup);roundtrip=p.evaluate('HAM.DB.buildBackup()');ready(p,'/index.html');p.evaluate('b=>HAM.DB.restoreBackup(b)',roundtrip);ck('old new backup roundtrip',p.evaluate(state)==saved);ck('finance after roundtrip',p.evaluate(finance)==initial)
   ck('malformed new setting rejected before restore',p.evaluate('''async b=>{b.stores.settings.find(r=>r.key==='yarikuriV1').value.rows[0].amount=-1;b.integrity.dataHash=await HAM.DB.sha256Text(HAM.DB.stableStringify(b.stores));try{await HAM.DB.restoreBackup(b);return false;}catch(e){return true;}}''',newBackup));ck('failed restore retains records',p.evaluate(state)==saved and p.evaluate(finance)==initial);p.evaluate('b=>HAM.DB.restoreBackup(b)',oldBackup);ck('old backup no fabricated data',p.evaluate(state) is None);ck('old restore finance',p.evaluate(finance)==initial)
   # Use actual d-card file input, parser, deduplication and import transaction; synthetic file content only.
   p.evaluate('''async()=>{await HAM.DB.put('transactions',{id:'past-cash',month:'2026-11',date:'2026-11-04',kind:'expense',amount:300,paymentMethod:'cash',category:'食費',sourceType:'manual'});await HAM.DB.updateYarikuri(raw=>YariStore.add(YariStore.initial('2026-11'),{id:'past-fixture',date:'2026-11-05',amount:1800,category:'食費'},'2026-12-04',()=> '未分類'));}''')
   p.locator('#globalMonth').fill('2026-11');p.locator('#globalMonth').dispatch_event('change');p.wait_for_function('document.querySelector("#yariMetrics").textContent.includes("2,100円")');past=p.evaluate(state)
   header='ご利用年月日,利用店名,利用金額,支払い金額,支払区分,今回回数,摘要\n'
   for i,(pay,day,amount) in enumerate([('20261210','2026/11/05',4321),('20270110','2026/11/25',678)]):
    p.locator('[data-go="input"][data-subview="csv"]').click();p.locator('#dcardFile').set_input_files({'name':'synthetic_'+pay+'.csv','mimeType':'text/csv','buffer':(header+f'{day},ローソン,{amount},{amount},一括,1,\n').encode('utf-8')});p.locator('#csvImportButton').wait_for(state='visible');p.locator('#csvImportButton').click();p.wait_for_function('document.querySelector("#csvPreview").textContent.includes("1件を登録しました")');p.locator('[data-nav=home]').click();p.locator('#globalMonth').fill('2026-11');p.locator('#globalMonth').dispatch_event('change')
    if i==0:
     p.wait_for_function('document.querySelector("#yariCoverage").textContent.includes("4,321円")');ck('one CSV keeps provisional total separate','2,100円' in p.locator('#yariMetrics').inner_text() and '加算しません' in p.locator('#yariCoverage').inner_text())
    else:
     p.locator("#yariCard").wait_for(state="hidden");ck("two real CSV imports hide previous month",p.locator("#yariCard").is_hidden())
    ck('CSV import preserves provisional row '+str(i),p.evaluate(state)==past)
   ck('CSV only writes real file transactions',p.evaluate('''async()=> (await HAM.DB.getAll('transactions')).filter(x=>x.sourceType==='dcard_csv').map(x=>x.amount).sort((a,b)=>a-b)''')==[678,4321]);ck('no page errors',not errors);ctx.close();browser.close()
 finally:server.shutdown();server.server_close()
(ROOT/'artifacts').mkdir(exist_ok=True);(ROOT/'artifacts/yari_idb_qa.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2));print('TOTAL',len(checks))
