"""Synthetic real IndexedDB, same-origin old/new/old/new, approved savings analysis."""
from pathlib import Path
from datetime import datetime, timezone
import functools, http.server, threading, json, os, subprocess, tempfile, tarfile, io
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
BASE='4c8f4b9b3ed79b7d7c244c00bf7d32a334717010'
checks=[];errors=[];dialogs=[]
def ck(name,value):
    assert value,name
    checks.append(name);print('PASS',name,flush=True)
SEED='''async()=>{const d=HAM.DB,at='2026-01-01T00:00:00Z';const rows=[];let i=0;function add(month,kind,amount,extra={}){rows.push({id:'saving-idb-'+(++i),month,date:month+'-01',kind,amount,category:kind==='income'?'給与':'食費',sourceType:'manual',paymentMethod:kind==='income'?'bank_transfer':'cash',createdAt:at,updatedAt:at,...extra})}
add('2026-11','income',310000);add('2026-11','expense',76000,{category:'家賃'});add('2026-11','expense',131000);add('2026-11','expense',24000,{isTemporaryExpense:true});add('2026-11','transfer',70000);add('2026-11','advance_repayment',12000);add('2026-11','expense',20000,{ownShare:0,advanceShare:20000});add('2026-10','income',290000);add('2026-10','expense',76000,{category:'家賃'});add('2026-10','expense',130000);add('2026-10','expense',110000,{isTemporaryExpense:true});add('2026-09','income',300000);add('2026-09','expense',76000,{category:'家賃'});add('2026-09','expense',5000,{category:'未分類'});add('2026-08','income',280000);add('2026-08','expense',76000,{category:'家賃'});add('2026-08','expense',120000);add('2026-08','refund',6000);add('2026-12','expense',76000,{category:'家賃'});
await d.atomicChanges({transactions:rows,cardImports:['09','10','11','12'].map(x=>({id:'saving-idb-import-'+x,paymentDate:'2026-'+x+'-10'})).concat([{id:'saving-idb-import-jan',paymentDate:'2027-01-10'}]),settings:[{key:'householdProfileV1',value:{version:1,policies:[],display:{priority:['食費'],exclude:[],hiddenCards:['historyMeals']}}},{key:'petGameStateV1',value:{version:2,enabled:false}}]});for(const month of ['2026-08','2026-10','2026-11']){const s=await d.getMonthStatus(month);s.completedAt='2026-12-03T00:00:00Z';s.completionItems.dcard=true;await d.put('monthStatus',s)}}'''
with tempfile.TemporaryDirectory() as tmp:
    old=Path(tmp)/'old';old.mkdir()
    if os.environ.get('QA_STABLE_DIR'):old=Path(os.environ['QA_STABLE_DIR']).resolve()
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
            def trend():return p.evaluate('async()=>{const a=HAM.Analysis;return a.savingsTrend(await Promise.all(["2026-11","2026-10","2026-09","2026-08","2026-07","2026-12"].map(m=>a.summary(m))))}')
            def history():
                p.locator('[data-nav=history]').click();p.wait_for_function('document.querySelector("#historyCashflowChart")?.textContent.length>0')
            ready('/old/index.html');ck('old version',p.evaluate('HAM.DB.APP_VERSION')=='0.2.70');p.evaluate(SEED);oldBackup=p.evaluate('HAM.DB.buildBackup()');initial=finance()
            ready('/index.html');ck('same schema',p.evaluate('HAM.DB.DB_NAME')=='householdAssetManagerDB_v2' and p.evaluate('HAM.DB.SCHEMA_VERSION')==3);ck('old finance survives',finance()==initial)
            before=p.evaluate('HAM.DB.householdEvidence()');t=trend();ck('actual savings',t[0]['saving']==79000 and abs(t[0]['rate']-79/310*100)<1e-6);ck('actual confirmed',t[0]['confirmed']);ck('normal temporary and excluded movements',t[0]['normal']==207000 and t[0]['temporary']==24000);ck('deficit',t[1]['saving']==-26000 and t[1]['rate']<0);ck('unclassified provisional',t[2]['state']=='provisional');ck('refund',t[3]['saving']==90000);ck('missing not zero',t[4]['saving'] is None and t[4]['state']=='missing');ck('partial current',t[5]['state']=='current' and t[5]['saving'] is None);ck('direct read-only',p.evaluate('HAM.DB.householdEvidence()')==before)
            history();p.wait_for_function('document.querySelectorAll("[data-saving-month]").length===6');ck('actual card visible',p.locator('#historySavingsTrend').is_visible());ck('actual UI values','79,000' in p.locator('[data-saving-month="2026-11"]').inner_text());profile();ck('existing settings retained',not p.locator('[data-profile-analysis=historyMeals]').is_checked());p.locator('[data-profile-analysis=historyCashflowChart]').uncheck();save();history();p.wait_for_function('document.querySelector("#historySavingsTrend").closest(".card").classList.contains("profile-analysis-hidden")');ck('existing preference hides whole card',not p.locator('#historySavingsTrend').is_visible());newBackup=p.evaluate('HAM.DB.buildBackup()');ck('finance unchanged',finance()==initial)
            ready('/old/index.html');ck('rollback opens same DB',p.evaluate('HAM.DB.APP_VERSION')=='0.2.70');profile();ck('old profile readable',not p.locator('[data-profile-analysis=historyCashflowChart]').is_checked());ck('old accepts new JSON',p.evaluate('b=>HAM.DB.validateBackup(b)',newBackup));p.evaluate('b=>HAM.DB.restoreBackup(b)',newBackup);roundTrip=p.evaluate('HAM.DB.buildBackup()');ready('/index.html');p.evaluate('b=>HAM.DB.restoreBackup(b)',roundTrip);ck('roundtrip finance',finance()==initial);profile();ck('roundtrip preference',not p.locator('[data-profile-analysis=historyCashflowChart]').is_checked());p.locator('[data-profile-analysis=historyCashflowChart]').check();save();history();p.wait_for_function('document.querySelectorAll("[data-saving-month]").length===6 && !document.querySelector("#historySavingsTrend").closest(".card").classList.contains("profile-analysis-hidden")');ck('re-enabled actual values',p.locator('#historySavingsTrend').is_visible() and '79,000' in p.locator('[data-saving-month="2026-11"]').inner_text());p.evaluate('b=>HAM.DB.restoreBackup(b)',oldBackup);ck('old JSON restores values',finance()==initial and trend()[0]['saving']==79000)
            p.evaluate('''async()=>{const d=HAM.DB,r=await d.get('settings','householdProfileV1');r.value.policies=[{from:'2026-07',mode:'manual',required:[]}];await d.put('settings',r)}''')
            ck('empty manual month is missing before proof',trend()[4]['state']=='missing');p.locator('#globalMonth').fill('2026-07');p.locator('#globalMonth').dispatch_event('change');p.locator('#manageNav').click();p.locator('#manageMenu [data-nav=monthend]').click();p.locator('#r7ConfirmRecords').wait_for(state='visible');p.locator('#r7ConfirmRecords').click()
            def wait_model(field):
                for _ in range(120):
                    if p.evaluate('async f=>Boolean((await HAM.ProfileClose.model("2026-07"))[f])',field):return
                    p.wait_for_timeout(100)
                print('MODEL TIMEOUT',field,p.evaluate('HAM.ProfileClose.model("2026-07")'),flush=True)
                print('MONTH STATUS',p.evaluate('HAM.DB.getMonthStatus("2026-07")'),flush=True)
                print('DIALOGS',dialogs,flush=True)
                raise AssertionError('manual month model did not reach '+field)
            wait_model('qualified');ck('explicit registration confirmation dialog',dialogs==[{'type':'confirm','message':expected_confirmation}]);p.locator('#completeMonthButton').click();wait_model('completed');zero=trend()[4];ck('actual manual confirmed zero',zero['confirmed'] and zero['saving']==0 and zero['rate'] is None and zero['normal']==0 and zero['temporary']==0)
            p.evaluate('''async()=>{await HAM.DB.put('transactions',{id:'saving-idb-stale',month:'2026-07',date:'2026-07-01',kind:'income',amount:100,category:'給与',sourceType:'manual',paymentMethod:'bank_transfer'})}''');stale=trend()[4];ck('stale proof is not confirmed',not stale['confirmed'] and stale['saving'] is None);p.evaluate('b=>HAM.DB.restoreBackup(b)',oldBackup);ck('restore after manual proof test',finance()==initial);ck('no unexpected dialogs',dialogs==[{'type':'confirm','message':expected_confirmation}]);ck('no page errors',not errors);ctx.close();b.close()
    finally:server.shutdown();server.server_close()
(ROOT/'artifacts').mkdir(exist_ok=True);(ROOT/'artifacts/savings_trend_idb_result.json').write_text(json.dumps({'checks':checks,'errors':errors,'dialogs':dialogs},ensure_ascii=False,indent=2));print('TOTAL',len(checks))
