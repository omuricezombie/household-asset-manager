import pathlib,json,traceback,sys,time
from playwright.sync_api import sync_playwright
root=pathlib.Path(__file__).resolve().parent.parent;out=root/'results';f=out/'household_receipt_real_ocr_trial_r1.html';r={'checks':{},'page_errors':[],'external':[],'cases':{}}
def check(k,v):r['checks'][k]=bool(v);print('CHECK '+k+' '+str(bool(v)),flush=True)
try:
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--disable-background-networking','--no-sandbox','--disable-dev-shm-usage']);ctx=browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,service_workers='block',offline=True)
  def route(rt):
   u=rt.request.url
   if u.startswith(('file:','data:','blob:')):rt.continue_()
   else:r['external'].append(u);rt.abort()
  ctx.route('**/*',route);page=ctx.new_page();page.on('pageerror',lambda e:r['page_errors'].append(str(e)));page.set_content(f.read_text(),wait_until='load',timeout=30000);page.set_default_timeout(15000)
  check('inline_offline_initial_load',page.title()=='レシート実OCR 確認試作 r1');check('no_horizontal_overflow',page.evaluate('document.documentElement.scrollWidth<=innerWidth'))
  def fields():return {k:page.locator('#'+k).input_value() for k in ['amount','date','merchant','payment']}
  def wait_idle():page.wait_for_function('!ReceiptTrial.state().active',timeout=50000)
  def load(name):page.locator('#file').set_input_files(str(root/name));page.wait_for_function('ReceiptTrial.state().chosen')
  def read():page.locator('#read').click();wait_idle();return fields()
  page.locator('#sample').click();wait_idle();r['cases']['sample']=fields();check('actual_sample',fields()=={'amount':'300','date':'2026-12-05','merchant':'架空コンビニ','payment':'cash'});check('released_after_read',not page.evaluate('ReceiptTrial.state().worker'));r['cases']['sample_status']=page.locator('#status').inner_text();print('STATUS '+r['cases']['sample_status'],flush=True);assert r['checks']['actual_sample'],r['cases']['sample_status']
  load('fixtures/supermarket_clean.png');r['cases']['selected']=read();check('actual_selected_image',fields()['amount']=='1274' and fields()['date']=='2026-12-04' and fields()['payment']=='cash');page.locator('#merchant').fill('手修正');check('editable_result',fields()['merchant']=='手修正')
  load('fixtures/ambiguous_clean.png');r['cases']['ambiguous']=read();check('ambiguous_amount_blank',fields()['amount']=='');check('missing_not_defaulted',fields()['date']=='2026-12-01')
  # Start a real worker then cancel during initialization; test result and retry.
  load('fixtures/convenience_clean.png');page.evaluate('()=>{window.pending=ReceiptTrial.start();}');page.wait_for_function('ReceiptTrial.state().worker || !ReceiptTrial.state().active');was=page.evaluate('ReceiptTrial.state().worker')
  if was: page.locator('#cancel').click()
  wait_idle();check('actual_initialization_cancel',was and fields()['amount']=='' and not page.evaluate('ReceiptTrial.state().worker'));page.wait_for_timeout(350);check('no_late_result',fields()['amount']=='');check('retry_after_cancel',read()['amount']=='300')
  # Deadline path with real image preparation and worker creation, using a short QA-only override.
  load('fixtures/convenience_clean.png');res=page.evaluate('()=>ReceiptTrial.start({deadlineMs:5})');check('deadline_cleanup',res is False and not page.evaluate('ReceiptTrial.state().active || ReceiptTrial.state().worker') and 'タイムアウト' in page.locator('#status').inner_text());check('retry_after_deadline',read()['amount']=='300')
  load('fixtures/convenience_clean.png');res=page.evaluate('()=>ReceiptTrial.start({failBeforeInit:true})');check('failure_cleanup',res is False and not page.evaluate('ReceiptTrial.state().active || ReceiptTrial.state().worker'));check('retry_after_failure',read()['amount']=='300')
  # file replacement mid-job fences original result.
  load('fixtures/convenience_clean.png');page.evaluate('()=>{window.pending=ReceiptTrial.start();}');page.wait_for_function('ReceiptTrial.state().worker || !ReceiptTrial.state().active');load('fixtures/supermarket_clean.png');wait_idle();check('replacement_fence',fields()['amount']=='');check('replacement_read',read()['amount']=='1274')
  # Large photo-like synthetic input: check resizing path and real recognition.
  page.evaluate('async()=>{const a=JSON.parse(document.querySelector("#embedded").textContent);const f=new Blob([Uint8Array.from(atob(a.sample),c=>c.charCodeAt(0))],{type:"image/png"});const bmp=await createImageBitmap(f);const c=document.createElement("canvas");c.width=bmp.width*4;c.height=bmp.height*4;c.getContext("2d").drawImage(bmp,0,0,c.width,c.height);bmp.close();const b=await new Promise(r=>c.toBlob(r,"image/png"));ReceiptTrial.choose(new File([b],"large.png",{type:"image/png"}));}');r['cases']['large']=read();check('large_resize_actual_read',fields()['amount']=='300')
  check('offline_no_external_requests',not r['external']);check('no_page_errors',not r['page_errors']);page.set_content(f.read_text(),wait_until='load');check('no_persistent_finance_data',fields()=={'amount':'','date':'','merchant':'','payment':''});browser.close()
except Exception as e:r['exception']=str(e);traceback.print_exc()
finally:
 (out/'trial_inline_qa.json').write_text(json.dumps(r,ensure_ascii=False,indent=2));print('TRIALQA '+json.dumps(r,ensure_ascii=False),flush=True)
if r.get('exception') or len(r['checks'])<17 or not all(r['checks'].values()):sys.exit(1)
