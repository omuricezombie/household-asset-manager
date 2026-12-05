import json, pathlib, threading, http.server, functools, time, statistics, traceback, sys
from playwright.sync_api import sync_playwright
root=pathlib.Path(__file__).resolve().parent.parent; site=root/'site'; result=root/'results'; result.mkdir(exist_ok=True)
requests=[]
class Handler(http.server.SimpleHTTPRequestHandler):
 def end_headers(self):
  self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self' 'unsafe-eval' 'wasm-unsafe-eval'; worker-src 'self' blob:; connect-src 'self'; img-src 'self' blob: data:; object-src 'none'")
  super().end_headers()
 def log_message(self,fmt,*args):requests.append(fmt%args)
 def do_POST(self):self.send_error(405)
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(site)));threading.Thread(target=server.serve_forever,daemon=True).start();url=f'http://127.0.0.1:{server.server_port}/'
rows=json.loads((root/'fixtures.json').read_text())+json.loads((root/'holdout_native.json').read_text());fields=['amount','date','merchant','payment'];results={'rows':[],'checks':{},'external_requests':[],'page_errors':[],'network_errors':[]}
try:
 with sync_playwright() as p:
  browser=p.chromium.launch(headless=True,args=['--disable-background-networking']);ctx=browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,service_workers='block');
  def route(r):
   if r.request.url.startswith(url):r.continue_()
   else:results['external_requests'].append(r.request.url);r.abort()
  ctx.route('**/*',route);page=ctx.new_page();page.on('pageerror',lambda e:results['page_errors'].append(str(e)));page.on('requestfailed',lambda r:results['network_errors'].append({'url':r.url,'failure':r.failure}));page.goto(url,wait_until='load');page.set_default_timeout(60000)
  # evaluate bounded by JS timeouts, and the CI job itself has an overall timeout.
  def js(expr,arg=None):return page.evaluate('''async ([source,arg])=>{let id;try{return await Promise.race([(new Function('arg','return ('+source+')(arg)'))(arg),new Promise((_,reject)=>id=setTimeout(()=>reject(Error('lab deadline')),90000))]);}finally{clearTimeout(id)}}''',[expr,arg])
  results['init_ms']=js('()=>ocrLab.create()');results['checks']['initialization']=results['init_ms'] is not None
  for x in rows:
   r=js('f=>ocrLab.read(f)',x['file']);expected=x['expected'].copy();expected['payment']='credit_card' if expected['payment']=='card' else expected['payment'];results['rows'].append({'file':x['file'],'expected':expected,**r});print('READ '+json.dumps(results['rows'][-1],ensure_ascii=False),flush=True)
  results['checks']['all_16_images']=len(results['rows'])==16 and all(x['status']=='ok' for x in results['rows'])
  results['early_cancel']=js("f=>ocrLab.cancelTest(f,'early')",rows[0]['file']);results['checks']['early_recognition_cancel']=results['early_cancel']['workerCleared'] and results['early_cancel']['epochChanged'] and not results['early_cancel']['lateAccepted'] and results['early_cancel']['finished']
  js('()=>ocrLab.create()');results['active_cancel']=js("f=>ocrLab.cancelTest(f,'active')",rows[1]['file']);results['checks']['active_recognition_cancel']=results['active_cancel']['workerCleared'] and results['active_cancel']['epochChanged'] and not results['active_cancel']['lateAccepted'] and results['active_cancel']['activeReached']
  results['reinit_ms']=js('()=>ocrLab.create()');after=js('f=>ocrLab.read(f)',rows[0]['file']);results['checks']['recovery']=after['status']=='ok' and after['parsed']['amount']==300
  # Download the sample blob before disabling networking, then invoke the initialized worker.
  page.evaluate("async f=>window.offlineBlob=await (await fetch(f)).blob()",rows[0]['file']);ctx.set_offline(True);offline=js('async()=>{const r=await ocrLab.worker.recognize(window.offlineBlob);return ReceiptOCRLab2.parse(r.data.text)}');results['checks']['warm_offline']=offline['amount']==300;ctx.set_offline(False)
  # Initializing cancellation fences all progress/results and cleans late worker, not a hard abort of unresolved createWorker.
  initcancel=js('async()=>{await ocrLab.close();const promise=ocrLab.create();await ocrLab.close();const r=await promise;return {discarded:r===null,cleared:ocrLab.worker===null}}');results['checks']['initialization_cancel_late_cleanup']=initcancel['discarded'] and initcancel['cleared'];
  results['checks']['no_external_requests']=not results['external_requests'];results['checks']['no_page_errors']=not results['page_errors'];results['checks']['no_post']=not any('POST ' in x for x in requests);results['progress']=page.evaluate('ocrLab.progress.slice(-20)');results['worker_errors']=page.evaluate('ocrLab.errors');browser.close()
except Exception as e:results['exception']=str(e);traceback.print_exc()
finally:
 server.shutdown();results['scores']={k:sum(x.get('parsed',{}).get(k)==x['expected'][k] for x in results['rows']) for k in fields};results['unsafe']=[{'file':x['file'],'field':k,'value':x.get('parsed',{}).get(k),'expected':x['expected'][k]} for x in results['rows'] for k in ['amount','date','payment'] if x.get('parsed',{}).get(k) not in (None,'',x['expected'][k])];ms=[x['ms'] for x in results['rows'] if 'ms'in x];results['merchant_space_insensitive_matches']=sum(''.join(x.get('parsed',{}).get('merchant','').split())==''.join(x['expected']['merchant'].split()) for x in results['rows']);results['recognition_ms']={'min':min(ms),'median':statistics.median(ms),'max':max(ms)} if ms else {};results['server_requests']=requests;(result/'browser.json').write_text(json.dumps(results,ensure_ascii=False,indent=2));print('SUMMARY '+json.dumps({k:v for k,v in results.items() if k not in ['rows','server_requests','progress']},ensure_ascii=False),flush=True)
if results.get('exception') or not all(results['checks'].values()) or len(results['rows'])!=16:sys.exit(1)
