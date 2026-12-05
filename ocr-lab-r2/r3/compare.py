import json,pathlib,threading,http.server,functools,statistics,traceback,sys,shutil,time
from playwright.sync_api import sync_playwright
root=pathlib.Path(__file__).resolve().parent.parent;site=root/'site';out=root/'results';out.mkdir(exist_ok=True)
# Copy only synthetic fixtures; external requests are prohibited during browser tests.
for folder in ['new_fixtures','r3/fresh']:
 shutil.copytree(root/folder,site/folder,dirs_exist_ok=True)
shutil.copyfile(root/'r3/compare.js',site/'compare.js');shutil.copyfile(root/'r3/compare.html',site/'compare.html')
requests=[]
class Handler(http.server.SimpleHTTPRequestHandler):
 def log_message(self,fmt,*args):requests.append(fmt%args)
 def do_POST(self):self.send_error(405)
 def end_headers(self):
  self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self' 'wasm-unsafe-eval' 'unsafe-eval'; worker-src 'self' blob:; connect-src 'self'; img-src 'self' blob: data:; object-src 'none'");super().end_headers()
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(site)));threading.Thread(target=server.serve_forever,daemon=True).start();url=f'http://127.0.0.1:{server.server_port}/'
rows=[]
for fn,split in [('fixtures.json','development'),('holdout_native.json','development'),('new_fixtures.json','wasm_new'),('r3/fresh.json','fresh')]:
 for r in json.loads((root/fn).read_text()):
  e=r['expected'].copy();e['payment']='credit_card' if e['payment']=='card' else e['payment'];rows.append({'file':r['file'],'expected':e,'split':split})
results={'models':{},'checks':{},'external':[],'page_errors':[]}
def summarize(rs):
 fields=['amount','date','payment'];return {'count':len(rs),'scores':{k:sum(r['parsed'][k]==r['expected'][k] for r in rs) for k in fields},'merchant_exact':sum(r['parsed']['merchant']==r['expected']['merchant'] for r in rs),'merchant_no_spaces':sum(''.join(r['parsed']['merchant'].split())==''.join(r['expected']['merchant'].split()) for r in rs),'unsafe':[{'file':r['file'],'field':k,'expected':r['expected'][k],'got':r['parsed'][k]} for r in rs for k in fields if r['parsed'][k] not in ('',None,r['expected'][k])],'median_ms':statistics.median(r['ms'] for r in rs)}
try:
 with sync_playwright() as p:
  b=p.chromium.launch(headless=True,args=['--disable-background-networking']);
  for model in ['best_int','fast']:
   ctx=b.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,service_workers='block');ctx.route('**/*',lambda r:r.continue_() if r.request.url.startswith(url) else (results['external'].append(r.request.url),r.abort()));page=ctx.new_page();page.on('pageerror',lambda e:results['page_errors'].append(str(e)));page.goto(url+'compare.html');cdp=ctx.new_cdp_session(page);cdp.send('Emulation.setCPUThrottlingRate',{'rate':4});
   def js(expr,arg=None):return page.evaluate('''async ([source,arg])=>{let id;try{return await Promise.race([(new Function('arg','return ('+source+')(arg)'))(arg),new Promise((_,reject)=>id=setTimeout(()=>reject(Error('deadline')),60000))]);}finally{clearTimeout(id)}}''',[expr,arg])
   init=js('m=>compareLab.create(m)',model);rr=[]
   for r in rows:
    got=js('f=>compareLab.read(f)',r['file']);rr.append({**r,**got});print('READ '+json.dumps({'model':model,**rr[-1]},ensure_ascii=False),flush=True)
   results['models'][model]={'init_ms':init,'rows':rr,'summary':summarize(rr),'splits':{s:summarize([r for r in rr if r['split']==s]) for s in ['development','wasm_new','fresh']}}
   results['checks'][model+'_all']=len(rr)==len(rows);js('()=>compareLab.close()');ctx.close()
  b.close()
 results['checks']['no_external']=not results['external'];results['checks']['no_page_errors']=not results['page_errors'];results['checks']['no_post']=not any('POST ' in r for r in requests)
except Exception as e:results['exception']=str(e);traceback.print_exc()
finally:
 server.shutdown();results['requests']=requests;(out/'compare3.json').write_text(json.dumps(results,ensure_ascii=False,indent=2));print('COMPARE '+json.dumps({**{k:v for k,v in results.items() if k not in ('models','requests')},'models':{k:{x:y for x,y in v.items() if x!='rows'} for k,v in results['models'].items()}},ensure_ascii=False),flush=True)
if results.get('exception') or len(results['models'])!=2 or not all(results['checks'].values()):sys.exit(1)
