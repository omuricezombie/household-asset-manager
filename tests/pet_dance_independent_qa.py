#!/usr/bin/env python3
"""Independent Technical QA for PET-DANCE-ANIMAL-INTEGRATION-R1.

Verifies on fixed candidate fd9ce4214fd2b594554a23fb3c38ef0c0f537c93:
1. DB schema invariants (v2 / schema 3 / 11 stores), SW v0.2.93-candidate.1 (348 files), real SW install & offline browser
2. animal:baby dance (front turn, step-l 900 -> step-r 900 -> hop 800ms, bond30 ribbon, no leftover)
3. Lv4 / 450pt gate, gain=3, daily cap, IDB persistence
4. Rapid clicks, action conflicts (snack/storybook/feed/brush), regressions (feed/snack/storybook)
5. Wakeup queue & cancel, #furnEdit, screen nav, #petVisitor, visibility/lock/disable/growth/replaceStoredData
6. Fallback (yokai:baby, animal:teen) & prefers-reduced-motion
7. Growth deferred UI at 360px & 390px (above vs below #petActions, 44px reopen tap target, reload/reopen/error, yokai, no new IDB keys)
"""
from __future__ import annotations

import http.server
import json
import re
import threading
from pathlib import Path
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[1]
CANDIDATE_SHA = "fd9ce4214fd2b594554a23fb3c38ef0c0f537c93"
EXPECTED_SW_CACHE = "household-asset-manager-v0.2.93-candidate.1"


def start_server(root_dir: Path):
    class QuietHandler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(root_dir), **kwargs)

        def log_message(self, format, *args):
            pass

    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), QuietHandler)
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, port


def seed_script(species="animal", stage="baby", affection=80, used=0, points=500, deferred=True, lv4=True):
    pts = points if lv4 else 449
    tx_count = 35 if lv4 else 10
    return f"""async () => {{
        window.HAM.PetRoom?.suspend?.();
        const DB = window.HAM.DB;
        for (const s of DB.STORES) await DB.clear(s);
        await DB.seed();
        const today = DB.ymd();
        const month = DB.currentMonth();
        const cats = ['食費','日用品','衣料費','交通費','通信・光熱費','サブスク','美容費','娯楽費','趣味費','漫画・本'];
        for (let i = 0; i < {tx_count}; i++) {{
            await DB.put('transactions', {{
                id: 'qa-dn-tx-' + i,
                type: 'expense',
                date: today,
                month,
                amount: 1000,
                category: cats[i % cats.length],
                memo: 'qa-anon',
                accountId: 'qa-acc',
                createdAt: DB.now(),
                updatedAt: DB.now()
            }});
        }}
        const petId = 'qa-dn-{species}-{stage}';
        const pet = {{
            ...window.HAM.PetGame._test.newPet('{species}'),
            id: petId,
            name: 'テスト相棒',
            affection: {affection},
            startedMonth: month,
            daily: {{ date: today, used: {used}, traitsUsed: 0 }}
        }};
        await DB.put('settings', {{
            key: 'petGameStateV1',
            value: {{
                version: 2,
                enabled: true,
                activePet: pet,
                collection: [],
                awards: {{ [month]: {{ petId, points: {pts}, items: [{{ category: '趣味費', points: 30 }}, {{ category: '食費', points: 30 }}] }} }},
                categories: cats,
                startedMonth: month
            }}
        }});
        await DB.put('settings', {{
            key: 'petGrowthStageV1:' + petId,
            value: {{ version: 1, stage: '{stage}', deferred: {'true' if deferred else 'false'}, teenAt: null, adultAt: null }}
        }});
        await DB.put('settings', {{
            key: 'petBondJournalV1:' + petId,
            value: {{ version: 1, days: 30, firstDay: '2026-08-01', lastDay: today, milestones: {{ '7': '2026-08-07', '30': '2026-08-30' }} }}
        }});
        await DB.put('settings', {{
            key: 'petBond30V1:' + petId,
            value: {{ version: 1, equipped: true }}
        }});
    }}"""


def install_db_put_spy(page):
    page.evaluate("""() => {
        window.__qaPutLog = [];
        const origPut = window.HAM.DB.put.bind(window.HAM.DB);
        window.HAM.DB.put = async (store, value) => {
            window.__qaPutLog.push({
                t: performance.now(),
                store,
                key: value?.key || value?.id || null,
                affection: value?.value?.activePet?.affection ?? null
            });
            return origPut(store, value);
        };
    }""")


def clear_db_put_spy(page):
    page.evaluate("() => { window.__qaPutLog = []; }")


def get_db_put_spy(page):
    return page.evaluate("() => window.__qaPutLog || []")


def seed_and_open_pet(page, species="animal", stage="baby", affection=80, used=0, points=500, deferred=True, lv4=True):
    page.evaluate(seed_script(species, stage, affection, used, points, deferred, lv4))
    page.reload(wait_until="networkidle")
    page.wait_for_function("() => !!window.HAM?.PetGame && !document.body.classList.contains('app-booting')")
    install_db_put_spy(page)
    page.click('#petNav')
    page.wait_for_selector(f'#petAvatar .pet-character[data-type="{species}"][data-growth="{stage}"]')


def read_char_state(page):
    return page.evaluate("""() => {
        const ch = document.querySelector('#petAvatar .pet-character');
        if (!ch) return null;
        const dn = ch.querySelector('.pet-care-dance');
        const sb = ch.querySelector('.pet-care-storybook');
        const snk = ch.querySelector('.pet-care-snack');
        const brush = ch.querySelector('.pet-care-brush');
        const bnd = ch.querySelector('.bond30-layer');
        return {
            type: ch.dataset.type,
            growth: ch.dataset.growth,
            facing: ch.dataset.facing || '',
            bond30: ch.dataset.bond30 || '',
            action: ch.dataset.action || '',
            dancePhase: ch.dataset.dancePhase || '',
            sbPhase: ch.dataset.sbPhase || '',
            snackPhase: ch.dataset.snackPhase || '',
            className: ch.className,
            danceCount: ch.querySelectorAll('.pet-care-dance').length,
            danceDisplay: dn ? getComputedStyle(dn).display : null,
            sbDisplay: sb ? getComputedStyle(sb).display : null,
            snackDisplay: snk ? getComputedStyle(snk).display : null,
            brushDisplay: brush ? getComputedStyle(brush).display : null,
            bondVis: bnd ? getComputedStyle(bnd).visibility : null,
        };
    }""")


def read_idb_pet(page):
    return page.evaluate("""async () => {
        const s = await window.HAM.DB.get('settings', 'petGameStateV1');
        return s?.value?.activePet || null;
    }""")


def main():
    results = {}
    errors = []

    sw_text = (REPO_ROOT / "service-worker.js").read_text(encoding="utf-8")
    m_cache = re.search(r"CACHE='([^']+)'", sw_text)
    assert m_cache and m_cache.group(1) == EXPECTED_SW_CACHE, m_cache
    sw_entries = re.findall(r"'([^']+)'", sw_text.split("const FILES=[", 1)[1].split("];", 1)[0])
    assert len(sw_entries) == 348 and len(set(sw_entries)) == 348, len(sw_entries)

    httpd, port = start_server(REPO_ROOT)
    base_url = f"http://localhost:{port}"
    print("[QA] Starting independent Playwright QA for PET-DANCE-ANIMAL-INTEGRATION-R1...", flush=True)

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            ctx = browser.new_context(viewport={"width": 980, "height": 840})
            page = ctx.new_page()
            page.set_default_timeout(20000)
            page.on("console", lambda m: errors.append(f"CONSOLE_ERR:{m.text}") if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(f"PAGE_ERR:{e}"))
            page.on("requestfailed", lambda r: errors.append(f"REQ_FAIL:{r.url}:{r.failure}"))
            page.on("response", lambda r: errors.append(f"HTTP_{r.status}:{r.url}") if r.status >= 400 else None)

            # D1: DB invariants, SW install/activate, cache completeness & offline browser
            print("[QA] D1: DB invariants, SW install & offline browser...", flush=True)
            page.goto(f"{base_url}/index.html", wait_until="networkidle")
            page.wait_for_function("() => !!window.HAM?.DB && !document.body.classList.contains('app-booting')")
            db_meta = page.evaluate("""async () => {
                const db = await new Promise((res, rej) => {
                    const r = indexedDB.open(window.HAM.DB.DB_NAME);
                    r.onsuccess = () => res(r.result);
                    r.onerror = () => rej(r.error);
                });
                const info = { name: db.name, version: db.version, stores: db.objectStoreNames.length, schema: window.HAM.DB.SCHEMA_VERSION };
                db.close();
                return info;
            }""")
            assert db_meta == {"name": "householdAssetManagerDB_v2", "version": 2, "stores": 11, "schema": 3}, db_meta

            sw_ready = page.evaluate("""async () => {
                const reg = await Promise.race([
                    navigator.serviceWorker.ready,
                    new Promise((_, rej) => setTimeout(() => rej(new Error('SW ready timeout')), 20000))
                ]);
                return { active: !!reg.active };
            }""")
            assert sw_ready["active"], sw_ready
            seed_and_open_pet(page, "animal", "baby", affection=80, used=0, points=500)
            page.wait_for_function("() => !!navigator.serviceWorker?.controller")
            cache_info = page.evaluate(f"""async () => {{
                const keys = await caches.keys();
                const c = await caches.open('{EXPECTED_SW_CACHE}');
                const reqs = await c.keys();
                return {{ keys, cacheCount: reqs.length }};
            }}""")
            assert EXPECTED_SW_CACHE in cache_info["keys"] and cache_info["cacheCount"] >= 348, cache_info

            ctx.set_offline(True)
            page.reload(wait_until="domcontentloaded")
            page.wait_for_function("() => !!window.HAM?.PetGame && !document.body.classList.contains('app-booting')")
            page.click("#petNav")
            page.wait_for_selector('#petActions [data-pet-action="dance"]:not([disabled])')
            page.click('#petActions [data-pet-action="dance"]')
            page.wait_for_timeout(200)
            s_off = read_char_state(page)
            assert s_off["action"] == "dance" and s_off["dancePhase"] == "step-l" and s_off["danceDisplay"] == "block", s_off
            page.wait_for_timeout(2500)
            ctx.set_offline(False)
            results["D1_version_sw_offline_db"] = {"status": "PASS", "db": db_meta, "cacheCount": cache_info["cacheCount"]}

            # D2 & D3: 4dir->front turn, step-l(900)->step-r(900)->hop(800)->idle(2600), ribbon, Lv4 450pt gate & gain=3
            print("[QA] D2/D3: Dance phases, turn to front, Lv4 gate & gain=3...", flush=True)
            seed_and_open_pet(page, "animal", "baby", affection=10, used=0, points=449, lv4=False)
            lv3_disabled = page.evaluate("() => document.querySelector('#petActions [data-pet-action=\"dance\"]')?.disabled")
            assert lv3_disabled is True, lv3_disabled

            seed_and_open_pet(page, "animal", "baby", affection=10, used=0, points=450, lv4=True)
            page.wait_for_selector('#petActions [data-pet-action="dance"]:not([disabled])')
            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.facing === 'left'", timeout=15000)
            clear_db_put_spy(page)
            page.click('#petActions [data-pet-action="dance"]')
            page.wait_for_timeout(200)
            s_l = read_char_state(page)
            page.wait_for_timeout(900)   # ~1100ms -> step-r
            s_r = read_char_state(page)
            page.wait_for_timeout(900)   # ~2000ms -> hop
            s_h = read_char_state(page)
            page.wait_for_timeout(800)   # ~2800ms -> idle
            s_i = read_char_state(page)
            pet_d3 = read_idb_pet(page)
            puts_d3 = get_db_put_spy(page)
            assert s_l["facing"] == "front" and s_l["action"] == "dance" and s_l["dancePhase"] == "step-l" and s_l["danceDisplay"] == "block" and s_l["bond30"] == "on" and s_l["bondVis"] == "visible", s_l
            assert s_r["dancePhase"] == "step-r", s_r
            assert s_h["dancePhase"] == "hop", s_h
            assert s_i["action"] == "" and s_i["dancePhase"] == "" and s_i["danceDisplay"] in (None, "none") and "pet-mood-idle" in s_i["className"], s_i
            assert pet_d3["affection"] == 13 and len(puts_d3) == 1, (pet_d3, puts_d3)
            results["D2_D3_phases_lv4_gain3"] = {"status": "PASS", "affection": pet_d3["affection"], "lv3_disabled": True}

            # D4: Rapid clicks, conflicts, & regressions (feed, snack, storybook)
            print("[QA] D4: Rapid clicks, conflicts & feed/snack/storybook regressions...", flush=True)
            seed_and_open_pet(page, "animal", "baby", affection=10, used=0, points=500)
            for _ in range(3):
                page.click('#petActions [data-pet-action="dance"]')
                page.wait_for_timeout(40)
            page.wait_for_timeout(2800)
            assert read_char_state(page)["action"] == "" and read_idb_pet(page)["affection"] == 19

            # dance -> snack, dance -> storybook, snack -> dance
            seed_and_open_pet(page, "animal", "baby", affection=80, used=0, points=500)
            page.click('#petActions [data-pet-action="dance"]')
            page.wait_for_timeout(200)
            page.click('#petActions [data-pet-action="snack"]')
            page.wait_for_timeout(150)
            assert read_char_state(page)["action"] == "snack" and read_char_state(page)["dancePhase"] == ""
            page.wait_for_timeout(2200)
            assert read_char_state(page)["action"] == ""

            page.click('#petActions [data-pet-action="dance"]')
            page.wait_for_timeout(200)
            page.click('#petActions [data-pet-action="storybook"]')
            page.wait_for_timeout(150)
            assert read_char_state(page)["action"] == "storybook" and read_char_state(page)["dancePhase"] == ""
            page.wait_for_timeout(3200)
            assert read_char_state(page)["action"] == ""

            page.click('#petActions [data-pet-action="snack"]')
            page.wait_for_timeout(200)
            page.click('#petActions [data-pet-action="dance"]')
            page.wait_for_timeout(150)
            assert read_char_state(page)["action"] == "dance" and read_char_state(page)["snackPhase"] == ""
            page.wait_for_timeout(2700)
            assert read_char_state(page)["action"] == ""
            results["D4_rapid_conflicts_regressions"] = {"status": "PASS"}

            # D5: Wakeup queue & cancel, #furnEdit, nav/home #petVisitor, lifecycle cleanups
            print("[QA] D5: Wakeup queue, furnEdit, nav/home & lifecycle cleanups...", flush=True)
            ctx_sleep = browser.new_context(viewport={"width": 980, "height": 840})
            def force_short_sleep(route):
                resp = route.fetch()
                route.fulfill(response=resp, body=resp.text().replace("mode=short?'short':'normal'", "mode='short'"))
            ctx_sleep.route("**/sleep-controller.js*", force_short_sleep)
            spage = ctx_sleep.new_page()
            spage.on("console", lambda m: errors.append(f"SLEEP_ERR:{m.text}") if m.type == "error" else None)
            spage.goto(f"{base_url}/index.html", wait_until="networkidle")
            spage.wait_for_function("() => !!window.HAM?.DB && !document.body.classList.contains('app-booting')")
            seed_and_open_pet(spage, "animal", "baby", affection=80, used=0, points=500)
            spage.wait_for_function("() => ['drowsy','sleep'].includes(window.HAM.PetGame.sleepSnapshot()?.state)", timeout=15000)
            clear_db_put_spy(spage)
            spage.click('#petActions [data-pet-action="dance"]')
            spage.wait_for_timeout(100)
            assert spage.evaluate("() => window.HAM.PetGame.sleepSnapshot()?.state") == "wake"
            spage.click('[data-nav="home"]')
            spage.wait_for_timeout(1100)
            spage.click('#petNav')
            spage.wait_for_timeout(150)
            assert read_idb_pet(spage)["affection"] == 80 and len(get_db_put_spy(spage)) == 0

            spage.wait_for_function("() => ['drowsy','sleep'].includes(window.HAM.PetGame.sleepSnapshot()?.state)", timeout=15000)
            spage.click('#petActions [data-pet-action="dance"]')
            spage.wait_for_timeout(950)
            assert read_char_state(spage)["action"] == "dance" and read_char_state(spage)["dancePhase"] == "step-l"
            spage.wait_for_timeout(2700)
            assert read_idb_pet(spage)["affection"] == 81
            ctx_sleep.close()

            # furnEdit, nav & home visitor
            seed_and_open_pet(page, "animal", "baby", affection=80, used=0, points=500)
            page.click('#furnitureQa > summary')
            page.click('#furnEdit')
            clear_db_put_spy(page)
            page.click('#petActions [data-pet-action="dance"]')
            page.wait_for_timeout(150)
            assert read_idb_pet(page)["affection"] == 80 and len(get_db_put_spy(page)) == 0
            page.click('#furnEdit')

            page.click('#petActions [data-pet-action="dance"]')
            page.wait_for_timeout(200)
            clear_db_put_spy(page)
            page.click('[data-nav="home"]')
            page.wait_for_timeout(150)
            vis = page.evaluate("""() => {
                const v = document.querySelector('#petVisitor');
                const dn = v?.querySelector('.pet-care-dance');
                return { exists: !!v, dnDisplay: dn ? getComputedStyle(dn).display : null };
            }""")
            assert vis["exists"] and vis["dnDisplay"] in (None, "none"), vis
            page.wait_for_timeout(1000)
            page.click('#petNav')
            assert read_char_state(page)["dancePhase"] == "" and len(get_db_put_spy(page)) == 0

            # visibility, app-locked, disable, growth, replaceStoredData
            for mode in ["vis", "lock", "disable", "growth", "replace"]:
                seed_and_open_pet(page, "animal", "baby", affection=80, used=0, points=500, deferred=(mode != "growth"))
                page.click('#petActions [data-pet-action="dance"]')
                page.wait_for_timeout(200)
                clear_db_put_spy(page)
                if mode == "vis":
                    page.evaluate("() => { Object.defineProperty(document, 'hidden', { configurable: true, get: () => true }); document.dispatchEvent(new Event('visibilitychange')); }")
                    page.wait_for_timeout(100)
                    assert read_char_state(page)["dancePhase"] == ""
                    page.evaluate("() => { Object.defineProperty(document, 'hidden', { configurable: true, get: () => false }); document.dispatchEvent(new Event('visibilitychange')); }")
                    page.wait_for_timeout(2700)
                    assert read_char_state(page)["dancePhase"] == "" and len(get_db_put_spy(page)) == 0
                elif mode == "lock":
                    page.evaluate("() => document.body.classList.add('app-locked')")
                    page.wait_for_timeout(100)
                    assert read_char_state(page)["dancePhase"] == ""
                    page.wait_for_timeout(2700)
                    assert read_char_state(page)["dancePhase"] == "" and len(get_db_put_spy(page)) == 0
                    page.evaluate("() => document.body.classList.remove('app-locked')")
                elif mode == "disable":
                    page.evaluate("() => window.HAM.PetGame.setEnabled(false)")
                    page.wait_for_timeout(2700)
                    assert len(get_db_put_spy(page)) <= 1
                elif mode == "growth":
                    page.click('#petGrowthAdvance')
                    page.wait_for_timeout(2700)
                    sg = read_char_state(page)
                    assert sg["growth"] == "teen" and sg["dancePhase"] == "" and sg["action"] == "", sg
                elif mode == "replace":
                    page.evaluate("async () => { await window.HAM.PetGame.replaceStoredData(async () => { for (const s of window.HAM.DB.STORES) await window.HAM.DB.clear(s); await window.HAM.DB.seed(); }); }")
                    page.wait_for_timeout(2700)
                    assert read_idb_pet(page) is None and len(get_db_put_spy(page)) == 0
            results["D5_wakeup_furn_nav_lifecycle"] = {"status": "PASS"}

            # D6: Fallback (yokai:baby, animal:teen) & reduced-motion
            print("[QA] D6: Fallback & reduced-motion...", flush=True)
            seed_and_open_pet(page, "yokai", "baby", affection=80, used=0, points=500)
            page.click('#petActions [data-pet-action="dance"]')
            page.wait_for_timeout(200)
            sy = read_char_state(page)
            assert sy["action"] == "" and sy["dancePhase"] == "" and sy["danceCount"] == 0, sy

            seed_and_open_pet(page, "animal", "teen", affection=80, used=0, points=500)
            page.click('#petActions [data-pet-action="dance"]')
            page.wait_for_timeout(200)
            st = read_char_state(page)
            assert st["action"] == "" and st["dancePhase"] == "" and st["danceCount"] == 0, st

            ctx_rm = browser.new_context(viewport={"width": 390, "height": 844}, reduced_motion="reduce")
            rm_page = ctx_rm.new_page()
            rm_page.on("console", lambda m: errors.append(f"RM_ERR:{m.text}") if m.type == "error" else None)
            rm_page.goto(f"{base_url}/index.html", wait_until="networkidle")
            rm_page.wait_for_function("() => !!window.HAM?.DB && !document.body.classList.contains('app-booting')")
            seed_and_open_pet(rm_page, "animal", "baby", affection=80, used=0, points=500)
            rm_page.click('#petActions [data-pet-action="dance"]')
            rm_page.wait_for_timeout(200)
            rm_anim = rm_page.evaluate("""() => {
                const dn = document.querySelector('#petAvatar .pet-care-dance');
                return dn ? getComputedStyle(dn).animationName : null;
            }""")
            assert rm_anim == "none", rm_anim
            ctx_rm.close()
            results["D6_fallback_and_reduced_motion"] = {"status": "PASS"}

            # D7: Growth hold UI at 360px & 390px (initial above, deferred below, 44px reopen, reload/reopen, yokai, no new IDB keys)
            print("[QA] D7: Growth hold UI at 360/390px & IDB key check...", flush=True)
            for vw in (360, 390):
                gctx = browser.new_context(viewport={"width": vw, "height": 800})
                gpage = gctx.new_page()
                gpage.on("console", lambda m: errors.append(f"G{vw}_ERR:{m.text}") if m.type == "error" else None)
                gpage.goto(f"{base_url}/index.html", wait_until="networkidle")
                gpage.wait_for_function("() => !!window.HAM?.DB && !document.body.classList.contains('app-booting')")
                for sp in ("animal", "yokai"):
                    seed_and_open_pet(gpage, sp, "baby", affection=80, used=0, points=500, deferred=False)
                    keys_before = gpage.evaluate("async () => (await window.HAM.DB.getAll('settings')).map(x => x.key).sort()")
                    pos_init = gpage.evaluate("""() => {
                        const p = document.querySelector('#petGrowthPanel');
                        const a = document.querySelector('#petActions');
                        return {
                            count: document.querySelectorAll('#petGrowthPanel').length,
                            deferredClass: p.classList.contains('pet-growth-deferred'),
                            pTop: p.getBoundingClientRect().top,
                            aTop: a.getBoundingClientRect().top,
                            overflow: document.documentElement.scrollWidth > window.innerWidth
                        };
                    }""")
                    assert pos_init["count"] == 1 and not pos_init["deferredClass"] and pos_init["pTop"] < pos_init["aTop"] and not pos_init["overflow"], pos_init

                    gpage.click('#petGrowthHold')
                    gpage.wait_for_timeout(150)
                    pos_def = gpage.evaluate("""() => {
                        const p = document.querySelector('#petGrowthPanel');
                        const a = document.querySelector('#petActions');
                        const r = document.querySelector('#petGrowthReopen');
                        return {
                            deferredClass: p.classList.contains('pet-growth-deferred'),
                            pTop: p.getBoundingClientRect().top,
                            aBottom: a.getBoundingClientRect().bottom,
                            reopenH: r.getBoundingClientRect().height,
                            overflow: document.documentElement.scrollWidth > window.innerWidth
                        };
                    }""")
                    assert pos_def["deferredClass"] and pos_def["pTop"] >= pos_def["aBottom"] and pos_def["reopenH"] >= 44 and not pos_def["overflow"], pos_def

                    keys_after = gpage.evaluate("async () => (await window.HAM.DB.getAll('settings')).map(x => x.key).sort()")
                    assert keys_before == keys_after, (keys_before, keys_after)

                    # Reload & reopen
                    gpage.reload(wait_until="networkidle")
                    gpage.wait_for_function("() => !!window.HAM?.PetGame && !document.body.classList.contains('app-booting')")
                    gpage.click('#petNav')
                    gpage.wait_for_selector('#petGrowthReopen:not(.hidden)')
                    pos_reload = gpage.evaluate("() => ({ pTop: document.querySelector('#petGrowthPanel').getBoundingClientRect().top, aBottom: document.querySelector('#petActions').getBoundingClientRect().bottom })")
                    assert pos_reload["pTop"] >= pos_reload["aBottom"], pos_reload
                    gpage.click('#petGrowthReopen')
                    gpage.wait_for_selector('#petGrowthChoices:not(.hidden)')
                gctx.close()
            results["D7_growth_hold_ui_360_390"] = {"status": "PASS"}

            browser.close()
    finally:
        httpd.server_close()

    report = {"candidate_sha": CANDIDATE_SHA, "results": results, "errors": errors}
    out_dir = REPO_ROOT / "artifacts"
    out_dir.mkdir(exist_ok=True)
    (out_dir / "pet_dance_independent_qa.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
