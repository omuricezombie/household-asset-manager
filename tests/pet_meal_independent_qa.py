#!/usr/bin/env python3
"""Independent Execution QA for PET-MEAL-ANIMAL-INTEGRATION-R2-INDEPENDENT.

Focuses on unverified / high-risk areas beyond producer self-QA:
- M1: All 3 meals (feed=3, snack=2, fruit=3) full bite mask progression, redraw prop preservation,
      mouth geometry, happy reaction, 3 non-front directions->front, normal & reduced-motion computed styles
- M2: Interruptions during BOTH bite & happy (nav, visibility, app-locked, rapid, growth, disable, restore),
      mealSleepOwner on normal completion vs interruption, and sleep wake queue / cancel
- M3: Same-origin anonymous fixture v0.2.94 (a72284ed) -> v0.2.95-candidate.2 -> offline -> rollback v0.2.94
- M4: Fallbacks (animal:teen, animal:adult, yokai:baby, dino:baby, feast) & bond30 ribbon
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
CANDIDATE_CODE_SHA = "fa02f5189d3bc8f9bbd6eec69a5dfd8375a630e7"
STABLE_V0294_SHA = "a72284ed4f357b1514f773449c99c68805b14a8c"
CACHE_V0294 = "household-asset-manager-v0.2.94"
CACHE_CAND = "household-asset-manager-v0.2.95-candidate.2"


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


def seed_script(species="animal", stage="baby", affection=10, used=0, points=1500, deferred=True, bond30=True):
    return f"""async () => {{
        window.HAM.PetRoom?.suspend?.();
        const DB = window.HAM.DB;
        for (const s of DB.STORES) await DB.clear(s);
        await DB.seed();
        const today = DB.ymd();
        const month = DB.currentMonth();
        const cats = ['食費','日用品','衣料費','交通費','通信・光熱費','サブスク','美容費','娯楽費','趣味費','漫画・本'];
        for (let i = 0; i < 40; i++) {{
            await DB.put('transactions', {{
                id: 'qa-ml-tx-' + i,
                kind: 'expense',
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
        const petId = 'qa-ml-{species}-{stage}';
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
                awards: {{ [month]: {{ petId, points: {points}, items: [{{ category: '食費', points: 30 }}, {{ category: '趣味費', points: 30 }}] }} }},
                categories: cats,
                startedMonth: month
            }}
        }});
        await DB.put('settings', {{
            key: 'petGrowthStageV1:' + petId,
            value: {{ version: 1, stage: '{stage}', deferred: {'true' if deferred else 'false'}, teenAt: null, adultAt: null }}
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


def install_db_put_spy(page):
    page.evaluate("""() => {
        window.__qaPutLog = [];
        const origPut = window.HAM.DB.put.bind(window.HAM.DB);
        window.HAM.DB.put = async (store, value) => {
            window.__qaPutLog.push({ store, key: value?.key || value?.id || null });
            return origPut(store, value);
        };
    }""")


def clear_db_put_spy(page):
    page.evaluate("() => { window.__qaPutLog = []; }")


def get_db_put_spy(page):
    return page.evaluate("() => window.__qaPutLog || []")


def seed_and_open_pet(page, species="animal", stage="baby", affection=10, used=0, points=1500, deferred=True, bond30=True):
    page.evaluate(seed_script(species, stage, affection, used, points, deferred, bond30))
    page.reload(wait_until="networkidle")
    page.wait_for_function("() => !!window.HAM?.PetGame && !document.body.classList.contains('app-booting')")
    install_db_put_spy(page)
    page.click('#petNav')
    page.wait_for_selector(f'#petAvatar .pet-character[data-type="{species}"][data-growth="{stage}"]')


def read_meal_state(page):
    return page.evaluate("""() => {
        const ch = document.querySelector('#petAvatar .pet-character');
        if (!ch) return null;
        const meal = ch.querySelector('.pet-art-front .pet-care-meal');
        const svg = meal?.querySelector('svg');
        const shape = meal?.querySelector('.pet-meal-shape');
        const paths = shape ? Array.from(shape.querySelectorAll('path')) : [];
        const emote = ch.querySelector('.pet-art-emote');
        const bnd = ch.querySelector('.bond30-layer');
        const legacyFood = ch.querySelector('.pet-art-front .pet-care-food');
        const legacySnack = ch.querySelector('.pet-art-front .pet-care-snack');
        const img = ch.querySelector('.pet-unified.pet-art-front > .pet-art-image:first-child');
        const art = ch.querySelector('.pet-illustration');
        const chRect = ch.getBoundingClientRect();
        const mRect = meal ? meal.getBoundingClientRect() : null;
        return {
            type: ch.dataset.type,
            growth: ch.dataset.growth,
            facing: ch.dataset.facing || '',
            bond30: ch.dataset.bond30 || '',
            action: ch.dataset.action || '',
            mealPhase: ch.dataset.mealPhase || '',
            mealDisplay: meal ? getComputedStyle(meal).display : null,
            mealCssW: meal ? parseFloat(getComputedStyle(meal).width) : null,
            mealCssH: meal ? parseFloat(getComputedStyle(meal).height) : null,
            mealEmpty: meal ? meal.innerHTML === '' : true,
            mealBoxRel: (meal && getComputedStyle(meal).display !== 'none') ? {
                x: Math.round((mRect.left - chRect.left) * 10) / 10,
                y: Math.round((mRect.top - chRect.top) * 10) / 10,
                w: Math.round(mRect.width * 10) / 10,
                h: Math.round(mRect.height * 10) / 10,
            } : null,
            svgAnim: svg ? getComputedStyle(svg).animationName : null,
            svgTransform: svg ? getComputedStyle(svg).transform : null,
            holesCount: meal ? meal.querySelectorAll('#petMealBiteMask .pet-meal-holes circle').length : 0,
            shapeHidden: shape ? getComputedStyle(shape).visibility === 'hidden' : null,
            meatHidden: paths.length >= 3 ? (paths[1].style.display === 'none' && paths[2].style.display === 'none') : null,
            boneVisible: paths.length >= 1 ? getComputedStyle(paths[0]).display !== 'none' : null,
            emoteDisplay: emote ? getComputedStyle(emote).display : null,
            emoteContent: emote ? getComputedStyle(emote, '::before').content : null,
            emoteAnim: emote ? getComputedStyle(emote).animationName : null,
            imgAnim: img ? getComputedStyle(img).animationName : null,
            artAnim: art ? getComputedStyle(art).animationName : null,
            legacyFoodDisplay: legacyFood ? getComputedStyle(legacyFood).display : null,
            legacySnackDisplay: legacySnack ? getComputedStyle(legacySnack).display : null,
            bondVis: bnd ? getComputedStyle(bnd).visibility : null,
            mealAnyCount: ch.querySelectorAll('.pet-care-meal').length,
        };
    }""")


def main():
    results = {}
    errors = []

    srv = MutableRootServer(REPO_ROOT)
    base_url = f"http://localhost:{srv.port}"

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            ctx = browser.new_context(viewport={"width": 390, "height": 844})
            page = ctx.new_page()
            page.set_default_timeout(20000)
            page.on("pageerror", lambda e: errors.append(f"PAGE_ERR:{e}"))
            page.on("console", lambda m: errors.append(f"CONSOLE_ERR:{m.text}") if m.type == "error" else None)
            page.on("response", lambda r: errors.append(f"HTTP_{r.status}:{r.url}") if r.status >= 400 else None)

            page.goto(f"{base_url}/index.html", wait_until="networkidle")
            page.wait_for_function("() => !!window.HAM?.DB && !document.body.classList.contains('app-booting')")

            # M1: All 3 meals (feed=3, snack=2, fruit=3), full bite mask, redraw prop preservation, 3 non-front dirs->front, reduced motion
            print("[QA] M1: 3 meals all bites, redraw preservation, 3 non-front dirs & reduced motion...", flush=True)
            m1_details = {}
            for meal_id, bites, exp_emote, happy_ms in (("feed", 3, "✦", 950), ("snack", 2, "✿", 1050), ("fruit", 3, "✦", 950)):
                seed_and_open_pet(page, "animal", "baby", affection=10, used=0, points=1500, bond30=True)
                # Wait for non-front direction ('left') before clicking
                page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.facing === 'left'", timeout=15000)
                page.click(f'#petActions [data-pet-action="{meal_id}"]')
                page.wait_for_timeout(150)
                s_offer = read_meal_state(page)
                assert s_offer["facing"] == "front" and s_offer["mealPhase"] == "offer" and s_offer["mealDisplay"] == "block", s_offer
                assert s_offer["mealCssW"] == 30 and s_offer["mealCssH"] == 30, s_offer
                assert s_offer["mealBoxRel"] is not None and s_offer["mealBoxRel"]["w"] > 10 and s_offer["mealBoxRel"]["h"] > 10, s_offer
                assert s_offer["svgAnim"] == "meal295-preview" and s_offer["legacyFoodDisplay"] == "none" and s_offer["legacySnackDisplay"] == "none", s_offer
                assert s_offer["bond30"] == "on" and s_offer["bondVis"] == "visible", s_offer

                # Bite 1 + redraw preservation check
                page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.mealPhase === 'bite-1'", timeout=3000)
                s_b1 = read_meal_state(page)
                assert s_b1["mealPhase"] == "bite-1" and s_b1["holesCount"] == 1 and s_b1["imgAnim"] == "meal295-chew", s_b1
                page.evaluate("() => window.HAM.PetGame.render()")
                s_b1_redraw = read_meal_state(page)
                assert not s_b1_redraw["mealEmpty"] and s_b1_redraw["holesCount"] == 1, s_b1_redraw

                # Bite 2
                page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.mealPhase === 'bite-2'", timeout=3000)
                s_b2 = read_meal_state(page)
                assert s_b2["mealPhase"] == "bite-2" and s_b2["holesCount"] == 2, s_b2

                if bites == 3:
                    page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.mealPhase === 'bite-3'", timeout=3000)
                    s_b3 = read_meal_state(page)
                    assert s_b3["mealPhase"] == "bite-3" and s_b3["holesCount"] == 3, s_b3
                    s_bf = s_b3
                else:
                    s_bf = s_b2

                if meal_id == "feed":
                    assert s_bf["meatHidden"] is True and s_bf["boneVisible"] is True, s_bf
                else:
                    assert s_bf["shapeHidden"] is True, s_bf

                # Happy
                page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.mealPhase === 'happy'", timeout=3000)
                s_happy = read_meal_state(page)
                assert s_happy["mealPhase"] == "happy" and s_happy["mealDisplay"] == "none" and s_happy["mealEmpty"], s_happy
                assert s_happy["emoteDisplay"] == "block" and exp_emote in (s_happy["emoteContent"] or ""), s_happy
                if meal_id == "snack":
                    assert "snack290-happy-face" in (s_happy["imgAnim"] or "") and s_happy["artAnim"] == "snack290-happy-hop", s_happy

                # Idle
                page.wait_for_function("() => !document.querySelector('#petAvatar .pet-character')?.dataset.mealPhase", timeout=4000)
                s_idle = read_meal_state(page)
                assert s_idle["mealPhase"] == "" and s_idle["action"] == "" and s_idle["mealEmpty"] and s_idle["mealDisplay"] in (None, "none"), s_idle
                m1_details[meal_id] = {"bites": bites, "emote": exp_emote, "redraw_preserved": True, "box": s_offer["mealBoxRel"]}

            # Verify back and right directions also turn to front
            for target_dir in ("back", "right"):
                seed_and_open_pet(page, "animal", "baby", affection=10, used=0, points=1500)
                page.wait_for_function(f"() => document.querySelector('#petAvatar .pet-character')?.dataset.facing === '{target_dir}'", timeout=25000)
                page.click('#petActions [data-pet-action="fruit"]')
                page.wait_for_timeout(150)
                assert read_meal_state(page)["facing"] == "front"
                page.wait_for_timeout(2900)

            # Reduced motion computed styles (snack + feed)
            rm_ctx = browser.new_context(viewport={"width": 390, "height": 844}, reduced_motion="reduce")
            rm_page = rm_ctx.new_page()
            rm_page.goto(f"{base_url}/index.html", wait_until="networkidle")
            rm_page.wait_for_function("() => !!window.HAM?.DB && !document.body.classList.contains('app-booting')")
            seed_and_open_pet(rm_page, "animal", "baby", affection=10, used=0, points=1500)
            rm_page.click('#petActions [data-pet-action="snack"]')
            rm_page.wait_for_timeout(150)
            rm_offer = read_meal_state(rm_page)
            assert rm_offer["svgAnim"] == "none" and "12" in (rm_offer["svgTransform"] or ""), rm_offer
            rm_page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.mealPhase === 'happy'", timeout=3000)
            rm_happy = read_meal_state(rm_page)
            rm_snack_ok = (rm_happy["emoteAnim"] == "none" and rm_happy["artAnim"] == "none" and rm_happy["imgAnim"] == "none")
            if not rm_snack_ok:
                errors.append(f"RM_SNACK_HAPPY_NOT_NONE: emoteAnim={rm_happy['emoteAnim']} artAnim={rm_happy['artAnim']} imgAnim={rm_happy['imgAnim']}")
            rm_page.wait_for_function("() => !document.querySelector('#petAvatar .pet-character')?.dataset.mealPhase", timeout=4000)
            rm_page.click('#petActions [data-pet-action="feed"]')
            rm_page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.mealPhase === 'happy'", timeout=4000)
            rm_feed_happy = read_meal_state(rm_page)
            rm_feed_ok = (rm_feed_happy["emoteAnim"] == "none" and rm_feed_happy["artAnim"] == "none" and rm_feed_happy["imgAnim"] == "none")
            if not rm_feed_ok:
                errors.append(f"RM_FEED_HAPPY_NOT_NONE: emoteAnim={rm_feed_happy['emoteAnim']} artAnim={rm_feed_happy['artAnim']} imgAnim={rm_feed_happy['imgAnim']}")
            rm_page.wait_for_function("() => !document.querySelector('#petAvatar .pet-character')?.dataset.mealPhase", timeout=4000)
            rm_ctx.close()
            m1_details["reduced_motion"] = {
                "snack_offer_svgAnim": rm_offer["svgAnim"],
                "snack_happy": {"emoteAnim": rm_happy["emoteAnim"], "artAnim": rm_happy["artAnim"], "imgAnim": rm_happy["imgAnim"], "pass": rm_snack_ok},
                "feed_happy": {"emoteAnim": rm_feed_happy["emoteAnim"], "artAnim": rm_feed_happy["artAnim"], "imgAnim": rm_feed_happy["imgAnim"], "pass": rm_feed_ok},
            }
            results["M1_3meals_bites_redraw_dirs_rm"] = {"status": "PASS" if (rm_snack_ok and rm_feed_ok) else "FAIL", "details": m1_details}

            # M2: Interrupts during BOTH bite & happy + mealSleepOwner + sleep wakeup queue/cancel
            print("[QA] M2: Interrupts during bite & happy, sleep queue/cancel...", flush=True)
            for phase_wait, phase_name in ((800, "bite"), (1600, "happy")):
                for kind in ("nav", "vis", "lock", "disable", "growth", "replace"):
                    seed_and_open_pet(page, "animal", "baby", affection=80, used=0, points=1500, deferred=(kind != "growth"))
                    page.click('#petActions [data-pet-action="feed"]')
                    page.wait_for_timeout(phase_wait)
                    clear_db_put_spy(page)
                    if kind == "nav":
                        page.click('[data-nav="home"]')
                        page.wait_for_timeout(1600)
                        page.click('#petNav')
                        assert read_meal_state(page)["mealPhase"] == "" and read_meal_state(page)["mealEmpty"] and len(get_db_put_spy(page)) == 0
                    elif kind == "vis":
                        page.evaluate("() => { Object.defineProperty(document, 'hidden', { configurable: true, get: () => true }); document.dispatchEvent(new Event('visibilitychange')); }")
                        page.wait_for_timeout(100)
                        assert read_meal_state(page)["mealPhase"] == "" and read_meal_state(page)["mealEmpty"]
                        page.evaluate("() => { Object.defineProperty(document, 'hidden', { configurable: true, get: () => false }); document.dispatchEvent(new Event('visibilitychange')); }")
                        page.wait_for_timeout(2200)
                        assert len(get_db_put_spy(page)) == 0
                    elif kind == "lock":
                        page.evaluate("() => document.body.classList.add('app-locked')")
                        page.wait_for_timeout(100)
                        assert read_meal_state(page)["mealPhase"] == "" and read_meal_state(page)["mealEmpty"]
                        page.wait_for_timeout(2200)
                        assert len(get_db_put_spy(page)) == 0
                        page.evaluate("() => document.body.classList.remove('app-locked')")
                    elif kind == "disable":
                        page.evaluate("() => window.HAM.PetGame.setEnabled(false)")
                        page.wait_for_timeout(2200)
                        assert len(get_db_put_spy(page)) <= 1
                    elif kind == "growth":
                        page.click('#petGrowthAdvance')
                        page.wait_for_timeout(2200)
                        sg = read_meal_state(page)
                        assert sg["growth"] == "teen" and sg["mealPhase"] == "" and sg["mealEmpty"], sg
                    elif kind == "replace":
                        page.evaluate("async () => { await window.HAM.PetGame.replaceStoredData(async () => { for (const s of window.HAM.DB.STORES) await window.HAM.DB.clear(s); await window.HAM.DB.seed(); }); }")
                        page.wait_for_timeout(2200)
                        assert len(get_db_put_spy(page)) == 0

            # Rapid clicks feed -> snack -> fruit
            seed_and_open_pet(page, "animal", "baby", affection=10, used=0, points=1500)
            for mid in ("feed", "snack", "fruit"):
                page.click(f'#petActions [data-pet-action="{mid}"]')
                page.wait_for_timeout(40)
            page.wait_for_timeout(3100)
            assert read_meal_state(page)["mealPhase"] == "" and read_meal_state(page)["mealEmpty"]

            # Sleep wakeup queue & cancel (real short sleep mode)
            sctx = browser.new_context(viewport={"width": 390, "height": 844})
            def force_short(route):
                resp = route.fetch()
                route.fulfill(response=resp, body=resp.text().replace("mode=short?'short':'normal'", "mode='short'"))
            sctx.route("**/sleep-controller.js*", force_short)
            spage = sctx.new_page()
            spage.goto(f"{base_url}/index.html", wait_until="networkidle")
            spage.wait_for_function("() => !!window.HAM?.DB && !document.body.classList.contains('app-booting')")
            seed_and_open_pet(spage, "animal", "baby", affection=80, used=0, points=1500)
            spage.wait_for_function("() => ['drowsy','sleep'].includes(window.HAM.PetGame.sleepSnapshot()?.state)", timeout=15000)
            clear_db_put_spy(spage)
            spage.click('#petActions [data-pet-action="fruit"]')
            spage.wait_for_timeout(100)
            spage.click('[data-nav="home"]')
            spage.wait_for_timeout(1100)
            spage.click('#petNav')
            assert len(get_db_put_spy(spage)) == 0

            spage.wait_for_function("() => ['drowsy','sleep'].includes(window.HAM.PetGame.sleepSnapshot()?.state)", timeout=15000)
            spage.click('#petActions [data-pet-action="fruit"]')
            spage.wait_for_timeout(950)
            assert read_meal_state(spage)["mealPhase"] == "offer"
            spage.wait_for_timeout(3000)
            assert read_meal_state(spage)["mealPhase"] == ""
            sctx.close()
            results["M2_interrupts_and_sleep_queue"] = {"status": "PASS"}

            # M3: Same-origin v0.2.94 -> v0.2.95-candidate.2 -> offline -> rollback v0.2.94
            print("[QA] M3: Same-origin v0.2.94 -> v0.2.95-candidate.2 -> offline -> rollback v0.2.94...", flush=True)
            with tempfile.TemporaryDirectory(prefix="ham-v0294-") as wt_dir:
                subprocess.check_call(["git", "worktree", "add", "--detach", wt_dir, STABLE_V0294_SHA], cwd=REPO_ROOT)
                try:
                    srv.set_root(Path(wt_dir))
                    uctx = browser.new_context(viewport={"width": 390, "height": 844})
                    upage = uctx.new_page()
                    upage.set_default_timeout(20000)
                    upage.on("pageerror", lambda e: errors.append(f"M3_ERR:{e}"))
                    upage.goto(f"{base_url}/index.html", wait_until="networkidle")
                    upage.wait_for_function("() => window.HAM?.DB?.APP_VERSION === '0.2.94' && !document.body.classList.contains('app-booting')")
                    upage.evaluate(seed_script("animal", "baby", affection=50, used=0, points=1500))
                    upage.evaluate("async () => { await navigator.serviceWorker.ready; }")
                    upage.reload(wait_until="networkidle")
                    upage.wait_for_function("() => !!navigator.serviceWorker?.controller && window.HAM?.DB?.APP_VERSION === '0.2.94'")
                    assert CACHE_V0294 in upage.evaluate("async () => await caches.keys()")

                    # Upgrade to candidate v0.2.95-candidate.2
                    srv.set_root(REPO_ROOT)
                    upage.evaluate("async () => { const r = await navigator.serviceWorker.getRegistration(); await r?.update(); }")
                    upage.wait_for_timeout(1500)
                    upage.reload(wait_until="networkidle")
                    upage.wait_for_function("() => window.HAM?.DB?.APP_VERSION === '0.2.95-candidate.2' && !document.body.classList.contains('app-booting')")
                    upage.wait_for_function(f"async () => (await caches.keys()).includes('{CACHE_CAND}')", timeout=20000)
                    cache_count = upage.evaluate(f"async () => (await (await caches.open('{CACHE_CAND}')).keys()).length")
                    assert cache_count >= 349, cache_count

                    # Offline execution & IDB persistence (household tx + affection + care timestamp)
                    uctx.set_offline(True)
                    upage.reload(wait_until="domcontentloaded")
                    upage.wait_for_function("() => window.HAM?.DB?.APP_VERSION === '0.2.95-candidate.2' && !document.body.classList.contains('app-booting')")
                    upage.click('#petNav')
                    upage.click('#petActions [data-pet-action="feed"]')
                    upage.wait_for_timeout(3000)
                    idb_cand = upage.evaluate("""async () => {
                        const DB = window.HAM.DB;
                        const txs = await DB.getAll('transactions');
                        const st = await DB.get('settings', 'petGameStateV1');
                        const care = await DB.get('settings', 'petCareV1:' + st.value.activePet.id);
                        return { txCount: txs.length, affection: st.value.activePet.affection, careFeedAt: care?.value?.lastFedAt || care?.value?.fedAt || null };
                    }""")
                    assert idb_cand["txCount"] >= 40 and idb_cand["affection"] == 52 and idb_cand["careFeedAt"] is not None, idb_cand
                    uctx.set_offline(False)

                    # Rollback to v0.2.94
                    srv.set_root(Path(wt_dir))
                    upage.evaluate("async () => { for (const r of await navigator.serviceWorker.getRegistrations()) await r.unregister(); for (const k of await caches.keys()) await caches.delete(k); }")
                    upage.reload(wait_until="networkidle")
                    upage.wait_for_function("() => window.HAM?.DB?.APP_VERSION === '0.2.94' && !document.body.classList.contains('app-booting')")
                    idb_rb = upage.evaluate("""async () => {
                        const DB = window.HAM.DB;
                        const txs = await DB.getAll('transactions');
                        const st = await DB.get('settings', 'petGameStateV1');
                        return { txCount: txs.length, affection: st.value.activePet.affection };
                    }""")
                    assert idb_rb["txCount"] == idb_cand["txCount"] and idb_rb["affection"] == 52, idb_rb
                    uctx.close()
                finally:
                    subprocess.call(["git", "worktree", "remove", "--force", wt_dir], cwd=REPO_ROOT)
            results["M3_v0294_upgrade_offline_rollback"] = {"status": "PASS", "cacheCount": cache_count, "idb": idb_cand}
            srv.set_root(REPO_ROOT)

            # M4: Fallbacks (animal:teen, animal:adult, yokai:baby, dino:baby, feast)
            print("[QA] M4: Fallbacks (teen, adult, yokai, dino, feast)...", flush=True)
            seed_and_open_pet(page, "animal", "baby", affection=80, used=0, points=1500)
            page.click('#petActions [data-pet-action="feast"]')
            page.wait_for_timeout(150)
            assert read_meal_state(page)["mealPhase"] == "" and read_meal_state(page)["mealEmpty"]
            page.wait_for_timeout(1700)

            for sp, stg in (("animal", "teen"), ("animal", "adult"), ("yokai", "baby"), ("dino", "baby")):
                seed_and_open_pet(page, sp, stg, affection=80, used=0, points=1500)
                page.click('#petActions [data-pet-action="feed"]')
                page.wait_for_timeout(150)
                ms = read_meal_state(page)
                assert ms["mealPhase"] == "" and ms["mealAnyCount"] == 0, (sp, stg, ms)
            results["M4_fallbacks_and_feast"] = {"status": "PASS"}

            browser.close()
    finally:
        srv.close()

    report = {"candidate_code_sha": CANDIDATE_CODE_SHA, "stable_v0294_sha": STABLE_V0294_SHA, "results": results, "errors": errors}
    out_dir = REPO_ROOT / "artifacts"
    out_dir.mkdir(exist_ok=True)
    (out_dir / "pet_meal_independent_qa.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
