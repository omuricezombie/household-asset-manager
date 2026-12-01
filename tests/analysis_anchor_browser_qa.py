"""Native Chromium CDP swipe position comparison; synthetic data, no real household data."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import os,sys,json
checks=[]; measurements=[]; errors=[]
def ck(name,ok):
 assert ok,name
 checks.append(name);print('PASS',name,flush=True)
with sync_playwright() as pw:
 launch={'args':['--no-sandbox']}
 if os.environ.get('CHROMIUM_BIN'):launch['executable_path']=os.environ['CHROMIUM_BIN']
 b=pw.chromium.launch(**launch)
 for width,height in [(390,844),(320,700)]:
  p=b.new_page(viewport={'width':width,'height':height},has_touch=True,is_mobile=True,device_scale_factor=1);p.on('pageerror',lambda e:errors.append(str(e)))
  p.set_content(Path(os.environ.get('QA_HTML','artifacts/analysis_anchor_r1.html')).read_text(),wait_until='domcontentloaded');p.wait_for_function('!!window.HAM?.DB&&!document.body.classList.contains("app-booting")')
  p.locator('[data-nav=history]').click();p.wait_for_function('document.querySelector("#historyMerchants").textContent.includes("確認用店舗")');p.wait_for_timeout(150)
  current=p.evaluate('HAM.DB.currentMonth()');prior=p.evaluate('HAM.DB.prevMonth(HAM.DB.currentMonth())');cdp=p.context.new_cdp_session(p)
  def wait(m):
   p.wait_for_function('m=>document.getElementById("globalMonth").value===m&&document.querySelector("#historyMonthly tr td")?.textContent===m&&!document.documentElement.classList.contains("analysis-swipe-restoring")',arg=m);p.wait_for_timeout(100)
  def move(sel,dx,m,*,place=True):
   loc=p.locator(sel).first
   if place:loc.evaluate('e=>e.scrollIntoView({block:"center",inline:"nearest"})');p.wait_for_timeout(80)
   geo=loc.bounding_box();header=p.locator('.app-header').bounding_box()['height'];nav=p.locator('.bottom-nav').bounding_box()['y'];x=width/2;y=max(header+8,min(nav-10,geo['y']+min(22,geo['height']/2)))
   assert loc.evaluate('(e,xy)=>e.contains(document.elementFromPoint(...xy))',[x,y]),(sel,geo,x,y)
   pre=p.evaluate('''([x,y])=>{let n=document.elementFromPoint(x,y),c=n.closest('.card'),block=c||n;while(n&&c&&n!==c&&n.parentElement!==c)n=n.parentElement;if(c&&n!==c)block=n;window.qaAnchor=block;let r=block.getBoundingClientRect();return {top:r.top,height:r.height,offset:Math.max(0,Math.min(r.height,y-r.top)),y,scroll:scrollY};}''',[x,y]);
   cdp.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[{'x':x,'y':y,'id':0}]})
   for i in range(1,7):cdp.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':[{'x':x+dx*i/6,'y':y,'id':0}]});p.wait_for_timeout(12)
   cdp.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]});wait(m)
   post=p.evaluate('''()=>{const r=window.qaAnchor.getBoundingClientRect();return {top:r.top,height:r.height,scroll:scrollY,max:document.scrollingElement.scrollHeight-innerHeight};}''')
   expected=pre['top']+pre['offset']-min(pre['offset'],max(0,post['height']-1));delta=post['top']-expected
   # At page boundaries the browser clamps scroll; otherwise exact within CSS pixel rounding.
   clamped=(post['scroll']<=1 and delta<0) or (post['scroll']>=post['max']-1 and delta>0)
   if clamped: assert post['top']<nav and post['top']+post['height']>header
   measurements.append({'width':width,'selector':sel,'before':pre,'after':post,'delta':delta,'boundary':clamped})
   ck(f'{width}px {sel} month {m}, offset error {delta:.1f}px',abs(delta)<=2 or clamped)
   return pre,post
  h0=p.locator('#historyMerchants').bounding_box()['height']
  move('#historyMeals',130,prior);h1=p.locator('#historyMerchants').bounding_box()['height'];ck(f'{width}px genuine height difference',abs(h0-h1)>60)
  move('#historyMeals',-130,current,place=False)
  move('#historyMeals',130,prior,place=False)
  move('#historyMeals',-130,current,place=False)
  move('#historyStockYoY',130,prior);move('#historyStockYoY',-130,current,place=False)
  move('#annualExpenseCategories tr',130,prior);move('#annualExpenseCategories tr',-130,current)
  move('#historyMerchants',130,prior);move('#historyMerchants',-130,current)
  ck(f'{width}px temporary CSS cleared',p.evaluate('!document.documentElement.classList.contains("analysis-swipe-restoring")'))
  # Move from the earliest seeded month to a month without eligible records.
  empty_edge=p.evaluate('()=>{let m=HAM.DB.currentMonth();for(let i=0;i<5;i++)m=HAM.DB.prevMonth(m);return m;}')
  empty=p.evaluate('m=>HAM.DB.prevMonth(m)',empty_edge)
  p.locator('#globalMonth').fill(empty_edge);p.locator('#globalMonth').dispatch_event('change');wait(empty_edge)
  p.wait_for_function('document.querySelector("#livingCostBreakdown").textContent.includes("対象月")')
  loc=p.locator('#livingCostBreakdown');loc.evaluate('e=>e.scrollIntoView({block:"center"})');p.wait_for_timeout(80)
  geo=loc.bounding_box();x=width/2;y=max(p.locator('.app-header').bounding_box()['height']+8,min(p.locator('.bottom-nav').bounding_box()['y']-10,geo['y']+20))
  cdp.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[{'x':x,'y':y,'id':0}]})
  for i in range(1,7):cdp.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':[{'x':x+130*i/6,'y':y,'id':0}]});p.wait_for_timeout(12)
  cdp.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]});wait(empty)
  ck(f'{width}px no eligible month fallback',p.locator('#livingCostBreakdown').inner_text()=='' and p.locator('#livingCostMetrics').inner_text().startswith('分析対象月がありません'))
  r=p.locator('#livingCostCard h2').bounding_box();ck(f'{width}px empty card title retained',r['y']>=p.locator('.app-header').bounding_box()['height']-2 and r['y']+r['height']<=p.locator('.bottom-nav').bounding_box()['y']+2)
  if width==390:
   # Hold the first summary read to exercise user input during async rendering.
   def interrupt(kind):
    p.locator('#globalMonth').fill(current);p.locator('#globalMonth').dispatch_event('change');wait(current)
    p.wait_for_function('document.querySelector("#historyMerchants").textContent.includes("確認用店舗")')
    p.evaluate("""()=>{const orig=HAM.Analysis.summary;let first=true;window.qaResume=null;HAM.Analysis.summary=async(...args)=>{if(first){first=false;await new Promise(resolve=>window.qaResume=resolve);}return orig(...args)};const st=window.scrollTo;window.qaRestoreCalls=0;window.scrollTo=function(...args){if(args[0]?.behavior==='instant')window.qaRestoreCalls++;return st.apply(window,args)};window.qaUnpatch=()=>{HAM.Analysis.summary=orig;window.scrollTo=st;};}""")
    loc=p.locator('#historyMeals');loc.evaluate('e=>e.scrollIntoView({block:"center"})');p.wait_for_timeout(80);geo=loc.bounding_box();x=width/2;y=geo['y']+8
    cdp.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[{'x':x,'y':y,'id':0}]})
    for i in range(1,7):cdp.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':[{'x':x+130*i/6,'y':y,'id':0}]});p.wait_for_timeout(12)
    cdp.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]});p.wait_for_function('typeof window.qaResume==="function"&&document.documentElement.classList.contains("analysis-swipe-restoring")')
    if kind=='wheel':p.locator('#historyMeals').dispatch_event('wheel',{'deltaY':100})
    elif kind=='vertical touch':
     cdp.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[{'x':x,'y':y,'id':0}]})
     for i in range(1,6):cdp.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':[{'x':x,'y':y-100*i/5,'id':0}]});p.wait_for_timeout(16)
     cdp.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]})
    else:p.locator('[data-nav=home]').click()
    p.evaluate('window.qaResume()');wait(prior)
    ck('async render: '+kind+' prevents late scroll correction',p.evaluate('window.qaRestoreCalls')==0)
    p.evaluate('window.qaUnpatch()')
    if kind=='screen change':p.locator('[data-nav=history]').click();p.wait_for_timeout(150)
   for kind in ['wheel','vertical touch','screen change']:interrupt(kind)
  p.close()
 b.close()
ck('no page errors',not errors)
Path('AI_QA_analysis_anchor_r1.json').write_text(json.dumps({'checks':checks,'measurements':measurements,'errors':errors},ensure_ascii=False,indent=2));print('ANCHOR PASS',len(checks))
