from pathlib import Path
from playwright.sync_api import sync_playwright
import json,os
base=Path(os.environ.get("QA_STABILITY_DIR", "artifacts"));checks=[];errors=[]
def ck(n,v):
 assert v,n
 checks.append(n);print('PASS',n,flush=True)
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_BIN'),args=['--no-sandbox'])
 p=b.new_page(viewport={'width':390,'height':844},has_touch=True,is_mobile=True,device_scale_factor=1);p.on('pageerror',lambda e:errors.append(str(e)))
 p.set_content((base/'analysis_anchor_r1.html').read_text(),wait_until='domcontentloaded');p.wait_for_function('!!window.HAM?.DB&&!document.body.classList.contains("app-booting")');p.locator('[data-nav=history]').click();p.wait_for_timeout(150)
 cur=p.evaluate('HAM.DB.currentMonth()');prior=p.evaluate('HAM.DB.prevMonth(HAM.DB.currentMonth())');prior2=p.evaluate('HAM.DB.prevMonth(HAM.DB.prevMonth(HAM.DB.currentMonth()))');cdp=p.context.new_cdp_session(p)
 snapshot=lambda:p.evaluate('document.querySelector("[data-screen=history]").innerHTML')
 def wait(m):p.wait_for_function('m=>document.querySelector("#globalMonth").value===m&&document.querySelector("#historyMonthly tr td")?.textContent===m&&!document.documentElement.classList.contains("analysis-swipe-restoring")',arg=m,timeout=5000);p.wait_for_timeout(100)
 def pick(m):p.locator('#globalMonth').fill(m);p.locator('#globalMonth').dispatch_event('change')
 def swipe(dx=130):
  p.locator('#historyMeals').evaluate('e=>e.scrollIntoView({block:"center"})');p.wait_for_timeout(80);g=p.locator('#historyMeals').bounding_box();x=195;y=g['y']+8
  cdp.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[{'x':x,'y':y,'id':0}]})
  for i in range(1,7):cdp.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':[{'x':x+dx*i/6,'y':y,'id':0}]});p.wait_for_timeout(12)
  cdp.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]})
 def gate():
  p.evaluate('''()=>{const a=HAM.Analysis;const orig=a.stockYearComparison;let once=true;window.resumeQA=null;window.rejectQA=null;window.callsQA=0;const scroll=window.scrollTo;window.scrollTo=function(...args){if(args[0]?.behavior==='instant')callsQA++;return scroll.apply(window,args)};a.stockYearComparison=async(...args)=>{if(once){once=false;await new Promise((r,j)=>{window.resumeQA=r;window.rejectQA=()=>j(Error('QA intentional rejection'))})}return orig(...args)};window.cleanupQA=()=>{a.stockYearComparison=orig;window.scrollTo=scroll}}''')
 def pending():p.wait_for_function('typeof window.resumeQA==="function"&&document.documentElement.classList.contains("analysis-swipe-restoring")',timeout=5000)
 def reset():p.evaluate('window.cleanupQA()');pick(cur);wait(cur)
 # Late read blocked: no DOM published and month stays old. Failure restores exact old content.
 before=snapshot();gate();swipe();pending();ck('late read: all old content and header retained',snapshot()==before and p.locator('#globalMonth').input_value()==cur);p.evaluate('window.rejectQA()');wait(cur);ck('read rejection: exact content preserved',snapshot()==before);ck('read rejection: error feedback', '分析を更新できません' in p.locator('#toast').inner_text());p.evaluate('window.cleanupQA()');swipe();wait(prior);ck('retry succeeds',p.locator('#globalMonth').input_value()==prior);pick(cur);wait(cur)
 # User selection overrides old request before it completes.
 gate();swipe();pending();pick(prior2);p.wait_for_function('m=>document.querySelector("#historyMonthly tr td")?.textContent===m',arg=prior2,timeout=5000);latest=snapshot();p.evaluate('window.resumeQA()');wait(prior2);ck('stale async result cannot overwrite newer month',snapshot()==latest);ck('stale request no scroll correction',p.evaluate('callsQA')==0);reset()
 # Same screen re-entry and another screen: no stale render or late scroll.
 gate();swipe();pending();p.locator('[data-nav=home]').click();p.wait_for_timeout(80);ck('screen navigation synchronizes month header',p.locator('#globalMonth').input_value()==prior);p.locator('[data-nav=history]').click();p.evaluate('window.resumeQA()');wait(prior);ck('leave and return: no late correction',p.evaluate('callsQA')==0);reset()
 # Management menu and hidden/locked state guards.
 for kind in ['menu','hidden','locked']:
  gate();swipe();pending()
  if kind=='menu':p.locator('#manageNav').click();p.wait_for_function('document.querySelector("#manageMenu").open');p.locator('#manageMenuClose').click();p.wait_for_timeout(100)
  elif kind=='hidden':p.evaluate('''()=>{Object.defineProperty(document,'hidden',{value:true,configurable:true});document.dispatchEvent(new Event('visibilitychange'));Object.defineProperty(document,'hidden',{value:false,configurable:true});document.dispatchEvent(new Event('visibilitychange'))}''')
  else:p.evaluate('document.body.classList.add("app-locked")')
  p.evaluate('window.resumeQA()');wait(prior);ck(kind+' suppresses late correction',p.evaluate('callsQA')==0)
  if kind=='locked':p.evaluate('document.body.classList.remove("app-locked")')
  if kind=='hidden':p.evaluate('delete document.hidden')
  reset()
 ck('no uncaught page errors',not errors);b.close()
(base/'analysis-stability-race-results.json').write_text(json.dumps({'checks':checks,'errors':errors},ensure_ascii=False,indent=2))
