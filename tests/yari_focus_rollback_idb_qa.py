"""Actual IndexedDB, v0.2.76 -> candidate -> v0.2.76 -> candidate, synthetic data."""
from pathlib import Path
from datetime import datetime,timezone
from playwright.sync_api import sync_playwright
from urllib.parse import urlsplit
import tempfile,tarfile,io,subprocess,http.server,threading,functools,os,json

def open_provisional_inputs(page):
    details = page.locator('#yariEntryDetails')
    if details.count() and not details.evaluate('element => element.open'):
        details.locator(':scope > summary').click()

ROOT=Path(__file__).resolve().parents[1]; BASE='0f08bbfa46060482319a4b47f008bda029bf2ccc'; checks=[];errors=[]
def ck(n,v):
 assert v,n
 checks.append(n); print('PASS',n,flush=True)
with tempfile.TemporaryDirectory() as tmp:
 old=Path(tmp)/'old';old.mkdir()
 if os.environ.get('QA_FOCUS_BASE_DIR'):old=Path(os.environ['QA_FOCUS_BASE_DIR']).resolve()
 else:
  with tarfile.open(fileobj=io.BytesIO(subprocess.check_output(['git','archive',BASE],cwd=ROOT))) as tar:tar.extractall(old,filter='data')
 class Handler(http.server.SimpleHTTPRequestHandler):
  def log_message(self,*args):pass
  def translate_path(self,path):
   p=urlsplit(path).path
   return str(old/p.removeprefix('/old/')) if p.startswith('/old/') else super().translate_path(path)
 server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(ROOT)));threading.Thread(target=server.serve_forever,daemon=True).start();url=f'http://127.0.0.1:{server.server_port}'
 try:
  with sync_playwright() as pw:
   b=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_BIN') or None,args=['--no-sandbox']);ctx=b.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,service_workers='block',timezone_id='Asia/Tokyo');p=ctx.new_page();p.on('pageerror',lambda e:errors.append(str(e)));p.clock.set_fixed_time(datetime(2026,12,5,0,tzinfo=timezone.utc));p.set_default_timeout(15000)
   def ready(path):
    p.goto(url+path,wait_until='domcontentloaded');p.wait_for_function('window.HAM?.DB&&!document.body.classList.contains("app-booting")');p.wait_for_function('document.querySelector("#yariBreakdown .yari-break-row")')
   state='async()=> (await HAM.DB.get("settings","yarikuriV1"))?.value??null'
   finance='async()=>Object.fromEntries(await Promise.all(HAM.DB.STORES.filter(k=>!["meta","settings","monthStatus"].includes(k)).map(async k=>[k,await HAM.DB.getAll(k)])))'
   # First boot may not be in dcard mode; seed before waiting for budgeting UI.
   p.goto(url+'/old/index.html',wait_until='domcontentloaded');p.wait_for_function('window.HAM?.DB&&!document.body.classList.contains("app-booting")');ck('old actual version',p.evaluate('HAM.DB.APP_VERSION')=='0.2.76')
   p.evaluate('''async()=>{const d=HAM.DB;await d.put('settings',{key:'householdProfileV1',value:{version:1,policies:[{from:'2026-01',mode:'dcard',required:[]}],display:{priority:['食費','日用品'],exclude:[]}}});await d.put('settings',{key:'petGameStateV1',value:{version:2,enabled:false}});for(const [id,category,amount] of [['books','漫画・本',1200],['hobby','趣味費',800]])await d.put('transactions',{id:'focus-qa-'+id,date:'2026-12-01',month:'2026-12',kind:'expense',category,amount,paymentMethod:'cash',sourceType:'manual'});const s=YariStore.initial('2026-11');s.focusLocks['2026-12']=YariModel.chooseFocus();await d.put('settings',{key:'yarikuriV1',value:YariStore.validate(s)});}''');ready('/old/index.html');saved=p.evaluate(state);initial=p.evaluate(finance);oldBackup=p.evaluate('HAM.DB.buildBackup()');ck('old lock includes bundled books','漫画・本' in saved['focusLocks']['2026-12']['groups'][2]['categories']);ck('old empty rows',saved['rows']==[])
   ready('/index.html');ck('new actual version',p.evaluate('HAM.DB.APP_VERSION')=='0.2.82-candidate.1');ck('same DB/schema',p.evaluate('HAM.DB.DB_NAME')=='householdAssetManagerDB_v2' and p.evaluate('HAM.DB.SCHEMA_VERSION')==3);ck('old lock unmodified',p.evaluate(state)==saved);ck('no phantom undo',p.locator('#yariDetails').is_hidden());ck('books and hobby separate', '1,200円' in p.locator('#yariBreakdown .yari-break-row').nth(1).inner_text() and '800円' in p.locator('#yariBreakdown .yari-break-row').nth(2).inner_text());ck('finance preserved',p.evaluate(finance)==initial)
   open_provisional_inputs(p);p.locator('#yariManual').click();p.locator('#yariAmount').fill('321');p.locator('#yariManualPanel [type=submit]').click();p.locator('#yariDetails').wait_for(state='visible');ck('real provisional persisted',p.evaluate(state)['rows'][0]['amount']==321);p.reload(wait_until='domcontentloaded');p.locator('#yariDetails').wait_for(state='visible');ck('reload shows actual record',p.locator('#yariRecent [data-yari-remove]').count()==1);p.locator('#yariDetails summary').click();p.locator('#yariRecent [data-yari-remove]').click();p.locator('#yariDetails').wait_for(state='hidden');ck('last cancel hides and closes',not p.locator('#yariDetails').evaluate('e=>e.open'));ck('cancel preserves lock and finance',p.evaluate(state)==saved and p.evaluate(finance)==initial)
   # Verify both legacy and new focus lock groups are accepted by rollback validation.
   p.evaluate('''async()=>{const d=HAM.DB,s=(await d.get('settings','yarikuriV1')).value;s.focusLocks['2026-12']=YariModel.chooseFocus();await d.put('settings',{key:'yarikuriV1',value:YariStore.validate(s)});}''');newState=p.evaluate(state);newBackup=p.evaluate('HAM.DB.buildBackup()');ck('new lock validation and real hash',p.evaluate('b=>HAM.DB.validateBackup(b)',newBackup) and len(newBackup['integrity']['dataHash'])==64)
   ready('/old/index.html');ck('old reads new lock',p.evaluate(state)==newState);ck('old validates new JSON',p.evaluate('b=>HAM.DB.validateBackup(b)',newBackup));p.evaluate('b=>HAM.DB.restoreBackup(b)',newBackup);roundtrip=p.evaluate('HAM.DB.buildBackup()');ready('/index.html');p.evaluate('b=>HAM.DB.restoreBackup(b)',roundtrip);ck('old/new JSON roundtrip',p.evaluate(state)==newState and p.evaluate(finance)==initial);p.evaluate('b=>HAM.DB.restoreBackup(b)',oldBackup);ck('old JSON restores legacy lock',p.evaluate(state)==saved and p.evaluate(finance)==initial);ck('no page errors',not errors);ctx.close();b.close()
 finally:server.shutdown();server.server_close()
(ROOT/'artifacts').mkdir(exist_ok=True);(ROOT/'artifacts/yari_focus_rollback_idb.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2));print('TOTAL',len(checks))
