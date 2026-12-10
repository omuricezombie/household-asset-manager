"""Real same-origin IndexedDB QA: old/new/old/new, actual CSV UI, CAS conflict. Synthetic data only."""
from pathlib import Path
from datetime import datetime, timezone
from playwright.sync_api import sync_playwright
from urllib.parse import urlsplit
import tempfile, tarfile, io, subprocess, http.server, threading, functools, os, json, csv

def open_provisional_inputs(page):
    details = page.locator('#yariEntryDetails')
    if details.count() and not details.evaluate('element => element.open'):
        details.locator(':scope > summary').click()

ROOT=Path(__file__).resolve().parents[1]; BASE='a62fcdba321ede6dd5a83ef444ac2d65163d5d68'; checks=[]; errors=[]
def ck(name,ok):
 assert ok,name
 checks.append(name);print('PASS',name,flush=True)
def pending_csv(amount, pay='2027/01'):
 b=io.StringIO();csv.writer(b).writerows([['ご利用年月日','利用店名','支払区分','カード利用者区分','ご利用金額','消費税金額','支払予定月','初回請求月','現地通貨額','略称','換算レート','換算日','摘要'],['2026/12/01','架空店舗','１回払','本人',str(amount),'',pay,pay,'','','','','']]);return b.getvalue()
with tempfile.TemporaryDirectory() as tmp:
 old=Path(tmp)/'old';old.mkdir()
 if os.environ.get('QA_PENDING_BASE_DIR'):old=Path(os.environ['QA_PENDING_BASE_DIR']).resolve()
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
   browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_BIN') or None,args=['--no-sandbox']);ctx=browser.new_context(viewport={'width':390,'height':844},service_workers='block',timezone_id='Asia/Tokyo')
   def page():
    p=ctx.new_page();p.on('pageerror',lambda e:errors.append(str(e)));p.clock.set_fixed_time(datetime(2026,12,5,0,tzinfo=timezone.utc));p.set_default_timeout(15000);return p
   def ready(p,path):
    p.goto(url+path,wait_until='domcontentloaded');p.wait_for_function('window.HAM?.DB&&!document.body.classList.contains("app-booting")');assert p.locator('#globalMonth').count()==1
   state='async()=> (await HAM.DB.get("settings","dcardPendingV1"))?.value??null'
   finance='async()=>Object.fromEntries(await Promise.all(HAM.DB.STORES.filter(k=>k!=="meta"&&k!=="settings").map(async k=>[k,await HAM.DB.getAll(k)])))'
   p=page();ready(p,'/old/index.html');ck('old actual version',p.evaluate('HAM.DB.APP_VERSION')=='0.2.75');p.evaluate('''async()=>{const d=HAM.DB;await d.put('settings',{key:'householdProfileV1',value:{version:1,policies:[{from:'2026-01',mode:'dcard',required:[]}],display:{priority:['食費','日用品'],exclude:[]}}});await d.put('settings',{key:'petGameStateV1',value:{version:2,enabled:false}});await d.put('transactions',{id:'pending-qa-cash',month:'2026-12',date:'2026-12-01',kind:'expense',amount:500,category:'食費',sourceType:'manual',paymentMethod:'cash'});}''');oldBackup=p.evaluate('HAM.DB.buildBackup()');initial=p.evaluate(finance);ck('old no pending data',p.evaluate(state) is None)
   ready(p,'/index.html');ck('new version',p.evaluate('HAM.DB.APP_VERSION')=='0.2.82-candidate.1');ck('same DB/schema',p.evaluate('HAM.DB.DB_NAME')=='householdAssetManagerDB_v2' and p.evaluate('HAM.DB.SCHEMA_VERSION')==3);ck('old data retained',p.evaluate(finance)==initial)
   def open_pending(p):
    p.locator('[data-nav=home]').click();open_provisional_inputs(p);p.locator('#yariPendingOpen').click();p.locator('#pendingFile').wait_for(state='visible')
   def load(p,amount):
    p.locator('#pendingFile').set_input_files({'name':'synthetic.csv','mimeType':'text/csv','buffer':pending_csv(amount).encode('utf-8-sig')});p.locator('#pendingSave').wait_for(state='visible')
   def save(p):
    p.locator('#pendingSave').click();p.wait_for_function('document.querySelector("#pendingStatus").textContent.includes("途中明細を登録しました")')
   open_pending(p);load(p,1000);save(p);saved=p.evaluate(state);ck('actual file save persisted',saved['statements']['2027-01']['snapshot']['rows'][0]['amount']==1000);ck('formal stores unchanged by pending save',p.evaluate(finance)==initial);p.reload(wait_until='domcontentloaded');p.wait_for_function('window.HAM?.DB&&!document.body.classList.contains("app-booting")');ck('reload persists pending',p.evaluate(state)==saved);p.wait_for_function('document.querySelector("#pendingMonthlyHome").textContent.includes("1,500")');ck('reference separated',p.locator('#pendingMonthlyHome').is_visible())
   # Two open previews from same revision. One succeeds, the other must reject stale revision.
   q=page();ready(q,'/index.html');open_pending(p);open_pending(q);load(p,1200);load(q,1300);p.locator('#pendingConfirmRemoval').check();q.locator('#pendingConfirmRemoval').check();save(p);q.locator('#pendingSave').click();q.wait_for_function('document.querySelector("#pendingStatus").textContent.includes("保存できません")');new_state=p.evaluate(state);ck('stale tab rejected',new_state['statements']['2027-01']['snapshot']['rows'][0]['amount']==1200 and new_state['revision']==saved['revision']+1);ck('stale tab cannot alter finance',p.evaluate(finance)==initial)
   # Capture a valid snapshot/evidence, then actual confirmed CSV is registered by other tab.
   ev=p.evaluate('''async()=>{const e=await HAM.DB.householdEvidence();return {settings:e.settings,cardImports:e.cardImports}}''');q.locator('[data-nav=home]').click();q.locator('[data-screen=home] [data-go=input][data-subview=csv]').last.click();header='ご利用年月日,利用店名,利用金額,支払い金額,支払区分,今回回数,摘要\n';q.locator('#dcardFile').set_input_files({'name':'synthetic_20270110.csv','mimeType':'text/csv','buffer':(header+'2026/12/01,架空店舗,1200,1200,一括,1,\n').encode()});q.locator('#csvImportButton').wait_for(state='visible');q.locator('#csvImportButton').click();q.wait_for_function('document.querySelector("#csvPreview").textContent.includes("1件を登録しました")');confirmed=p.evaluate(finance);ck('real confirmed CSV written',len([x for x in confirmed['transactions'] if x.get('sourceType')=='dcard_csv'])==1)
   ck('atomic CAS rejects stale confirmation evidence',p.evaluate('''async e=>{try{await HAM.DB.atomicChanges({settings:[{key:'dcardPendingV1',value:DCardPendingStore.empty()}]}, {},null,e);return false}catch{return true}}''',ev));ck('CAS leaves data unchanged',p.evaluate(state)==new_state and p.evaluate(finance)==confirmed);q.close();p.reload(wait_until='domcontentloaded');p.wait_for_function('window.HAM?.DB&&!document.body.classList.contains("app-booting")&&!document.querySelector("#pendingMonthlyHome").textContent.trim()');ck('confirmed hides monthly reference',not p.locator('#pendingMonthlyHome').inner_text());ck('confirmed retains pending snapshot',p.evaluate(state)==new_state)
   backup=p.evaluate('HAM.DB.buildBackup()');ck('real SHA256',len(backup['integrity']['dataHash'])==64);ck('new backup valid',p.evaluate('b=>HAM.DB.validateBackup(b)',backup));ready(p,'/old/index.html');ck('old reads and retains unknown key',p.evaluate(state)==new_state);ck('old validates new backup',p.evaluate('b=>HAM.DB.validateBackup(b)',backup));p.evaluate('b=>HAM.DB.restoreBackup(b)',backup);roundtrip=p.evaluate('HAM.DB.buildBackup()');ready(p,'/index.html');p.evaluate('b=>HAM.DB.restoreBackup(b)',roundtrip);ck('old/new JSON roundtrip retains pending',p.evaluate(state)==new_state);ck('formal stores roundtrip',p.evaluate(finance)==confirmed);ck('bad pending backup rejected',p.evaluate('''async b=>{b.stores.settings.find(x=>x.key==='dcardPendingV1').value.revision=-1;b.integrity.dataHash=await HAM.DB.sha256Text(HAM.DB.stableStringify(b.stores));try{await HAM.DB.restoreBackup(b);return false}catch{return true}}''',backup));ck('failed restore preserves records',p.evaluate(state)==new_state and p.evaluate(finance)==confirmed);p.evaluate('b=>HAM.DB.restoreBackup(b)',oldBackup);ck('old backup no fabricated pending',p.evaluate(state) is None and p.evaluate(finance)==initial);ck('no page errors',not errors);ctx.close();browser.close()
 finally:server.shutdown();server.server_close()
(ROOT/'artifacts').mkdir(exist_ok=True);(ROOT/'artifacts/dcard_pending_idb_qa.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2));print('TOTAL',len(checks))
