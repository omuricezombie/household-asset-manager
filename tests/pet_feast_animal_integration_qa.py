#!/usr/bin/env python3
"""Integration Playwright + real IndexedDB QA for PET-FEAST-ANIMAL-BABY-R1 (v0.2.99-candidate.1)."""
import http.server
import json
import os
import threading
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[1]
EVIDENCE_DIR = Path(os.environ.get("FEAST_INTEGRATION_EVIDENCE_DIR", str(REPO_ROOT / "artifacts" / "feast-r1")))
EXPECTED_VERSION = "0.2.99-candidate.1"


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


def seed_pet_js(species: str, points: int, bond30: bool = True, stage_override: str = "baby", deferred: bool = True, affection: int = 80) -> str:
    return f"""async () => {{
        const DB = window.HAM.DB;
        const today = DB.ymd();
        const month = DB.currentMonth();
        const cats = ['食費','日用品','衣料費','交通費','通信・光熱費','サブスク','美容費','娯楽費','趣味費','漫画・本'];
        for (let i = 0; i < 60; i++) {{
            await DB.put('transactions', {{
                id: 'qa-feast-tx-' + i,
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
        const petId = 'qa-feast-pet-' + '{species}' + '-' + '{stage_override}';
        const pet = {{
            ...window.HAM.PetGame._test.newPet('{species}'),
            id: petId,
            name: 'ごちそうテスト',
            affection: {affection},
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
            value: {{
                version: 1,
                stage: {json.dumps(stage_override)},
                deferred: {'true' if deferred else 'false'},
                teenAt: {'DB.now()' if stage_override in ('teen', 'adult') else 'null'},
                adultAt: {'DB.now()' if stage_override == 'adult' else 'null'}
            }}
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


def load_pet_screen(page):
    page.reload(wait_until="domcontentloaded")
    page.wait_for_function("() => !!window.HAM?.PetGame && !document.body.classList.contains('app-booting')")
    page.click("#petNav")
    page.wait_for_selector("#petAvatar .pet-character")


def main():
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    httpd, port = start_server()
    base_url = f"http://127.0.0.1:{port}/index.html"
    report = {"version": EXPECTED_VERSION, "checks": {}, "errors": []}

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            context = browser.new_context(viewport={"width": 390, "height": 844}, service_workers="block")
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))

            page.goto(base_url, wait_until="networkidle")
            page.wait_for_function("() => !!window.HAM?.PetGame && !document.body.classList.contains('app-booting')")

            # 1. Lv5 locked (points=999 boundary) vs Lv6 unlocked (baby with growth deferred)
            page.evaluate(seed_pet_js("animal", points=999, bond30=True, stage_override="baby", deferred=False))
            load_pet_screen(page)
            page.wait_for_selector('#petActions [data-pet-action="feast"]')
            lv5_check = page.evaluate("""() => ({
                calcLevel: window.HAM.PetGame._test.level(999),
                uiText: document.querySelector('#petLevel')?.textContent?.trim() || '',
                disabled: !!document.querySelector('#petActions [data-pet-action="feast"]')?.disabled
            })""")
            assert lv5_check["calcLevel"] == 5, f"Expected level(999)==5, got {lv5_check}"
            assert "Lv. 5" in lv5_check["uiText"] or "5" in lv5_check["uiText"], lv5_check
            assert lv5_check["disabled"], "feast should be disabled at Lv5 (points=999)"
            report["checks"]["lv5_feast_locked"] = "PASS (points=999, level=5)"

            # Lv6 (points=1200) stays baby when growth is deferred
            page.evaluate(seed_pet_js("animal", points=1200, bond30=True, stage_override="baby", deferred=True, affection=50))
            load_pet_screen(page)
            page.wait_for_function('() => !document.querySelector(\'#petActions [data-pet-action="feast"]\')?.disabled')
            stage_info = page.evaluate("""() => {
                const ch = document.querySelector('#petAvatar .pet-character');
                return { growth: ch?.dataset.growth, type: ch?.dataset.type, bond30: ch?.dataset.bond30 };
            }""")
            assert stage_info["growth"] == "baby" and stage_info["type"] == "animal", stage_info
            assert stage_info["bond30"] == "on", stage_info
            report["checks"]["lv6_baby_unlocked_with_bond30"] = "PASS"

            # 2. Feast full completion: 4 bites, plate retained, 1650ms happy ★, +2 affection, natural idle
            page.click('#petActions [data-pet-action="feast"]')
            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.mealPhase === 'offer'")

            for b in range(1, 5):
                page.wait_for_function(
                    "(n) => document.querySelector('#petAvatar .pet-character')?.dataset.mealPhase === 'bite-' + n",
                    arg=b,
                    timeout=5000,
                )
                plate_ok = page.evaluate("""() => {
                    const p = document.querySelector('#petAvatar .feast-plate');
                    return !!p && getComputedStyle(p).display !== 'none' && getComputedStyle(p).visibility === 'visible';
                }""")
                assert plate_ok, f"feast plate hidden at bite-{b}"
                if b == 4:
                    food_hidden = page.evaluate("() => getComputedStyle(document.querySelector('#petAvatar .feast-food')).visibility === 'hidden'")
                    assert food_hidden, "feast food should be hidden at bite-4"

            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.mealPhase === 'happy'", timeout=5000)
            t_happy = time.monotonic()
            happy_state = page.evaluate("""() => {
                const ch = document.querySelector('#petAvatar .pet-character');
                const emote = ch?.querySelector('.pet-art-emote');
                return {
                    action: ch?.dataset.action,
                    phase: ch?.dataset.mealPhase,
                    emoteContent: emote ? getComputedStyle(emote, '::before').content : '',
                    speech: document.querySelector('#petSpeech')?.textContent || ''
                };
            }""")
            assert happy_state["action"] == "feast" and happy_state["phase"] == "happy", happy_state
            assert "★" in happy_state["emoteContent"], happy_state
            assert "愛情度 +2" in happy_state["speech"], happy_state
            page.screenshot(path=str(EVIDENCE_DIR / "int-feast-happy.png"))

            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.classList.contains('pet-mood-idle')", timeout=5000)
            happy_ms = (time.monotonic() - t_happy) * 1000
            assert happy_ms >= 1350, f"happy phase too short: {happy_ms:.1f}ms"
            report["checks"]["feast_4bites_plate_1650ms_happy"] = f"PASS ({happy_ms:.0f}ms)"

            # 3. Affection +2 persisted & reload compatibility
            aff_after = page.evaluate("""async () => {
                const row = await window.HAM.DB.get('settings', 'petGameStateV1');
                return row?.value?.activePet?.affection;
            }""")
            assert aff_after == 52, f"Expected affection 52 (+2), got {aff_after}"

            load_pet_screen(page)
            page.wait_for_selector('#petActions [data-pet-action="feast"]')
            aff_reloaded = page.evaluate("""async () => {
                const row = await window.HAM.DB.get('settings', 'petGameStateV1');
                return row?.value?.activePet?.affection;
            }""")
            assert aff_reloaded == 52, f"Expected affection 52 after reload, got {aff_reloaded}"
            report["checks"]["affection_plus2_and_reload_persistence"] = "PASS"

            # 4. Mid-action switch (feast -> snack)
            page.click('#petActions [data-pet-action="feast"]')
            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.mealPhase === 'offer'")
            page.click('#petActions [data-pet-action="snack"]')
            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.action === 'snack'")
            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.classList.contains('pet-mood-idle')", timeout=4000)
            report["checks"]["mid_action_switch"] = "PASS"

            # 5. Other species (yokai:baby, fantasy:baby) & other stages (animal:teen) unaffected
            for sp in ("yokai", "fantasy"):
                page.evaluate(seed_pet_js(sp, points=1200, bond30=False, stage_override="baby", deferred=True))
                load_pet_screen(page)
                page.wait_for_function("(s) => document.querySelector('#petAvatar .pet-character')?.dataset.type === s", arg=sp)
                page.click('#petActions [data-pet-action="feast"]')
                page.wait_for_timeout(150)
                other_st = page.evaluate("""() => {
                    const ch = document.querySelector('#petAvatar .pet-character');
                    return {
                        phase: ch?.dataset.mealPhase || '',
                        plate: document.querySelectorAll('#petAvatar .feast-plate').length
                    };
                }""")
                assert other_st["phase"] == "" and other_st["plate"] == 0, (sp, other_st)
                page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.classList.contains('pet-mood-idle')", timeout=4000)

            page.evaluate(seed_pet_js("animal", points=1200, bond30=False, stage_override="teen", deferred=False))
            load_pet_screen(page)
            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.growth === 'teen'")
            page.click('#petActions [data-pet-action="feast"]')
            page.wait_for_timeout(150)
            teen_st = page.evaluate("""() => {
                const ch = document.querySelector('#petAvatar .pet-character');
                return {
                    phase: ch?.dataset.mealPhase || '',
                    plate: document.querySelectorAll('#petAvatar .feast-plate').length
                };
            }""")
            assert teen_st["phase"] == "" and teen_st["plate"] == 0, teen_st
            page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.classList.contains('pet-mood-idle')", timeout=4000)
            report["checks"]["other_species_and_stages_unchanged"] = "PASS"

            # 6. Reduced motion: bite-1..4 .pet-art-image:first-child animationName === 'none', happy static, idle return
            rm_ctx = browser.new_context(viewport={"width": 390, "height": 844}, reduced_motion="reduce", service_workers="block")
            rm_page = rm_ctx.new_page()
            rm_page.on("pageerror", lambda e: errors.append(str(e)))
            rm_page.goto(base_url, wait_until="networkidle")
            rm_page.wait_for_function("() => !!window.HAM?.PetGame && !document.body.classList.contains('app-booting')")
            rm_page.evaluate(seed_pet_js("animal", points=1200, bond30=True, stage_override="baby", deferred=True, affection=50))
            load_pet_screen(rm_page)
            rm_page.wait_for_function('() => !document.querySelector(\'#petActions [data-pet-action="feast"]\')?.disabled')
            rm_page.click('#petActions [data-pet-action="feast"]')
            rm_page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.mealPhase === 'offer'")

            for b in range(1, 5):
                rm_page.wait_for_function(
                    "(n) => document.querySelector('#petAvatar .pet-character')?.dataset.mealPhase === 'bite-' + n",
                    arg=b,
                    timeout=5000,
                )
                rm_bite_state = rm_page.evaluate("""() => {
                    const img = document.querySelector('#petAvatar .pet-character .pet-unified.pet-art-baby.pet-art-front > .pet-art-image:first-child');
                    return {
                        imgAnim: img ? getComputedStyle(img).animationName : null,
                        bgX: img ? getComputedStyle(img).backgroundPositionX : null
                    };
                }""")
                assert rm_bite_state["imgAnim"] == "none", f"reduced-motion bite-{b} img animationName should be 'none', got {rm_bite_state}"

            rm_page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.mealPhase === 'happy'", timeout=5000)
            rm_happy_state = rm_page.evaluate("""() => {
                const ch = document.querySelector('#petAvatar .pet-character');
                const ill = ch?.querySelector('.pet-illustration');
                const img = ch?.querySelector('.pet-unified.pet-art-baby.pet-art-front > .pet-art-image:first-child');
                const emote = ch?.querySelector('.pet-art-emote');
                return {
                    illAnim: ill ? getComputedStyle(ill).animationName : null,
                    imgAnim: img ? getComputedStyle(img).animationName : null,
                    emoteAnim: emote ? getComputedStyle(emote).animationName : null,
                    emoteOpacity: emote ? getComputedStyle(emote).opacity : null
                };
            }""")
            assert rm_happy_state["illAnim"] == "none" and rm_happy_state["imgAnim"] == "none" and rm_happy_state["emoteAnim"] == "none", rm_happy_state
            assert rm_happy_state["emoteOpacity"] == "1", rm_happy_state
            rm_page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.classList.contains('pet-mood-idle')", timeout=5000)
            rm_ctx.close()
            report["checks"]["reduced_motion_feast_bite1_to_4_happy_idle"] = "PASS"

            assert not errors, f"Console/page errors: {errors}"
            report["errors"] = errors
            browser.close()
    finally:
        httpd.shutdown()

    (EVIDENCE_DIR / "feast_integration_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        import traceback
        tb = traceback.format_exc().strip().splitlines()
        msg = " | ".join(tb[-4:])
        print(f"::error::FEAST_QA_FAIL: {msg}", flush=True)
        raise
