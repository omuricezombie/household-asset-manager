import json,sys,os
from pathlib import Path
from playwright.sync_api import sync_playwright
base=Path(os.environ.get("QA_STABILITY_DIR", "artifacts"));out=[]
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_BIN'),args=['--no-sandbox'])
 for kind in ['new']:
  for width,height in [(390,844),(320,700)]:
   p=b.new_page(viewport={'width':width,'height':height},has_touch=True,is_mobile=True,device_scale_factor=1);errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
   p.set_content((base/'analysis_anchor_r1.html').read_text(),wait_until='domcontentloaded');p.wait_for_function('!!window.HAM?.DB&&!document.body.classList.contains("app-booting")');p.locator('[data-nav=history]').click();p.wait_for_timeout(200)
   cur=p.evaluate('HAM.DB.currentMonth()');prev=p.evaluate('HAM.DB.prevMonth(HAM.DB.currentMonth())');cdp=p.context.new_cdp_session(p)
   p.evaluate('''()=>{const a=HAM.Analysis;for(const k of ['summary','bankBalanceDelta','annualCumulative','householdQualityReport','stockYearComparison']){const old=a[k];a[k]=async(...args)=>{await new Promise(r=>setTimeout(r,k==='summary'?15:70));return old(...args)}}}''')
   for target,dx in [(prev,130),(cur,-130)]:
    p.locator('#historyMeals').evaluate('e=>e.scrollIntoView({block:"center"})');p.wait_for_timeout(80);geo=p.locator('#historyMeals').bounding_box();x=width/2;y=geo['y']+8
    p.evaluate('''()=>{const e=document.querySelector('#historyMeals');window.framesQA=[];window.frameRunning=true;const sample=()=>{if(!window.frameRunning)return;framesQA.push({t:performance.now(),top:e.getBoundingClientRect().top,scroll:scrollY,month:document.querySelector('#globalMonth').value,table:document.querySelector('#historyMonthly tr td').textContent,merchant:document.querySelector('#historyMerchants').innerHTML,annual:document.querySelector('#annualExpenseTitle').textContent,quality:document.querySelector('#householdQualityRows').textContent});requestAnimationFrame(sample)};sample()}''')
    cdp.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[{'x':x,'y':y,'id':0}]})
    for i in range(1,7):cdp.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':[{'x':x+dx*i/6,'y':y,'id':0}]});p.wait_for_timeout(12)
    cdp.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]});p.wait_for_function('m=>document.querySelector("#globalMonth").value===m&&document.querySelector("#historyMonthly tr td")?.textContent===m&&!document.documentElement.classList.contains("analysis-swipe-restoring")',arg=target,timeout=5000);p.wait_for_timeout(100)
    frames=p.evaluate('()=>{window.frameRunning=false;return window.framesQA}');first,last=frames[0],frames[-1];delta=max(abs(f['top']-first['top']) for f in frames);mixed=sum(any(f[k]!=first[k] for k in ['month','table','merchant','annual','quality']) and any(f[k]!=last[k] for k in ['month','table','merchant','annual','quality']) for f in frames)
    row=dict(kind=kind,width=width,target=target,frames=len(frames),max_deviation=delta,final_deviation=last['top']-first['top'],mixed_frames=mixed,errors=errors,trace=[{k:f[k] for k in ['t','top','scroll','month','table']} for f in frames]);out.append(row);print({k:v for k,v in row.items() if k!='trace'},flush=True)
    (base/'analysis-stability-frame-results.json').write_text(json.dumps(out,ensure_ascii=False,indent=2));assert not errors
    if kind=='new':assert delta<=2 and mixed==0
   p.close()
 b.close()
