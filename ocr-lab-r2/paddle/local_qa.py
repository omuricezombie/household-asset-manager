import pathlib,json,threading,http.server,functools,traceback,sys,shutil
from playwright.sync_api import sync_playwright
root=pathlib.Path(__file__).resolve().parent.parent;site=root/'paddle/dist';out=root/'paddle/results'
# Synthetic fixture only, not included in final asset inventory.
shutil.copyfile(root/'fixtures/convenience_clean.png',site/'sample.png')
class Handler(http.server.SimpleHTTPRequestHandler):
 def log_message(self,*a):pass
 def do_POST(self):self.send_error(405)
 def end_headers(self):
  self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self' 'wasm-unsafe-eval' 'unsafe-eval'; worker-src 'self' blob:; connect-src 'self'; img-src 'self' data: blob:; object-src 'none'");super().end_headers()
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(site)));threading.Thread(target=server.serve_forever,daemon=True).start();url=f'http://127.0.0.1:{server.server_port}/'
r={'blocked':[],'pageerrors':[],'requests':[],'checks':{}}
try:
 with sync_playwright() as p:
  b=p.chromium.launch(headless=True,args=['--disable-background-networking']);ctx=b.new_context(service_workers='block',viewport={'width':390,'height':844})
  def route(rt):
   q=rt.request
   if q.method=='GET' and q.url.startswith(url):r['requests'].append(q.url[len(url):]);rt.continue_()
   else:r['blocked'].append({'method':q.method,'url':q.url});rt.abort()
  ctx.route('**/*',route);page=ctx.new_page();page.on('pageerror',lambda e:r['pageerrors'].append(str(e)));page.goto(url);page.wait_for_function('!!window.paddleLab',timeout=60000)
  r['initialization']=page.evaluate('async()=>await Promise.race([paddleLab.init(),new Promise((_,r)=>setTimeout(()=>r(Error("init timeout")),120000))])')
  r['sample']=page.evaluate('()=>paddleLab.read("sample.png")');r['checks']['sample']=r['sample']['parsed']['amount']==300 and r['sample']['parsed']['date']=='2026-12-05'
  page.evaluate('()=>paddleLab.close()');r['checks']['no_external']=not r['blocked'];r['checks']['no_pageerrors']=not r['pageerrors'];b.close()
except Exception as e:r['error']=str(e);traceback.print_exc()
finally:
 server.shutdown();(site/'sample.png').unlink(missing_ok=True);(out/'local_qa.json').write_text(json.dumps(r,ensure_ascii=False,indent=2));print('LOCALQA '+json.dumps(r,ensure_ascii=False),flush=True)
if r.get('error') or len(r['checks'])!=3 or not all(r['checks'].values()):sys.exit(1)
