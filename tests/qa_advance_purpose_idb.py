"""Real IDB new entry, purpose metadata and cash own share. Synthetic data only."""
from pathlib import Path
from playwright.sync_api import sync_playwright
from datetime import datetime,timezone
import os,json,http.server,threading,functools,tempfile,tarfile,io,subprocess
ROOT=Path(__file__).resolve().parents[1]; BASE='5703466e72f3f9944fea93b5e1ded239f96a600f';checks=[];errors=[]
def ck(n,v):
 assert v,n
 checks.append(n);print('PASS',n,flush=True)
with tempfile.TemporaryDirectory() as tmp:
 old=Path(tmp)/'old';old.mkdir()
 if os.environ.get('QA_ADV_BASE_DIR'):old=Path(os.environ['QA_ADV_BASE_DIR']).resolve()
 else:
  with tarfile.open(fileobj=io.BytesIO(subprocess.check_output(['git','archive',BASE],cwd=ROOT))) as t:t.extractall(old,filter='data')
 class Handler(http.server.SimpleHTTPRequestHandler):
  def log_message(self,*args):pass
  def translate_path(self,path):
   if path.startswith('/old/'):return str(old/path[5:].split('?',1)[0])
   return super().translate_path(path)
 server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(ROOT)));threading.Thread(target=server.serve_forever,daemon=True).start();url=f'http://127.0.0.1:{server.server_port}'
 try:
  with sync_playwright() as pw:
   b=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_BIN'),args=['--no-sandbox']);c=b.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,service_workers='block',timezone_id='Asia/Tokyo');p=c.new_page();p.clock.set_fixed_time(datetime(2026,12,5,3,tzinfo=timezone.utc));p.set_default_timeout(15000);p.on('pageerror',lambda e:errors.append(str(e)))
   def ready(path):
    p.goto(url+path,wait_until='domcontentloaded');p.wait_for_function('window.HAM?.DB&&!document.body.classList.contains("app-booting")')
   ready('/old/index.html');ck('old version',p.evaluate('HAM.DB.APP_VERSION')=='0.2.74');p.evaluate('''async()=>{const d=HAM.DB;await d.put('settings',{key:'petGameStateV1',value:{version:2,enabled:false}});await d.put('settings',{key:'householdProfileV1',value:{version:1,policies:[{from:'2026-12',mode:'dcard',required:[]}],display:{priority:['食費','日用品'],exclude:[]}}});}''');oldbackup=p.evaluate('HAM.DB.buildBackup()')
   ready('/index.html');ck('candidate version',p.evaluate('HAM.DB.APP_VERSION')=='0.2.77-candidate.1');ck('same DB and schema',p.evaluate('HAM.DB.DB_NAME')=='householdAssetManagerDB_v2' and p.evaluate('HAM.DB.SCHEMA_VERSION')==3)
   p.locator('[data-nav=input]').click();p.locator('[data-input-panel=advance]').click();ck('direct new form',p.locator('#advanceTotal').is_visible());ck('no duplicate shortcut',p.locator('[data-correction-open]').count()==0)
   def save(name,amount,own,cat,method='cash'):
    p.locator('#advanceTotal').fill(str(amount));p.locator('#advanceOwn').fill(str(own));p.locator('#advanceCategory').select_option(cat);p.locator('#advancePayment').select_option(method);p.locator('#advanceMerchant').fill(name);p.locator('#advanceSave').click();p.wait_for_function('!document.querySelector("#advanceSave").disabled&&document.querySelector("#advanceTotal").value===""');return p.evaluate('async name=>(await HAM.DB.getAll("transactions")).find(t=>t.merchantNormalized===name)',name)
   def purpose(row):return p.evaluate('id=>HAM.DB.get("settings","advanceHistoryV1:"+id)',row['id'])
   a=save('QA full',2300,0,'食費');ck('full transaction saved',a['ownShare']==0 and a['advanceShare']==2300 and a['category']=='未分類');ck('purpose in real IDB',purpose(a)['value']['category']=='食費');z=save('QA partial',2000,750,'食費');ck('partial in real IDB',z['ownShare']==750 and z['advanceShare']==1250 and z['category']=='食費' and purpose(z) is None);q=save('QA pending',4200,0,'日用品','dcard');ck('pending purpose saved',q['kind']=='advance_pending' and purpose(q)['value']['category']=='日用品')
   p.locator('[data-nav=home]').click();p.wait_for_function('document.querySelector("#yariCoverage").textContent.includes("現金の自分負担支出 750円")');ck('own share total only','750円' in p.locator('#yariMetrics').inner_text());ck('own share category','750円' in p.locator('#yariBreakdown').inner_text());ck('formal expense agrees',p.evaluate('async()=> (await HAM.Analysis.summary("2026-12")).expense')==750);ck('no copied provisional rows',p.evaluate('async()=> (await HAM.DB.get("settings","yarikuriV1")).value.rows.length')==0)
   p.reload(wait_until='domcontentloaded');p.wait_for_function('!document.body.classList.contains("app-booting")&&document.querySelector("#yariCoverage").textContent.includes("750円")');ck('reload purpose',purpose(a)['value']['category']=='食費');ck('reload own share',p.evaluate('id=>HAM.DB.get("transactions",id)',z['id'])==z)
   newbackup=p.evaluate('HAM.DB.buildBackup()');ready('/old/index.html');ck('old version reads purpose',purpose(a)['value']['category']=='食費');ck('old backup validates new',p.evaluate('b=>HAM.DB.validateBackup(b)',newbackup));p.evaluate('b=>HAM.DB.restoreBackup(b)',newbackup);roundtrip=p.evaluate('HAM.DB.buildBackup()');ready('/index.html');p.evaluate('b=>HAM.DB.restoreBackup(b)',roundtrip);ck('new old new roundtrip purpose',purpose(a)['value']['category']=='食費');ck('roundtrip own share',p.evaluate('id=>HAM.DB.get("transactions",id)',z['id'])==z);p.evaluate('b=>HAM.DB.restoreBackup(b)',oldbackup);ck('old backup clears added transaction',p.evaluate('id=>HAM.DB.get("transactions",id)',z['id']) is None);ck('old backup clears purpose',purpose(a) is None);ck('no page errors',not errors);b.close()
 finally:server.shutdown();server.server_close()
(ROOT/'artifacts').mkdir(exist_ok=True);(ROOT/'artifacts/advance_purpose_idb.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2));print('TOTAL',len(checks))
