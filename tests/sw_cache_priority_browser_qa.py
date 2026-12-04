"""Use isolated synthetic origin, actual service worker, controlled slow image route."""
from pathlib import Path
import functools,http.server,threading
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
class Handler(http.server.SimpleHTTPRequestHandler):
 def log_message(self,*_):pass
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(root)));threading.Thread(target=server.serve_forever,daemon=True).start()
try:
 with sync_playwright() as pw:
  b=pw.chromium.launch(args=['--no-sandbox']);c=b.new_context();p=c.new_page();p.goto(f'http://127.0.0.1:{server.server_port}/index.html');p.wait_for_function('navigator.serviceWorker.controller',timeout=120000)
  image='./assets/hq-baby/animal-base.webp?v=0269c1';p.evaluate('async u=>{let i=new Image();i.src=u;await i.decode()}',image)
  c.set_offline(True);p.evaluate('async u=>{let i=new Image();i.src=u;await i.decode()}',image)
  assert p.evaluate("async()=>{try{let r=await fetch('./assets/qa-absent.webp');return !r.ok&&!r.headers.get('content-type')?.includes('text/html')}catch(_){return true}}")
  p.reload();p.wait_for_function('window.HAM?.DB&&!document.body.classList.contains("app-booting")');assert p.evaluate('HAM.DB.APP_VERSION')=='0.2.69-candidate.1';print('CACHE BROWSER PASS offline decoded image, missing image no HTML, offline app reload');c.set_offline(False);b.close()
finally:server.shutdown();server.server_close()
