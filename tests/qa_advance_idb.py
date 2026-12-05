from profile_qa_helpers import open_cash_revision
"""Run on GitHub Actions/normal Chromium with real isolated IndexedDB; no actual user data."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import http.server,threading,functools,os,json,subprocess,tempfile,tarfile,io
old=tempfile.TemporaryDirectory()
tarfile.open(fileobj=io.BytesIO(subprocess.check_output(["git","archive","bf0ee14b621bed5732aedfac215816585d5d7f84"])),mode="r:").extractall(old.name,filter="data")
root=Path('.').resolve();checks=[]
def ck(n,v):
 assert v,n
 checks.append(n);print('PASS',n,flush=True)
class Handler(http.server.SimpleHTTPRequestHandler):
 def log_message(self,*args):pass
 def translate_path(self,path):
  if path.startswith("/old/"):
   return str(Path(old.name)/path[5:].split("?",1)[0])
  return super().translate_path(path)
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(root)));threading.Thread(target=server.serve_forever,daemon=True).start();url=f'http://127.0.0.1:{server.server_port}/index.html'
# CSV evidence is read from one real IndexedDB transaction and asserted in Python.
csv_evidence=[]
def csv_snapshot(p):
 return p.evaluate('''()=>new Promise((resolve,reject)=>{
  const open=indexedDB.open(HAM.DB.DB_NAME);
  open.onerror=()=>reject(open.error);open.onsuccess=()=>{
   const db=open.result,tx=db.transaction(['transactions','settings','cardImports'],'readonly'),out={};
   for(const [key,store,id] of [['rows','transactions',null],['draft','settings','dcardCsvDraft'],['imports','cardImports',null]]){
    const s=tx.objectStore(store),r=id?s.get(id):s.getAll();r.onsuccess=()=>out[key]=r.result??null;
   }
   tx.oncomplete=()=>{db.close();resolve(out)};tx.onabort=()=>{db.close();reject(tx.error)};
  };
 })''')
def evidence(mode,phase,snapshot,ok):
 record={'mode':mode,'phase':phase,'snapshot':snapshot,'pass':bool(ok)}
 csv_evidence.append(record)
 Path('qa_advance_csv_evidence.json').write_text(json.dumps(csv_evidence,ensure_ascii=False,indent=2))
 print('CSV_EVIDENCE '+json.dumps(record,ensure_ascii=False,separators=(',',':')),flush=True)
 ck('CSV '+mode+' '+phase,ok)
def wait_db(p,expression):
 for _ in range(100):
  if p.evaluate(expression) is True:return
  p.wait_for_timeout(100)
 raise AssertionError('DB state did not reach expected value: '+expression)
def csv_case(p,mode):
 p.wait_for_function('window.HAM?.DB&&!document.body.classList.contains("app-booting")')
 date=p.evaluate('''async()=>{const D=HAM.DB,m=D.currentMonth(),date=m+'-01',at=D.now();
  for(const [id,amount] of [['qa-file-a',7100],['qa-file-b',7200]])await D.put('transactions',{id,date,month:m,amount,ownShare:2100,advanceShare:amount-2100,advanceStatus:'unpaid',kind:'advance_pending',sourceType:'manual',paymentMethod:'dcard',category:'食費',mealType:'dinner',merchantNormalized:id,createdAt:at,updatedAt:at});
  await D.registerAdvanceRepayment({id:'qa-file-repay',date,month:m,kind:'advance_repayment',sourceType:'manual',paymentMethod:'cash',amount:1000,linkedTransactionId:'qa-file-a',createdAt:at});return date}''')
 def csv_screen():
  p.locator('[data-nav=home]').click();p.locator('[data-go=input][data-subview=csv]').click()
  p.locator('#dcardFile').wait_for(state='visible')
 csv_screen()
 filename='qa_synthetic_'+mode+'.csv'
 data='ご利用年月日,利用店名,利用金額,支払い金額,支払区分,今回回数,摘要\n'+date+',確認用店舗A,7100,7100,1回,1,\n'+date+',確認用店舗B,7200,7200,1回,1,\n'
 p.locator('#dcardFile').set_input_files({'name':filename,'mimeType':'text/csv','buffer':data.encode()})
 p.wait_for_function('document.querySelectorAll("[data-advance-match]").length===2')
 p.locator('[data-csv-review-mode=all]').click()
 # Dispatch real change handlers and, for immediate mode, click within the same JS task.
 p.evaluate('''immediate=>{
  const set=(el,v)=>{if(!el||![...el.options].some(o=>o.value===v))throw Error('missing option '+v);el.value=v;el.dispatchEvent(new Event('change',{bubbles:true}));};
  for(const id of ['qa-file-a','qa-file-b'])set(document.querySelector('[data-advance-match]:has(option[value="'+id+'"] )'),id);
  const row=[...document.querySelectorAll('[data-review-key]')].find(x=>x.textContent.includes('確認用店舗B'));
  set(row?.querySelector('[data-review-category]'),'日用品');if(immediate)document.querySelector('#csvImportButton').click();
 }''',mode=='immediate')
 if mode!='immediate':
  def draft_ready(pre):
   d=(pre.get('draft') or {}).get('payload',{});by={r['merchantNormalized']:r for r in d.get('rows',[]) if 'merchantNormalized' in r};a=by.get('確認用店舗A',{});z=by.get('確認用店舗B',{})
   return d.get('matchIds',{}).get(a.get('sourceRowKey'))=='qa-file-a' and d.get('matchIds',{}).get(z.get('sourceRowKey'))=='qa-file-b' and z.get('category')=='日用品' and z.get('categoryConfirmed') is True and not any(r.get('advanceRecordId') in ('qa-file-a','qa-file-b') for r in pre['rows'])
  # wait_for_function treats a Promise as truthy; poll the actual resolved DB snapshot.
  for _ in range(100):
   pre=csv_snapshot(p)
   if draft_ready(pre):break
   p.wait_for_timeout(100)
  evidence(mode,'draft',pre,draft_ready(pre))
  if mode=='reload':
   p.reload();p.wait_for_function('window.HAM?.DB&&!document.body.classList.contains("app-booting")');csv_screen();p.locator('#csvDraftResume').click();p.wait_for_function('document.querySelectorAll("[data-advance-match]").length===2');p.locator('[data-csv-review-mode=all]').click()
   ui=p.evaluate('''()=>({matches:[...document.querySelectorAll('[data-advance-match]')].map(e=>e.value).sort(),category:[...document.querySelectorAll('[data-review-key]')].find(e=>e.textContent.includes('確認用店舗B'))?.querySelector('[data-review-category]').value})''')
   evidence(mode,'restored UI',ui,ui=={'matches':['qa-file-a','qa-file-b'],'category':'日用品'})
  p.locator('#csvImportButton').click()
 try:p.wait_for_function('document.querySelector("#csvPreview").textContent.includes("2件を登録しました")&&!document.querySelector("#csvImportButton").disabled',timeout=15000)
 except Exception:
  evidence(mode,'import timeout',{'db':csv_snapshot(p),'preview':p.locator('#csvPreview').inner_text(),'toast':p.locator('#toast').text_content()},False)
 def verify(s):
  by={r['id']:r for r in s['rows']};imp=[r for r in s['imports'] if r.get('fileName')==filename]
  linked=[r for r in s['rows'] if r.get('advanceRecordId') in ('qa-file-a','qa-file-b')]
  if len(imp)!=1 or imp[0].get('importedCount')!=2 or len(linked)!=2 or s.get('draft') is not None:return False
  for ident,amount,category,meal in [('qa-file-a',7100,'食費','dinner'),('qa-file-b',7200,'日用品',None)]:
   m=by.get(ident,{});rows=[r for r in linked if r.get('advanceRecordId')==ident]
   if len(rows)!=1:return False
   r=rows[0]
   if not (m.get('kind')=='advance_linked' and m.get('linkedCsvTransactionId')==r['id'] and r.get('sourceType')=='dcard_csv' and r.get('kind')=='expense' and r.get('sourceImportId')==imp[0]['id'] and r.get('amount')==amount and r.get('ownShare')==2100 and r.get('advanceShare')==amount-2100 and r.get('category')==category and r.get('mealType')==meal):return False
  repay=by.get('qa-file-repay',{})
  return repay.get('amount')==1000 and repay.get('kind')=='advance_repayment' and repay.get('linkedTransactionId')=='qa-file-a' and sum(r.get('ownShare',0) for r in linked)==4200
 post=csv_snapshot(p);evidence(mode,'committed',post,verify(post))
 p.reload();p.wait_for_function('window.HAM?.DB&&!document.body.classList.contains("app-booting")')
 reread=csv_snapshot(p);evidence(mode,'reopened',reread,verify(reread) and reread==post)
 remaining=p.evaluate('''async()=>Object.fromEntries((await HAM.Analysis.outstandingAdvances()).filter(t=>['qa-file-a','qa-file-b'].includes(t.id)).map(t=>[t.id,t.outstanding]))''')
 evidence(mode,'repayment balance',remaining,remaining=={'qa-file-a':4000,'qa-file-b':5100})

try:
 with sync_playwright() as pw:
  b=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_BIN'),args=['--no-sandbox']);c=b.new_context(service_workers='block',viewport={'width':390,'height':844});p=c.new_page();p.on('dialog',lambda d:d.accept());p.goto(url);p.wait_for_function('window.HAM?.DB&&!document.body.classList.contains("app-booting")');ck('real DB boot',p.locator('#historyCashEditList').count()==1)
  original=p.evaluate('''async()=>{const D=HAM.DB,m=D.currentMonth(),date=m+'-01',at=D.now();const t={id:'qa-cash',kind:'expense',sourceType:'manual',paymentMethod:'cash',date,month:m,amount:5000,category:'食費',mealType:'dinner',createdAt:at,updatedAt:at};await D.put('transactions',t);await D.put('assetSnapshots',{month:D.prevMonth(m),accountId:'cash-wallet',value:20000,confirmed:true,updatedAt:D.prevMonth(m)+'-01T00:00:00Z'});return t}''')
  before=p.evaluate('async()=>({summary:(await HAM.Analysis.summary(HAM.DB.currentMonth())).expense,wallet:(await HAM.Analysis.liveCashBalance()).value,assets:await HAM.DB.getAll("assetSnapshots")})');p.locator('[data-nav=correction]').click();p.locator('[data-repair-mode=legacy]').click() if p.locator('#repairMenu').count() and p.locator('#repairMenu').is_visible() else None;p.locator('#cashCorrectionDetails > summary').click() if not p.locator('#cashCorrectionDetails').evaluate('e=>e.open') else None;r=open_cash_revision(p,'qa-cash');r.locator('[data-revision-own]').fill('2000');r.locator('[data-revision-save]').click();wait_db(p,'HAM.DB.get("transactions","qa-cash").then(t=>t?.advanceShare===3000)');saved=p.evaluate('HAM.DB.get("transactions","qa-cash")');ck('actual app edit preserves original row',all(saved[k]==v for k,v in original.items() if k!='updatedAt'));after=p.evaluate('async()=>({summary:(await HAM.Analysis.summary(HAM.DB.currentMonth())).expense,wallet:(await HAM.Analysis.liveCashBalance()).value,assets:await HAM.DB.getAll("assetSnapshots"),count:(await HAM.DB.getAll("transactions")).length})');ck('wallet and snapshots unchanged',before['wallet']==after['wallet'] and before['assets']==after['assets']);ck('expense correction no duplicate',before['summary']-after['summary']==3000 and after['count']==1)
  q=c.new_page();q.goto(url);q.wait_for_function('window.HAM?.DB&&!document.body.classList.contains("app-booting")');ck('second tab stale original blocked',q.evaluate('t=>HAM.DB.reviseManualExpense(t,{own:1,category:"食費",mealType:null}).then(()=>false,()=>true)',original));ck('second tab stale date blocked',q.evaluate('t=>HAM.DB.reviseManualCashDate(t,t.month+"-02").then(()=>false,()=>true)',original));q.close()
  ck('commit abort leaves correction intact',p.evaluate('''async()=>{const D=HAM.DB,t=await D.get('transactions','qa-cash'),put=IDBObjectStore.prototype.put;IDBObjectStore.prototype.put=function(v,...args){const r=put.call(this,v,...args);if(v.id==='qa-cash')this.transaction.abort();return r};try{await D.reviseManualExpense(t,{own:0,category:'未分類',mealType:null});return false}catch{return (await D.get('transactions','qa-cash')).ownShare===2000}finally{IDBObjectStore.prototype.put=put}}'''))
  backup=p.evaluate('HAM.DB.buildBackup()');p.reload();p.wait_for_function('window.HAM?.DB&&!document.body.classList.contains("app-booting")');ck('reload preserves split',p.evaluate('HAM.DB.get("transactions","qa-cash").then(t=>t.ownShare===2000&&t.advanceShare===3000)'));p.evaluate('''async()=>{const D=HAM.DB,t=await D.get('transactions','qa-cash');await D.reviseManualExpense(t,{own:5000,category:'食費',mealType:'dinner'})}''');ck('normal restoration',p.evaluate('HAM.DB.get("transactions","qa-cash").then(t=>t.ownShare==null&&t.advanceShare==null)'));p.evaluate('b=>HAM.DB.restoreBackup(b)',backup);ck('backup restoration keeps split',p.evaluate('HAM.DB.get("transactions","qa-cash").then(t=>t.advanceShare===3000)'));ck('repayment locks correction',p.evaluate('''async()=>{const D=HAM.DB,t=await D.get('transactions','qa-cash');await D.registerAdvanceRepayment({id:'qa-repay',date:t.date,month:t.month,amount:1000,kind:'advance_repayment',paymentMethod:'cash',sourceType:'manual',linkedTransactionId:t.id,createdAt:D.now()});return D.reviseManualExpense(t,{own:5000,category:'食費',mealType:'dinner'}).then(()=>false,()=>true)}'''));ck('remaining repayment preserved',p.evaluate('HAM.Analysis.outstandingAdvances().then(a=>a.find(t=>t.id==="qa-cash").outstanding===2000)'))
  ck('repaid method change blocked',p.evaluate('''async()=>{const D=HAM.DB,t=await D.get('transactions','qa-cash');return D.reviseManualExpense(t,{own:2000,category:'食費',mealType:'dinner',paymentMethod:'dcard'}).then(()=>false,()=>true)}'''))
  p.evaluate('''async()=>{const D=HAM.DB,t=await D.get('transactions','qa-cash');await D.put('transactions',{...t,id:'qa-method',amount:6000,ownShare:2000,advanceShare:4000,merchantNormalized:'支払方法QA'});}''')
  before_method=p.evaluate('async()=>({wallet:(await HAM.Analysis.liveCashBalance()).value,assets:await HAM.DB.getAll("assetSnapshots")})')
  p.locator('[data-nav=correction]').click();p.locator('[data-repair-mode=legacy]').click() if p.locator('#repairMenu').count() and p.locator('#repairMenu').is_visible() else None;p.locator('#cashCorrectionDetails > summary').click() if not p.locator('#cashCorrectionDetails').evaluate('e=>e.open') else None;r=open_cash_revision(p,'qa-method');r.locator('[data-revision-payment]').select_option('dcard');r.locator('[data-revision-save]').click();wait_db(p,'HAM.DB.get("transactions","qa-method").then(t=>t?.kind==="advance_pending")');after_method=p.evaluate('async()=>({wallet:(await HAM.Analysis.liveCashBalance()).value,assets:await HAM.DB.getAll("assetSnapshots")})');ck('actual payment correction wallet and snapshots',after_method['wallet']-before_method['wallet']==6000 and after_method['assets']==before_method['assets'])
  ck('real CSV atomic stale guard',p.evaluate('''async()=>{const D=HAM.DB,t=await D.get('transactions','qa-method'),csv={...t,id:'qa-csv',sourceType:'dcard_csv',kind:'expense',sourceRowKey:'qa-csv'},guard={rows:[csv],expected:D.advanceImportCandidates(await D.getAll('transactions'),[csv])};await D.reviseManualExpense(t,{own:2000,category:'食費',mealType:'dinner',paymentMethod:'cash'});try{await D.atomicChanges({transactions:[csv,{...t,kind:'advance_linked',linkedCsvTransactionId:csv.id}],cardImports:[{id:'qa-import'}]},{},guard);return false}catch{return !await D.get('transactions',csv.id)&&!await D.get('cardImports','qa-import')&&(await D.get('transactions',t.id)).paymentMethod==='cash'}}'''))
  ck('real CSV link after fresh guard',p.evaluate('''async()=>{const D=HAM.DB,t=await D.get('transactions','qa-method'),pending=await D.reviseManualExpense(t,{own:2000,category:'食費',mealType:'dinner',paymentMethod:'dcard'}),csv={...pending,id:'qa-csv',sourceType:'dcard_csv',kind:'expense',sourceRowKey:'qa-csv',advanceRecordId:pending.id},guard={rows:[csv],expected:D.advanceImportCandidates(await D.getAll('transactions'),[csv])};await D.atomicChanges({transactions:[csv,{...pending,kind:'advance_linked',linkedCsvTransactionId:csv.id}],cardImports:[{id:'qa-import'}]},{},guard);return (await D.get('transactions',pending.id)).kind==='advance_linked'&&(await D.get('transactions',csv.id)).advanceRecordId===pending.id&&(await D.get('cardImports','qa-import')).id==='qa-import'}'''))
  csv_case(p,'saved')
  for mode in ('immediate','reload'):
   isolated=b.new_context(service_workers='block',viewport={'width':390,'height':844});page=isolated.new_page();page.on('dialog',lambda d:d.accept());page.goto(url)
   try:csv_case(page,mode)
   finally:isolated.close()
  current_backup=p.evaluate('HAM.DB.buildBackup()');all_tx=p.evaluate('HAM.DB.getAll("transactions")');p.goto(url.replace('/index.html','/old/index.html'));p.wait_for_function('window.HAM?.DB&&!document.body.classList.contains("app-booting")');ck('old app is blocked from new records',p.evaluate('HAM.DB.APP_VERSION')=='0.2.58' and p.evaluate("()=>HAM.DB.open().then(()=>false,e=>e.name==='VersionError')"));ck('old JSON validator rejects new backup',p.evaluate('b=>HAM.DB.validateBackup(b).then(()=>false,()=>true)',current_backup));p.goto(url);p.wait_for_function('window.HAM?.DB&&!document.body.classList.contains("app-booting")');ck('candidate reopen preserves records',p.evaluate('HAM.DB.getAll("transactions")')==all_tx);p.evaluate('b=>HAM.DB.restoreBackup(b)',current_backup);ck('candidate backup restores corrected records',p.evaluate('HAM.DB.getAll("transactions")')==all_tx)
  b.close()
finally:server.shutdown();server.server_close()
Path('qa_advance_idb.json').write_text(json.dumps({'checks':checks,'count':len(checks),'environment':'real IndexedDB isolated localhost'},ensure_ascii=False,indent=2));print('TOTAL',len(checks))
