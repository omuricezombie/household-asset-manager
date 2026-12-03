"""Actual app / real Chromium IndexedDB. Temporary isolated origin and synthetic rows only."""
from pathlib import Path
import http.server, threading, functools, json, subprocess, os
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
checks=[];errors=[]
def ck(name,result):
    assert result,name
    checks.append(name);print('PASS',name,flush=True)
class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_GET(self):
        if self.path=='/stable-db.html':
            html=b'<!doctype html><html><script src="/stable-db.js"></script></html>'
            self.send_response(200);self.send_header('Content-Type','text/html');self.end_headers();self.wfile.write(html);return
        if self.path=='/stable-db.js':
            old=subprocess.check_output(['git','show','6fe6af7f9089ff2850505975b856e594c5acda4a:db.js'],cwd=root)
            self.send_response(200);self.send_header('Content-Type','text/javascript');self.end_headers();self.wfile.write(old);return
        return super().do_GET()
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(root)));threading.Thread(target=server.serve_forever,daemon=True).start();url=f'http://127.0.0.1:{server.server_port}'
try:
 with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_BIN'),args=['--no-sandbox']);c=b.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,service_workers='block');p=c.new_page();p.set_default_timeout(12000);p.on('pageerror',lambda e:errors.append(str(e)));p.on('dialog',lambda d:d.accept())
    def ready():
        p.goto(url+'/index.html');p.wait_for_function('window.HAM?.DB&&!document.body.classList.contains("app-booting")');ck('candidate boots',p.locator('#homeAssetSummary').count()==1)
    ready();ck('schema remains 3',p.evaluate('HAM.DB.SCHEMA_VERSION')==3)
    month=p.evaluate('''async()=>{const D=HAM.DB,m=D.prevMonth(D.currentMonth()),date=m+'-10',at=D.now(),common={date,month:m,kind:'expense',sourceType:'manual',paymentMethod:'cash',createdAt:at,updatedAt:at};const r=await D.get('settings','householdProfileV1');r.value.policies=[{from:m,mode:'manual',required:[]}];await D.put('settings',r);await D.bulkPut('transactions',[
      {...common,id:'qa-csv',amount:735,category:'食費',mealType:null,merchantNormalized:'人工CSV',sourceType:'dcard_csv',paymentMethod:'dcard',sourceRowKey:'qa-csv-1'},
      {...common,id:'qa-manual',amount:2100,ownShare:420,advanceShare:1680,category:'食費',mealType:null,merchantNormalized:'人工手入力'},
      {...common,id:'qa-excluded',amount:800,category:'食費',isOtherPersonExpense:true},
      {...common,id:'qa-full',amount:1300,ownShare:0,advanceShare:1300,category:'未分類'},
      {...common,id:'qa-repay',kind:'advance_repayment',amount:1300,linkedTransactionId:'qa-full'},
      {...common,id:'qa-linked',kind:'advance_linked',paymentMethod:'dcard',amount:960,ownShare:0,advanceShare:960,category:'未分類',linkedCsvTransactionId:'qa-linked-csv'},
      {...common,id:'qa-linked-csv',sourceType:'dcard_csv',paymentMethod:'dcard',amount:960,ownShare:0,advanceShare:960,category:'食費',advanceRecordId:'qa-linked',sourceRowKey:'qa-csv-2'}]);return m}''')
    def txs():return p.evaluate('HAM.DB.getAll("transactions")')
    def summary():return p.evaluate('m=>HAM.Analysis.summary(m)',month)
    def select_month():
        # Await the actual month-change handler once; do not start overlapping renderAll calls.
        p.evaluate("""async m=>{const el=document.querySelector('#globalMonth');el.value=m;await el.onchange();}""",month)
        assert p.locator('#globalMonth').input_value()==month
    def open_meal_correction():
        p.locator('[data-nav=history]').click()
        p.locator('[data-meal-revise]').wait_for(state='visible')
        p.wait_for_function('document.querySelector("#historyMeals").textContent.includes("1,155")')
        p.locator('[data-meal-revise]').click()
        p.wait_for_function('history.state?.screen==="correction" && document.querySelector("#mealCorrectionDetails").open')
        p.locator('[data-meal-correction-row=qa-csv]').wait_for(state='visible')
    def save_and_wait(row,button,message,condition):
        # Observe a NEW toast, not the message left over from the preceding save.
        p.evaluate("""()=>{window.qaSaveToast=null;const t=document.querySelector('#toast');window.qaToastObserver?.disconnect();window.qaToastObserver=new MutationObserver(()=>{window.qaSaveToast=t.textContent});window.qaToastObserver.observe(t,{childList:true,characterData:true,subtree:true})}""")
        try:
            row.locator(button).click()
            p.wait_for_function('window.qaSaveToast!==null')
            assert p.evaluate('window.qaSaveToast')==message,p.evaluate('window.qaSaveToast')
            p.wait_for_function(condition)
        except Exception:
            print('SAVE DIAGNOSTIC',json.dumps(p.evaluate("""async()=>({toast:document.querySelector('#toast')?.textContent,screen:document.querySelector('.screen.active')?.dataset.screen,month:document.querySelector('#globalMonth')?.value,count:document.querySelector('#mealCorrectionCount')?.textContent,rows:Array.from(document.querySelectorAll('[data-meal-correction-row]')).map(r=>({id:r.dataset.mealCorrectionRow,meal:r.querySelector('select')?.value})),transactions:await HAM.DB.getAll('transactions')})"""),ensure_ascii=False),flush=True)
            print('PAGE ERRORS',errors,flush=True)
            raise
        finally:
            p.evaluate('window.qaToastObserver?.disconnect()')
    select_month();before=summary();orig=txs();open_meal_correction();ck('direct analysis route and same month',p.locator('#globalMonth').input_value()==month and p.locator('#mealCorrectionDetails').evaluate('e=>e.open'));ck('only two positive unclassified rows',p.locator('[data-meal-correction-row]').count()==2 and '1,155' in p.locator('#mealCorrectionCount').inner_text());
    # A real second tab edits the displayed row. The first tab must not overwrite it.
    q=c.new_page();q.goto(url+'/index.html');q.wait_for_function('window.HAM?.DB&&!document.body.classList.contains("app-booting")');q.evaluate('''async()=>{const d=HAM.DB,t=await d.get('transactions','qa-csv');await d.put('transactions',{...t,merchantNormalized:'別タブ更新'})}''');q.close();r=p.locator('[data-meal-correction-row=qa-csv]');r.locator('select').select_option('snack');r.locator('button').click();p.wait_for_function('document.querySelector("#toast").textContent.includes("明細が変更されています")');ck('stale meal edit rejected',p.evaluate('async()=>{const t=await HAM.DB.get("transactions","qa-csv");return t.mealType===null&&t.merchantNormalized==="別タブ更新"}'))
    p.reload();p.wait_for_function('window.HAM?.DB&&!document.body.classList.contains("app-booting")');p.locator('[data-nav=home]').click();p.wait_for_function('history.state?.screen==="home"');select_month();open_meal_correction();r=p.locator('[data-meal-correction-row=qa-csv]');r.locator('select').select_option('snack');save_and_wait(r,'button','食事区分を保存しました。','!document.querySelector("[data-meal-correction-row=qa-csv]")');after=summary();ck('CSV classification saves actual DB',after['meals']['snack']==735 and after['meals']['unclassified']==420 and after['expense']==before['expense'] and after['saving']==before['saving'] and after['categories']==before['categories']);ck('CSV source key retained',p.evaluate('HAM.DB.get("transactions","qa-csv")')['sourceRowKey']=='qa-csv-1');r=p.locator('[data-meal-correction-row=qa-manual]');r.locator('select').select_option('lunch');save_and_wait(r,'button','食事区分を保存しました。','document.querySelector("#mealCorrectionCount").textContent.includes("0件")');ck('only own share counted',summary()['meals']['lunch']==420 and summary()['meals']['unclassified']==0)
    if not p.locator('#advanceHistoryDetails').evaluate('e=>e.open'):p.locator('#advanceHistoryDetails>summary').click()
    ck('linked full advance appears once',p.locator('[data-advance-history-row]').count()==2 and p.locator('[data-advance-history-row=qa-linked-csv]').count()==0);r=p.locator('[data-advance-history-row=qa-full]');r.locator('summary').click();ck('repaid row editable','返金済み' in r.inner_text());finger=p.evaluate('async m=>(await HAM.ProfileClose.model(m)).fingerprint',month);txn_before=txs();stores_before=p.evaluate('HAM.DB.readAllStores()');r.locator('select').select_option('食費');r.locator('input').fill('人工メモ');save_and_wait(r,'button','立替の目的・メモを保存しました。','document.querySelector("[data-advance-history-row=qa-full] summary").textContent.includes("人工メモ")');stores_after=p.evaluate('HAM.DB.readAllStores()');ck('all non-settings stores bytewise values unchanged',all(stores_before[k]==stores_after[k] for k in stores_before if k!='settings'));ck('only history setting added',len(stores_after['settings'])==len(stores_before['settings'])+1 and all(x in stores_after['settings'] for x in stores_before['settings']));ck('month fingerprint unchanged',p.evaluate('async m=>(await HAM.ProfileClose.model(m)).fingerprint',month)==finger);ck('metadata not included in household totals',txs()==txn_before and summary()['expense']==before['expense']);backup=p.evaluate('HAM.DB.buildBackup()');ck('schema3 JSON contains history',any(x['key']=='advanceHistoryV1:qa-full' for x in backup['stores']['settings']));p.reload();p.wait_for_function('window.HAM?.DB&&!document.body.classList.contains("app-booting")');ck('persist after real reload',p.evaluate('HAM.DB.get("settings","advanceHistoryV1:qa-full")')['value']['memo']=='人工メモ');p.evaluate('b=>HAM.DB.restoreBackup(b)',backup);ck('JSON restoration retains metadata and transactions',p.evaluate('HAM.DB.get("settings","advanceHistoryV1:qa-full")')['value']['category']=='食費' and txs()==txn_before)
    # v0.2.66 uses the same DB2/schema3. It must accept the new backup and preserve unknown history settings.
    q=c.new_page();q.goto(url+'/stable-db.html');q.wait_for_function('window.HAM?.DB');q.evaluate('HAM.DB.open()');ck('v0.2.66 can open DB2',q.evaluate('HAM.DB.APP_VERSION')=='0.2.66');ck('v0.2.66 accepts new JSON',q.evaluate('b=>HAM.DB.validateBackup(b)',backup));rolled=q.evaluate('HAM.DB.buildBackup()');ck('v0.2.66 backup preserves history',any(x['key']=='advanceHistoryV1:qa-full' for x in rolled['stores']['settings']));q.close();ck('no page errors',not errors);b.close()
finally:
 server.shutdown();server.server_close()
(root/'qa_classification_idb.json').write_text(json.dumps({'checks':checks,'errors':errors},ensure_ascii=False,indent=2));print('TOTAL',len(checks))
