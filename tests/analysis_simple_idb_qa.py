"""Synthetic real IndexedDB, same-origin old/new/old/new, approved analysis simple mode and pet navigation."""
from pathlib import Path
from datetime import datetime, timezone
import functools, http.server, threading, json, os, subprocess, tempfile, tarfile, io
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
BASE='cbce521a3e0dc68092d2f1bfe95713d593da5049'
checks=[];errors=[];dialogs=[]
def ck(name,value):
    assert value,name
    checks.append(name);print('PASS',name,flush=True)
SEED='''async()=>{
 const db=HAM.DB,cur=db.currentMonth(),year=Number(cur.slice(0,4)),old=year-1;
let i=0;
 const add=async(y,m,kind,amount,extra={})=>{const month=y+'-'+String(m).padStart(2,'0');await db.put('transactions',{id:'yoy-qa-'+(++i),month,date:month+'-01',kind,amount,category:kind==='income'?'給与':'食費',sourceType:'manual',paymentMethod:kind==='income'?'bank_transfer':'cash',...extra});};
 async function month(y,m,income,normal,temp,complete=true){await add(y,m,'income',income);await add(y,m,'expense',76000,{category:'家賃'});await add(y,m,'expense',normal-76000);if(temp)await add(y,m,'expense',temp,{isTemporaryExpense:true});if(!complete)return;const key=y+'-'+String(m).padStart(2,'0'),st=await db.getMonthStatus(key);st.completedAt=key+'-28T00:00:00Z';st.completionItems.dcard=true;await db.put('monthStatus',st);for(let a=1;a<=2;a++){const d=new Date(y,m-1+a,10),paymentDate=d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-10';await db.put('cardImports',{id:'yoy-import-'+paymentDate,paymentDate});}}
 await month(year,8,310000,200000,20000);await month(old,8,300000,210000,40000);
 await month(year,9,310000,210000,0);await month(old,9,280000,205000,0,false);
 await month(year,10,310000,200000,140000);await month(old,10,300000,220000,20000);
 await month(year,11,310000,205000,15000);await month(old,11,300000,230000,0);
 await add(year,11,'transfer',200000);await add(year,11,'advance_repayment',50000);await add(year,11,'expense',50000,{ownShare:0,advanceShare:50000});
 await month(year,7,310000,210000,0);await month(old,6,300000,200000,0);await month(year,12,310000,85000,0,false);
 await db.put('settings',{key:'householdProfileV1',value:{version:1,policies:[],display:{priority:['食費'],exclude:[],hiddenCards:['historyMeals']}}});
 await db.put('settings',{key:'petGameStateV1',value:{version:2,enabled:false}});
}
'''
with tempfile.TemporaryDirectory() as tmp:
    old=Path(tmp)/'old';old.mkdir()
    if os.environ.get('QA_SIMPLE_BASE_DIR'):old=Path(os.environ['QA_SIMPLE_BASE_DIR']).resolve()
    else:
        with tarfile.open(fileobj=io.BytesIO(subprocess.check_output(['git','archive',BASE],cwd=ROOT))) as tar:tar.extractall(old,filter='data')
    class Handler(http.server.SimpleHTTPRequestHandler):
        def log_message(self,*args):pass
        def translate_path(self,path):
            url=urlsplit(path).path
            if url.startswith('/old/'):return str(old/url.removeprefix('/old/'))
            return super().translate_path(path)
    server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(ROOT)))
    threading.Thread(target=server.serve_forever,daemon=True).start();url=f'http://127.0.0.1:{server.server_port}'
    try:
        with sync_playwright() as pw:
            b=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_BIN') or None,args=['--no-sandbox']);ctx=b.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,service_workers='block',timezone_id='Asia/Tokyo');p=ctx.new_page();p.on('pageerror',lambda e:errors.append(str(e)));p.clock.set_fixed_time(datetime(2026,12,4,3,tzinfo=timezone.utc));p.set_default_timeout(15000)
            expected_confirmation='この月の登録内容を確認しましたか？ 未登録の収入・支出がないこと、0円の項目は実際に0円であることを確認してください。'
            def handle_dialog(d):
                dialogs.append({'type':d.type,'message':d.message})
                if d.type=='confirm' and d.message==expected_confirmation:d.accept()
                else:d.dismiss()
            p.on('dialog',handle_dialog)
            def ready(path):
                p.goto(url+path,wait_until='domcontentloaded');p.wait_for_function('window.HAM?.DB&&!document.body.classList.contains("app-booting")')
            def finance():return p.evaluate('async()=>{const d=HAM.DB;return Object.fromEntries(await Promise.all(["accounts","assetSnapshots","transactions","cardImports","pointAccounts","pointSnapshots","paymentPlans","categoryRules"].map(async k=>[k,await d.getAll(k)])))}')
            def nav():return p.locator('.bottom-nav button:visible').evaluate_all('es=>es.map(e=>e.dataset.nav||e.id)')
            def screen(k):p.locator('.bottom-nav [data-nav='+k+']').click();p.wait_for_function('k=>document.querySelector("[data-screen="+k+"].active")',arg=k)
            def mode(k):
                p.locator('#analysisMode'+k.capitalize()).click();p.wait_for_function('k=>document.querySelector("#analysisMode"+k).getAttribute("aria-pressed")==="true"&&!document.querySelector("#analysisMode"+k).disabled',arg=k.capitalize())
            def stored():return p.evaluate('async()=> (await HAM.DB.get("settings","analysisModeV1"))?.value??null')
            def pref():return p.evaluate('async()=> (await HAM.DB.get("settings","householdProfileV1"))?.value')
            def waitmode(k):p.wait_for_function('k=>document.querySelector("#analysisMode"+k).getAttribute("aria-pressed")==="true"',arg=k.capitalize())
            ready('/old/index.html');ck('old version',p.evaluate('HAM.DB.APP_VERSION')=='0.2.72');p.evaluate(SEED);oldBackup=p.evaluate('HAM.DB.buildBackup()');initial=finance();preference=pref()
            ready('/index.html');ck('new version',p.evaluate('HAM.DB.APP_VERSION')=='0.2.73-candidate.1');ck('same DB/schema',p.evaluate('HAM.DB.DB_NAME')=='householdAssetManagerDB_v2' and p.evaluate('HAM.DB.SCHEMA_VERSION')==3);ck('old finance survives',finance()==initial);screen('history');waitmode('normal');ck('default normal',stored() is None and not p.locator('#analysisSimpleContent').is_visible());ck('original hidden meal',not p.locator('#historyMeals').is_visible())
            before=p.evaluate('async()=>{const e=await HAM.DB.householdEvidence();return JSON.stringify(e)}');mode('simple');ck('simple four cards',p.locator('#analysisSimpleContent .card:visible').count()==4);ck('selected data visible','310,000' in p.locator('#simpleCashflow').inner_text());ck('comparison visible','150,000' in p.locator('[data-simple-yoy=saving]').inner_text());ck('setting saved',stored()=='simple');after=p.evaluate('async()=>{const e=await HAM.DB.householdEvidence();e.settings=e.settings.filter(x=>x.key!=="analysisModeV1");return JSON.stringify(e)}');ck('only mode setting changed',json.loads(before)==json.loads(after));ck('normal preferences intact',pref()==preference);ck('no overflow',p.locator('#analysisSimpleContent').evaluate('e=>e.scrollWidth<=e.clientWidth+1'))
            p.reload(wait_until='domcontentloaded');p.wait_for_function('!document.body.classList.contains("app-booting")');screen('history');waitmode('simple');ck('reload persisted',stored()=='simple' and p.locator('#analysisSimpleContent').is_visible());screen('home');screen('history');ck('revisit persisted',p.locator('#analysisSimpleContent').is_visible());mode('normal');ck('normal restore',p.locator('#historyCashflowChart').is_visible() and not p.locator('#historyMeals').is_visible());ck('normal stored',stored()=='normal');mode('simple');newBackup=p.evaluate('HAM.DB.buildBackup()');ck('finance unchanged',finance()==initial)
            ready('/old/index.html');ck('rollback old version',p.evaluate('HAM.DB.APP_VERSION')=='0.2.72');ck('rollback finance',finance()==initial);ck('rollback ignores mode safely',stored()=='simple' and pref()==preference);ck('old validates new JSON',p.evaluate('b=>HAM.DB.validateBackup(b)',newBackup));p.evaluate('b=>HAM.DB.restoreBackup(b)',newBackup);roundTrip=p.evaluate('HAM.DB.buildBackup()');ready('/index.html');p.evaluate('b=>HAM.DB.restoreBackup(b)',roundTrip);screen('history');waitmode('simple');ck('new roundtrip settings',stored()=='simple' and pref()==preference);ck('new roundtrip finance',finance()==initial)
            ck('pet off order',nav()==['home','input','history','correction','manageNav']);screen('home');p.evaluate('HAM.PetGame.setEnabled(true)');p.wait_for_function('document.body.classList.contains("pet-game-enabled")');ck('pet on order',nav()==['home','pet','input','history','correction','manageNav']);screen('pet');ck('pet route',p.locator('#petNav').get_attribute('aria-current')=='page');screen('home');ck('home route',p.locator('[data-nav=home]').get_attribute('aria-current')=='page');p.locator('#manageNav').click();ck('manage open',p.locator('#manageMenu').is_visible());p.locator('#manageMenuClose').click();p.wait_for_function('!document.querySelector("#manageMenu").open');ck('manage close',not p.locator('#manageMenu').is_visible());p.evaluate('HAM.PetGame.setEnabled(false)');p.wait_for_function('!document.body.classList.contains("pet-game-enabled")');ck('pet off restored',nav()==['home','input','history','correction','manageNav']);p.evaluate('b=>HAM.DB.restoreBackup(b)',oldBackup);p.reload(wait_until='domcontentloaded');p.wait_for_function('!document.body.classList.contains("app-booting")');screen('history');waitmode('normal');ck('old backup normal default',stored() is None);ck('old backup finance',finance()==initial);ck('no page errors',not errors);ctx.close();b.close()
    finally:server.shutdown();server.server_close()
(ROOT/'artifacts').mkdir(exist_ok=True);(ROOT/'artifacts/analysis_simple_idb_result.json').write_text(json.dumps({'checks':checks,'errors':errors},ensure_ascii=False,indent=2));print('TOTAL',len(checks))
