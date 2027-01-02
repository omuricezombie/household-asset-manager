import subprocess, time
from playwright.sync_api import sync_playwright
p=subprocess.Popen(["python","-m","http.server","8765","--bind","127.0.0.1","--directory","qa-publish"])
try:
    time.sleep(1)
    with sync_playwright() as pw:
        b=pw.chromium.launch()
        page=b.new_page(viewport={"width":390,"height":844})
        errors=[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.goto("http://127.0.0.1:8765/qa-fixture.html")
        page.click("#seed")
        page.wait_for_function("document.querySelector('#status').textContent.includes('準備完了')")
        page.reload()
        page.click("#seed")
        page.wait_for_function("document.querySelector('#status').textContent.includes('上書き拒否')")
        page.click("a")
        page.wait_for_function("() => !!window.HAM?.DB && !document.body.classList.contains('app-booting')")
        page.evaluate("() => {const e=document.getElementById('globalMonth');e.value='2026-12';e.dispatchEvent(new Event('change'));}")
        page.click('[data-nav="history"]')
        page.click('#referenceMode')
        page.evaluate("() => document.querySelectorAll('#spendingReference details').forEach(d=>d.open=true)")
        assert page.locator('#registeredReference .trend-table').count()==3
        assert not errors, errors
        print("FIXTURE PASS seed, overwrite refusal, app, analysis")
finally:
    p.terminate()
