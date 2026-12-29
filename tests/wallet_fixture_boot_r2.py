from pathlib import Path
import http.server, threading
from functools import partial
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]/'qa-publish'
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),partial(http.server.SimpleHTTPRequestHandler,directory=str(root)))
threading.Thread(target=server.serve_forever,daemon=True).start()
url=f'http://localhost:{server.server_port}'
with sync_playwright() as p:
 b=p.chromium.launch()
 for width in (360,390):
  ctx=b.new_context(viewport={'width':width,'height':844})
  page=ctx.new_page()
  page.goto(url+'/qa-fixture.html')
  page.locator('#btnSeedWallet').click()
  page.wait_for_function("document.querySelector('#statusOut').textContent==='SEEDED_ANONYMOUS_WALLET_FIXTURE'")
  page.locator('#btnSeedWallet').click()
  page.wait_for_function("document.querySelector('#statusOut').textContent==='REFUSED_EXISTING_DATA'")
  page.get_by_role('link',name='アプリを開く (./index.html)').click()
  page.wait_for_function("!document.body.classList.contains('app-booting') && !!document.querySelector('#globalMonth')")
  assert '起動エラー' not in page.locator('body').inner_text()
  page.locator('.transfer-entry[data-go="transfer"]:not([data-transfer-mode])').click()
  page.locator('#trHistoryPanel > summary').click()
  row=page.locator('#trHistory [data-transfer-id="hist-atm-1"]')
  row.get_by_role('button',name='ATM出金済みを記録').click()
  page.wait_for_function("!document.getElementById('trExceptionPanel').hidden")
  assert page.evaluate("document.querySelector('#trHistory [data-transfer-id=hist-atm-1] button').parentElement!==null")
  ctx.close()
 b.close()
print('FIXTURE_BOOT_PASS 360/390')
