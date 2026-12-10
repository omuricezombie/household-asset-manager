"""Artificial memory DB, real UI touch gestures, no user data."""
from pathlib import Path
from datetime import datetime,timezone
import os,json,csv,io
from playwright.sync_api import sync_playwright

def open_provisional_inputs(page):
    details = page.locator('#yariEntryDetails')
    if details.count() and not details.evaluate('element => element.open'):
        details.locator(':scope > summary').click()

html=Path(os.environ['QA_HTML']).read_text();checks=[];errors=[]
def ck(n,v):
 assert v,n
 checks.append(n);print('PASS',n,flush=True)
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_BIN') or None,args=['--no-sandbox'])
 for width in [int(x) for x in os.environ.get("QA_WIDTHS","320,390").split(",")]:
  p=b.new_page(viewport={'width':width,'height':844},is_mobile=True,has_touch=True,timezone_id='Asia/Tokyo',device_scale_factor=1);p.clock.set_fixed_time(datetime(2026,12,5,0,tzinfo=timezone.utc));p.on('pageerror',lambda e:errors.append(str(e)));p.set_default_timeout(8000);p.set_content(html);p.wait_for_function('!!window.HAM?.DB&&!document.body.classList.contains("app-booting")&&document.querySelector("#homeAssetSummary .metric")');p.locator('.qa-note').evaluate('e=>e.remove()')
  cdp=p.context.new_cdp_session(p)
  def settle(m):
   p.wait_for_function('m=>document.getElementById("globalMonth").value===m&&!document.documentElement.classList.contains("analysis-swipe-restoring")',arg=m);p.wait_for_timeout(50)
  def pick(m):
   p.locator('#globalMonth').fill(m);p.locator('#globalMonth').dispatch_event('change');p.wait_for_timeout(120);settle(m)
  def gesture(sel,dx,dy=0,place=True):
   l=p.locator(sel).first
   if place:l.evaluate("e=>e.scrollIntoView({block:'center'})");p.wait_for_timeout(40)
   r=l.bounding_box();assert r,sel
   x=max(114,min(width-114,r["x"]+r["width"]*0.8));y=max(125,min(735,r['y']+min(24,r['height']/2)))
   assert l.evaluate('(e,xy)=>e.contains(document.elementFromPoint(...xy))',[x,y]),(sel,r,x,y)
   top=r['y'];cdp.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[{'x':x,'y':y,'id':0}]})
   for i in range(1,4):
    cdp.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':[{'x':x+dx*i/3,'y':y+dy*i/3,'id':0}]});p.wait_for_timeout(5)
   cdp.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]});return top
  def pos(sel):return p.locator(sel).first.bounding_box()['y']
  def snapshot():return p.evaluate('async()=>JSON.stringify(await Promise.all(HAM.DB.STORES.filter(s=>s!=="meta"&&s!=="monthStatus").map(s=>HAM.DB.getAll(s))))')
  suffix=f' {width}px';ck('initial no phantom undo'+suffix,p.locator('#yariDetails').is_hidden());ck('initial independent books'+suffix,p.locator('#yariBreakdown').inner_text().count('漫画・本')==1 and '日用品' not in p.locator('#yariBreakdown').inner_text())
  # Real UI provisional save/cancel, no record in other month.
  open_provisional_inputs(p);p.locator('#yariManual').click();p.locator('#yariAmount').fill('321');p.locator('#yariManualPanel [type=submit]').click();p.locator('#yariDetails').wait_for(state='visible');ck('provisional row visible'+suffix,p.locator('#yariRecent [data-yari-remove]').count()==1)
  pick('2026-11');ck('no provisional in prior month'+suffix,p.locator('#yariDetails').is_hidden());pick('2026-12');p.locator('#yariDetails summary').click();p.locator('#yariRecent [data-yari-remove]').click();p.locator('#yariDetails').wait_for(state='hidden');ck('last cancellation hides and closes'+suffix,not p.locator('#yariDetails').evaluate('e=>e.open'))
  # Synthetic transactions for display separation and a cross-month pending CSV.
  p.evaluate('''async()=>{const d=HAM.DB;const at=d.now();for(const [id,category,amount] of [['book','漫画・本',1200],['hobby','趣味費',800]])await d.put('transactions',{id:'qa-'+id,date:'2026-12-01',month:'2026-12',kind:'expense',category,amount,paymentMethod:'cash',sourceType:'manual',createdAt:at,updatedAt:at});}''');pick('2026-12')
  open_provisional_inputs(p);p.locator('#yariPendingOpen').click();p.locator('#pendingFile').wait_for(state='visible');head=['ご利用年月日','利用店名','支払区分','カード利用者区分','ご利用金額','消費税金額','支払予定月','初回請求月','現地通貨額','略称','換算レート','換算日','摘要'];buf=io.StringIO();csv.writer(buf).writerows([head,['2026/12/01','ローソン（架空）','１回払','本人','500','','2027/01','2027/01','','','','',''],['2026/11/30','ローソン（架空）','１回払','本人','1200','','2027/01','2027/01','','','','','']]);p.locator('#pendingFile').set_input_files({'name':'sample.csv','mimeType':'text/csv','buffer':buf.getvalue().encode('utf-8-sig')});p.locator('#pendingSave').wait_for(state='visible');p.locator('#pendingSave').click();p.wait_for_function('document.querySelector("#pendingStatus").textContent.includes("途中明細を登録しました")');p.locator('#pendingClose').click();p.locator('#pendingCsvBox').wait_for(state='hidden');p.wait_for_function('document.querySelector("#yariSource").textContent==="CSV参考値"');ck('pending books separate value'+suffix,'1,200円' in p.locator('#yariBreakdown .yari-break-row').nth(1).inner_text() and '800円' in p.locator('#yariBreakdown .yari-break-row').nth(2).inner_text());ck('pending no phantom undo'+suffix,p.locator('#yariDetails').is_hidden());before=snapshot()
  # Wait through the DOM updates, and check positions after swiping between months with different card heights.
  p.evaluate('''()=>{const orig=HAM.DB.get;HAM.DB.get=async(...args)=>{await new Promise(r=>setTimeout(r,12));return orig(...args)}}''')
  for sel in os.environ.get('QA_TARGETS','#homeMonthlySummary;#homeBankDeltaCard h2;#homeAssetSummary button[data-asset-breakdown]').split(';'):
   pick('2026-12');y=gesture(sel,110);settle('2026-11');ck('current to prior stable '+sel+suffix,(abs(pos(sel)-y)<=3 or (p.evaluate('scrollY')<=1 and pos(sel)<y) or (p.evaluate('scrollY+innerHeight>=document.documentElement.scrollHeight-2') and pos(sel)>y)))
   y=gesture(sel,110);settle('2026-10');ck('prior to older stable '+sel+suffix,(abs(pos(sel)-y)<=3 or (p.evaluate('scrollY')<=1 and pos(sel)<y) or (p.evaluate('scrollY+innerHeight>=document.documentElement.scrollHeight-2') and pos(sel)>y)) and p.locator('#yariCard').is_hidden())
   y=gesture(sel,-110);settle('2026-11');ck('older to prior stable '+sel+suffix,(abs(pos(sel)-y)<=3 or (p.evaluate('scrollY')<=1 and pos(sel)<y) or (p.evaluate('scrollY+innerHeight>=document.documentElement.scrollHeight-2') and pos(sel)>y)) and p.locator('#yariCard').is_visible())
   y=gesture(sel,-110);settle('2026-12');ck('prior to current stable '+sel+suffix,(abs(pos(sel)-y)<=3 or (p.evaluate('scrollY')<=1 and pos(sel)<y) or (p.evaluate('scrollY+innerHeight>=document.documentElement.scrollHeight-2') and pos(sel)>y)))
  # Swiping within disappearing card falls back to the next visible card, not the page bottom.
  pick('2026-11');gesture('#yariFocus',110);settle('2026-10');ck('disappeared card has usable fallback'+suffix,p.locator('#yariCard').is_hidden() and pos('#homeMonthlySummary')<780 and pos('#homeMonthlySummary')>-500)
  pick('2026-12');p.evaluate('scrollTo(0,0)');gesture('#homeMonthlySummary',110,place=False);settle('2026-11');ck('top stays top'+suffix,p.evaluate('scrollY')<=1)
  ck('swipes no finance/pending write'+suffix,snapshot()==before);ck('no horizontal overflow'+suffix,p.evaluate('document.documentElement.scrollWidth<=innerWidth'))
  p.close()
 ck('no page errors',not errors);b.close()
print('TOTAL',len(checks));Path(os.environ.get('QA_RESULT','home_yari_swipe_qa.json')).write_text(json.dumps({'checks':checks,'errors':errors},ensure_ascii=False,indent=2))
