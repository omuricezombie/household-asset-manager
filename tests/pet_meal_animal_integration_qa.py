#!/usr/bin/env python3
"""Targeted integration Playwright + real IndexedDB + SW QA for PET-MEAL-ANIMAL-INTEGRATION-R2."""
import http.server
import json
import re
import socketserver
import subprocess
import threading
from pathlib import Path
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[1]
BASE_MAIN_SHA = "a72284ed4f357b1514f773449c99c68805b14a8c"
EXPECTED_VERSION = "0.2.98-candidate.2"
EXPECTED_SW_COUNT = 351
EXPECTED_CACHE = f"household-asset-manager-v{EXPECTED_VERSION}"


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


def verify_sw_files_on_disk():
    sw_text = (REPO_ROOT / "service-worker.js").read_text(encoding="utf-8")
    assert f"const CACHE='{EXPECTED_CACHE}';" in sw_text, "Unexpected CACHE name in service-worker.js"
    m = re.search(r"const FILES=\[(.*?)\];", sw_text, re.S)
    assert m, "FILES array not found in service-worker.js"
    entries = re.findall(r"'([^']+)'", m.group(1))
    assert len(entries) == len(set(entries)), "Duplicate entries in SW FILES"
    assert len(entries) == EXPECTED_SW_COUNT, f"Expected {EXPECTED_SW_COUNT} SW entries, got {len(entries)}"
    assert "./pet-meal.css?v=0298c2" in entries, "Missing ./pet-meal.css?v=0298c2 in SW FILES"
    for e in entries:
        rel = e.split("?", 1)[0].lstrip("./")
        if rel == "":
            rel = "index.html"
        assert (REPO_ROOT / rel).is_file(), f"Missing SW file on disk: {rel}"
    return len(entries)


def verify_protected_files():
    protected_paths = [
        "pet-snack.css",
        "pet-storybook.css",
        "pet-dance.css",
        "assets/hq-baby",
        "assets/bond30",
        "receipt-ocr",
    ]
    out = subprocess.check_output(
        ["git", "diff", "--name-only", BASE_MAIN_SHA, "--", *protected_paths],
        cwd=str(REPO_ROOT),
        text=True,
    ).strip()
    assert out == "", f"Protected files modified vs {BASE_MAIN_SHA}: {out}"


def seed_pet_js(species: str, bond30: bool = True, points: int = 1200) -> str:
    return f"""async () => {{
        const DB = window.HAM.DB;
        const today = DB.ymd();
        const month = DB.currentMonth();
        const cats = ['食費','日用品','衣料費','交通費','通信・光熱費','サブスク','美容費','娯楽費','趣味費','漫画・本'];
        for (let i = 0; i < 60; i++) {{
            await DB.put('transactions', {{
                id: 'qa-meal-tx-' + i,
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
        const petId = 'qa-meal-pet-' + '{species}';
        const pet = {{
            ...window.HAM.PetGame._test.newPet('{species}'),
            id: petId,
            name: 'ごはんテスト',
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
                awards: {{ [month]: {{ petId, points: {points}, items: [{{ category: '食費', label: '食費' }}] }} }},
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
                key: 'petBondJournalV1:' + pet.id,
                value: {{ version: 1, days: 30, firstDay: '2025-01-01', lastDay: '2025-01-30', milestones: {{ '7': '2025-01-07', '30': '2025-01-30' }} }}
            }});
            await DB.put('settings', {{
                key: 'petBond30V1:' + pet.id,
                value: {{ version: 1, equipped: true }}
            }});
        }}
    }}"""


def read_pet_state(page):
    return page.evaluate("""() => {
        const ch = document.querySelector('#petAvatar .pet-character');
        const meal = ch?.querySelector('.pet-art-front .pet-care-meal');
        const food = ch?.querySelector('.pet-care-food');
        const snk = ch?.querySelector('.pet-care-snack');
        const emo = ch?.querySelector('.pet-art-emote');
        const ill = ch?.querySelector('.pet-illustration');
        const bnd = ch?.querySelector('.bond30-layer');
        const svg = meal?.querySelector('svg');
        const paths = svg ? [...svg.querySelectorAll('.pet-meal-shape path')] : [];
        return {
            action: ch?.dataset.action || '',
            phase: ch?.dataset.mealPhase || '',
            facing: ch?.dataset.facing || '',
            idle: ch?.classList.contains('pet-mood-idle') || false,
            mealSvgCount: meal ? meal.querySelectorAll('svg').length : 0,
            holeCount: svg ? svg.querySelectorAll('.pet-meal-holes circle').length : 0,
            boneUnmasked: paths.length >= 2 ? (!paths[0].hasAttribute('mask') && paths[1].getAttribute('mask') === 'url(#petMealBiteMask)') : null,
            mealDisp: meal ? getComputedStyle(meal).display : '',
            foodDisp: food ? getComputedStyle(food).display : '',
            snackDisp: snk ? getComputedStyle(snk).display : '',
            emoteDisp: emo ? getComputedStyle(emo).display : '',
            emoteContent: emo ? getComputedStyle(emo, '::before').content : '',
            illAnim: ill ? getComputedStyle(ill).animationName : '',
            bondVis: bnd ? getComputedStyle(bnd).visibility : '',
            bondHidden: bnd ? bnd.hidden : null
        };
    }""")


def main():
    sw_count = verify_sw_files_on_disk()
    verify_protected_files()
    httpd, port = start_server()
    base_url = f"http://localhost:{port}/index.html"
    report = {"sw_files_count": sw_count, "checks": {}, "errors": []}

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            ctx = browser.new_context(viewport={"width": 390, "height": 844})
            page = ctx.new_page()
            page.on("console", lambda m: report["errors"].append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: report["errors"].append(str(e)))
            page.on("requestfailed", lambda r: report["errors"].append(f"FAILED:{r.url}:{r.failure}"))
            page.on("response", lambda r: report["errors"].append(f"HTTP{r.status}:{r.url}") if r.status >= 400 else None)

            page.goto(base_url, wait_until="networkidle")
            page.wait_for_function("() => !!window.HAM?.DB && !document.body.classList.contains('app-booting')")

            # T1: Version & DB invariants
            meta = page.evaluate("""async () => {
                const db = await new Promise((res, rej) => {
                    const r = indexedDB.open(HAM.DB.DB_NAME);
                    r.onsuccess = () => res(r.result);
                    r.onerror = () => rej(r.error);
                });
                const info = {
                    appVersion: HAM.DB.APP_VERSION,
                    dbName: HAM.DB.DB_NAME,
                    dbVersion: db.version,
                    storeCount: db.objectStoreNames.length,
                    schemaVersion: HAM.DB.SCHEMA_VERSION,
                    subText: document.querySelector('.sub')?.textContent?.trim() || ''
                };
                db.close();
                return info;
            }""")
            assert meta["appVersion"] == EXPECTED_VERSION, meta
            assert meta["subText"] == f"v{EXPECTED_VERSION}", meta
            assert meta["dbName"] == "householdAssetManagerDB_v2", meta
            assert meta["dbVersion"] == 2 and meta["schemaVersion"] == 3 and meta["storeCount"] == 11, meta
            report["checks"]["T1_version_db_and_protected"] = f"PASS (sw_files={sw_count}, stores=11)"

            # Seed anonymous Lv6+ animal baby + 30-day ribbon (all meal/snack/fruit/feast unlocked)
            page.evaluate(seed_pet_js("animal", bond30=True, points=1200))
            page.reload(wait_until="networkidle")
            page.wait_for_function("() => !!window.HAM?.PetGame && !document.body.classList.contains('app-booting')")
            page.click("#petNav")
            page.wait_for_selector('#petAvatar .pet-character[data-type="animal"][data-growth="baby"]')
            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.bond30 === 'on'")

            # T2: feed (meat: offer 700ms -> bite-1..3 with bone path[0] unmasked -> happy ✦ -> idle)
            page.click('#petActions [data-pet-action="feed"]')
            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.mealPhase === 'offer'", timeout=3000)
            st_offer = read_pet_state(page)
            assert st_offer["action"] == "feed" and st_offer["phase"] == "offer", st_offer
            assert st_offer["mealSvgCount"] == 1 and st_offer["boneUnmasked"] is True, st_offer
            assert st_offer["mealDisp"] == "block" and st_offer["foodDisp"] == "none", st_offer
            assert st_offer["bondVis"] == "visible" and not st_offer["bondHidden"], st_offer

            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.mealPhase === 'bite-1'", timeout=3000)
            st_b1 = read_pet_state(page)
            assert st_b1["phase"] == "bite-1" and st_b1["holeCount"] == 1 and st_b1["boneUnmasked"] is True, st_b1

            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.mealPhase === 'bite-2'", timeout=3000)
            st_b2 = read_pet_state(page)
            assert st_b2["phase"] == "bite-2" and st_b2["holeCount"] == 2 and st_b2["boneUnmasked"] is True, st_b2

            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.mealPhase === 'bite-3'", timeout=3000)
            st_b3 = read_pet_state(page)
            assert st_b3["phase"] == "bite-3" and st_b3["holeCount"] == 3 and st_b3["boneUnmasked"] is True, st_b3

            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.mealPhase === 'happy'", timeout=3000)
            st_happy = read_pet_state(page)
            assert st_happy["phase"] == "happy" and st_happy["emoteDisp"] == "block", st_happy
            assert "✦" in st_happy["emoteContent"] and st_happy["mealSvgCount"] == 0, st_happy

            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.classList.contains('pet-mood-idle')", timeout=4000)
            st_idle = read_pet_state(page)
            assert st_idle["idle"] and st_idle["action"] == "" and st_idle["phase"] == "", st_idle
            report["checks"]["T2_feed_meat_3bites_bone_happy_idle"] = "PASS"

            # T3: snack (flower cookie: offer -> bite-1..2 -> happy ✿ + snack290-* -> idle)
            page.click('#petActions [data-pet-action="snack"]')
            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.mealPhase === 'offer'", timeout=3000)
            snk_offer = read_pet_state(page)
            assert snk_offer["action"] == "snack" and snk_offer["phase"] == "offer" and snk_offer["mealSvgCount"] == 1, snk_offer
            assert snk_offer["snackDisp"] == "none", snk_offer
            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.mealPhase === 'bite-2'", timeout=3000)
            snk_b2 = read_pet_state(page)
            assert snk_b2["phase"] == "bite-2" and snk_b2["holeCount"] == 2, snk_b2
            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.mealPhase === 'happy'", timeout=3000)
            snk_happy = read_pet_state(page)
            assert snk_happy["phase"] == "happy" and "✿" in snk_happy["emoteContent"], snk_happy
            assert "snack290-happy-hop" in snk_happy["illAnim"], snk_happy
            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.classList.contains('pet-mood-idle')", timeout=4000)
            assert read_pet_state(page)["idle"], "snack did not return to idle"
            report["checks"]["T3_snack_2bites_flower_happy_idle"] = "PASS"

            # T4: fruit (apple: offer -> 3 bites -> happy ✦ -> idle)
            page.click('#petActions [data-pet-action="fruit"]')
            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.mealPhase === 'offer'", timeout=3000)
            fr_offer = read_pet_state(page)
            assert fr_offer["action"] == "fruit" and fr_offer["phase"] == "offer" and fr_offer["mealSvgCount"] == 1, fr_offer
            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.mealPhase === 'happy'", timeout=4000)
            fr_happy = read_pet_state(page)
            assert fr_happy["phase"] == "happy" and "✦" in fr_happy["emoteContent"], fr_happy
            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.classList.contains('pet-mood-idle')", timeout=4000)
            assert read_pet_state(page)["idle"], "fruit did not return to idle"
            report["checks"]["T4_fruit_apple_3bites_happy_idle"] = "PASS"

            # T5: feast R1 on animal:baby (4-bite platter, plate retained, 1650ms happy ★, natural idle)
            page.click('#petActions [data-pet-action="feast"]')
            page.wait_for_timeout(150)
            fst = read_pet_state(page)
            assert not fst["idle"] and fst["mealDisp"] == "block" and fst["phase"] == "offer" and fst["mealSvgCount"] == 1, fst
            for b in range(1, 5):
                page.wait_for_function("(n) => document.querySelector('#petAvatar .pet-character')?.dataset.mealPhase === 'bite-' + n", arg=b, timeout=3000)
                plate_ok = page.evaluate("() => { const p = document.querySelector('#petAvatar .feast-plate'); return !!p && getComputedStyle(p).display !== 'none' && getComputedStyle(p).visibility === 'visible'; }")
                assert plate_ok, f"feast plate hidden at bite-{b}"
            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.mealPhase === 'happy'", timeout=3000)
            fst_happy = read_pet_state(page)
            assert fst_happy["phase"] == "happy" and "★" in fst_happy["emoteContent"], fst_happy
            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.classList.contains('pet-mood-idle')", timeout=4000)
            assert read_pet_state(page)["idle"], "feast did not return to idle"
            report["checks"]["T5_feast_r1_4bites_happy_idle"] = "PASS"

            # T6: 4 directions turn to front on meal start
            for dir_val in ("left", "right", "back", "front"):
                page.evaluate(f"() => {{ const ch = document.querySelector('#petAvatar .pet-character'); if (ch) ch.dataset.facing = '{dir_val}'; }}")
                page.click('#petActions [data-pet-action="feed"]')
                page.wait_for_timeout(120)
                st_dir = read_pet_state(page)
                assert st_dir["facing"] == "front" and st_dir["phase"] == "offer", (dir_val, st_dir)
                # Cancel cleanly with brush so next iteration is fast
                page.click('#petActions [data-pet-action="brush"]')
                page.wait_for_timeout(1300)
            report["checks"]["T6_4directions_turn_front"] = "PASS"

            # T7: Cancellation & rapid click (competing action, home nav, simulated visibilitychange, app-locked)
            # Re-seed so daily cap is fresh for rapid double-click affection gain check
            page.evaluate(seed_pet_js("animal", bond30=True, points=1200))
            page.reload(wait_until="networkidle")
            page.wait_for_function("() => !!window.HAM?.PetGame && !document.body.classList.contains('app-booting')")
            page.click("#petNav")
            page.wait_for_selector('#petAvatar .pet-character[data-type="animal"][data-growth="baby"]')
            before_aff = page.evaluate("async () => (await HAM.DB.get('settings', 'petGameStateV1')).value.activePet.affection")
            page.click('#petActions [data-pet-action="feed"]')
            page.click('#petActions [data-pet-action="feed"]')
            page.wait_for_timeout(120)
            assert read_pet_state(page)["phase"] == "offer"
            # Navigate to Home
            page.click('button[data-nav="home"]')
            page.wait_for_timeout(120)
            home_meal = page.evaluate("() => document.querySelector('#petVisitor .pet-character')?.dataset.mealPhase || ''")
            assert home_meal == "", home_meal
            page.click('#petNav')
            page.wait_for_timeout(120)
            assert read_pet_state(page)["phase"] == "", "mealPhase should be cleared on leaving pet screen"
            after_state = page.evaluate("async () => (await HAM.DB.get('settings', 'petGameStateV1')).value.activePet")
            assert after_state["affection"] == before_aff + 1 and after_state["daily"]["used"] == 1, f"Expected single feed gain (+1 at bonded, daily.used=1), got {before_aff} -> {after_state}"

            # Simulated visibilitychange (NOTE: synthetic document.hidden, not OS backgrounding)
            page.click('#petActions [data-pet-action="snack"]')
            page.wait_for_timeout(120)
            assert read_pet_state(page)["phase"] == "offer"
            page.evaluate("""() => {
                Object.defineProperty(document, 'hidden', { configurable: true, get: () => true });
                document.dispatchEvent(new Event('visibilitychange'));
                Object.defineProperty(document, 'hidden', { configurable: true, get: () => false });
            }""")
            page.wait_for_timeout(80)
            assert read_pet_state(page)["phase"] == "", "mealPhase not cleared on simulated visibilitychange"

            # app-locked body class
            page.click('#petActions [data-pet-action="fruit"]')
            page.wait_for_timeout(120)
            assert read_pet_state(page)["phase"] == "offer"
            page.evaluate("() => document.body.classList.add('app-locked')")
            page.wait_for_timeout(80)
            assert read_pet_state(page)["phase"] == "", "mealPhase not cleared on app-locked"
            page.evaluate("() => document.body.classList.remove('app-locked')")
            report["checks"]["T7_rapid_nav_visibility_lock_cleanup"] = "PASS"

            # T8: Real IDB persistence across reload & awards untouched
            pre_reload = page.evaluate("""async () => {
                const st = (await HAM.DB.get('settings', 'petGameStateV1')).value;
                return { affection: st.activePet.affection, awards: st.awards };
            }""")
            page.reload(wait_until="networkidle")
            page.wait_for_function("() => !!window.HAM?.PetGame && !document.body.classList.contains('app-booting')")
            post_reload = page.evaluate("""async () => {
                const st = (await HAM.DB.get('settings', 'petGameStateV1')).value;
                return { affection: st.activePet.affection, awards: st.awards };
            }""")
            assert pre_reload == post_reload, (pre_reload, post_reload)
            report["checks"]["T8_real_idb_reload_persistence"] = "PASS"

            # T9: Non-target fallback (yokai:baby)
            page.evaluate(seed_pet_js("yokai", bond30=True, points=1200))
            page.reload(wait_until="networkidle")
            page.wait_for_function("() => !!window.HAM?.PetGame && !document.body.classList.contains('app-booting')")
            page.click("#petNav")
            page.wait_for_selector('#petAvatar .pet-character[data-type="yokai"][data-growth="baby"]')
            for act in ("feed", "snack", "fruit"):
                page.click(f'#petActions [data-pet-action="{act}"]')
                page.wait_for_function("() => !document.querySelector('#petAvatar .pet-character')?.classList.contains('pet-mood-idle')", timeout=3000)
                yk = read_pet_state(page)
                assert not yk["idle"] and yk["foodDisp"] == "block" and yk["mealDisp"] in ("none", "") and yk["phase"] == "" and yk["mealSvgCount"] == 0, (act, yk)
                page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.classList.contains('pet-mood-idle')", timeout=5000)
            report["checks"]["T9_yokai_baby_fallback"] = "PASS"

            # T10: Reduced motion context
            rm_ctx = browser.new_context(viewport={"width": 390, "height": 844}, reduced_motion="reduce")
            rm_page = rm_ctx.new_page()
            rm_page.on("pageerror", lambda e: report["errors"].append(f"RM:{e}"))
            rm_page.goto(base_url, wait_until="networkidle")
            rm_page.wait_for_function("() => !!window.HAM?.PetGame && !document.body.classList.contains('app-booting')")
            rm_page.evaluate(seed_pet_js("animal", bond30=True, points=1200))
            rm_page.reload(wait_until="networkidle")
            rm_page.wait_for_function("() => !!window.HAM?.PetGame && !document.body.classList.contains('app-booting')")
            rm_page.click("#petNav")
            rm_page.wait_for_selector('#petAvatar .pet-character[data-type="animal"][data-growth="baby"]')
            rm_page.click('#petActions [data-pet-action="snack"]')
            rm_page.wait_for_timeout(150)
            rm_anim = rm_page.evaluate("() => getComputedStyle(document.querySelector('#petAvatar .pet-character')).animationName")
            assert rm_anim == "none", rm_anim
            rm_page.wait_for_timeout(2600)
            assert read_pet_state(rm_page)["idle"], "reduced-motion snack did not return to idle"
            rm_ctx.close()
            report["checks"]["T10_reduced_motion"] = "PASS"

            # T11: Service Worker install + cache count + offline reload
            sw_res = page.evaluate(f"""async () => {{
                const reg = await Promise.race([
                    navigator.serviceWorker.ready,
                    new Promise((_, rej) => setTimeout(() => rej(new Error('SW ready timeout')), 15000))
                ]);
                const keys = await caches.keys();
                const cache = await caches.open('{EXPECTED_CACHE}');
                const cachedReqs = await cache.keys();
                return {{ active: !!reg.active, keys, count: cachedReqs.length }};
            }}""")
            assert sw_res["active"] and EXPECTED_CACHE in sw_res["keys"], sw_res
            assert sw_res["count"] == EXPECTED_SW_COUNT, sw_res
            ctx.set_offline(True)
            page.reload(wait_until="domcontentloaded")
            page.wait_for_function("() => !!window.HAM?.DB && !document.body.classList.contains('app-booting')")
            offline_ver = page.evaluate("() => HAM.DB.APP_VERSION")
            assert offline_ver == EXPECTED_VERSION, offline_ver
            ctx.set_offline(False)
            report["checks"]["T11_sw_cache_and_offline_boot"] = f"PASS (cached={sw_res['count']})"

            # T12: Sleep -> Wake -> Queued meal (via Playwright clock, no reload after clock.install)
            slp_ctx = browser.new_context(viewport={"width": 390, "height": 844})
            slp_page = slp_ctx.new_page()
            slp_page.on("pageerror", lambda e: report["errors"].append(f"SLP:{e}"))
            slp_page.clock.install()
            slp_page.goto(base_url, wait_until="domcontentloaded")
            slp_page.wait_for_function("() => !!window.HAM?.PetGame && !document.body.classList.contains('app-booting')")
            slp_page.evaluate(f"async () => await HAM.PetGame.replaceStoredData({seed_pet_js('animal', bond30=True, points=1200)})")
            slp_page.click("#petNav")
            slp_page.wait_for_selector('#petAvatar .pet-character[data-type="animal"][data-growth="baby"]')
            slp_page.wait_for_function("() => HAM.PetGame._test.sleepSnapshot()?.state === 'idle'")
            rem = slp_page.evaluate("() => HAM.PetGame._test.sleepSnapshot().remaining")
            slp_page.clock.fast_forward(int(rem) + 20)
            slp_page.wait_for_function("() => HAM.PetGame._test.sleepSnapshot()?.state === 'drowsy'")
            slp_page.clock.fast_forward(3620)
            slp_page.wait_for_function("() => HAM.PetGame._test.sleepSnapshot()?.state === 'sleep'")
            slp_page.click('#petActions [data-pet-action="feed"]')
            slp_page.wait_for_function("() => HAM.PetGame._test.sleepSnapshot()?.state === 'wake'")
            slp_page.clock.fast_forward(760)
            slp_page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.mealPhase === 'offer'")
            slp_page.clock.fast_forward(3000)
            slp_page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.classList.contains('pet-mood-idle')")
            assert read_pet_state(slp_page)["phase"] == ""
            slp_ctx.close()
            report["checks"]["T12_sleep_wake_queued_meal"] = "PASS"

            browser.close()
    finally:
        httpd.shutdown()

    assert not report["errors"], f"Console/page/network errors: {report['errors']}"
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
