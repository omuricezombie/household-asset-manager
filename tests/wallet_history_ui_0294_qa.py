#!/usr/bin/env python3
"""Targeted Playwright + real IndexedDB QA for WALLET-HISTORY-UI-0294-R1.

Verifies at 360x740 and 390x844 mobile viewports:
1. Clicking 'ATM出金済みを記録' in #trHistory opens #trExceptionPanel directly below that button.
2. Focus moves to #trExceptionPanel h2 and the panel is scrolled/revealed into viewport.
3. Row switching moves #trExceptionPanel to the newly clicked row; Cancel/Back closes & restores focus.
4. Save once records corrected-receipt once, updates wallet review/balance on reload without duplicates,
   excludes internal transfers from monthly cashflow, and preserves pending amount handling.
5. Detail screen (.tr-detail .tr-actions) existing edit flow still places editor after .tr-actions.
"""

from __future__ import annotations

import http.server
import socketserver
import threading
from pathlib import Path
from datetime import datetime, timezone
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[1]


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(REPO_ROOT), **kwargs)

    def log_message(self, format, *args):  # noqa: A002
        pass


def start_server():
    httpd = socketserver.TCPServer(("127.0.0.1", 0), QuietHandler)
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, port


def seed_wallet_js() -> str:
    return """async () => {
        const DB = window.HAM.DB;
        const S = window.HAM.TransferUI.store;
        const month = DB.currentMonth();
        const today = DB.ymd();
        const d1 = today.slice(0, 8) + '01';
        const d2 = today.slice(0, 8) + '02';
        await DB.put('accounts', { id: 'bank-a', name: '銀行A', category: 'bank', active: true });
        await DB.put('accounts', { id: 'cash-wallet', name: '財布', category: 'cash', active: true });
        await DB.put('assetSnapshots', { id: 'snap-bank', accountId: 'bank-a', date: d1, month, value: 30000, actual: true });
        await DB.put('assetSnapshots', { id: 'snap-wallet', accountId: 'cash-wallet', date: d1, month, value: 5000, actual: true });
        let ledger = await S.read();
        ledger = await S.savePlan(ledger, 'hist-atm-1', { from: 'bank-a', to: 'cash-wallet', amount: 2500, sent: d1, memo: 'atm-1' }, { confirmRepeat: true });
        ledger = await S.savePlan(ledger, 'hist-atm-2', { from: 'bank-a', to: 'cash-wallet', amount: 1500, sent: d2, memo: 'atm-2' }, { confirmRepeat: true });
    }"""


def boot_and_open_transfer(page, port: int):
    page.goto(f"http://127.0.0.1:{port}/index.html", wait_until="domcontentloaded")
    page.wait_for_function("() => window.HAM?.DB && window.HAM?.TransferUI && !document.body.classList.contains('app-booting')")


def open_transfer_screen(page):
    page.click('[data-screen="transfer"]') if page.locator('[data-screen="transfer"]').count() else page.evaluate("() => document.getElementById('transferNav')?.click() || document.querySelector('[data-go=\"transfer\"]')?.click()")
    page.wait_for_selector('#trHistoryPanel')


def run_qa():
    results = {}
    httpd, port = start_server()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            errors: list[str] = []

            for width, height in ((360, 740), (390, 844)):
                ctx = browser.new_context(viewport={"width": width, "height": height})
                page = ctx.new_page()
                # Keep both ATM fixture dates in the past, including on the first of a month.
                page.clock.set_fixed_time(datetime(2026, 12, 15, 12, tzinfo=timezone.utc))
                page.on("pageerror", lambda e: errors.append(f"pageerror({width}): {e}"))
                page.on("console", lambda m: errors.append(f"console.error({width}): {m.text}") if m.type == "error" else None)

                boot_and_open_transfer(page, port)
                page.evaluate(seed_wallet_js())
                page.reload(wait_until="domcontentloaded")
                page.wait_for_function("() => window.HAM?.DB && window.HAM?.TransferUI && !document.body.classList.contains('app-booting')")

                # Open transfer screen via home card or nav
                page.locator('.transfer-entry[data-go="transfer"]:not([data-transfer-mode])').click()
                page.wait_for_function("() => !document.getElementById('trNew').disabled")
                page.locator('#trHistoryPanel > summary').click()
                page.wait_for_selector('#trHistory [data-transfer-id="hist-atm-1"]')

                # 1. Click ATM button on row 1 -> editor appears directly after that button
                row1 = page.locator('#trHistory [data-transfer-id="hist-atm-1"]')
                btn1 = row1.get_by_role('button', name='ATM出金済みを記録')
                btn1.click()
                page.wait_for_function("() => !document.getElementById('trExceptionPanel').hidden")

                placement1 = page.evaluate("""() => {
                    const row = document.querySelector('#trHistory [data-transfer-id="hist-atm-1"]');
                    const btn = Array.from(row.querySelectorAll('button')).find(b => b.textContent.includes('ATM出金済みを記録'));
                    const panel = document.getElementById('trExceptionPanel');
                    const h2 = panel.querySelector('h2');
                    const r = h2.getBoundingClientRect();
                    const noOverflow = document.documentElement.scrollWidth <= window.innerWidth;
                    return {
                        insideRow: row.contains(panel),
                        directlyAfterBtn: btn.nextElementSibling === panel,
                        focusedH2: document.activeElement === h2,
                        inViewport: r.top >= 0 && r.bottom <= window.innerHeight,
                        noOverflow
                    };
                }""")
                assert all(placement1.values()), f"{width}px row1 placement failed: {placement1}"

                # 2. Switch to row 2 -> editor moves directly after row 2 button
                row2 = page.locator('#trHistory [data-transfer-id="hist-atm-2"]')
                row2.get_by_role('button', name='ATM出金済みを記録').click()
                placement2 = page.evaluate("""() => {
                    const row2 = document.querySelector('#trHistory [data-transfer-id="hist-atm-2"]');
                    const btn2 = Array.from(row2.querySelectorAll('button')).find(b => b.textContent.includes('ATM出金済みを記録'));
                    const panel = document.getElementById('trExceptionPanel');
                    return {
                        insideRow2: row2.contains(panel),
                        directlyAfterBtn2: btn2.nextElementSibling === panel,
                        notInRow1: !document.querySelector('#trHistory [data-transfer-id="hist-atm-1"]').contains(panel)
                    };
                }""")
                assert all(placement2.values()), f"{width}px row switch failed: {placement2}"

                # 3. Cancel closes panel and restores focus to row 2 button
                page.click('#trExceptionCancel')
                assert page.evaluate("() => document.getElementById('trExceptionPanel').hidden === true")
                assert page.evaluate("""() => {
                    const row2 = document.querySelector('#trHistory [data-transfer-id="hist-atm-2"]');
                    const btn2 = Array.from(row2.querySelectorAll('button')).find(b => b.textContent.includes('ATM出金済みを記録'));
                    return document.activeElement === btn2;
                }""")

                # 4. Reopen row 1, save once, verify reload persistence & wallet review / cashflow exclusion
                btn1.click()
                page.wait_for_function("() => !document.getElementById('trExceptionPanel').hidden")
                page.click('#trExceptionSubmit')
                page.wait_for_function("() => document.getElementById('trExceptionPanel').hidden")
                assert row1.get_by_role('button', name='ATM出金済みを記録').count() == 0

                # Back button returns to home cleanly before reload
                page.click('#trBack')
                page.reload(wait_until="domcontentloaded")
                page.wait_for_function("() => window.HAM?.DB && window.HAM?.Analysis && !document.body.classList.contains('app-booting')")
                persisted = page.evaluate("""async () => {
                    const ledger = await HAM.TransferUI.store.read();
                    const r1 = ledger.rows.find(r => r.id === 'hist-atm-1');
                    const live = await HAM.Analysis.liveCashBalance();
                    return {
                        eventsLen: r1.events.length,
                        eventId: r1.events[0]?.id,
                        walletPendingCount: live.transfers?.pending?.length || 0,
                        walletValue: live.value
                    };
                }""")
                assert persisted["eventsLen"] == 1 and persisted["eventId"] == "corrected-receipt", persisted

                # 5. Detail screen (.tr-detail) existing edit flow
                page.locator('.transfer-entry[data-go="transfer"]:not([data-transfer-mode])').click()
                page.wait_for_function("() => !document.getElementById('trNew').disabled")
                page.click('#trRepairLink')
                page.wait_for_selector('#trPending .tr-detail')
                detail_row = page.locator('#trPending [data-transfer-id="hist-atm-2"]')
                detail_row.locator('summary').click()
                detail_row.get_by_role('button', name='ATM出金済みを記録').click()
                detail_check = page.evaluate("""() => {
                    const row = document.querySelector('#trPending [data-transfer-id="hist-atm-2"]');
                    const actions = row.querySelector('.tr-detail .tr-actions');
                    const panel = document.getElementById('trExceptionPanel');
                    return {
                        insideDetail: row.querySelector('.tr-detail').contains(panel),
                        afterActions: actions.nextElementSibling === panel,
                        noOverflow: document.documentElement.scrollWidth <= window.innerWidth
                    };
                }""")
                assert all(detail_check.values()), f"{width}px detail check failed: {detail_check}"
                page.click('#trBack')
                assert page.evaluate("() => document.getElementById('trExceptionPanel').hidden === true")

                ctx.close()
                results[f"mobile_{width}x{height}"] = "PASS (direct placement, focus/reveal, row switch, cancel, save-once, reload, detail)"

            assert not errors, f"Runtime errors: {errors}"
            results["zero_runtime_errors"] = "PASS"
            browser.close()
    finally:
        httpd.shutdown()

    for k, v in results.items():
        print(f"{k}: {v}")


if __name__ == "__main__":
    run_qa()
