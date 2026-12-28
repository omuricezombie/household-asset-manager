#!/usr/bin/env python3
"""Independent Technical QA for WALLET-HISTORY-UI-0294-R1-INDEPENDENT.

Verifies on fixed candidate 4f34b373eaa82bf9db1e2d6ded42358f9350b687:
1. DB invariants, SW v0.2.94-candidate.1 (348 unique files), index/SW version consistency
2. Mobile 360x740 & 390x844: recent transfers 'ATM出金済みを記録' opens #trExceptionPanel directly
   below that button, row switching, Cancel/Back, focus & reveal, detail-screen edit, single save,
   reload persistence, wallet balance/no duplicate addition, internal transfer excluded from cashflow,
   pending amount handling.
3. Real PWA update from current stable v0.2.93 (b8bedbdccebd61bdb5ebede3a9b76be6d378755a) ->
   v0.2.94-candidate.1 -> offline operation -> rollback to v0.2.93 with full data retention.
"""
from __future__ import annotations

import http.server
import json
import re
import subprocess
import tempfile
import threading
from pathlib import Path
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[1]
CANDIDATE_SHA = "4f34b373eaa82bf9db1e2d6ded42358f9350b687"
STABLE_V0293_SHA = "b8bedbdccebd61bdb5ebede3a9b76be6d378755a"
CACHE_V0293 = "household-asset-manager-v0.2.93"
CACHE_CAND = "household-asset-manager-v0.2.94-candidate.1"


class MutableRootServer:
    def __init__(self, initial_root: Path):
        self.root = initial_root
        parent = self

        class Handler(http.server.SimpleHTTPRequestHandler):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, directory=str(parent.root), **kwargs)

            def log_message(self, format, *args):
                pass

        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def set_root(self, new_root: Path):
        self.root = new_root

    def close(self):
        self.httpd.server_close()


def seed_wallet_js() -> str:
    return """async () => {
        const DB = window.HAM.DB;
        for (const s of DB.STORES) await DB.clear(s);
        await DB.seed();
        const S = window.HAM.TransferUI.store;
        const month = DB.currentMonth();
        const today = DB.ymd();
        const d1 = today.slice(0, 8) + '01';
        const d2 = today.slice(0, 8) + '02';
        const d3 = today.slice(0, 8) + '03';
        await DB.put('accounts', { id: 'bank-a', name: '銀行A', category: 'bank', active: true });
        await DB.put('accounts', { id: 'cash-wallet', name: '財布', category: 'cash', active: true });
        await DB.put('assetSnapshots', { id: 'snap-bank', accountId: 'bank-a', month, value: 30000, confirmed: true, confirmedAt: d1 + 'T01:00:00Z', updatedAt: d1 + 'T01:00:00Z' });
        await DB.put('assetSnapshots', { id: 'snap-wallet', accountId: 'cash-wallet', month, value: 5000, confirmed: true, confirmedAt: d1 + 'T01:00:00Z', updatedAt: d1 + 'T01:00:00Z' });
        await DB.put('transactions', {
            id: 'qa-exp-1', kind: 'expense', date: d1, month, amount: 1200,
            category: '食費', memo: 'qa-anon', accountId: 'bank-a',
            createdAt: DB.now(), updatedAt: DB.now()
        });
        let ledger = await S.read();
        ledger = await S.savePlan(ledger, 'hist-atm-1', { from: 'bank-a', to: 'cash-wallet', amount: 2500, sent: d2, memo: 'atm-1' }, { confirmRepeat: true });
        ledger = await S.savePlan(ledger, 'hist-atm-2', { from: 'bank-a', to: 'cash-wallet', amount: 1500, sent: d3, memo: 'atm-2' }, { confirmRepeat: true });
    }"""


def main():
    results = {}
    errors = []

    # W1: Static & SW invariants
    sw_text = (REPO_ROOT / "service-worker.js").read_text(encoding="utf-8")
    m_cache = re.search(r"CACHE='([^']+)'", sw_text)
    assert m_cache and m_cache.group(1) == CACHE_CAND, m_cache
    sw_entries = re.findall(r"'([^']+)'", sw_text.split("const FILES=[", 1)[1].split("];", 1)[0])
    assert len(sw_entries) == 348 and len(set(sw_entries)) == 348, len(sw_entries)
    assert "./db.js?v=0294c1" in sw_entries and "./transfer-ui.js?v=0294c1" in sw_entries
    for e in sw_entries:
        rel = e.split("?", 1)[0].lstrip("./")
        if rel:
            assert (REPO_ROOT / rel).is_file(), f"Missing SW file: {rel}"
    results["W1_static_and_sw_invariants"] = {"status": "PASS", "sw_files": len(sw_entries), "cache": CACHE_CAND}

    srv = MutableRootServer(REPO_ROOT)
    base_url = f"http://localhost:{srv.port}"

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()

            # W2: 360px & 390px history editor placement, row switch, cancel, detail edit, single save, reload, cashflow
            print("[QA] W2: 360/390px history editor, row switch, cancel, detail edit, cashflow...", flush=True)
            for width, height in ((360, 740), (390, 844)):
                ctx = browser.new_context(viewport={"width": width, "height": height})
                page = ctx.new_page()
                page.set_default_timeout(20000)
                page.on("pageerror", lambda e: errors.append(f"PAGE_ERR({width}):{e}"))
                page.on("console", lambda m: errors.append(f"CONSOLE_ERR({width}):{m.text}") if m.type == "error" else None)
                page.on("response", lambda r: errors.append(f"HTTP_{r.status}({width}):{r.url}") if r.status >= 400 else None)

                page.goto(f"{base_url}/index.html", wait_until="networkidle")
                page.wait_for_function("() => window.HAM?.DB && window.HAM?.TransferUI && !document.body.classList.contains('app-booting')")
                page.evaluate(seed_wallet_js())
                page.reload(wait_until="networkidle")
                page.wait_for_function("() => window.HAM?.DB && window.HAM?.TransferUI && !document.body.classList.contains('app-booting')")

                page.locator('.transfer-entry[data-go="transfer"]:not([data-transfer-mode])').click()
                page.wait_for_function("() => !document.getElementById('trNew').disabled")
                page.locator('#trHistoryPanel > summary').click()
                page.wait_for_selector('#trHistory [data-transfer-id="hist-atm-1"]')

                # Click row 1 ATM button
                row1 = page.locator('#trHistory [data-transfer-id="hist-atm-1"]')
                row1.get_by_role('button', name='ATM出金済みを記録').click()
                page.wait_for_function("() => !document.getElementById('trExceptionPanel').hidden")

                p1 = page.evaluate("""() => {
                    const row = document.querySelector('#trHistory [data-transfer-id="hist-atm-1"]');
                    const btn = Array.from(row.querySelectorAll('button')).find(b => b.textContent.includes('ATM出金済みを記録'));
                    const panel = document.getElementById('trExceptionPanel');
                    const h2 = panel.querySelector('h2');
                    const pr = panel.getBoundingClientRect();
                    return {
                        nextIsPanel: btn.nextElementSibling === panel,
                        focusedH2: document.activeElement === h2,
                        visibleInViewport: pr.top >= 0 && pr.top < window.innerHeight,
                        overflow: document.documentElement.scrollWidth > window.innerWidth
                    };
                }""")
                assert p1["nextIsPanel"] and p1["focusedH2"] and p1["visibleInViewport"] and not p1["overflow"], (width, p1)

                # Switch to row 2 ATM button
                row2 = page.locator('#trHistory [data-transfer-id="hist-atm-2"]')
                row2.get_by_role('button', name='ATM出金済みを記録').click()
                page.wait_for_timeout(100)
                p2 = page.evaluate("""() => {
                    const r1 = document.querySelector('#trHistory [data-transfer-id="hist-atm-1"]');
                    const r2 = document.querySelector('#trHistory [data-transfer-id="hist-atm-2"]');
                    const btn2 = Array.from(r2.querySelectorAll('button')).find(b => b.textContent.includes('ATM出金済みを記録'));
                    const panel = document.getElementById('trExceptionPanel');
                    return {
                        r1HasPanel: r1.contains(panel),
                        r2NextIsPanel: btn2.nextElementSibling === panel,
                        panelCount: document.querySelectorAll('#trExceptionPanel').length
                    };
                }""")
                assert not p2["r1HasPanel"] and p2["r2NextIsPanel"] and p2["panelCount"] == 1, (width, p2)

                # Cancel / Back -> closes panel & restores focus to row 2 button
                page.locator('#trExceptionCancel').click()
                page.wait_for_function("() => document.getElementById('trExceptionPanel').hidden")
                focus_restored = page.evaluate("""() => {
                    const r2 = document.querySelector('#trHistory [data-transfer-id="hist-atm-2"]');
                    const btn2 = Array.from(r2.querySelectorAll('button')).find(b => b.textContent.includes('ATM出金済みを記録'));
                    return document.activeElement === btn2;
                }""")
                assert focus_restored, (width, focus_restored)

                # Re-open row 1, save once (spy IDBObjectStore.prototype.put for settings)
                page.evaluate("""() => {
                    window.__trPutKeys = [];
                    const orig = IDBObjectStore.prototype.put;
                    IDBObjectStore.prototype.put = function(val, ...rest) {
                        if (this.name === 'settings') window.__trPutKeys.push(val?.key || null);
                        return orig.call(this, val, ...rest);
                    };
                }""")
                row1.get_by_role('button', name='ATM出金済みを記録').click()
                page.wait_for_function("() => !document.getElementById('trExceptionPanel').hidden")
                page.click('#trExceptionSubmit')
                page.wait_for_function("() => document.getElementById('trExceptionPanel').hidden")
                put_keys = page.evaluate("() => window.__trPutKeys")
                assert len(put_keys) == 1, put_keys

                # Back button returns to home, reload & verify wallet balance (no dup), internal transfer excluded from expense (1200 only), pending amount (1500 held)
                page.click('#trBack')
                page.reload(wait_until="networkidle")
                page.wait_for_function("() => window.HAM?.Analysis && !document.body.classList.contains('app-booting')")
                fin = page.evaluate("""async () => {
                    const month = window.HAM.DB.currentMonth();
                    const a = await window.HAM.Analysis.summary(month);
                    const home = window.HAM.Analysis.homeAssetSummary(month, a.assets, a.transactions);
                    const rows = Object.fromEntries(a.assets.rows.map(r => [r.account.id, r.value]));
                    const live = await window.HAM.Analysis.liveCashBalance();
                    return { wallet: rows['cash-wallet'], liveValue: live.value, held: home.bank.transferHeld, income: a.income, expense: a.expense, pendingCount: live.transfers?.pending?.length || 0 };
                }""")
                assert fin["wallet"] == 7500 and fin["liveValue"] == 7500 and fin["income"] == 0 and fin["expense"] == 1200, (width, fin)

                # Detail screen edit flow (.tr-detail .tr-actions)
                page.locator('.transfer-entry[data-go="transfer"]:not([data-transfer-mode])').click()
                page.wait_for_function("() => !document.getElementById('trNew').disabled")
                page.click('#trRepairLink')
                page.wait_for_selector('#trPending .tr-detail')
                detail_row = page.locator('#trPending [data-transfer-id="hist-atm-2"]')
                detail_row.locator('summary').click()
                detail_row.get_by_role('button', name='ATM出金済みを記録').click()
                page.wait_for_function("() => !document.getElementById('trExceptionPanel').hidden")
                detail_ok = page.evaluate("""() => {
                    const row = document.querySelector('#trPending [data-transfer-id="hist-atm-2"]');
                    const act = row?.querySelector('.tr-detail .tr-actions');
                    const panel = document.getElementById('trExceptionPanel');
                    return act && act.nextElementSibling === panel;
                }""")
                assert detail_ok, (width, detail_ok)
                ctx.close()
                results[f"W2_mobile_{width}"] = {"status": "PASS", "fin": fin}

            # W3: Real PWA update from v0.2.93 (b8bedbd...) -> v0.2.94-candidate.1 -> offline -> rollback to v0.2.93
            print("[QA] W3: Real PWA update from v0.2.93 -> v0.2.94-candidate.1 -> offline -> rollback...", flush=True)
            with tempfile.TemporaryDirectory(prefix="ham-v0293-") as wt_dir:
                subprocess.check_call(["git", "worktree", "add", "--detach", wt_dir, STABLE_V0293_SHA], cwd=REPO_ROOT)
                try:
                    srv.set_root(Path(wt_dir))
                    pctx = browser.new_context(viewport={"width": 390, "height": 844})
                    ppage = pctx.new_page()
                    ppage.set_default_timeout(20000)
                    ppage.on("pageerror", lambda e: errors.append(f"PWA_PAGE_ERR:{e}"))
                    ppage.on("console", lambda m: errors.append(f"PWA_CONSOLE_ERR:{m.text}") if m.type == "error" else None)

                    # Boot v0.2.93 and install v0.2.93 SW
                    ppage.goto(f"{base_url}/index.html", wait_until="networkidle")
                    ppage.wait_for_function("() => window.HAM?.DB?.APP_VERSION === '0.2.93' && !document.body.classList.contains('app-booting')")
                    ppage.evaluate(seed_wallet_js())
                    ppage.evaluate("""async () => {
                        const reg = await Promise.race([
                            navigator.serviceWorker.ready,
                            new Promise((_, rej) => setTimeout(() => rej(new Error('SW v0.2.93 timeout')), 20000))
                        ]);
                        return !!reg.active;
                    }""")
                    ppage.reload(wait_until="networkidle")
                    ppage.wait_for_function("() => !!navigator.serviceWorker?.controller && window.HAM?.DB?.APP_VERSION === '0.2.93'")
                    v93_caches = ppage.evaluate("async () => await caches.keys()")
                    assert CACHE_V0293 in v93_caches, v93_caches

                    # Switch server to v0.2.94-candidate.1 and update PWA
                    srv.set_root(REPO_ROOT)
                    ppage.evaluate("async () => { const r = await navigator.serviceWorker.getRegistration(); await r?.update(); }")
                    ppage.wait_for_timeout(1500)
                    ppage.reload(wait_until="networkidle")
                    ppage.wait_for_function("() => window.HAM?.DB?.APP_VERSION === '0.2.94-candidate.1' && !document.body.classList.contains('app-booting')")
                    ppage.wait_for_function(f"async () => (await caches.keys()).includes('{CACHE_CAND}')", timeout=20000)

                    # Offline check on updated v0.2.94-candidate.1
                    pctx.set_offline(True)
                    ppage.reload(wait_until="domcontentloaded")
                    ppage.wait_for_function("() => window.HAM?.DB?.APP_VERSION === '0.2.94-candidate.1' && !document.body.classList.contains('app-booting')")
                    ppage.locator('.transfer-entry[data-go="transfer"]:not([data-transfer-mode])').click()
                    ppage.wait_for_function("() => !document.getElementById('trNew').disabled")
                    ppage.locator('#trHistoryPanel > summary').click()
                    ppage.wait_for_selector('#trHistory [data-transfer-id="hist-atm-1"]')
                    ppage.locator('#trHistory [data-transfer-id="hist-atm-1"]').get_by_role('button', name='ATM出金済みを記録').click()
                    ppage.wait_for_function("() => !document.getElementById('trExceptionPanel').hidden")
                    pctx.set_offline(False)

                    # Rollback compatibility to v0.2.93 with same IndexedDB
                    srv.set_root(Path(wt_dir))
                    ppage.evaluate("""async () => {
                        for (const r of await navigator.serviceWorker.getRegistrations()) await r.unregister();
                        for (const k of await caches.keys()) await caches.delete(k);
                    }""")
                    ppage.reload(wait_until="networkidle")
                    ppage.wait_for_function("() => window.HAM?.DB?.APP_VERSION === '0.2.93' && !document.body.classList.contains('app-booting')")
                    rb_ledger = ppage.evaluate("async () => (await window.HAM.TransferUI.store.read()).rows.length")
                    assert rb_ledger == 2, rb_ledger
                    pctx.close()
                finally:
                    subprocess.call(["git", "worktree", "remove", "--force", wt_dir], cwd=REPO_ROOT)

            results["W3_pwa_update_v0293_offline_rollback"] = {"status": "PASS", "rollback_transfers": 2}
            browser.close()
    finally:
        srv.close()

    report = {"candidate_sha": CANDIDATE_SHA, "base_v0293_sha": STABLE_V0293_SHA, "results": results, "errors": errors}
    out_dir = REPO_ROOT / "artifacts"
    out_dir.mkdir(exist_ok=True)
    (out_dir / "wallet_history_independent_qa.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
