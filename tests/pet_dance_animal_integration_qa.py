#!/usr/bin/env python3
"""Targeted integration Playwright + real IndexedDB QA for PET-DANCE-ANIMAL-INTEGRATION-R1.

Covers:
1. Dance R1 integration (animal:baby only, 4-dir->front, step-l 900ms->step-r 900ms->hop 800ms->idle,
   bond30 ribbon, single affection increment, rapid click/sleep/home/visibility/lock/competing action/replace,
   reduced motion, yokai fallback, snack/storybook regression).
2. Growth deferral UI improvement (initial prompt above care actions vs deferred notice/reopen moved below
   care actions at room bottom, reload persistence, re-selection & advance, 360/390px mobile layout,
   all-species support, zero duplicate panels).
"""

from __future__ import annotations

import http.server
import re
import socketserver
import subprocess
import threading
from pathlib import Path
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[1]
MAIN_SHA = "ed58c91aa4de3101423d5fb4ef3825284fd612b3"

PROTECTED_FILES = [
    "pet-snack.css",
    "pet-storybook.css",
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
    assert "v0.2.98-candidate.2" in idx, "Version subtitle missing in index.html"
    assert 'href="pet-dance.css?v=0293"' in idx, "pet-dance.css?v=0293 missing in index.html"
    assert 'href="pet-game.css?v=0293"' in idx, "pet-game.css?v=0293 missing in index.html"
    assert 'src="pet-illustration.js?v=0295"' in idx, "pet-illustration.js?v=0295 missing in index.html"
    assert 'src="pet-game.js?v=0298c1"' in idx, "pet-game.js?v=0298c1 missing in index.html"

    sw_text = (REPO_ROOT / "service-worker.js").read_text(encoding="utf-8")
    assert "const CACHE='household-asset-manager-v0.2.98-candidate.2';" in sw_text, "SW CACHE mismatch"
    assert "'./pet-dance.css?v=0293'" in sw_text, "SW missing pet-dance.css?v=0293"
    assert "'./pet-game.css?v=0293'" in sw_text, "SW missing pet-game.css?v=0293"
    assert "'./pet-illustration.js?v=0295'" in sw_text, "SW missing pet-illustration.js?v=0295"
    assert "'./pet-game.js?v=0298c1'" in sw_text, "SW missing pet-game.js?v=0298c1"

    m = re.search(r"const FILES=\[(.*?)\];", sw_text, re.S)
    assert m, "FILES array not found in service-worker.js"
    entries = re.findall(r"'([^']+)'", m.group(1))
    assert len(entries) == len(set(entries)), "Duplicate entries in SW FILES"
    assert len(entries) == 351, f"Expected 351 SW entries, got {len(entries)}"
    for e in entries:
        rel = e.split("?", 1)[0].lstrip("./") or "index.html"
        assert (REPO_ROOT / rel).is_file(), f"Missing SW file on disk: {rel}"
    return len(entries)


def seed_pet_js(
    species: str,
    *,
    affection: int = 40,
    points: int = 500,
    deferred: bool = True,
    bond30: bool = True,
) -> str:
    return f"""async () => {{
        const DB = window.HAM.DB;
        const month = DB.currentMonth();
        const petId = 'qa-dance-pet-' + '{species}';
        const pet = {{
            ...window.HAM.PetGame._test.newPet('{species}'),
            id: petId,
            name: 'ダンスQA',
            affection: {affection},
            startedMonth: month
        }};
        await DB.put('settings', {{
            key: 'petGameStateV1',
            value: {{
                version: 2,
                enabled: true,
                startedMonth: month,
                activePet: pet,
                collection: [],
                awards: {{
                    [month]: {{
                        points: {points},
                        bonus: 0,
                        items: [{{ category: '趣味費', points: 30 }}],
                        petId
                    }}
                }}
            }}
        }});
        await DB.put('settings', {{
            key: 'petGrowthStageV1:' + petId,
            value: {{
                version: 1,
                stage: 'baby',
                deferred: {'true' if deferred else 'false'},
                teenAt: null,
                adultAt: null
            }}
        }});
        if ({'true' if bond30 else 'false'}) {{
            const today = DB.ymd();
            await DB.put('settings', {{
                key: 'petBondJournalV1:' + petId,
                value: {{
                    version: 1,
                    days: 30,
                    firstDay: '2026-08-01',
                    lastDay: today,
                    milestones: {{ '7': '2026-08-07', '30': '2026-08-30' }}
                }}
            }});
            await DB.put('settings', {{
                key: 'petBond30V1:' + petId,
                value: {{
                    version: 1,
                    equipped: true
                }}
            }});
        }} else {{
            await DB.del('settings', 'petBondJournalV1:' + petId);
            await DB.del('settings', 'petBond30V1:' + petId);
        }}
        await window.HAM.PetGame.replaceStoredData(async () => {{}});
    }}"""


def boot_and_open_pet(page, port: int):
    page.goto(f"http://127.0.0.1:{port}/index.html", wait_until="domcontentloaded")
    page.wait_for_function("() => window.HAM?.DB && window.HAM?.PetGame && !document.body.classList.contains('app-booting')")


def go_pet_room(page):
    page.click('#petNav')
    page.wait_for_selector('#petRoom .pet-character')


def run_qa():
    sw_count = verify_invariants()
    results = {}
    httpd, port = start_server()

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            errors: list[str] = []

            def attach_error_listeners(pg):
                pg.on("pageerror", lambda err: errors.append(f"pageerror: {err}"))
                pg.on("console", lambda msg: errors.append(f"console.error: {msg.text}") if msg.type == "error" else None)

            # Context 1: Dance integration + cancellations + IDB persistence
            ctx = browser.new_context(viewport={"width": 390, "height": 844})
            page = ctx.new_page()
            attach_error_listeners(page)
            boot_and_open_pet(page, port)

            db_info = page.evaluate(
                """async () => {
                    const dbs = indexedDB.databases ? await indexedDB.databases() : [];
                    const found = dbs.find(d => d.name === HAM.DB.DB_NAME);
                    return {name: HAM.DB.DB_NAME, version: found?.version ?? 2, schema: HAM.DB.SCHEMA_VERSION, stores: HAM.DB.STORES.length};
                }"""
            )
            assert db_info == {"name": "householdAssetManagerDB_v2", "version": 2, "schema": 3, "stores": 11}, db_info
            results["T1_version_sw_and_db_invariants"] = f"PASS (sw_files={sw_count}, db={db_info})"

            # T2: animal:baby dance phases + front turn + bond30
            page.evaluate(seed_pet_js("animal", affection=40, points=500, deferred=True, bond30=True))
            go_pet_room(page)
            page.evaluate("""() => {
                const ch = document.querySelector('#petAvatar .pet-character');
                ch.dataset.facing = 'left';
                const art = ch.querySelector('.pet-illustration');
                if (art) {
                    art.classList.remove('pet-art-front');
                    art.classList.add('pet-art-left');
                    art.dataset.artFacing = 'left';
                }
            }""")
            assert page.get_attribute("#petAvatar .pet-character", "data-bond30") == "on"
            assert page.locator("#petAvatar .bond30-layer").count() >= 1

            page.click('[data-pet-action="dance"]')
            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.action === 'dance'")
            assert page.get_attribute("#petAvatar .pet-character", "data-facing") == "front"
            assert page.get_attribute("#petAvatar .pet-character", "data-dance-phase") == "step-l"
            assert page.locator("#petAvatar .pet-art-front .pet-care-dance svg").is_visible()

            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.dancePhase === 'step-r'", timeout=2000)
            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.dancePhase === 'hop'", timeout=2000)
            page.wait_for_function("() => (document.querySelector('#petAvatar .pet-character')?.dataset.action || '') === ''", timeout=2000)
            assert page.get_attribute("#petAvatar .pet-character", "data-dance-phase") is None
            assert page.get_attribute("#petAvatar .pet-character", "data-bond30") == "on"
            results["T2_animal_dance_front_turn_phases_and_bond30"] = "PASS (left->front, step-l->step-r->hop->idle, bond30=on)"

            # T3: Single increment + rapid click + real IndexedDB persistence across reload
            aff_after_one = page.evaluate("""async () => {
                const row = await HAM.DB.get('settings', 'petGameStateV1');
                return row.value.activePet.affection;
            }""")
            assert aff_after_one == 43, f"Expected 43, got {aff_after_one}"

            # Rapid clicks during dance (below daily cap=5, 43+3->45 capped at 45)
            page.click('[data-pet-action="dance"]')
            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.action === 'dance'")
            page.wait_for_timeout(120)
            page.click('[data-pet-action="dance"]')
            page.wait_for_function("() => (document.querySelector('#petAvatar .pet-character')?.dataset.action || '') === ''", timeout=4000)
            page.reload(wait_until="domcontentloaded")
            page.wait_for_function("() => window.HAM?.DB && !document.body.classList.contains('app-booting')")
            aff_reloaded = page.evaluate("async () => (await HAM.DB.get('settings', 'petGameStateV1')).value.activePet.affection")
            assert aff_reloaded == 45, f"Expected 45 (daily cap +5 from 40), got {aff_reloaded}"
            results["T3_idb_affection_persistence_and_cap"] = "PASS (40->43->45 across reload)"

            # T4: Cancellations (home nav, visibilitychange, app-locked, competing snack/storybook) & mobile 390px
            go_pet_room(page)
            page.click('[data-pet-action="dance"]')
            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.dancePhase === 'step-l'")
            page.click('[data-go="home"]')
            page.wait_for_timeout(100)
            go_pet_room(page)
            assert (page.get_attribute("#petAvatar .pet-character", "data-action") or "") == ""
            assert page.get_attribute("#petAvatar .pet-character", "data-dance-phase") is None

            page.click('[data-pet-action="dance"]')
            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.dancePhase === 'step-l'")
            page.evaluate("""() => {
                Object.defineProperty(document, 'hidden', {configurable: true, get: () => true});
                document.dispatchEvent(new Event('visibilitychange'));
            }""")
            page.wait_for_timeout(100)
            assert (page.get_attribute("#petAvatar .pet-character", "data-action") or "") == ""
            assert page.get_attribute("#petAvatar .pet-character", "data-dance-phase") is None
            page.evaluate("() => { Object.defineProperty(document, 'hidden', {configurable: true, get: () => false}); document.dispatchEvent(new Event('visibilitychange')); }")

            page.click('[data-pet-action="dance"]')
            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.dancePhase === 'step-l'")
            page.evaluate("() => document.body.classList.add('app-locked')")
            page.wait_for_timeout(100)
            assert (page.get_attribute("#petAvatar .pet-character", "data-action") or "") == ""
            assert page.get_attribute("#petAvatar .pet-character", "data-dance-phase") is None
            page.evaluate("() => document.body.classList.remove('app-locked')")

            # Competing action (snack) interrupts dance cleanly
            page.click('[data-pet-action="dance"]')
            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.dancePhase === 'step-l'")
            page.click('[data-pet-action="snack"]')
            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.action === 'snack'")
            assert page.get_attribute("#petAvatar .pet-character", "data-dance-phase") is None
            assert page.get_attribute("#petAvatar .pet-character", "data-meal-phase") == "offer"
            page.wait_for_function("() => (document.querySelector('#petAvatar .pet-character')?.dataset.action || '') === ''", timeout=3500)

            # Storybook regression check
            page.click('[data-pet-action="storybook"]')
            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.action === 'storybook'")
            assert page.get_attribute("#petAvatar .pet-character", "data-sb-phase") == "read"
            page.wait_for_function("() => (document.querySelector('#petAvatar .pet-character')?.dataset.action || '') === ''", timeout=4500)

            overflow_390 = page.evaluate("() => document.documentElement.scrollWidth > window.innerWidth")
            assert not overflow_390, "Horizontal overflow at 390px"

            # Data replacement during active dance must clear dancePhase/timers cleanly
            page.click('[data-pet-action="dance"]')
            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.dancePhase === 'step-l'")
            page.evaluate(seed_pet_js("yokai", affection=40, points=500, deferred=True, bond30=False))
            go_pet_room(page)
            assert (page.get_attribute("#petAvatar .pet-character", "data-action") or "") == ""
            assert page.get_attribute("#petAvatar .pet-character", "data-dance-phase") is None
            results["T4_cancellations_snack_storybook_regression_390"] = "PASS (nav, hidden, app-locked, replace, snack/storybook ok, no overflow)"

            # T5: yokai:baby fallback
            page.click('[data-pet-action="dance"]')
            page.wait_for_timeout(120)
            assert (page.get_attribute("#petAvatar .pet-character", "data-action") or "") == ""
            assert page.get_attribute("#petAvatar .pet-character", "data-dance-phase") is None
            assert page.locator("#petAvatar .pet-care-dance").count() == 0
            assert "pet-mood-play" in (page.get_attribute("#petAvatar .pet-character", "class") or "")
            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.classList.contains('pet-mood-idle')", timeout=3000)
            results["T5_yokai_fallback"] = "PASS (fallback play mood, 0 .pet-care-dance)"

            ctx.close()

            # T6: Reduced motion
            ctx_rm = browser.new_context(viewport={"width": 390, "height": 844}, reduced_motion="reduce")
            page_rm = ctx_rm.new_page()
            attach_error_listeners(page_rm)
            boot_and_open_pet(page_rm, port)
            page_rm.evaluate(seed_pet_js("animal", affection=40, points=500, deferred=True, bond30=True))
            go_pet_room(page_rm)
            page_rm.click('[data-pet-action="dance"]')
            page_rm.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.action === 'dance'")
            anim_name = page_rm.evaluate("() => getComputedStyle(document.querySelector('#petAvatar .pet-illustration')).animationName")
            assert anim_name == "none", f"Expected reduced-motion animationName 'none', got {anim_name}"
            page_rm.wait_for_function("() => (document.querySelector('#petAvatar .pet-character')?.dataset.action || '') === ''", timeout=4000)
            ctx_rm.close()
            results["T6_reduced_motion"] = "PASS (animationName=none, clean idle return)"

            # T7: Growth deferral UI placement (initial vs deferred, 360px & 390px, reload, re-select, advance, yokai)
            for width in (360, 390):
                ctx_g = browser.new_context(viewport={"width": width, "height": 780})
                pg = ctx_g.new_page()
                attach_error_listeners(pg)
                boot_and_open_pet(pg, port)
                pg.evaluate(seed_pet_js("animal", affection=40, points=300, deferred=False, bond30=False))
                go_pet_room(pg)

                # Initial prompt: above #petActions, NOT .pet-growth-deferred, choices visible
                assert pg.locator("#petGrowthPanel").count() == 1
                assert "pet-growth-deferred" not in (pg.get_attribute("#petGrowthPanel", "class") or "")
                assert pg.locator("#petGrowthChoices").is_visible()
                assert not pg.locator("#petGrowthReopen").is_visible()
                pos_init = pg.evaluate("""() => {
                    const p = document.getElementById('petGrowthPanel').getBoundingClientRect();
                    const a = document.getElementById('petActions').getBoundingClientRect();
                    return {panelY: p.y, panelBottom: p.bottom, actionsY: a.y, actionsBottom: a.bottom};
                }""")
                assert pos_init["panelBottom"] <= pos_init["actionsY"] + 2, f"{width}px initial panel not above actions: {pos_init}"

                # Click hold -> deferred: moved below #petActions, has .pet-growth-deferred, reopen visible
                pg.click("#petGrowthHold")
                pg.wait_for_function("() => document.getElementById('petGrowthPanel')?.classList.contains('pet-growth-deferred')")
                assert pg.locator("#petGrowthPanel").count() == 1
                assert pg.locator("#petGrowthReopen").is_visible()
                assert not pg.locator("#petGrowthChoices").is_visible()
                pos_def = pg.evaluate("""() => {
                    const p = document.getElementById('petGrowthPanel').getBoundingClientRect();
                    const a = document.getElementById('petActions').getBoundingClientRect();
                    return {panelY: p.y, actionsBottom: a.bottom};
                }""")
                assert pos_def["panelY"] >= pos_def["actionsBottom"] - 2, f"{width}px deferred panel not below actions: {pos_def}"

                # Reload preserves deferred position and IDB value
                pg.reload(wait_until="domcontentloaded")
                pg.wait_for_function("() => window.HAM?.DB && !document.body.classList.contains('app-booting')")
                go_pet_room(pg)
                assert pg.locator("#petGrowthPanel").count() == 1
                assert "pet-growth-deferred" in (pg.get_attribute("#petGrowthPanel", "class") or "")
                assert pg.locator("#petGrowthReopen").is_visible()
                pos_reload = pg.evaluate("""() => {
                    const p = document.getElementById('petGrowthPanel').getBoundingClientRect();
                    const a = document.getElementById('petActions').getBoundingClientRect();
                    const overflow = document.documentElement.scrollWidth > window.innerWidth;
                    return {panelY: p.y, actionsBottom: a.bottom, overflow};
                }""")
                assert pos_reload["panelY"] >= pos_reload["actionsBottom"] - 2
                assert not pos_reload["overflow"], f"Horizontal overflow at {width}px"

                # Reopen & Advance to teen
                pg.click("#petGrowthReopen")
                assert pg.locator("#petGrowthChoices").is_visible()
                pg.click("#petGrowthAdvance")
                pg.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.growth === 'teen'")
                assert not pg.locator("#petGrowthPanel").is_visible()
                ctx_g.close()

            # Non-animal (yokai) deferred placement check
            ctx_y = browser.new_context(viewport={"width": 360, "height": 780})
            pg_y = ctx_y.new_page()
            attach_error_listeners(pg_y)
            boot_and_open_pet(pg_y, port)
            pg_y.evaluate(seed_pet_js("yokai", affection=40, points=300, deferred=True, bond30=False))
            go_pet_room(pg_y)
            assert "pet-growth-deferred" in (pg_y.get_attribute("#petGrowthPanel", "class") or "")
            pos_y = pg_y.evaluate("""() => ({
                panelY: document.getElementById('petGrowthPanel').getBoundingClientRect().y,
                actionsBottom: document.getElementById('petActions').getBoundingClientRect().bottom
            })""")
            assert pos_y["panelY"] >= pos_y["actionsBottom"] - 2
            ctx_y.close()

            results["T7_growth_ui_initial_vs_deferred_360_390"] = "PASS (360/390px initial above, deferred below, reload/reopen/advance, yokai)"

            assert not errors, f"Runtime errors detected: {errors}"
            results["zero_runtime_errors"] = "PASS"
            browser.close()
    finally:
        httpd.shutdown()

    for k, v in results.items():
        print(f"{k}: {v}")


if __name__ == "__main__":
    run_qa()
