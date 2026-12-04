"""Synthetic, same-origin real IndexedDB: asset trend reader, settings and v0.2.69 rollback."""
from pathlib import Path
from datetime import datetime, timezone
import functools,http.server,threading,json,os,subprocess,tempfile,tarfile,io
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
BASE='fd524fb3f16b8cb3138d2b987f41f9070ccc2d69'
checks=[];errors=[]
def ck(name,ok):
    assert ok,name
    checks.append(name);print('PASS',name,flush=True)
with tempfile.TemporaryDirectory() as tmp:
    old=Path(tmp)/'old';old.mkdir()
    # Repository-controlled tracked source, not external/user ZIP.
    with tarfile.open(fileobj=io.BytesIO(subprocess.check_output(['git','archive',BASE],cwd=ROOT))) as tar:tar.extractall(old)
    class Handler(http.server.SimpleHTTPRequestHandler):
        def log_message(self,*args):pass
        def translate_path(self,path):
            url=urlsplit(path).path
            if url.startswith('/old/'):
                return str(old/url.removeprefix('/old/'))
            return super().translate_path(path)
    server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(ROOT)))
    threading.Thread(target=server.serve_forever,daemon=True).start();url=f'http://127.0.0.1:{server.server_port}'
    try:
        with sync_playwright() as pw:
            b=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_BIN') or None,args=['--no-sandbox']);ctx=b.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,service_workers='block',timezone_id='Asia/Tokyo');p=ctx.new_page();p.on('pageerror',lambda e:errors.append(str(e)));p.clock.set_fixed_time(datetime(2026,12,4,3,tzinfo=timezone.utc));p.set_default_timeout(15000)
            def ready(path):
                p.goto(url+path,wait_until='domcontentloaded');p.wait_for_function('window.HAM?.DB&&!document.body.classList.contains("app-booting")')
            def profile():
                p.locator('#manageNav').click();p.locator('#manageMenu [data-nav=profile]').click();p.locator('#profileEditor').wait_for(state='visible');p.locator('#profileAnalysisOptions summary').click() if not p.locator('#profileAnalysisOptions').evaluate('e=>e.open') else None
            def save():
                p.locator('#profileSave').click();p.wait_for_function('document.querySelector("#profileSaved").textContent.startsWith("保存しました")')
            def pref():return p.evaluate('HAM.DB.get("settings","analysisAssetTrendHiddenV1")')
            def finance():return p.evaluate('async()=>{const d=HAM.DB;return Object.fromEntries(await Promise.all(["accounts","assetSnapshots","transactions","cardImports","pointAccounts","pointSnapshots","paymentPlans","categoryRules"].map(async k=>[k,await d.getAll(k)])))}')
            ready('/old/index.html');ck('old stable starts',p.evaluate('HAM.DB.APP_VERSION')=='0.2.69')
            p.evaluate('''async()=>{const d=HAM.DB,at='2026-01-01T00:00:00Z';await d.atomicChanges({accounts:[{id:'cash-wallet',category:'cash',name:'現金',active:true,createdAt:at},{id:'bank-test',category:'bank',name:'銀行QA',active:true,createdAt:at},{id:'stock-test',category:'stock',name:'株式QA',active:true,createdAt:at}],assetSnapshots:[{accountId:'cash-wallet',month:'2026-11',value:0,confirmed:true},{accountId:'bank-test',month:'2026-11',value:100000,confirmed:true},{accountId:'stock-test',month:'2026-11',value:200000,confirmed:true},{accountId:'cash-wallet',month:'2026-10',value:1000,confirmed:true},{accountId:'bank-test',month:'2026-10',value:90000,confirmed:true}],transactions:[{id:'qa-expense',kind:'expense',amount:3000,category:'食費',paymentMethod:'cash',sourceType:'manual',month:'2026-11',date:'2026-11-02',createdAt:at,updatedAt:at}],settings:[{key:'householdProfileV1',value:{version:1,policies:[{from:'2026-01',mode:'manual',required:[]}],display:{priority:['食費'],exclude:[],hiddenCards:['historyMeals']}}}]});}''')
            oldBackup=p.evaluate('HAM.DB.buildBackup()');initial=finance();ready('/index.html');ck('same DB/schema',p.evaluate('HAM.DB.DB_NAME')=='householdAssetManagerDB_v2' and p.evaluate('HAM.DB.SCHEMA_VERSION')==3);ck('old finance survives',finance()==initial)
            before=p.evaluate('HAM.DB.householdEvidence()');result=p.evaluate('HAM.Analysis.confirmedAssetTrend(["2026-11","2026-10","2026-12"])');ck('real confirmed total',result[0]['total']['value']==300000);ck('real confirmed zero',result[0]['liquid']['value']==100000);ck('missing total not zero',result[1]['total']['value'] is None and result[1]['liquid']['value']==91000);ck('current excluded',result[2]['total']['value'] is None);ck('real readonly',p.evaluate('HAM.DB.householdEvidence()')==before)
            profile();ck('default visible and old hidden card retained',p.locator('#profileAssetTrendVisible').is_checked() and not p.locator('[data-profile-analysis=historyMeals]').is_checked());p.locator('#profileAssetTrendVisible').uncheck();save();ck('separate key saved',pref()['value'] is True);ck('old profile whitelist',p.evaluate('async()=> (await HAM.DB.get("settings","householdProfileV1")).value.display.hiddenCards')==['historyMeals']);newBackup=p.evaluate('HAM.DB.buildBackup()');p.reload();p.wait_for_function('window.HAM?.DB&&!document.body.classList.contains("app-booting")');ck('preference persists',pref()['value'] is True);ck('finance unchanged',finance()==initial)
            ready('/old/index.html');ck('rollback opens same DB',p.evaluate('HAM.DB.APP_VERSION')=='0.2.69');profile();ck('rollback profile readable',not p.locator('[data-profile-analysis=historyMeals]').is_checked());save();ck('old profile save preserves new key',pref()['value'] is True);ck('old accepts new JSON',p.evaluate('b=>HAM.DB.validateBackup(b)',newBackup));p.evaluate('b=>HAM.DB.restoreBackup(b)',newBackup);ck('old restore preserves new key',pref()['value'] is True);oldRoundTrip=p.evaluate('HAM.DB.buildBackup()');ready('/index.html');p.evaluate('b=>HAM.DB.restoreBackup(b)',oldRoundTrip);ck('new round trip retains hidden',pref()['value'] is True);ck('round trip finance unchanged',finance()==initial);p.evaluate('b=>HAM.DB.restoreBackup(b)',oldBackup);ck('old backup restores default visible',pref() is None and finance()==initial);ck('no page errors',not errors);ctx.close();b.close()
    finally:server.shutdown();server.server_close()
(ROOT/'artifacts').mkdir(exist_ok=True);(ROOT/'artifacts/asset_trend_idb_result.json').write_text(json.dumps({'checks':checks,'errors':errors},ensure_ascii=False,indent=2));print('TOTAL',len(checks))
