"""Synthetic real IndexedDB, same-origin old/new/old/new, consumption trend integration."""
from pathlib import Path
from datetime import datetime, timezone
import functools, http.server, threading, json, os, subprocess, tempfile, tarfile, io
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
BASE='20de45c6b34c794616283b24730d6bc896e1d8a3'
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
    if os.environ.get('QA_YEAR_BASE_DIR'):old=Path(os.environ['QA_YEAR_BASE_DIR']).resolve()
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
            def profile():
                p.locator('#manageNav').click();p.locator('#manageMenu [data-nav=profile]').click();p.locator('#profileEditor').wait_for(state='visible')
                if not p.locator('#profileAnalysisOptions').evaluate('e=>e.open'):p.locator('#profileAnalysisOptions summary').click()
            def save():
                p.locator('#profileSave').click();p.wait_for_function('document.querySelector("#profileSaved").textContent.startsWith("保存しました")')
            def finance():return p.evaluate('async()=>{const d=HAM.DB;return Object.fromEntries(await Promise.all(["accounts","assetSnapshots","transactions","cardImports","pointAccounts","pointSnapshots","paymentPlans","categoryRules"].map(async k=>[k,await d.getAll(k)])))}')
            def trend(m='2026-12'):return p.evaluate('m=>HAM.Analysis.confirmedYearComparison(m)',m)
            def history():
                p.locator('[data-nav=history]').click();p.wait_for_function('document.querySelector("#historyCashflowChart")?.textContent.length>0')
            ready('/old/index.html');ck('old version',p.evaluate('HAM.DB.APP_VERSION')=='0.2.78');p.evaluate(SEED);oldBackup=p.evaluate('HAM.DB.buildBackup()');initial=finance()
            ready('/index.html');ck('same schema',p.evaluate('HAM.DB.DB_NAME')=='householdAssetManagerDB_v2' and p.evaluate('HAM.DB.SCHEMA_VERSION')==3);ck('old finance survives',finance()==initial)
            before=p.evaluate('HAM.DB.householdEvidence()');x=trend();ck('paired months',x['months']==[8,10,11]);ck('income expense saving',x['now']['income']==930000 and x['now']['expense']==780000 and x['now']['saving']==150000);ck('weighted rate',abs(x['now']['rate']-150000/930000*100)<1e-7);ck('normal temporary',x['now']['normal']==605000 and x['now']['temporary']==175000);ck('prior totals',x['prior']['income']==900000 and x['prior']['expense']==720000);ck('unconfirmed excluded',x['pairs'][8]['prior']=='unconfirmed');ck('missing excluded',x['pairs'][5]['current']=='missing');ck('current excluded',x['pairs'][11]['current']=='current');ck('selected end',trend('2026-10')['months']==[8,10]);ck('no pair null',trend('2026-06')['now']['income'] is None);ck('future year no pairs',trend('2027-01')['count']==0);ck('direct readonly',p.evaluate('HAM.DB.householdEvidence()')==before)
            history();p.wait_for_function('document.querySelectorAll("[data-yoy-month]").length===12');p.locator('#confirmedMode').click();card=p.locator('#historyYearComparison');ck('actual UI',card.is_visible() and '3 / 12か月' in card.inner_text() and '150,000' in card.locator('[data-yoy-key=saving]').inner_text());ck('existing annual',p.locator('#annualExpenseTotals').inner_text().strip()!='');
            ck('candidate version',p.evaluate('HAM.DB.APP_VERSION')=='0.2.82-candidate.1')
            ck('rolling display',card.locator('[data-trend-window]').count()==3)
            d=p.evaluate('HAM.Analysis.confirmedYearComparison("2026-12",new Map(),true)')['detail'];ck('actual rolling count',d['rolling'][0]['count']==3);ck('actual rolling expense',d['rolling'][0]['expense']==(210000+340000+220000)/3)
            cat=card.locator('[data-category-trend-select]');cat.locator('xpath=ancestor::details[1]/summary').click();cat.wait_for(state='visible');cat.select_option(label='食費');ck('category display',card.locator('[data-category-trend-output]').is_visible());
            sec=card.locator('[data-long-history]');sec.locator(':scope > summary').click();out=sec.locator('[data-long-history-output]');out.locator('svg').first.wait_for(state='visible');ck('actual annual and monthly charts',out.locator('svg').count()==2);ck('annual and monthly text','直近36か月' in out.inner_text());ck('actual historic gaps',out.locator('[data-long-month]').count()==36)
            cat.select_option(label='家賃');ck('switch updates graphs',out.locator('svg').count()==2)
            ck('trend no writes',finance()==initial and p.evaluate('HAM.DB.householdEvidence()')==before)
            ck('no page overflow',p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'))
            profile();ck('existing settings retained',not p.locator('[data-profile-analysis=historyMeals]').is_checked());p.locator('[data-profile-analysis=annualExpenseCard]').uncheck();save();history();p.wait_for_function('document.querySelector("#historyYearComparison").closest(".card").classList.contains("profile-analysis-hidden")');ck('annual setting hides comparison',not card.is_visible());newBackup=p.evaluate('HAM.DB.buildBackup()');ck('finance unchanged',finance()==initial)
            ready('/old/index.html');ck('rollback same DB',p.evaluate('HAM.DB.APP_VERSION')=='0.2.78' and finance()==initial);profile();ck('rollback preference',not p.locator('[data-profile-analysis=annualExpenseCard]').is_checked());ck('old accepts new JSON',p.evaluate('b=>HAM.DB.validateBackup(b)',newBackup));p.evaluate('b=>HAM.DB.restoreBackup(b)',newBackup);roundTrip=p.evaluate('HAM.DB.buildBackup()');ready('/index.html');p.evaluate('b=>HAM.DB.restoreBackup(b)',roundTrip);ck('new roundtrip finance',finance()==initial);ck('new roundtrip values',trend()['months']==[8,10,11]);profile();ck('roundtrip preference',not p.locator('[data-profile-analysis=annualExpenseCard]').is_checked());p.locator('[data-profile-analysis=annualExpenseCard]').check();save();history();p.wait_for_function('document.querySelectorAll("[data-yoy-month]").length===12 && !document.querySelector("#historyYearComparison").closest(".card").classList.contains("profile-analysis-hidden")');p.locator('#confirmedMode').click();ck('reenabled comparison',card.is_visible());p.evaluate('b=>HAM.DB.restoreBackup(b)',oldBackup);ck('old backup restores values',finance()==initial and trend()['months']==[8,10,11]);ck('no page errors',not errors);ctx.close();b.close()
    finally:server.shutdown();server.server_close()
(ROOT/'artifacts').mkdir(exist_ok=True);(ROOT/'artifacts/spending_trend_idb_result.json').write_text(json.dumps({'checks':checks,'errors':errors},ensure_ascii=False,indent=2));print('TOTAL',len(checks))
