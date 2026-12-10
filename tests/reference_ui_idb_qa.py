"""Actual production app and real IndexedDB, anonymous data, no external reference in transactions."""
from pathlib import Path
from playwright.sync_api import sync_playwright
from datetime import datetime, timezone
import functools,http.server,threading,json,os
ROOT=Path(__file__).resolve().parents[1];checks=[];errors=[]
def ck(name,value):
    assert value,name
    checks.append(name);print('PASS',name,flush=True)
class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(ROOT)));threading.Thread(target=server.serve_forever,daemon=True).start();url=f'http://127.0.0.1:{server.server_port}'
def pack(value=1200,id='qa-a'):
    return {'format':'household-reference-v1','datasets':[{'id':id,'title':'架空資料','source':'QA人工','definition':'参考額（円）','note':'実データなし','through':'2026-11','monthly':[{'month':'2026-11','scope':'same','value':value,'note':''}],'annual':[]}]}
try:
 with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_BIN') or None,args=['--no-sandbox']);ctx=b.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,timezone_id='Asia/Tokyo',service_workers='block');p=ctx.new_page();p.clock.set_fixed_time(datetime(2026,12,6,3,tzinfo=timezone.utc));p.on('pageerror',lambda e:errors.append(str(e)));p.on('dialog',lambda d:d.accept() if d.type=='confirm' else d.dismiss());p.set_default_timeout(15000)
    def ready():
        p.goto(url+'/index.html',wait_until='domcontentloaded');p.wait_for_function('window.HAM?.DB&&!document.body.classList.contains("app-booting")')
    def finance():return p.evaluate('async()=>{const d=HAM.DB;return Object.fromEntries(await Promise.all(["accounts","assetSnapshots","transactions","cardImports","pointAccounts","pointSnapshots","paymentPlans","categoryRules"].map(async k=>[k,await d.getAll(k)])))}')
    def data():return p.evaluate('HAM.DB.readExternalReference()')
    def history():
        p.locator('[data-nav=history]').click();p.wait_for_function('document.querySelector("#registeredReference [data-ref-key=expense]")!==null')
    def external():
        p.locator('#showExternal').click();p.wait_for_function('!document.querySelector("#extFile").disabled')
    def upload(v,id='qa-a'):
        if not p.locator('#extManage').evaluate('e=>e.open'):p.locator('#extManage > summary').click()
        p.locator('#extFile').set_input_files({'name':'qa.json','mimeType':'application/json','buffer':json.dumps(pack(v,id),ensure_ascii=False).encode()});p.wait_for_function('!document.querySelector("#extApply").disabled');p.locator('#extApply').click();p.wait_for_function('!document.querySelector("#extSelect").disabled && document.querySelector("#extStatus").textContent.includes("登録しました")')
    ready();ck('version and schema',p.evaluate('HAM.DB.APP_VERSION')=='0.2.82-candidate.1' and p.evaluate('HAM.DB.SCHEMA_VERSION')==3)
    p.evaluate('''async()=>{const d=HAM.DB;await d.put('settings',{key:'petGameStateV1',value:{version:2,enabled:false}});for(const [i,month] of ['2025-11','2026-11'].entries()){await d.put('transactions',{id:'reference-qa-'+i,month,date:month+'-01',kind:'expense',amount:500+i*100,category:'食費',paymentMethod:'cash',sourceType:'manual'})}}''');original=finance();old=p.evaluate('HAM.DB.buildBackup()');model=p.evaluate('HAM.Analysis.loadRegistered("2026-12")');m=model['metrics']['expense'];ck('seeded registered comparison model',m['count']==1 and m['months']==[11] and m['prior']==500 and m['now']==600 and m['delta']==100);history();row=p.locator('#registeredReference [data-ref-key=expense]');expected=p.evaluate('''()=>[500,600].map(n=>new Intl.NumberFormat('ja-JP',{style:'currency',currency:'JPY',maximumFractionDigits:0}).format(n))''')
    try:
        p.wait_for_function('''expected=>{const row=document.querySelector('#registeredReference [data-ref-key=expense]');const values=Array.from(row?.querySelectorAll('.yoy-values strong')||[],e=>e.textContent.trim());return row?.querySelector('.finance-note')?.textContent.includes('1か月比較')&&values.length===2&&values.every((v,i)=>v===expected[i])}''',arg=expected)
    finally:
        print('REFERENCE UI diagnostic',json.dumps({'month':p.locator('#globalMonth').input_value(),'expected':expected,'actual':row.text_content(),'errors':errors},ensure_ascii=False),flush=True)
    ck('registered default visible',p.locator('#registeredReference').is_visible() and not p.locator('#historyYearComparison').is_visible());ck('expense comparison observed','1か月比較' in row.locator('.finance-note').inner_text() and row.locator('.yoy-values strong').all_text_contents()==expected);p.locator('#confirmedMode').click();ck('confirmed view visible',p.locator('#historyYearComparison').is_visible());p.locator('#referenceMode').click();external();ck('empty',data()==[]);upload(1200);ck('register real DB',data()[0]['monthly'][0]['value']==1200);upload(900);ck('replace real DB',len(data())==1 and data()[0]['monthly'][0]['value']==900);upload(600,'qa-b');ck('another dataset retained',len(data())==2);ck('no finance writes',finance()==original)
    ready();history();external();ck('reload real DB',len(data())==2 and p.locator('#extSelect option').count()==2);ck('registered management collapsed',not p.locator('#extManage').evaluate('e=>e.open'));p.locator('#extSelect').select_option('qa-b');p.locator('#extManage > summary').click();p.locator('#extMaintenance > summary').click();p.locator('#extDelete').click();p.wait_for_function('document.querySelectorAll("#extSelect option").length===1');ck('delete only selected',len(data())==1 and data()[0]['id']=='qa-a')
    saved=p.evaluate('HAM.DB.buildBackup()');p.evaluate('p=>HAM.DB.restoreBackup(p)',old);ready();history();external();ck('old backup clears reference',data()==[]);p.evaluate('p=>HAM.DB.restoreBackup(p)',saved);ready();history();external();ck('new backup restores reference',len(data())==1 and data()[0]['monthly'][0]['value']==900);ck('finance unchanged after restore',finance()==original);ck('no horizontal overflow',p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'));ck('no page errors',not errors);ctx.close();b.close()
finally:
 server.shutdown();server.server_close();(ROOT/'artifacts').mkdir(exist_ok=True);(ROOT/'artifacts/reference_ui_idb_result.json').write_text(json.dumps({'checks':checks,'errors':errors},ensure_ascii=False,indent=2));print('TOTAL',len(checks))
