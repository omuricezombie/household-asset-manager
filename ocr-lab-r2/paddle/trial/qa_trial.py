import pathlib,json,sys,traceback,os
from playwright.sync_api import sync_playwright
p=pathlib.Path(__file__).resolve().parent;r={'checks':{},'errors':[],'external':[]};c=r['checks']
def ck(k,v):c[k]=bool(v);print('CHECK',k,bool(v),flush=True)
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=os.environ.get('OCR_CHROMIUM','/usr/bin/chromium') or None,args=['--no-sandbox','--disable-background-networking']);ctx=b.new_context(offline=True,viewport={'width':390,'height':844},service_workers='block');ctx.route('http*://**/*',lambda route:(r['external'].append('blocked HTTP'),route.abort()));page=ctx.new_page();page.on('pageerror',lambda e:r['errors'].append(str(e)));page.on('console',lambda msg:print('CONSOLE',msg.text[:200],flush=True) if msg.type=='error' else None)
 try:
  f=p/'household_receipt_paddle_trial_r1.html'
  try:page.goto(f.as_uri(),timeout=10000);page.wait_for_function('!!window.ReceiptTrial',timeout=3000);r['mode']='file'
  except Exception as e:
   print('file failed',str(e)[:150],flush=True);
   if os.environ.get('STRICT_FILE')=='1':raise
   page.close();page=ctx.new_page();page.on('pageerror',lambda e:r['errors'].append(str(e)));page.set_content(f.read_text(),timeout=60000);r['mode']='set_content'
  ck('loaded',page.evaluate('!!window.ReceiptTrial'));ck('no_overflow',page.evaluate('document.documentElement.scrollWidth<=innerWidth'))
  wait=lambda:page.wait_for_function('!ReceiptTrial.state().active',timeout=100000)
  page.locator('#sample').click();wait();print('SAMPLE',page.locator('#status').inner_text(),page.locator('#amount').input_value(),page.locator('#timing').inner_text(),flush=True)
  ck('actual_sample',page.locator('#amount').input_value()=='300' and page.locator('#date').input_value()=='2026-12-05' and page.locator('#payment').input_value()=='cash');ck('worker_released',not page.evaluate('ReceiptTrial.state().worker'))
  if not c['actual_sample']:raise RuntimeError('sample failed')
  page.locator('#amount').fill('301');ck('editable',page.locator('#amount').input_value()=='301');page.evaluate('()=>ReceiptTrial.rotate(-90)');ck('rotate_left',page.evaluate('ReceiptTrial.state().angle===270') and page.locator('#amount').input_value()=='');page.evaluate('()=>ReceiptTrial.rotate(90)');ck('rotate_restore',page.evaluate('ReceiptTrial.state().angle===0'))
  page.evaluate('()=>{void ReceiptTrial.start();}');page.wait_for_function('ReceiptTrial.state().worker',timeout=30000);page.locator('#cancel').click();ck('cancel_worker',page.evaluate('!ReceiptTrial.state().active&&!ReceiptTrial.state().worker'));page.wait_for_timeout(200);ck('no_late_result',page.locator('#amount').input_value()=='')
  page.evaluate('()=>ReceiptTrial.start({deadlineMs:20})');ck('timeout_cleanup','タイムアウト' in page.locator('#status').inner_text() and not page.evaluate('ReceiptTrial.state().worker'));page.evaluate('()=>ReceiptTrial.start({failBeforeInit:true})');ck('failure_cleanup','試験用' in page.locator('#status').inner_text())
  page.locator('#read').click();wait();ck('retry',page.locator('#amount').input_value()=='300')
  if len(sys.argv)>1:
   expected=json.loads(pathlib.Path(sys.argv[2]).read_text());page.locator('#file').set_input_files(sys.argv[1]);page.locator('#read').click();wait();ck('private_required',all(page.locator('#'+k).input_value()==str(expected[k]) for k in ('amount','date','payment')));ck('private_merchant',page.locator('#merchant').input_value()==expected['merchant']);print('PRIVATE timing',page.locator('#timing').inner_text(),flush=True)
  ck('no_external',not r['external']);ck('no_page_errors',not r['errors'])
 except Exception as e:r['error']=str(e);traceback.print_exc()
 finally:b.close();(p/'qa_result.json').write_text(json.dumps(r,ensure_ascii=False,indent=2));print(r,flush=True)
