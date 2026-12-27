#!/usr/bin/env python3
"""Independent Technical QA for PET-STORYBOOK-ANIMAL-INTEGRATION-R1.

Verifies:
1. Reproducible Cloudflare qa-publish packager against fixed candidate SHA 4c96d75b...
2. SW 347 URLs vs 343 allowlisted runtime files normalization & manifest/icon consistency
3. Anonymous qa-fixture.html seeding & existing-data overwrite refusal
4. Real Service Worker install/activate, cache completeness, and offline browser operation
5. Risk-focused Playwright + real IndexedDB checks for animal:baby storybook R2 integration
"""
from __future__ import annotations

import http.server
import json
import os
import re
import socketserver
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[1]
CANDIDATE_SHA = "4c96d75b6060f763f5fd2f0bb73084b38834e38b"
EXPECTED_SW_CACHE = "household-asset-manager-v0.2.92-candidate.1"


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


def verify_package_and_sw(pkg_dir: Path) -> dict:
    cmd = [
        sys.executable,
        str(REPO_ROOT / "scripts" / "build_qa_publish.py"),
        "--out",
        str(pkg_dir),
        "--candidate-sha",
        CANDIDATE_SHA,
    ]
    out = subprocess.check_output(cmd, cwd=REPO_ROOT, text=True)
    summary = json.loads(out)
    assert summary["candidate_head"] == CANDIDATE_SHA, summary
    assert summary["runtime_file_count"] == 343, summary
    assert summary["total_packaged_files"] == 344, summary
    assert summary["total_bytes"] == 75216099, summary
    assert summary["under_25mib_limit"] is True, summary
    assert summary["all_runtime_sha256_verified"] is True, summary

    sw_text = (pkg_dir / "service-worker.js").read_text(encoding="utf-8")
    m_cache = re.search(r"CACHE='([^']+)'", sw_text)
    assert m_cache and m_cache.group(1) == EXPECTED_SW_CACHE, m_cache
    sw_entries = re.findall(r"'([^']+)'", sw_text.split("const FILES=[", 1)[1].split("];", 1)[0])
    assert len(sw_entries) == 347 and len(set(sw_entries)) == 347, len(sw_entries)

    sw_norm = set()
    for e in sw_entries:
        p = e.split("?", 1)[0].lstrip("./")
        if p == "":
            p = "index.html"
        sw_norm.add(p)

    allow = json.loads((REPO_ROOT / "scripts" / "qa_publish_allowlist.json").read_text(encoding="utf-8"))
    rt = set(allow["runtime_files"])
    assert len(rt) == 343, len(rt)
    assert sw_norm - rt == set(), f"SW paths missing from allowlist: {sw_norm - rt}"
    assert rt - sw_norm == {"service-worker.js"}, f"Unexpected allowlist diff: {rt - sw_norm}"

    manifest = json.loads((pkg_dir / "manifest.webmanifest").read_text(encoding="utf-8"))
    for ic in manifest["icons"]:
        assert (pkg_dir / ic["src"]).is_file(), f"Missing icon: {ic['src']}"

    return {
        "status": "PASS",
        "runtime_file_count": summary["runtime_file_count"],
        "total_packaged_files": summary["total_packaged_files"],
        "total_bytes": summary["total_bytes"],
        "sw_urls": len(sw_entries),
        "sw_normalized_unique": len(sw_norm),
    }


def seed_script(species="animal", stage="baby", affection=80, used=0, cushion=False, deferred=True):
    return f"""async () => {{
        window.HAM.PetRoom?.suspend?.();
        const DB = window.HAM.DB;
        for (const s of DB.STORES) await DB.clear(s);
        await DB.seed();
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
                memo: 'qa-anon',
                accountId: 'qa-acc',
                createdAt: DB.now(),
                updatedAt: DB.now()
            }});
        }}
        const petId = 'qa-sb-{species}-{stage}';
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
                awards: {{ [month]: {{ petId, points: 300, items: [{{ category: '趣味費', points: 30 }}] }} }},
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
        if ({'true' if cushion else 'false'}) {{
            await DB.put('settings', {{
                key: 'petRoomRewardsV1',
                value: {{
                    version: 1,
                    purchases: {{}},
                    rooms: {{
                        [petId]: {{
                            version: 1,
                            rest: 'cushion',
                            item: 'none',
                            bg: 'normal',
                            positions: [{{x:0.2,y:0.75}},{{x:0.82,y:0.78}}]
                        }}
                    }}
                }}
            }});
        }}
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


def seed_and_open_pet(page, species="animal", stage="baby", affection=80, used=0, cushion=False, deferred=True):
    page.evaluate(seed_script(species, stage, affection, used, cushion, deferred))
    page.reload(wait_until="networkidle")
    page.wait_for_function("() => !!window.HAM?.PetGame && !document.body.classList.contains('app-booting')")
    install_db_put_spy(page)
    page.click('#petNav')
    page.wait_for_selector(f'#petAvatar .pet-character[data-type="{species}"][data-growth="{stage}"]')


def read_char_state(page):
    return page.evaluate("""() => {
        const ch = document.querySelector('#petAvatar .pet-character');
        if (!ch) return null;
        const sb = ch.querySelector('.pet-care-storybook');
        const sbPage = ch.querySelector('.pet-storybook-page');
        const food = ch.querySelector('.pet-care-food');
        const snack = ch.querySelector('.pet-care-snack');
        const brush = ch.querySelector('.pet-care-brush');
        const emote = ch.querySelector('.pet-art-emote');
        const bnd = ch.querySelector('.bond30-layer');
        return {
            type: ch.dataset.type,
            growth: ch.dataset.growth,
            facing: ch.dataset.facing || '',
            bond30: ch.dataset.bond30 || '',
            action: ch.dataset.action || '',
            sbPhase: ch.dataset.sbPhase || '',
            snackPhase: ch.dataset.snackPhase || '',
            className: ch.className,
            sbCount: ch.querySelectorAll('.pet-care-storybook').length,
            sbDisplay: sb ? getComputedStyle(sb).display : null,
            sbPageOpacity: sbPage ? getComputedStyle(sbPage).opacity : null,
            foodDisplay: food ? getComputedStyle(food).display : null,
            snackDisplay: snack ? getComputedStyle(snack).display : null,
            brushDisplay: brush ? getComputedStyle(brush).display : null,
            emoteDisplay: emote ? getComputedStyle(emote).display : null,
            emoteContent: emote ? getComputedStyle(emote, '::before').content : null,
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

    with tempfile.TemporaryDirectory(prefix="qa-publish-indep-") as tmp:
        pkg_dir = Path(tmp) / "qa-publish"
        results["PKG_BUILD_AND_VERIFY"] = verify_package_and_sw(pkg_dir)

        httpd, port = start_server(pkg_dir)
        base_url = f"http://localhost:{port}"
        print("[QA] Package verified, starting Playwright...", flush=True)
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

                # 2. Fixture seed & overwrite refusal
                print("[QA] Step 2: Fixture seed & overwrite refusal...", flush=True)
                page.goto(f"{base_url}/qa-fixture.html", wait_until="networkidle")
                page.wait_for_function("() => !!window.__QA_FIXTURE__")
                page.click("#btnSeed")
                page.wait_for_function("() => document.querySelector('#valDbStatus')?.textContent.includes('SEEDED')")
                page.click("#btnSeed")
                page.wait_for_function("() => document.querySelector('#valDbStatus')?.textContent.includes('REFUSED')")
                results["PKG_FIXTURE_SEED_AND_REFUSE"] = {"status": "PASS"}

                # 3. Real SW install/activate, cache completeness & offline browser
                print("[QA] Step 3: SW install/activate & offline browser...", flush=True)
                page.click("#linkApp")
                page.wait_for_load_state("networkidle")
                page.wait_for_function("() => !!window.HAM?.DB && !document.body.classList.contains('app-booting')")
                sw_ready = page.evaluate("""async () => {
                    if (!('serviceWorker' in navigator)) return { supported: false };
                    const reg = await Promise.race([
                        navigator.serviceWorker.ready,
                        new Promise((_, rej) => setTimeout(() => rej(new Error('SW ready timeout')), 20000))
                    ]);
                    return { supported: true, active: !!reg.active, scriptURL: reg.active?.scriptURL || '' };
                }""")
                assert sw_ready.get("active"), sw_ready
                # Reload once so active SW controls the page
                page.reload(wait_until="networkidle")
                page.wait_for_function("() => !!navigator.serviceWorker?.controller && !document.body.classList.contains('app-booting')")
                cache_info = page.evaluate(f"""async () => {{
                    const keys = await caches.keys();
                    const c = await caches.open('{EXPECTED_SW_CACHE}');
                    const reqs = await c.keys();
                    return {{ keys, cacheCount: reqs.length }};
                }}""")
                assert EXPECTED_SW_CACHE in cache_info["keys"], cache_info
                assert cache_info["cacheCount"] >= 347, cache_info

                # Go offline and reload!
                ctx.set_offline(True)
                page.reload(wait_until="domcontentloaded")
                page.wait_for_function("() => !!window.HAM?.PetGame && !document.body.classList.contains('app-booting')")
                page.click("#petNav")
                page.wait_for_selector('#petAvatar .pet-character[data-type="animal"][data-growth="baby"]')
                sb_btn_state = page.evaluate("() => { const b = document.querySelector('#petActions [data-pet-action=\"storybook\"]'); return b ? { disabled: b.disabled, text: b.textContent } : null; }")
                print("[QA] Step 3 offline storybook btn:", sb_btn_state, flush=True)
                page.wait_for_selector('#petActions [data-pet-action="storybook"]:not([disabled])')
                page.click('#petActions [data-pet-action="storybook"]')
                page.wait_for_timeout(200)
                s_offline = read_char_state(page)
                assert s_offline["action"] == "storybook" and s_offline["sbPhase"] == "read" and s_offline["sbDisplay"] == "block", s_offline
                page.wait_for_timeout(3100)
                ctx.set_offline(False)
                results["SW_INSTALL_AND_OFFLINE"] = {
                    "status": "PASS",
                    "cache_count": cache_info["cacheCount"],
                    "offline_storybook_read": True,
                }

                # 4. Normal storybook phases (1150+1100+950ms), left->front turn, no leftover book, ribbon preserved, gain=2 at affection=10
                print("[QA] Step 4: Storybook phases, turn to front & IDB gain=2...", flush=True)
                seed_and_open_pet(page, "animal", "baby", affection=10, used=0)
                page.wait_for_selector('#petActions [data-pet-action="storybook"]:not([disabled])')
                page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.facing === 'left'", timeout=15000)
                clear_db_put_spy(page)
                page.click('#petActions [data-pet-action="storybook"]')
                page.wait_for_timeout(200)
                s_read = read_char_state(page)
                page.wait_for_timeout(1150)  # ~1350ms -> page
                s_page = read_char_state(page)
                page.wait_for_timeout(1100)  # ~2450ms -> react
                s_react = read_char_state(page)
                page.wait_for_timeout(950)   # ~3400ms -> idle
                s_idle = read_char_state(page)
                pet_after = read_idb_pet(page)
                puts_sb1 = get_db_put_spy(page)
                assert s_read["facing"] == "front" and s_read["action"] == "storybook" and s_read["sbPhase"] == "read" and s_read["sbDisplay"] == "block" and s_read["bond30"] == "on" and s_read["bondVis"] == "visible", s_read
                assert s_page["sbPhase"] == "page" and float(s_page["sbPageOpacity"] or 0) > 0, s_page
                assert s_react["sbPhase"] == "react" and s_react["emoteDisplay"] == "block" and "♪" in (s_react["emoteContent"] or ""), s_react
                assert s_idle["action"] == "" and s_idle["sbPhase"] == "" and s_idle["sbDisplay"] in (None, "none") and "pet-mood-idle" in s_idle["className"], s_idle
                assert pet_after["affection"] == 12, pet_after
                results["SB1_PHASES_TIMING_NO_LEFTOVER_RIBBON"] = {
                    "status": "PASS",
                    "turned_from_left_to_front": True,
                    "affection": pet_after["affection"],
                    "db_puts_count": len(puts_sb1),
                }

                # 5. Rapid clicks & conflicts (storybook->snack, storybook->feed, storybook->brush, snack->storybook)
                seed_and_open_pet(page, "animal", "baby", affection=10, used=0)
                page.wait_for_selector('#petActions [data-pet-action="storybook"]:not([disabled])')
                for _ in range(3):
                    page.click('#petActions [data-pet-action="storybook"]')
                    page.wait_for_timeout(40)
                page.wait_for_timeout(3400)
                s_rapid_idle = read_char_state(page)
                pet_rapid = read_idb_pet(page)
                assert s_rapid_idle["action"] == "" and s_rapid_idle["sbPhase"] == "" and s_rapid_idle["sbDisplay"] in (None, "none"), s_rapid_idle
                assert pet_rapid["affection"] == 16 and pet_rapid["daily"]["used"] == 6, pet_rapid

                # storybook -> snack
                seed_and_open_pet(page, "animal", "baby", affection=80, used=0)
                page.click('#petActions [data-pet-action="storybook"]')
                page.wait_for_timeout(250)
                page.click('#petActions [data-pet-action="snack"]')
                page.wait_for_timeout(150)
                s_sb2snk = read_char_state(page)
                assert s_sb2snk["action"] == "snack" and s_sb2snk["sbPhase"] == "" and s_sb2snk["sbDisplay"] == "none" and s_sb2snk["snackPhase"] == "chew", s_sb2snk
                page.wait_for_timeout(1200)
                s_sb2snk_later = read_char_state(page)
                assert s_sb2snk_later["sbPhase"] == "", s_sb2snk_later

                # storybook -> brush (during page phase)
                seed_and_open_pet(page, "animal", "baby", affection=80, used=0)
                page.click('#petActions [data-pet-action="storybook"]')
                page.wait_for_timeout(1300)
                page.click('#petActions [data-pet-action="brush"]')
                page.wait_for_timeout(150)
                s_sb2br = read_char_state(page)
                assert s_sb2br["action"] == "brush" and s_sb2br["sbPhase"] == "" and s_sb2br["brushDisplay"] == "block", s_sb2br
                page.wait_for_timeout(1100)
                assert read_char_state(page)["sbPhase"] == ""

                # snack -> storybook
                seed_and_open_pet(page, "animal", "baby", affection=80, used=0)
                page.click('#petActions [data-pet-action="snack"]')
                page.wait_for_timeout(250)
                page.click('#petActions [data-pet-action="storybook"]')
                page.wait_for_timeout(150)
                s_snk2sb = read_char_state(page)
                assert s_snk2sb["action"] == "storybook" and s_snk2sb["sbPhase"] == "read" and s_snk2sb["snackPhase"] == "", s_snk2sb
                page.wait_for_timeout(3200)
                assert read_char_state(page)["action"] == ""
                results["SB2_RAPID_AND_CONFLICTS"] = {"status": "PASS", "rapid_affection": 16}

                # 6. Wakeup queue & cancellation (dedicated context with short sleep mode)
                ctx_sleep = browser.new_context(viewport={"width": 980, "height": 840})
                def force_short_sleep(route):
                    resp = route.fetch()
                    body = resp.text().replace("mode=short?'short':'normal'", "mode='short'")
                    route.fulfill(response=resp, body=body)
                ctx_sleep.route("**/sleep-controller.js*", force_short_sleep)
                spage = ctx_sleep.new_page()
                spage.on("console", lambda m: errors.append(f"SLEEP_ERR:{m.text}") if m.type == "error" else None)
                spage.goto(f"{base_url}/index.html", wait_until="networkidle")
                spage.wait_for_function("() => !!window.HAM?.DB && !document.body.classList.contains('app-booting')")
                seed_and_open_pet(spage, "animal", "baby", affection=80, used=0)
                spage.wait_for_function("() => ['drowsy','sleep'].includes(window.HAM.PetGame.sleepSnapshot()?.state)", timeout=15000)
                clear_db_put_spy(spage)
                spage.click('#petActions [data-pet-action="storybook"]')
                spage.wait_for_timeout(100)
                snap_waking = spage.evaluate("() => window.HAM.PetGame.sleepSnapshot()")
                spage.click('[data-nav="home"]')
                spage.wait_for_timeout(1200)
                spage.click('#petNav')
                spage.wait_for_timeout(200)
                assert snap_waking["state"] == "wake", snap_waking
                assert read_idb_pet(spage)["affection"] == 80
                assert len(get_db_put_spy(spage)) == 0

                spage.wait_for_function("() => ['drowsy','sleep'].includes(window.HAM.PetGame.sleepSnapshot()?.state)", timeout=15000)
                clear_db_put_spy(spage)
                spage.click('#petActions [data-pet-action="storybook"]')
                spage.wait_for_timeout(950)
                s_ws = read_char_state(spage)
                assert s_ws["action"] == "storybook" and s_ws["sbPhase"] == "read", s_ws
                spage.wait_for_timeout(3200)
                assert read_idb_pet(spage)["affection"] == 81
                ctx_sleep.close()
                results["SB3_WAKEUP_QUEUE_AND_CANCEL"] = {"status": "PASS"}

                # 7. Furniture (#furnEdit + cushion approach abort), nav & home #petVisitor
                seed_and_open_pet(page, "animal", "baby", affection=80, used=0, cushion=True)
                page.click('#furnitureQa > summary')
                page.click('#furnEdit')
                clear_db_put_spy(page)
                page.click('#petActions [data-pet-action="storybook"]')
                page.wait_for_timeout(200)
                assert read_idb_pet(page)["affection"] == 80 and len(get_db_put_spy(page)) == 0
                page.click('#furnEdit')
                page.wait_for_timeout(150)

                clear_db_put_spy(page)
                page.click('#petActions [data-pet-action="storybook"]')
                page.wait_for_timeout(80)
                page.click('[data-nav="home"]')
                page.wait_for_timeout(1200)
                assert read_idb_pet(page)["affection"] == 80 and len(get_db_put_spy(page)) == 0

                page.click('#petNav')
                seed_and_open_pet(page, "animal", "baby", affection=80, used=0, cushion=False)
                page.click('#petActions [data-pet-action="storybook"]')
                page.wait_for_timeout(250)
                clear_db_put_spy(page)
                page.click('[data-nav="home"]')
                page.wait_for_timeout(150)
                vis = page.evaluate("""() => {
                    const v = document.querySelector('#petVisitor');
                    const sb = v?.querySelector('.pet-care-storybook');
                    return { exists: !!v, sbDisplay: sb ? getComputedStyle(sb).display : null };
                }""")
                assert vis["exists"] and vis["sbDisplay"] in (None, "none"), vis
                page.wait_for_timeout(1200)
                page.click('#petNav')
                page.wait_for_timeout(150)
                assert read_char_state(page)["sbPhase"] == "" and len(get_db_put_spy(page)) == 0
                results["SB4_FURN_NAV_AND_HOME"] = {"status": "PASS", "visitor": vis}

                # 8. Visibility, Lock, Disable, Growth, Data Restore
                # 8a visibility
                seed_and_open_pet(page, "animal", "baby", affection=80, used=0)
                page.click('#petActions [data-pet-action="storybook"]')
                page.wait_for_timeout(250)
                clear_db_put_spy(page)
                page.evaluate("""() => {
                    Object.defineProperty(document, 'hidden', { configurable: true, get: () => true });
                    document.dispatchEvent(new Event('visibilitychange'));
                }""")
                page.wait_for_timeout(100)
                assert read_char_state(page)["sbPhase"] == ""
                page.evaluate("""() => {
                    Object.defineProperty(document, 'hidden', { configurable: true, get: () => false });
                    document.dispatchEvent(new Event('visibilitychange'));
                }""")
                page.wait_for_timeout(3200)
                assert read_char_state(page)["sbPhase"] == "" and len(get_db_put_spy(page)) == 0

                # 8b lock
                seed_and_open_pet(page, "animal", "baby", affection=80, used=0)
                page.click('#petActions [data-pet-action="storybook"]')
                page.wait_for_timeout(250)
                clear_db_put_spy(page)
                page.evaluate("() => document.body.classList.add('app-locked')")
                page.wait_for_timeout(100)
                assert read_char_state(page)["sbPhase"] == ""
                page.wait_for_timeout(3200)
                assert read_char_state(page)["sbPhase"] == "" and len(get_db_put_spy(page)) == 0
                page.evaluate("() => document.body.classList.remove('app-locked')")

                # 8c disable
                seed_and_open_pet(page, "animal", "baby", affection=80, used=0)
                page.click('#petActions [data-pet-action="storybook"]')
                page.wait_for_timeout(250)
                clear_db_put_spy(page)
                page.evaluate("() => window.HAM.PetGame.setEnabled(false)")
                page.wait_for_timeout(3200)
                assert len(get_db_put_spy(page)) <= 1

                # 8d growth
                seed_and_open_pet(page, "animal", "baby", affection=80, used=0, deferred=False)
                page.click('#petActions [data-pet-action="storybook"]')
                page.wait_for_timeout(250)
                page.click('#petGrowthAdvance')
                page.wait_for_timeout(3200)
                s_g = read_char_state(page)
                assert s_g["growth"] == "teen" and s_g["sbPhase"] == "" and s_g["action"] == "", s_g

                # 8e data restore
                seed_and_open_pet(page, "animal", "baby", affection=80, used=0)
                page.click('#petActions [data-pet-action="storybook"]')
                page.wait_for_timeout(250)
                clear_db_put_spy(page)
                page.evaluate("""async () => {
                    await window.HAM.PetGame.replaceStoredData(async () => {
                        for (const s of window.HAM.DB.STORES) await window.HAM.DB.clear(s);
                        await window.HAM.DB.seed();
                    });
                }""")
                page.wait_for_timeout(3200)
                assert read_idb_pet(page) is None and len(get_db_put_spy(page)) == 0
                results["SB5_LIFECYCLE_CLEANUP"] = {"status": "PASS"}

                # 9. Fallback (yokai:baby, animal:teen) & prefers-reduced-motion
                seed_and_open_pet(page, "yokai", "baby", affection=80, used=0)
                page.click('#petActions [data-pet-action="storybook"]')
                page.wait_for_timeout(200)
                s_yk = read_char_state(page)
                assert s_yk["action"] == "" and s_yk["sbPhase"] == "" and s_yk["sbCount"] == 0, s_yk

                seed_and_open_pet(page, "animal", "teen", affection=80, used=0)
                page.click('#petActions [data-pet-action="storybook"]')
                page.wait_for_timeout(200)
                s_tn = read_char_state(page)
                assert s_tn["action"] == "" and s_tn["sbPhase"] == "" and s_tn["sbCount"] == 0, s_tn

                ctx_rm = browser.new_context(viewport={"width": 390, "height": 844}, reduced_motion="reduce")
                rm_page = ctx_rm.new_page()
                rm_page.on("console", lambda m: errors.append(f"RM_ERR:{m.text}") if m.type == "error" else None)
                rm_page.goto(f"{base_url}/index.html", wait_until="networkidle")
                rm_page.wait_for_function("() => !!window.HAM?.DB && !document.body.classList.contains('app-booting')")
                seed_and_open_pet(rm_page, "animal", "baby", affection=80, used=0)
                rm_page.click('#petActions [data-pet-action="storybook"]')
                rm_page.wait_for_timeout(200)
                rm_anim = rm_page.evaluate("""() => {
                    const ch = document.querySelector('#petAvatar .pet-character');
                    const sb = ch?.querySelector('.pet-care-storybook');
                    const overflow = document.documentElement.scrollWidth > window.innerWidth;
                    return { anim: sb ? getComputedStyle(sb).animationName : null, overflow };
                }""")
                assert rm_anim["anim"] == "none" and not rm_anim["overflow"], rm_anim
                ctx_rm.close()
                results["SB6_FALLBACK_AND_REDUCED_MOTION"] = {"status": "PASS"}

                browser.close()
        finally:
            httpd.server_close()

    report = {"candidate_sha": CANDIDATE_SHA, "results": results, "errors": errors}
    out_dir = REPO_ROOT / "artifacts"
    out_dir.mkdir(exist_ok=True)
    (out_dir / "pet_storybook_independent_qa.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
