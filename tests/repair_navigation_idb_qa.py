"""Real IndexedDB: old -> candidate UI navigation/save -> reload -> old/new JSON roundtrip. Synthetic data only."""
from pathlib import Path
import tempfile,tarfile,io,subprocess,http.server,threading,functools,os,json
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]; BASE='3f5248ba7e662611ce5607ed318d52943efa6842'; checks=[];errors=[]
def ck(n,v):
 assert v,n
 checks.append(n);print('PASS',n,flush=True)
with tempfile.TemporaryDirectory() as tmp:
 old=Path(tmp)/'old';old.mkdir()
 with tarfile.open(fileobj=io.BytesIO(subprocess.check_output(['git','archive',BASE],cwd=ROOT))) as t:t.extractall(old,filter='data')
 class Handler(http.server.SimpleHTTPRequestHandler):
  def log_message(self,*args):pass
  def translate_path(self,path):
   s=urlsplit(path).path
   return str(old/s.removeprefix('/old/')) if s.startswith('/old/') else super().translate_path(path)
 server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(ROOT)));threading.Thread(target=server.serve_forever,daemon=True).start();url=f'http://127.0.0.1:{server.server_port}'
 try:
  with sync_playwright() as pw:
   b=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_BIN') or None,args=['--no-sandbox']);ctx=b.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,service_workers='block',timezone_id='Asia/Tokyo');p=ctx.new_page();p.set_default_timeout(15000);p.on('pageerror',lambda e:errors.append(str(e)));p.on('dialog',lambda d:d.accept())
   def ready(path):
    p.goto(url+path,wait_until='domcontentloaded');p.wait_for_function('window.HAM?.DB&&!document.body.classList.contains("app-booting")')
   row='HAM.DB.get("transactions","qa-repair-1")';finance='async()=>Object.fromEntries(await Promise.all(["transactions","accounts","assetSnapshots","pointAccounts","pointSnapshots","categoryRules","paymentPlans","cardImports"].map(async n=>[n,await HAM.DB.getAll(n)])))'
   ready('/old/index.html');ck('old version',p.evaluate('HAM.DB.APP_VERSION')=='0.2.77')
   p.evaluate('''async()=>{const d=HAM.DB,m=d.currentMonth();await d.put('settings',{key:'petGameStateV1',value:{version:2,enabled:false}});for(const [id,name,amount] of [['qa-repair-1','QA synthetic shop',1234],['qa-repair-2','QA unrelated shop',4321]])await d.put('transactions',{id,month:m,date:m+'-01',kind:'expense',amount,category:'日用品',merchantRaw:name,merchantNormalized:name,paymentMethod:'cash',sourceType:'manual'});}''')
   original=p.evaluate(finance);backup=p.evaluate('HAM.DB.buildBackup()');ready('/index.html');ck('new version',p.evaluate('HAM.DB.APP_VERSION')=='0.2.82-candidate.1');ck('database/schema unchanged',p.evaluate('HAM.DB.DB_NAME')=='householdAssetManagerDB_v2' and p.evaluate('HAM.DB.SCHEMA_VERSION')==3);ck('upgrade reads unchanged data',p.evaluate(finance)==original)
   p.locator('[data-nav=input]').click();ck('grouped input only',p.locator('#inputMenuV1 .input-group').count()==3 and p.locator('#inputMenuV1 button:visible').count()==4);ck('no mock OCR',p.locator('#receiptQuick,#receiptPanel,#receiptOpen').count()==0)
   p.locator('[data-nav=correction]').click();p.locator('[data-repair-mode=search]').click();p.locator('#repairQuery').fill('QA synthetic shop');p.locator('#repairResults .repair-result').first.wait_for();ck('one matching transaction',p.locator('#repairResults .repair-result').count()==1);p.locator('#repairResults summary').first.click();p.locator('#repairResults button').first.click();p.locator('.repair-hit').wait_for();ck('correct actual editor',p.locator('.repair-hit').get_attribute('data-manual-ordinary-id')=='qa-repair-1');ck('navigation no finance writes',p.evaluate(finance)==original)
   p.locator('.repair-hit [data-ordinary-edit=category]').select_option('漫画・本');p.locator('.repair-hit [data-ordinary-save]').click();p.wait_for_function('HAM.DB.get("transactions","qa-repair-1").then(t=>t?.category==="漫画・本")');p.wait_for_function('document.getElementById("toast").textContent.includes("修正しました")');saved=p.evaluate(finance);ck('actual saved amount unchanged',p.evaluate(row)['amount']==1234);ck('unrelated stores and row unchanged',all(saved[k]==v for k,v in original.items() if k!='transactions') and [t for t in saved['transactions'] if t['id']!='qa-repair-1']==[t for t in original['transactions'] if t['id']!='qa-repair-1']);p.locator('#repairBack').click();p.locator('#repairSearch').wait_for();ck('back restores search',p.locator('#repairQuery').input_value()=='QA synthetic shop')
   p.reload(wait_until='domcontentloaded');p.wait_for_function('!document.body.classList.contains("app-booting")');ck('reload reads actual saved value',p.evaluate(finance)==saved);newbackup=p.evaluate('HAM.DB.buildBackup()');ready('/old/index.html');ck('rollback reads same saved value',p.evaluate(finance)==saved);ck('old validates new backup',p.evaluate('b=>HAM.DB.validateBackup(b)',newbackup));p.evaluate('b=>HAM.DB.restoreBackup(b)',newbackup);roundtrip=p.evaluate('HAM.DB.buildBackup()');ready('/index.html');p.evaluate('b=>HAM.DB.restoreBackup(b)',roundtrip);ck('old/new JSON roundtrip',p.evaluate(finance)==saved);p.evaluate('b=>HAM.DB.restoreBackup(b)',backup);ck('original backup restores original finance',p.evaluate(finance)==original);ck('no page errors',not errors);ctx.close();b.close()
 finally:server.shutdown();server.server_close()
(ROOT/'artifacts').mkdir(exist_ok=True);(ROOT/'artifacts/repair_navigation_idb.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2));print('TOTAL',len(checks))
