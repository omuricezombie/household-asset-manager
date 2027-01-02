#!/usr/bin/env python3
"""Playwright layout QA for analysis tables (v0.2.99-candidate.1) across 320/360/390/412/1280px."""
import http.server
import json
import os
import threading
from pathlib import Path
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[1]
EVIDENCE_DIR = Path(os.environ.get("ANALYSIS_LAYOUT_EVIDENCE_DIR", str(REPO_ROOT / "artifacts" / "analysis-layout-r1")))


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(REPO_ROOT), **kwargs)

    def log_message(self, format, *args):
        pass


def start_server():
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), QuietHandler)
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, port


def seed_js(include_prior_year: bool = True, huge_amounts: bool = True) -> str:
    years = "[2025, 2026]" if include_prior_year else "[2026]"
    return f"""async () => {{
        const DB = window.HAM.DB;
        await DB.clear('transactions');
        await DB.clear('monthStatus');
        await DB.clear('cardImports');
        await DB.clear('accounts');
        await DB.put('accounts', {{ id: 'acc-main', name: 'メイン口座', type: 'bank', balance: 5000000 }});
        const txs = [];
        for (const y of {years}) {{
            for (let m = 1; m <= 12; m++) {{
                if (y === 2026 && m === 2) continue; // unregistered month (—)
                const month = `${{y}}-${{String(m).padStart(2, '0')}}`;
                const date = `${{month}}-15`;
                txs.push({{
                    id: `inc-${{month}}`, kind: 'income', date, month,
                    amount: y === 2026 ? 480000 : 420000,
                    category: '給与', sourceType: 'manual', paymentMethod: 'bank_transfer',
                    memo: 'anon-inc', accountId: 'acc-main',
                    createdAt: DB.now(), updatedAt: DB.now()
                }});
                txs.push({{
                    id: `exp-n-${{month}}`, kind: 'expense', date, month,
                    amount: {1850000 if huge_amounts else 185000} + (y === 2025 ? 25000 : 0),
                    category: '食費', sourceType: 'manual', paymentMethod: 'cash',
                    memo: 'anon-normal', accountId: 'acc-main',
                    createdAt: DB.now(), updatedAt: DB.now()
                }});
                txs.push({{
                    id: `exp-t-${{month}}`, kind: 'expense', date, month,
                    amount: m % 3 === 0 ? {1234567 if huge_amounts else 95000} : (m % 2 === 0 ? -15000 : 28000),
                    category: '特別費', isTemporaryExpense: true, sourceType: 'manual', paymentMethod: 'cash',
                    memo: 'anon-temp', accountId: 'acc-main',
                    createdAt: DB.now(), updatedAt: DB.now()
                }});
                const st = await DB.getMonthStatus(month);
                st.completedAt = `${{month}}-28T00:00:00Z`;
                st.completionItems.dcard = true;
                await DB.put('monthStatus', st);
                for (let a = 1; a <= 2; a++) {{
                    const d = new Date(y, m - 1 + a, 10);
                    const paymentDate = `${{d.getFullYear()}}-${{String(d.getMonth() + 1).padStart(2, '0')}}-10`;
                    await DB.put('cardImports', {{ id: `imp-${{paymentDate}}`, paymentDate }});
                }}
            }}
        }}
        await DB.bulkPut('transactions', txs);
        await DB.put('settings', {{ key: 'householdProfileV1', value: {{ version: 1, inputMode: 'manual', policies: [], display: {{ priority: ['食費'], exclude: [] }} }} }});
    }}"""


INSPECT_JS = """(containerSel) => {
    const roots = [document.documentElement,document.body,...document.querySelectorAll("main,.app-header,.bottom-nav")].map(e=>({tag:e.tagName,id:e.id,cls:String(e.className),w:e.clientWidth,scroll:e.scrollWidth,right:e.getBoundingClientRect().right,overflow:getComputedStyle(e).overflowX}));
    const offenders = [...document.querySelectorAll('body *')].filter(e => { const r=e.getBoundingClientRect(); return r.width && r.right > innerWidth+0.5 && !e.closest('.trend-table-wrap,.table-wrap') && ![...function*(n){while(n.parentElement){n=n.parentElement;yield n}}(e)].some(a=>['auto','scroll','hidden','clip'].includes(getComputedStyle(a).overflowX)); }).map(e=>({tag:e.tagName,id:e.id,cls:String(e.className).slice(0,120),right:e.getBoundingClientRect().right,width:e.getBoundingClientRect().width})).slice(0,40);
    const docOverflow = document.documentElement.scrollWidth > document.documentElement.clientWidth;
    const container = document.querySelector(containerSel);
    if (!container) return { docOverflow, tables: [] };
    const tables = [...container.querySelectorAll('.trend-table')].map((t, idx) => {
        const wrap = t.closest('.trend-table-wrap');
        const ths = [...t.querySelectorAll('thead th')].map(th => {
            const r = th.getBoundingClientRect();
            const cs = getComputedStyle(th);
            return {
                text: th.textContent.trim(),
                w: Math.round(r.width * 10) / 10,
                h: Math.round(r.height * 10) / 10,
                fontSize: parseFloat(cs.fontSize),
                whiteSpace: cs.whiteSpace,
            };
        });
        const tds = [...t.querySelectorAll('tbody td')].map(td => {
            const r = td.getBoundingClientRect();
            const cs = getComputedStyle(td);
            return {
                text: td.textContent.trim(),
                w: Math.round(r.width * 10) / 10,
                h: Math.round(r.height * 10) / 10,
                whiteSpace: cs.whiteSpace,
                fits: td.scrollWidth <= td.clientWidth + 1,
            };
        });
        return {
            idx,
            classes: t.className,
            hasWrap: !!wrap,
            wrapClientW: wrap ? wrap.clientWidth : null,
            wrapScrollW: wrap ? wrap.scrollWidth : null,
            tableW: Math.round(t.getBoundingClientRect().width),
            ths,
            tds,
        };
    });
    return {
        roots, offenders,
        clientW: document.documentElement.clientWidth,
        scrollW: document.documentElement.scrollWidth,
        docOverflow,
        containerOverflow: container.scrollWidth > container.clientWidth,
        tables,
    };
}"""


def main():
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    httpd, port = start_server()
    url = f"http://127.0.0.1:{port}/index.html"
    report = {"viewports": {}, "scenarios": {}, "errors": []}

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            errors = []

            # Scenario A: Comparable YoY with large & negative amounts across 320/360/390/412/1280px
            for width, height in [(320, 800), (360, 800), (390, 844), (412, 915), (1280, 800)]:
                ctx = browser.new_context(viewport={"width": width, "height": height}, service_workers="block")
                page = ctx.new_page()
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.goto(url, wait_until="networkidle")
                page.wait_for_function("() => !!window.HAM?.DB && !document.body.classList.contains('app-booting')")
                page.evaluate(seed_js(include_prior_year=True, huge_amounts=True))
                page.reload(wait_until="domcontentloaded")
                page.wait_for_function("() => !!window.HAM?.DB && !document.body.classList.contains('app-booting')")
                page.evaluate("() => { const el = document.getElementById('globalMonth'); if (el) { el.value = '2026-12'; el.dispatchEvent(new Event('change')); } }")
                page.click('[data-nav="history"]')
                page.wait_for_timeout(350)

                # Registered mode
                page.click('#referenceMode')
                page.wait_for_timeout(300)
                page.evaluate("() => document.querySelectorAll('#spendingReference details').forEach(d => { d.open = true; })")
                page.wait_for_timeout(200)
                reg_res = page.evaluate(INSPECT_JS, "#registeredReference")
                if os.environ.get("BASELINE_PROBE"):
                    print("BASELINE PROBE", json.dumps({k:reg_res[k] for k in ("roots","offenders","clientW","scrollW")}, ensure_ascii=False), flush=True)
                    return
                assert not reg_res["containerOverflow"], f"{width}px containerOverflow in registeredReference: {reg_res}"
                if width == 320: print("OVERFLOW DIAG", json.dumps({k:reg_res[k] for k in ("roots","offenders","clientW","scrollW")}, ensure_ascii=False), flush=True)
                if width >= 360:
                    assert not reg_res["docOverflow"], f"{width}px docOverflow in registeredReference: {reg_res}"
                assert len(reg_res["tables"]) == 3, reg_res
                for tbl in reg_res["tables"]:
                    assert tbl["hasWrap"], tbl
                    for th in tbl["ths"]:
                        assert th["w"] >= 30, f"{width}px header too narrow: {th}"
                        assert th["whiteSpace"] == "nowrap" and th["h"] <= 36, f"{width}px header wrapped vertically: {th}"
                        assert th["fontSize"] >= 11.0, f"{width}px font too small: {th}"
                    for td in tbl["tds"]:
                        assert td["fits"], f"{width}px clipped cell: {td}"
                        assert td["whiteSpace"] == "nowrap", f"{width}px td must be nowrap: {td}"

                if width in (320, 390, 1280):
                    page.locator('#registeredReference .trend-table').first.scroll_into_view_if_needed()
                    page.screenshot(path=str(EVIDENCE_DIR / f"post-{width}-pace.png"))
                    page.locator('#registeredReference .trend-progress').first.scroll_into_view_if_needed()
                    page.screenshot(path=str(EVIDENCE_DIR / f"post-{width}-progress.png"))

                # Confirmed mode
                page.click('#confirmedMode')
                page.wait_for_timeout(300)
                page.evaluate("() => document.querySelectorAll('#spendingReference details').forEach(d => { d.open = true; })")
                page.wait_for_timeout(200)
                conf_res = page.evaluate(INSPECT_JS, "#historyYearComparison")
                if width == 320: print("CONFIRMED DIAG", json.dumps({k:conf_res[k] for k in ("roots","offenders","clientW","scrollW")}, ensure_ascii=False), flush=True)
                assert not conf_res["containerOverflow"], f"{width}px containerOverflow in historyYearComparison: {conf_res}"
                if width == 320: print("OVERFLOW DIAG", json.dumps({k:reg_res[k] for k in ("roots","offenders","clientW","scrollW")}, ensure_ascii=False), flush=True)
                if width >= 360:
                    assert not conf_res["docOverflow"], f"{width}px docOverflow in historyYearComparison: {conf_res}"
                assert len(conf_res["tables"]) >= 2, conf_res
                for tbl in conf_res["tables"]:
                    assert tbl["hasWrap"], tbl
                    for th in tbl["ths"]:
                        assert th["w"] >= 30 and th["whiteSpace"] == "nowrap" and th["h"] <= 36, (width, th)

                    for td in tbl["tds"]:
                        assert td["fits"] and td["whiteSpace"] == "nowrap", (width, td)

                # Check annualExpenseCard own 3-column tables still intact
                own_tables = page.evaluate("""() => [...document.querySelectorAll('#annualExpenseCard > .table-wrap table')].map(t => ({
                    cols: t.querySelectorAll('thead th').length,
                    w: Math.round(t.getBoundingClientRect().width),
                    ths: [...t.querySelectorAll('thead th')].map(th => Math.round(th.getBoundingClientRect().width))
                }))""")
                assert len(own_tables) == 2 and all(t["cols"] == 3 and all(w > 30 for w in t["ths"]) for t in own_tables), own_tables

                report["viewports"][f"{width}x{height}"] = {
                    "registered": reg_res,
                    "confirmed": conf_res,
                    "annualOwnTables": own_tables,
                }
                ctx.close()

            # Scenario B: Normal amounts at 390px -> full columns fit without horizontal scroll
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, service_workers="block")
            page = ctx.new_page()
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(url, wait_until="networkidle")
            page.wait_for_function("() => !!window.HAM?.DB && !document.body.classList.contains('app-booting')")
            page.evaluate(seed_js(include_prior_year=True, huge_amounts=False))
            page.reload(wait_until="domcontentloaded")
            page.wait_for_function("() => !!window.HAM?.DB && !document.body.classList.contains('app-booting')")
            page.evaluate("() => { const el = document.getElementById('globalMonth'); if (el) { el.value = '2026-12'; el.dispatchEvent(new Event('change')); } }")
            page.click('[data-nav="history"]')
            page.wait_for_timeout(300)
            page.click('#referenceMode')
            page.wait_for_timeout(300)
            page.evaluate("() => document.querySelectorAll('#spendingReference details').forEach(d => { d.open = true; })")
            page.wait_for_timeout(200)
            norm_res = page.evaluate(INSPECT_JS, "#registeredReference")
            for tbl in norm_res["tables"]:
                assert tbl["wrapScrollW"] <= tbl["wrapClientW"] + 1, f"390px normal amounts should fit without horizontal scroll: {tbl}"
            report["scenarios"]["390px_normal_amounts_no_hscroll"] = "PASS"
            ctx.close()

            # Scenario C: Non-comparable YoY (single year 2026 only, prior year missing -> —)
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, service_workers="block")
            page = ctx.new_page()
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(url, wait_until="networkidle")
            page.wait_for_function("() => !!window.HAM?.DB && !document.body.classList.contains('app-booting')")
            page.evaluate(seed_js(include_prior_year=False, huge_amounts=False))
            page.reload(wait_until="domcontentloaded")
            page.wait_for_function("() => !!window.HAM?.DB && !document.body.classList.contains('app-booting')")
            page.evaluate("() => { const el = document.getElementById('globalMonth'); if (el) { el.value = '2026-12'; el.dispatchEvent(new Event('change')); } }")
            page.click('[data-nav="history"]')
            page.wait_for_timeout(300)
            page.click('#referenceMode')
            page.wait_for_timeout(300)
            page.evaluate("() => document.querySelectorAll('#spendingReference details').forEach(d => { d.open = true; })")
            page.wait_for_timeout(200)
            noyoy_res = page.evaluate(INSPECT_JS, "#registeredReference")
            assert not noyoy_res["docOverflow"] and len(noyoy_res["tables"]) == 3
            report["scenarios"]["390px_no_prior_year_yoy"] = "PASS"
            ctx.close()

            assert not errors, f"Page errors: {errors}"
            report["errors"] = errors
            browser.close()
    finally:
        httpd.shutdown()

    (EVIDENCE_DIR / "analysis_layout_r1_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"scenarios": report["scenarios"], "errors": report["errors"], "viewports_checked": list(report["viewports"].keys())}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
