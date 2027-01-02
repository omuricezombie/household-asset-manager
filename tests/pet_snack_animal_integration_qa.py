#!/usr/bin/env python3
"""Targeted integration Playwright + real IndexedDB QA for PET-SNACK-ANIMAL-INTEGRATION-R1."""
import http.server
import json
import re
import socketserver
import threading
from pathlib import Path
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[1]


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(REPO_ROOT), **kwargs)

    def log_message(self, format, *args):
        pass


def start_server():
    httpd = socketserver.TCPServer(("127.0.0.1", 0), QuietHandler)
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, port


def verify_sw_files_on_disk():
    sw_text = (REPO_ROOT / "service-worker.js").read_text(encoding="utf-8")
    m = re.search(r"const FILES=\[(.*?)\];", sw_text, re.S)
    assert m, "FILES array not found in service-worker.js"
    entries = re.findall(r"'([^']+)'", m.group(1))
    assert len(entries) == len(set(entries)), "Duplicate entries in SW FILES"
    for e in entries:
        rel = e.split("?", 1)[0].lstrip("./")
        if rel == "":
            rel = "index.html"
        assert (REPO_ROOT / rel).is_file(), f"Missing SW file on disk: {rel}"
    return len(entries)


def seed_pet_js(species: str, bond30: bool = True) -> str:
    return f"""async () => {{
        const DB = window.HAM.DB;
        const today = DB.ymd();
        const month = DB.currentMonth();
        // Anonymous transactions for Lv3+ (>=250 points via category diversity + records)
        const cats = ['食費','日用品','衣料費','交通費','通信・光熱費','サブスク','美容費','娯楽費','趣味費','漫画・本'];
        for (let i = 0; i < 30; i++) {{
            await DB.put('transactions', {{
                id: 'qa-tx-' + i,
                type: 'expense',
                date: today,
                month,
                amount: 1000,
                category: cats[i % cats.length],
                memo: 'qa',
                accountId: 'qa-acc',
                createdAt: DB.now(),
                updatedAt: DB.now()
            }});
        }}
        const petId = 'qa-pet-' + '{species}';
        const pet = {{
            ...window.HAM.PetGame._test.newPet('{species}'),
            id: petId,
            name: 'テスト相棒',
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
                awards: {{ [month]: {{ petId, points: 300, categories: ['食費'] }} }},
                categories: ['食費','日用品','衣料費','交通費','通信・光熱費','サブスク','美容費','娯楽費','趣味費','漫画・本'],
                startedMonth: month
            }}
        }});
        await DB.put('settings', {{
            key: 'petGrowthStageV1:' + petId,
            value: {{ version: 1, stage: 'baby', deferred: true, teenAt: null, adultAt: null }}
        }});
        if ({'true' if bond30 else 'false'}) {{
            await DB.put('settings', {{
                key: 'petBondJournalV1:' + pet.id,
                value: {{ version: 1, days: 30, firstDay: '2026-08-01', lastDay: today, milestones: {{ '7': '2026-08-07', '30': '2026-08-30' }} }}
            }});
            await DB.put('settings', {{
                key: 'petBond30V1:' + pet.id,
                value: {{ version: 1, equipped: true }}
            }});
        }}
    }}"""


def main():
    sw_count = verify_sw_files_on_disk()
    httpd, port = start_server()
    base_url = f"http://127.0.0.1:{port}/index.html"
    report = {"sw_files_count": sw_count, "checks": {}, "errors": []}

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            ctx = browser.new_context(viewport={"width": 980, "height": 840})
            page = ctx.new_page()
            page.on("console", lambda m: report["errors"].append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: report["errors"].append(str(e)))
            page.on("requestfailed", lambda r: report["errors"].append(f"FAILED:{r.url}:{r.failure}"))
            page.on("response", lambda r: report["errors"].append(f"HTTP{r.status}:{r.url}") if r.status >= 400 else None)

            page.goto(base_url, wait_until="networkidle")
            page.wait_for_function("() => !!window.HAM?.DB && !document.body.classList.contains('app-booting')")

            # T1: Version, DB invariants, SW cache
            meta = page.evaluate("""async () => {
                const db = await new Promise((res, rej) => {
                    const r = indexedDB.open(HAM.DB.DB_NAME);
                    r.onsuccess = () => res(r.result);
                    r.onerror = () => rej(r.error);
                });
                const dbVersion = db.version;
                db.close();
                return {
                    appVersion: HAM.DB.APP_VERSION,
                    dbName: HAM.DB.DB_NAME,
                    dbVersion,
                    schemaVersion: HAM.DB.SCHEMA_VERSION
                };
            }""")
            assert meta["appVersion"] == "0.2.99-candidate.1", meta
            assert meta["dbName"] == "householdAssetManagerDB_v2", meta
            assert meta["dbVersion"] == 2 and meta["schemaVersion"] == 3, meta
            report["checks"]["T1_version_and_db_invariants"] = f"PASS (sw_files={sw_count})"

            # Seed anonymous Lv3 animal baby + 30-day ribbon
            page.evaluate(seed_pet_js("animal", bond30=True))
            page.reload(wait_until="networkidle")
            page.wait_for_function("() => !!window.HAM?.PetGame && !document.body.classList.contains('app-booting')")
            page.click('#petNav')
            page.wait_for_selector('#petAvatar .pet-character[data-type="animal"][data-growth="baby"]')
            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.bond30 === 'on'")

            # Ensure Lv3 snack button is unlocked
            snack_btn = page.locator('#petActions [data-pet-action="snack"]')
            assert snack_btn.is_visible() and snack_btn.is_enabled(), "Snack button should be unlocked at Lv3"

            # T2: Animal baby snack (chew -> happy -> idle) vs feed
            snack_btn.click()
            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.mealPhase === 'offer'")
            st_chew = page.evaluate("""() => {
                const ch = document.querySelector('#petAvatar .pet-character');
                const snk = ch.querySelector('.pet-care-snack');
                const fd = ch.querySelector('.pet-care-food');
                const bnd = ch.querySelector('.bond30-layer');
                return {
                    action: ch.dataset.action,
                    phase: ch.dataset.mealPhase,
                    mealDisp: getComputedStyle(ch.querySelector('.pet-care-meal')).display,
                    snackDisp: getComputedStyle(snk).display,
                    foodDisp: getComputedStyle(fd).display,
                    bondVis: getComputedStyle(bnd).visibility,
                    bondHidden: bnd.hidden
                };
            }""")
            assert st_chew["action"] == "snack" and st_chew["phase"] == "offer", st_chew
            assert st_chew["snackDisp"] == "none" and st_chew["foodDisp"] == "none", st_chew
            assert st_chew["mealDisp"] == "block", st_chew
            assert st_chew["bondVis"] == "visible" and not st_chew["bondHidden"], st_chew

            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.mealPhase === 'happy'")
            st_happy = page.evaluate("""() => {
                const ch = document.querySelector('#petAvatar .pet-character');
                const snk = ch.querySelector('.pet-care-snack');
                const emo = ch.querySelector('.pet-art-emote');
                return {
                    action: ch.dataset.action,
                    phase: ch.dataset.mealPhase,
                    snackDisp: getComputedStyle(snk).display,
                    emoteDisp: getComputedStyle(emo).display
                };
            }""")
            assert st_happy["action"] == "snack" and st_happy["phase"] == "happy", st_happy
            assert st_happy["snackDisp"] == "none" and st_happy["emoteDisp"] == "block", st_happy

            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.classList.contains('pet-mood-idle')")
            st_idle = page.evaluate("""() => {
                const ch = document.querySelector('#petAvatar .pet-character');
                return { mood: ch.classList.contains('pet-mood-idle'), action: ch.dataset.action, phase: ch.dataset.mealPhase || '' };
            }""")
            assert st_idle["mood"] and st_idle["action"] == "" and st_idle["phase"] == "", st_idle

            # Feed comparison
            page.click('#petActions [data-pet-action="feed"]')
            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.mealPhase === 'offer'")
            st_feed = page.evaluate("""() => {
                const ch = document.querySelector('#petAvatar .pet-character');
                return {
                    action: ch.dataset.action,
                    foodDisp: getComputedStyle(ch.querySelector('.pet-care-food')).display,
                    snackDisp: getComputedStyle(ch.querySelector('.pet-care-snack')).display
                };
            }""")
            assert st_feed["action"] == "feed" and st_feed["foodDisp"] == "none" and st_feed["snackDisp"] == "none", st_feed
            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.classList.contains('pet-mood-idle')")
            report["checks"]["T2_animal_snack_vs_feed_and_bond30"] = "PASS"

            # T3: IndexedDB persistence (affection per bondGain, identical semantics to feed) & reload invariance
            aff = page.evaluate("async () => (await HAM.DB.get('settings', 'petGameStateV1')).value.activePet.affection")
            assert 81 <= aff <= 84, f"Expected affection gain from snack+feed (81..84), got {aff}"
            page.reload(wait_until="networkidle")
            page.wait_for_function("() => !!window.HAM?.PetGame && !document.body.classList.contains('app-booting')")
            aff_reload = page.evaluate("async () => (await HAM.DB.get('settings', 'petGameStateV1')).value.activePet.affection")
            assert aff_reload == aff, f"Reload affection mismatch: {aff_reload} != {aff}"
            report["checks"]["T3_idb_affection_persistence"] = f"PASS (80->{aff})"

            # T4: Navigation / app-locked / visibilitychange cleanup mid-snack (no stale state, no double add)
            page.click('#petNav')
            page.wait_for_selector('#petAvatar .pet-character')
            page.click('#petActions [data-pet-action="snack"]')
            page.wait_for_timeout(150)
            # Navigate to home mid-snack
            page.click('[data-nav="home"]')
            page.wait_for_timeout(100)
            page.click('#petNav')
            st_nav = page.evaluate("""() => {
                const ch = document.querySelector('#petAvatar .pet-character');
                return { mood: ch.classList.contains('pet-mood-idle'), action: ch.dataset.action, phase: ch.dataset.mealPhase || '' };
            }""")
            assert st_nav["mood"] and st_nav["action"] == "" and st_nav["phase"] == "", st_nav

            # App-locked mid-snack
            page.click('#petActions [data-pet-action="snack"]')
            page.wait_for_timeout(150)
            page.evaluate("() => document.body.classList.add('app-locked')")
            page.wait_for_timeout(80)
            page.evaluate("() => document.body.classList.remove('app-locked')")
            st_lock = page.evaluate("""() => {
                const ch = document.querySelector('#petAvatar .pet-character');
                return { mood: ch.classList.contains('pet-mood-idle'), action: ch.dataset.action, phase: ch.dataset.mealPhase || '' };
            }""")
            assert st_lock["mood"] and st_lock["action"] == "" and st_lock["phase"] == "", st_lock
            report["checks"]["T4_cleanup_nav_and_lock"] = "PASS"

            # T5: Narrow mobile viewport 390x844
            page.set_viewport_size({"width": 390, "height": 844})
            page.click('#petActions [data-pet-action="snack"]')
            page.wait_for_timeout(180)
            overflow = page.evaluate("() => document.documentElement.scrollWidth > document.documentElement.clientWidth")
            assert not overflow, "Horizontal overflow on 390px mobile"
            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.classList.contains('pet-mood-idle')")
            page.set_viewport_size({"width": 980, "height": 840})
            report["checks"]["T5_mobile_390_no_overflow"] = "PASS"

            # T6: Representative fallback (yokai baby)
            page.evaluate(seed_pet_js("yokai", bond30=False))
            page.reload(wait_until="networkidle")
            page.wait_for_function("() => !!window.HAM?.PetGame && !document.body.classList.contains('app-booting')")
            page.click('#petNav')
            page.wait_for_selector('#petAvatar .pet-character[data-type="yokai"][data-growth="baby"]')
            page.click('#petActions [data-pet-action="snack"]')
            page.wait_for_timeout(180)
            st_yokai = page.evaluate("""() => {
                const ch = document.querySelector('#petAvatar .pet-character');
                return {
                    action: ch.dataset.action,
                    foodDisp: getComputedStyle(ch.querySelector('.pet-care-food')).display,
                    snackDisp: getComputedStyle(ch.querySelector('.pet-care-snack')).display
                };
            }""")
            assert st_yokai["action"] == "" and st_yokai["foodDisp"] == "block" and st_yokai["snackDisp"] == "none", st_yokai
            page.wait_for_timeout(1750)
            report["checks"]["T6_yokai_fallback"] = "PASS"
            ctx.close()

            # T7: prefers-reduced-motion: reduce on real app
            rm_ctx = browser.new_context(viewport={"width": 980, "height": 840}, reduced_motion="reduce")
            rm_page = rm_ctx.new_page()
            rm_page.on("console", lambda m: report["errors"].append(m.text) if m.type == "error" else None)
            rm_page.on("pageerror", lambda e: report["errors"].append(str(e)))
            rm_page.goto(base_url, wait_until="networkidle")
            rm_page.wait_for_function("() => !!window.HAM?.DB && !document.body.classList.contains('app-booting')")
            rm_page.evaluate(seed_pet_js("animal", bond30=True))
            rm_page.reload(wait_until="networkidle")
            rm_page.wait_for_function("() => !!window.HAM?.PetGame && !document.body.classList.contains('app-booting')")
            rm_page.click('#petNav')
            rm_page.wait_for_selector('#petAvatar .pet-character[data-type="animal"]')
            rm_page.click('#petActions [data-pet-action="snack"]')
            rm_page.wait_for_timeout(150)
            rm_chew = rm_page.evaluate("""() => ({
                ill: getComputedStyle(document.querySelector('#petAvatar .pet-illustration')).animationName,
                img: getComputedStyle(document.querySelector('#petAvatar .pet-art-image')).animationName,
                snk: getComputedStyle(document.querySelector('#petAvatar .pet-care-snack')).display
            })""")
            assert rm_chew["ill"] == "none" and rm_chew["img"] == "none" and rm_chew["snk"] == "none", rm_chew
            rm_ctx.close()
            report["checks"]["T7_reduced_motion"] = "PASS"

            assert len(report["errors"]) == 0, report["errors"]
            report["checks"]["zero_runtime_errors"] = "PASS"
            browser.close()
    finally:
        httpd.shutdown()

    out_path = REPO_ROOT / "artifacts" / "pet_snack_integration_qa.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report["checks"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
