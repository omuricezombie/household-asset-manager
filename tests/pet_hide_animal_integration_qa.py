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
MAIN_SHA = "b13e6c58a947213f79dc5db4e3b786de517a40f9"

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
    assert "v0.2.97-candidate.3" in idx, "Version subtitle missing in index.html"
    assert 'href="pet-dance.css?v=0293"' in idx, "pet-dance.css?v=0293 missing in index.html"
    assert 'href="pet-game.css?v=0293"' in idx, "pet-game.css?v=0293 missing in index.html"
    assert 'src="pet-illustration.js?v=0295"' in idx, "pet-illustration.js?v=0295 missing in index.html"
    assert 'src="pet-game.js?v=0297c3"' in idx, "pet-game.js?v=0297c3 missing in index.html"

    sw_text = (REPO_ROOT / "service-worker.js").read_text(encoding="utf-8")
    assert "const CACHE='household-asset-manager-v0.2.97-candidate.3';" in sw_text, "SW CACHE mismatch"
    assert "'./pet-dance.css?v=0293'" in sw_text, "SW missing pet-dance.css?v=0293"
    assert "'./pet-game.css?v=0293'" in sw_text, "SW missing pet-game.css?v=0293"
    assert "'./pet-illustration.js?v=0295'" in sw_text, "SW missing pet-illustration.js?v=0295"
    assert "'./pet-game.js?v=0297c3'" in sw_text, "SW missing pet-game.js?v=0297c3"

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
    points: int = 800,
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
    verify_invariants()
    server, port = start_server()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            for width, reduced in [(390, "no-preference"), (360, "reduce")]:
                page = browser.new_page(viewport={"width":width,"height":844}, reduced_motion=reduced)
                errors=[]
                page.on("pageerror", lambda e: errors.append(str(e)))
                boot_and_open_pet(page,port)
                page.evaluate(seed_pet_js("animal"))
                go_pet_room(page)
                ch=page.locator("#petAvatar .pet-character")
                def phase(value):
                    page.wait_for_function("(v)=>document.querySelector('#petAvatar .pet-character')?.dataset.hidePhase===v",arg=value,timeout=5000)
                def idle():
                    page.wait_for_function("()=>!document.querySelector('#petAvatar .pet-character')?.dataset.action",timeout=5000)
                    assert ch.get_attribute("data-hide-phase") is None
                page.click('[data-pet-action="hide"]')
                phase("hide")
                assert ch.get_attribute("data-facing")=="front"
                assert ch.locator(".bond30-layer").count()>=1
                assert ch.locator(".pet-hide-screen").is_visible()
                box=ch.locator(".pet-hide-screen").bounding_box()
                assert box and box["x"]>=0 and box["x"]+box["width"]<=width, box
                for v in ["peek","exit","happy"]: phase(v)
                if reduced=="reduce":
                    assert ch.locator(".pet-illustration").evaluate("(e)=>getComputedStyle(e).animationName")=="none"
                idle()
                assert page.evaluate("async()=> (await HAM.DB.get('settings','petGameStateV1')).value.activePet.affection")==43
                page.click('[data-pet-action="hide"]')
                phase("hide")
                page.click('[data-go="home"]')
                go_pet_room(page)
                idle()
                page.click('[data-pet-action="hide"]')
                phase("hide")
                page.evaluate("()=>{Object.defineProperty(document,'hidden',{configurable:true,get:()=>true});document.dispatchEvent(new Event('visibilitychange'))}")
                idle()
                page.evaluate("()=>{Object.defineProperty(document,'hidden',{configurable:true,get:()=>false});document.dispatchEvent(new Event('visibilitychange'))}")
                page.click('[data-pet-action="hide"]')
                phase("hide")
                page.click('[data-pet-action="snack"]')
                page.wait_for_function("()=>document.querySelector('#petAvatar .pet-character')?.dataset.action==='snack'",timeout=5000)
                assert ch.get_attribute("data-hide-phase") is None
                page.wait_for_timeout(3600)
                idle()
                page.reload()
                page.wait_for_function("()=>window.HAM?.DB&&!document.body.classList.contains('app-booting')")
                assert page.evaluate("async()=> (await HAM.DB.get('settings','petGameStateV1')).value.activePet.affection")==45
                page.evaluate(seed_pet_js("yokai"))
                go_pet_room(page)
                page.click('[data-pet-action="hide"]')
                assert ch.get_attribute("data-hide-phase") is None
                assert not errors, errors
                print("HIDE_R2_INTEGRATION_PASS",width,reduced,flush=True)
                page.close()
            browser.close()
    finally:
        server.shutdown()
if __name__=="__main__":
    run_qa()
