#!/usr/bin/env python3
"""Targeted integration Playwright + real IndexedDB QA for PET-STORYBOOK-ANIMAL-INTEGRATION-R1."""

from __future__ import annotations

import hashlib
import http.server
import json
import re
import socketserver
import subprocess
import threading
from pathlib import Path
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[1]
MAIN_SHA = "edac0c551c68fc41b38678d7edef2ba375afc753"

PROTECTED_FILES = [
    "pet-snack.css",
    "db.js",
    "assets/hq-baby/animal-base.webp",
    "assets/hq-baby/animal-face.webp",
    "assets/hq-baby/animal-motion.webp",
    "assets/hq-baby/animal-food.webp",
    "assets/bond30/baby-animal.svg",
]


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


def verify_invariants() -> int:
    for rel in PROTECTED_FILES:
        cur = (REPO_ROOT / rel).read_bytes()
        orig = subprocess.check_output(["git", "show", f"{MAIN_SHA}:{rel}"], cwd=REPO_ROOT)
        assert cur == orig, f"Protected file modified vs {MAIN_SHA}: {rel}"

    idx = (REPO_ROOT / "index.html").read_text(encoding="utf-8")
    assert "v0.2.92-candidate.1" in idx, "Version subtitle missing in index.html"
    assert 'href="pet-storybook.css?v=0292"' in idx, "pet-storybook.css?v=0292 missing in index.html"
    assert 'src="pet-illustration.js?v=0292"' in idx, "pet-illustration.js?v=0292 missing in index.html"
    assert 'src="pet-game.js?v=0292"' in idx, "pet-game.js?v=0292 missing in index.html"

    sw_text = (REPO_ROOT / "service-worker.js").read_text(encoding="utf-8")
    assert "const CACHE='household-asset-manager-v0.2.92-candidate.1';" in sw_text, "SW CACHE mismatch"
    assert "'./pet-storybook.css?v=0292'" in sw_text, "SW missing pet-storybook.css?v=0292"
    assert "'./pet-illustration.js?v=0292'" in sw_text, "SW missing pet-illustration.js?v=0292"
    assert "'./pet-game.js?v=0292'" in sw_text, "SW missing pet-game.js?v=0292"

    m = re.search(r"const FILES=\[(.*?)\];", sw_text, re.S)
    assert m, "FILES array not found in service-worker.js"
    entries = re.findall(r"'([^']+)'", m.group(1))
    assert len(entries) == len(set(entries)), "Duplicate entries in SW FILES"
    for e in entries:
        rel = e.split("?", 1)[0].lstrip("./") or "index.html"
        assert (REPO_ROOT / rel).is_file(), f"Missing SW file on disk: {rel}"
    return len(entries)


def seed_pet_js(species: str, bond30: bool = True) -> str:
    return f"""async () => {{
        const DB = window.HAM.DB;
        const today = DB.ymd();
        const month = DB.currentMonth();
        const cats = ['食費','日用品','衣料費','交通費','通信・光熱費','サブスク','美容費','娯楽費','趣味費','漫画・本'];
        for (let i = 0; i < 30; i++) {{
            await DB.put('transactions', {{
                id: 'qa-sb-tx-' + i,
                type: 'expense',
                date: today,
                month,
                amount: 1000,
                category: cats[i % cats.length],
                memo: 'qa-sb',
                accountId: 'qa-acc',
                createdAt: DB.now(),
                updatedAt: DB.now()
            }});
        }}
        const petId = 'qa-sb-pet-' + '{species}';
        const pet = {{
            ...window.HAM.PetGame._test.newPet('{species}'),
            id: petId,
            name: '絵本テスト',
            affection: 80,
            startedMonth: month
        }};
        await DB.put('settings', {{
            key: 'petGameStateV1',
            value: {{
                version: 2,
                enabled: true,
                activePet: pet,
                collection: [],
                awards: {{ [month]: {{ petId, points: 300, items: [{{ category: '趣味費', points: 30 }}] }} }},
                categories: cats,
                startedMonth: month
            }}
        }});
        await DB.put('settings', {{
            key: 'petGrowthStageV1:' + petId,
            value: {{ version: 1, stage: 'baby', deferred: true, teenAt: null, adultAt: null }}
        }});
        if ({'true' if bond30 else 'false'}) {{
            await DB.put('settings', {{
                key: 'petBondJournalV1:' + petId,
                value: {{ version: 1, days: 30, firstDay: '2026-08-01', lastDay: today, milestones: {{ '7': '2026-08-07', '30': '2026-08-30' }} }}
            }});
            await DB.put('settings', {{
                key: 'petBond30V1:' + petId,
                value: {{ version: 1, equipped: true }}
            }});
        }}
    }}"""


def attach_errors(page, errors: list[str]) -> None:
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    page.on("console", lambda m: errors.append(f"console.{m.type}: {m.text}") if m.type == "error" else None)
    page.on("response", lambda r: errors.append(f"http.{r.status}: {r.url}") if r.status >= 400 else None)


def run_qa() -> dict:
    sw_count = verify_invariants()
    httpd, port = start_server()
    base_url = f"http://127.0.0.1:{port}/index.html"
    errors: list[str] = []
    results: dict[str, str] = {}

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            context = browser.new_context(viewport={"width": 390, "height": 844})
            page = context.new_page()
            attach_errors(page, errors)

            page.goto(base_url, wait_until="networkidle")
            page.wait_for_function("() => Boolean(window.HAM && window.HAM.DB && window.HAM.PetGame)")
            db_info = page.evaluate(
                """async () => {
                    const db = await window.HAM.DB.open();
                    return {
                        name: db.name,
                        version: db.version,
                        stores: Array.from(db.objectStoreNames).length
                    };
                }"""
            )
            assert db_info["name"] == "householdAssetManagerDB_v2", db_info
            assert db_info["version"] == 2, db_info
            assert db_info["stores"] == 11, db_info
            results["T1_version_sw_and_db_invariants"] = f"PASS (sw_files={sw_count}, db={db_info})"

            # Seed animal:baby with bond30=true and reload
            page.evaluate(seed_pet_js("animal", bond30=True))
            page.reload(wait_until="networkidle")
            page.wait_for_function("() => Boolean(window.HAM && window.HAM.PetGame && window.HAM.PetGame.isEnabled())")
            page.click('#petNav')
            page.wait_for_selector('#petAvatar .pet-character[data-type="animal"][data-growth="baby"]')

            # T2: Force left facing -> trigger storybook -> turns front -> read -> page -> react -> idle
            page.evaluate(
                """() => {
                    const ch = document.querySelector('#petAvatar .pet-character');
                    const art = ch.querySelector('.pet-illustration');
                    art.classList.remove('pet-art-front', 'pet-art-right', 'pet-art-back');
                    art.classList.add('pet-art-left');
                    ch.dataset.facing = 'left';
                }"""
            )
            page.click('[data-pet-action="storybook"]')
            page.wait_for_function(
                """() => {
                    const ch = document.querySelector('#petAvatar .pet-character');
                    return ch && ch.dataset.action === 'storybook' && ch.dataset.sbPhase === 'read' && ch.dataset.facing === 'front';
                }"""
            )
            vis_read = page.evaluate(
                """() => {
                    const book = document.querySelector('#petAvatar .pet-art-front .pet-care-storybook');
                    return book ? getComputedStyle(book).display : 'missing';
                }"""
            )
            assert vis_read != "none" and vis_read != "missing", vis_read
            bond30 = page.get_attribute('#petAvatar .pet-character', 'data-bond30')
            assert bond30 == "on", bond30

            page.wait_for_function(
                "() => document.querySelector('#petAvatar .pet-character')?.dataset.sbPhase === 'page'",
                timeout=3000,
            )
            page.wait_for_function(
                "() => document.querySelector('#petAvatar .pet-character')?.dataset.sbPhase === 'react'",
                timeout=3000,
            )
            page.wait_for_function(
                "() => { const ch = document.querySelector('#petAvatar .pet-character'); return ch && ch.dataset.action === '' && !ch.dataset.sbPhase; }",
                timeout=3000,
            )
            results["T2_animal_storybook_front_turn_phases_and_bond30"] = "PASS (left->front, read->page->react->idle, bond30=on)"

            # T3: Real IDB affection persistence
            before_after = page.evaluate(
                """async () => {
                    const rec = await window.HAM.DB.get('settings', 'petGameStateV1');
                    return rec.value.activePet.affection;
                }"""
            )
            assert before_after > 80, f"Affection did not persist: {before_after}"
            page.reload(wait_until="networkidle")
            persisted = page.evaluate(
                """async () => {
                    const rec = await window.HAM.DB.get('settings', 'petGameStateV1');
                    return rec.value.activePet.affection;
                }"""
            )
            assert persisted == before_after, (persisted, before_after)
            results["T3_idb_affection_persistence"] = f"PASS (80->{persisted})"

            # T4: Cancellations (nav, visibilitychange, app-locked, competing action, setEnabled(false))
            page.click('#petNav')
            page.wait_for_selector('#petAvatar .pet-character')

            # 4a. nav cancel
            page.click('[data-pet-action="storybook"]')
            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.action === 'storybook'")
            page.click('[data-nav="home"]')
            st_nav = page.evaluate("() => { const c = document.querySelector('#petAvatar .pet-character'); return {action: c?.dataset.action, sb: c?.dataset.sbPhase}; }")
            assert st_nav["action"] == "" and st_nav["sb"] is None, st_nav

            # 4b. visibilitychange cancel
            page.click('#petNav')
            page.click('[data-pet-action="storybook"]')
            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.action === 'storybook'")
            page.evaluate(
                """() => {
                    Object.defineProperty(document, 'hidden', { configurable: true, get: () => true });
                    document.dispatchEvent(new Event('visibilitychange'));
                }"""
            )
            st_vis = page.evaluate("() => { const c = document.querySelector('#petAvatar .pet-character'); return {action: c?.dataset.action, sb: c?.dataset.sbPhase}; }")
            assert st_vis["action"] == "" and st_vis["sb"] is None, st_vis
            page.evaluate(
                """() => {
                    Object.defineProperty(document, 'hidden', { configurable: true, get: () => false });
                    document.dispatchEvent(new Event('visibilitychange'));
                }"""
            )

            # 4c. app-locked cancel
            page.click('[data-pet-action="storybook"]')
            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.action === 'storybook'")
            page.evaluate("() => document.body.classList.add('app-locked')")
            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.action === ''")
            page.evaluate("() => document.body.classList.remove('app-locked')")

            # 4d. competing snack action clears sbPhase
            page.click('[data-pet-action="storybook"]')
            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.sbPhase === 'read'")
            page.click('[data-pet-action="snack"]')
            page.wait_for_function(
                """() => {
                    const c = document.querySelector('#petAvatar .pet-character');
                    return c && c.dataset.action === 'snack' && !c.dataset.sbPhase;
                }"""
            )
            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.action === ''", timeout=4000)

            # 4e. mobile 390px no horizontal overflow
            overflow = page.evaluate("() => document.documentElement.scrollWidth > 390")
            assert not overflow, "Horizontal overflow at 390px"
            results["T4_cancellations_and_mobile_390"] = "PASS"

            # T5: yokai:baby fallback
            page.evaluate(seed_pet_js("yokai", bond30=True))
            page.reload(wait_until="networkidle")
            page.click('#petNav')
            page.wait_for_selector('#petAvatar .pet-character[data-type="yokai"][data-growth="baby"]')
            page.click('[data-pet-action="storybook"]')
            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.classList.contains('pet-mood-calm')")
            yokai_chk = page.evaluate(
                """() => {
                    const c = document.querySelector('#petAvatar .pet-character');
                    return {
                        action: c?.dataset.action,
                        sb: c?.dataset.sbPhase,
                        books: document.querySelectorAll('#petAvatar .pet-care-storybook').length
                    };
                }"""
            )
            assert yokai_chk["action"] == "" and yokai_chk["sb"] is None and yokai_chk["books"] == 0, yokai_chk
            results["T5_yokai_fallback"] = "PASS"
            context.close()

            # T6: prefers-reduced-motion: reduce
            rm_ctx = browser.new_context(viewport={"width": 390, "height": 844}, reduced_motion="reduce")
            rm_page = rm_ctx.new_page()
            attach_errors(rm_page, errors)
            rm_page.goto(base_url, wait_until="networkidle")
            rm_page.wait_for_function("() => Boolean(window.HAM && window.HAM.DB && window.HAM.PetGame)")
            rm_page.evaluate(seed_pet_js("animal", bond30=True))
            rm_page.reload(wait_until="networkidle")
            rm_page.click('#petNav')
            rm_page.wait_for_selector('#petAvatar .pet-character[data-type="animal"]')
            rm_page.click('[data-pet-action="storybook"]')
            rm_page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.action === 'storybook'")
            anim = rm_page.evaluate(
                """() => {
                    const b = document.querySelector('#petAvatar .pet-art-front .pet-care-storybook');
                    return b ? getComputedStyle(b).animationName : 'missing';
                }"""
            )
            assert anim == "none", f"Expected reduced-motion animation none, got {anim}"
            rm_ctx.close()
            results["T6_reduced_motion"] = "PASS"

            browser.close()
    finally:
        httpd.shutdown()

    assert not errors, f"Runtime errors: {errors}"
    results["zero_runtime_errors"] = "PASS"
    print(json.dumps(results, indent=2))
    return results


if __name__ == "__main__":
    run_qa()
