#!/usr/bin/env python3
"""Playwright Technical QA for animal:teen Snack R3 standalone prototype.
Verifies:
- Exactly 2 open->close mouth cycles for 2 bites (no continuous chewing loop)
- Atomic synchronization between food reduction and mouth closing (both DOM & Canvas pixels)
- Natural pause -> happy -> idle transition
- Fast speed, interruptions, sleep/wake, visibilitychange, reduced-motion, bond30, existing actions
- Mobile layout (360x640, 390x844) preserving R2 button placement
"""

import hashlib
import json
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
HTML_PATH = ROOT / "qa" / "pet-snack-animal-teen-r3.html"
ART_DIR = ROOT / "artifacts" / "pet-snack-animal-teen-r3"
ART_DIR.mkdir(parents=True, exist_ok=True)


def run():
    html_bytes = HTML_PATH.read_bytes()
    html_sha256 = hashlib.sha256(html_bytes).hexdigest()

    results = {
        "target": str(HTML_PATH.relative_to(ROOT)),
        "bytes": len(html_bytes),
        "sha256": html_sha256,
        "checks": {},
        "screenshots": [],
    }
    failures = []

    def check(name, cond, detail=""):
        results["checks"][name] = {"pass": bool(cond), "detail": detail}
        if not cond:
            failures.append(f"{name}: {detail}")

    with sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(viewport={"width": 1100, "height": 860})
        page = context.new_page()
        console_errors = []
        page.on("pageerror", lambda err: console_errors.append(str(err)))
        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)

        page.goto(HTML_PATH.as_uri(), wait_until="load")
        page.wait_for_function("() => document.querySelector('#petAvatar .pet-illustration')?.dataset.teenLive === 'true'", timeout=10000)
        page.wait_for_timeout(150)

        proto_stage = page.locator("#protoStage")
        proto_stage.screenshot(path=str(ART_DIR / "01-idle.png"))
        results["screenshots"].append("01-idle.png")

        # 1. Normal speed (1.0x): offer -> bite-1(open->close) -> bite-2(open->close) -> happy -> idle
        page.evaluate("() => window.__TEEN_SNACK_QA__.setSpeedFactor(1.0)")
        page.evaluate("() => window.__TEEN_SNACK_QA__.playSnack()")
        page.wait_for_timeout(160)
        st_offer = page.evaluate("() => window.__TEEN_SNACK_QA__.getProtoState()")
        check(
            "1a_offer_phase",
            st_offer["action"] == "snack"
            and st_offer["mealPhase"] == "offer"
            and st_offer["mouth"] == "closed"
            and st_offer["hasMealSvg"]
            and st_offer["holeCount"] == 0,
            json.dumps(st_offer),
        )
        proto_stage.screenshot(path=str(ART_DIR / "02-offer.png"))
        results["screenshots"].append("02-offer.png")

        # bite-1 open (holeCount must still be 0, mouth must be open with pink tongue pixels)
        page.wait_for_function(
            "() => window.__TEEN_SNACK_QA__.getProtoState().mealPhase === 'bite-1' && window.__TEEN_SNACK_QA__.getProtoState().biteSub === 'open'",
            polling=10,
            timeout=5000,
        )
        st_b1_open = page.evaluate("() => window.__TEEN_SNACK_QA__.getProtoState()")
        px_b1_open = page.evaluate("() => window.__TEEN_SNACK_QA__.getMouthCanvasStats()")
        proto_stage.screenshot(path=str(ART_DIR / "03-bite-1-open.png"))
        results["screenshots"].append("03-bite-1-open.png")

        # bite-1 close (holeCount must become 1 AT THE SAME TIME mouth closes)
        page.wait_for_function(
            "() => window.__TEEN_SNACK_QA__.getProtoState().mealPhase === 'bite-1' && window.__TEEN_SNACK_QA__.getProtoState().biteSub === 'close'",
            polling=10,
            timeout=5000,
        )
        st_b1_close = page.evaluate("() => window.__TEEN_SNACK_QA__.getProtoState()")
        px_b1_close = page.evaluate("() => window.__TEEN_SNACK_QA__.getMouthCanvasStats()")
        proto_stage.screenshot(path=str(ART_DIR / "04-bite-1-close.png"))
        results["screenshots"].append("04-bite-1-close.png")

        check(
            "r3_bite1_sync_and_canvas",
            st_b1_open["mouth"] == "open"
            and st_b1_open["holeCount"] == 0
            and st_b1_close["mouth"] == "closed"
            and st_b1_close["holeCount"] == 1
            and px_b1_open["pinkCount"] > 50
            and px_b1_close["pinkCount"] < 10
            and px_b1_open["sumR"] != px_b1_close["sumR"],
            json.dumps({"open": st_b1_open, "close": st_b1_close, "px_open": px_b1_open, "px_close": px_b1_close}),
        )

        # bite-2 open (holeCount must still be 1, mouth opens once for bite-2)
        page.wait_for_function(
            "() => window.__TEEN_SNACK_QA__.getProtoState().mealPhase === 'bite-2' && window.__TEEN_SNACK_QA__.getProtoState().biteSub === 'open'",
            polling=10,
            timeout=5000,
        )
        st_b2_open = page.evaluate("() => window.__TEEN_SNACK_QA__.getProtoState()")
        px_b2_open = page.evaluate("() => window.__TEEN_SNACK_QA__.getMouthCanvasStats()")
        proto_stage.screenshot(path=str(ART_DIR / "05-bite-2-open.png"))
        results["screenshots"].append("05-bite-2-open.png")

        # bite-2 close (holeCount=2 & visibility=hidden AT THE SAME TIME mouth closes)
        page.wait_for_function(
            "() => window.__TEEN_SNACK_QA__.getProtoState().mealPhase === 'bite-2' && window.__TEEN_SNACK_QA__.getProtoState().biteSub === 'close'",
            polling=10,
            timeout=5000,
        )
        st_b2_close = page.evaluate("() => window.__TEEN_SNACK_QA__.getProtoState()")
        px_b2_close = page.evaluate("() => window.__TEEN_SNACK_QA__.getMouthCanvasStats()")
        proto_stage.screenshot(path=str(ART_DIR / "06-bite-2-close.png"))
        results["screenshots"].append("06-bite-2-close.png")

        check(
            "r3_bite2_sync_and_canvas",
            st_b2_open["mouth"] == "open"
            and st_b2_open["holeCount"] == 1
            and st_b2_close["mouth"] == "closed"
            and st_b2_close["holeCount"] == 2
            and st_b2_close["shapeVisibility"] == "hidden"
            and px_b2_open["pinkCount"] > 50
            and px_b2_close["pinkCount"] < 10
            and px_b2_open["sumR"] != px_b2_close["sumR"],
            json.dumps({"open": st_b2_open, "close": st_b2_close, "px_open": px_b2_open, "px_close": px_b2_close}),
        )

        # happy phase
        page.wait_for_function("() => window.__TEEN_SNACK_QA__.getProtoState().mealPhase === 'happy'", polling=20, timeout=5000)
        page.wait_for_timeout(120)
        st_happy = page.evaluate("() => window.__TEEN_SNACK_QA__.getProtoState()")
        check(
            "1d_happy_phase",
            st_happy["mealPhase"] == "happy"
            and st_happy["face"] == "2"
            and st_happy["mouth"] == "closed"
            and not st_happy["hasMealSvg"],
            json.dumps(st_happy),
        )
        proto_stage.screenshot(path=str(ART_DIR / "07-happy.png"))
        results["screenshots"].append("07-happy.png")

        # idle return + verify exact mouth transition log has ONLY 2 opens (1 per bite)
        page.wait_for_function("() => window.__TEEN_SNACK_QA__.getProtoState().layerAction === 'idle'", polling=40, timeout=5000)
        st_idle = page.evaluate("() => window.__TEEN_SNACK_QA__.getProtoState()")
        mouth_log = page.evaluate("() => window.__TEEN_SNACK_QA__.getMouthCycleLog()")
        open_entries = [e for e in mouth_log if e["mouth"] == "open"]
        check(
            "1e_return_idle",
            st_idle["action"] == "" and st_idle["layerAction"] == "idle" and st_idle["mealPhase"] == "" and not st_idle["hasMealSvg"],
            json.dumps(st_idle),
        )
        check(
            "r3_exact_two_mouth_cycles",
            len(open_entries) == 2
            and open_entries[0]["mealPhase"] == "bite-1"
            and open_entries[1]["mealPhase"] == "bite-2"
            and [e["mouth"] for e in mouth_log] == ["closed", "open", "closed", "open", "closed"],
            json.dumps(mouth_log),
        )

        # 2. Fast speed (0.4x) + 4-direction start
        page.evaluate("() => window.__TEEN_SNACK_QA__.setSpeedFactor(0.4)")
        dir_ok = True
        dir_details = {}
        for d in ["front", "left", "back", "right"]:
            page.evaluate(f"() => window.__TEEN_SNACK_QA__.setDirection('{d}')")
            page.wait_for_timeout(40)
            before = page.evaluate("() => window.__TEEN_SNACK_QA__.getProtoState()")
            page.evaluate("() => window.__TEEN_SNACK_QA__.playSnack()")
            page.wait_for_timeout(80)
            during = page.evaluate("() => window.__TEEN_SNACK_QA__.getProtoState()")
            page.wait_for_timeout(1250)
            after = page.evaluate("() => window.__TEEN_SNACK_QA__.getProtoState()")
            ok = (
                before["direction"] == d
                and during["direction"] == "front"
                and during["action"] == "snack"
                and after["layerAction"] == "idle"
                and after["direction"] == d
            )
            dir_details[d] = {"before": before["direction"], "during": during["direction"], "after": after["direction"], "ok": ok}
            if not ok:
                dir_ok = False
        check("2_four_directions_and_fast_speed", dir_ok, json.dumps(dir_details))
        page.evaluate("() => window.__TEEN_SNACK_QA__.setDirection('front')")

        # 3a, 3b. Rapid click, switch to feed, sleep/wake
        page.evaluate("() => window.__TEEN_SNACK_QA__.setSpeedFactor(0.4)")
        for _ in range(4):
            page.evaluate("() => window.__TEEN_SNACK_QA__.playSnack()")
            page.wait_for_timeout(40)
        page.evaluate("() => window.__TEEN_SNACK_QA__.playExisting('feed')")
        page.wait_for_timeout(120)
        st_switch = page.evaluate("() => window.__TEEN_SNACK_QA__.getProtoState()")
        check("3a_rapid_and_switch_cleanup", st_switch["action"] == "feed" and not st_switch["hasMealSvg"], json.dumps(st_switch))
        page.evaluate("() => window.__TEEN_SNACK_QA__.toggleSleep(true)")
        page.wait_for_timeout(80)
        st_sleep = page.evaluate("() => window.__TEEN_SNACK_QA__.getProtoState()")
        page.evaluate("() => window.__TEEN_SNACK_QA__.toggleSleep(false)")
        page.wait_for_timeout(80)
        st_wake = page.evaluate("() => window.__TEEN_SNACK_QA__.getProtoState()")
        check(
            "3b_sleep_and_wake",
            st_sleep["action"] == "" and st_sleep["face"] == "2" and st_wake["layerAction"] == "idle",
            json.dumps({"sleep": st_sleep, "wake": st_wake}),
        )

        # 4. prefers-reduced-motion: reduce
        reduced_ctx = browser.new_context(viewport={"width": 1100, "height": 860}, reduced_motion="reduce")
        rpage = reduced_ctx.new_page()
        rpage.goto(HTML_PATH.as_uri(), wait_until="load")
        rpage.wait_for_function("() => document.querySelector('#petAvatar .pet-illustration')?.dataset.teenLive === 'true'", timeout=10000)
        rpage.evaluate("() => window.__TEEN_SNACK_QA__.setSpeedFactor(1.0)")
        rpage.evaluate("() => window.__TEEN_SNACK_QA__.playSnack()")
        rpage.wait_for_timeout(150)
        anim_offer = rpage.evaluate("() => getComputedStyle(document.querySelector('#petAvatar .teen-meal-prop')).animationName")
        rpage.wait_for_function("() => window.__TEEN_SNACK_QA__.getProtoState().mealPhase === 'happy'", polling=30, timeout=5000)
        st_r_happy = rpage.evaluate("() => window.__TEEN_SNACK_QA__.getProtoState()")
        anim_happy = rpage.evaluate("() => getComputedStyle(document.querySelector('#petAvatar .teen-live canvas')).animationName")
        rpage.locator("#protoStage").screenshot(path=str(ART_DIR / "09-reduced-motion.png"))
        results["screenshots"].append("09-reduced-motion.png")
        rpage.wait_for_function("() => window.__TEEN_SNACK_QA__.getProtoState().layerAction === 'idle'", polling=50, timeout=5000)
        st_r_idle = rpage.evaluate("() => window.__TEEN_SNACK_QA__.getProtoState()")
        check(
            "4_reduced_motion",
            anim_offer == "none" and anim_happy == "none" and st_r_happy["mealPhase"] == "happy" and st_r_idle["layerAction"] == "idle",
            json.dumps({"anim_offer": anim_offer, "anim_happy": anim_happy, "happy": st_r_happy["mealPhase"], "idle": st_r_idle["layerAction"]}),
        )
        reduced_ctx.close()

        # 5. bond30 ON during snack
        page.evaluate("() => window.__TEEN_SNACK_QA__.setBond30(true)")
        page.evaluate("() => window.__TEEN_SNACK_QA__.setSpeedFactor(1.0)")
        page.evaluate("() => window.__TEEN_SNACK_QA__.playSnack()")
        page.wait_for_function("() => window.__TEEN_SNACK_QA__.getProtoState().mealPhase === 'happy'", polling=30, timeout=5000)
        page.wait_for_timeout(80)
        st_b30 = page.evaluate("() => window.__TEEN_SNACK_QA__.getProtoState()")
        check("5_bond30_on", st_b30["bond30"] == "on" and st_b30["mealPhase"] == "happy", json.dumps(st_b30))
        proto_stage.screenshot(path=str(ART_DIR / "08-bond30-happy.png"))
        results["screenshots"].append("08-bond30-happy.png")
        page.evaluate("() => window.__TEEN_SNACK_QA__.resetToIdle()")
        page.evaluate("() => window.__TEEN_SNACK_QA__.setBond30(false)")

        # 6. Existing teen actions
        existing_ok = True
        existing_details = {}
        page.evaluate("() => window.__TEEN_SNACK_QA__.setSpeedFactor(0.4)")
        for act in ["feed", "pet", "rest", "brush", "ball"]:
            page.evaluate(f"() => window.__TEEN_SNACK_QA__.playExisting('{act}')")
            page.wait_for_timeout(80)
            st_act = page.evaluate("() => window.__TEEN_SNACK_QA__.getProtoState()")
            ok = st_act["layerAction"] == act and not st_act["hasMealSvg"]
            existing_details[act] = st_act["layerAction"]
            if not ok:
                existing_ok = False
        page.evaluate("() => window.__TEEN_SNACK_QA__.resetToIdle()")
        check("6_existing_teen_actions", existing_ok, json.dumps(existing_details))

        # Gap checks: direct sleep & visibilitychange cleanup
        check("fixed_html_sha256_nonempty", len(html_sha256) == 64, html_sha256)
        page.evaluate("() => window.__TEEN_SNACK_QA__.setSpeedFactor(1.0)")
        page.evaluate("() => window.__TEEN_SNACK_QA__.playSnack()")
        page.wait_for_function("() => window.__TEEN_SNACK_QA__.getProtoState().mealPhase === 'bite-1'")
        page.evaluate("() => window.__TEEN_SNACK_QA__.toggleSleep(true)")
        page.wait_for_timeout(100)
        st = page.evaluate("() => window.__TEEN_SNACK_QA__.getProtoState()")
        check("gap_direct_sleep", st["action"] == "" and not st["hasMealSvg"] and st["mealPhase"] == "", json.dumps(st))
        page.evaluate("() => window.__TEEN_SNACK_QA__.toggleSleep(false)")
        page.wait_for_timeout(2900)
        st = page.evaluate("() => window.__TEEN_SNACK_QA__.getProtoState()")
        check("gap_wake_no_stale_timer", st["layerAction"] == "idle" and not st["hasMealSvg"], json.dumps(st))

        page.evaluate("() => window.__TEEN_SNACK_QA__.playSnack()")
        page.wait_for_function("() => window.__TEEN_SNACK_QA__.getProtoState().mealPhase === 'bite-1'")
        page.evaluate("""() => {Object.defineProperty(document,'hidden',{configurable:true,value:true}); Object.defineProperty(document,'visibilityState',{configurable:true,value:'hidden'}); document.dispatchEvent(new Event('visibilitychange'));}""")
        page.wait_for_timeout(100)
        st = page.evaluate("() => window.__TEEN_SNACK_QA__.getProtoState()")
        check("gap_hidden_event_cleanup", st["action"] == "" and not st["hasMealSvg"], json.dumps(st))
        page.evaluate("""() => {delete document.hidden; delete document.visibilityState; document.dispatchEvent(new Event('visibilitychange'));}""")
        page.wait_for_timeout(2900)
        st = page.evaluate("() => window.__TEEN_SNACK_QA__.getProtoState()")
        check("gap_visible_no_stale_timer", st["layerAction"] == "idle" and not st["hasMealSvg"], json.dumps(st))

        check("7_zero_console_errors", len(console_errors) == 0, json.dumps(console_errors))
        context.close()

        # Mobile layout QA (preserving R2 button placement)
        for vw, vh in [(360, 640), (390, 844)]:
            mctx = browser.new_context(viewport={"width": vw, "height": vh})
            mpage = mctx.new_page()
            mpage.goto(HTML_PATH.as_uri(), wait_until="load")
            mpage.wait_for_function("() => document.querySelector('#petAvatar .pet-illustration')?.dataset.teenLive === 'true'", timeout=10000)
            mpage.wait_for_timeout(100)
            layout = mpage.evaluate("""() => {
                const vw = window.innerWidth, vh = window.innerHeight;
                const stage = document.getElementById('protoStage').getBoundingClientRect();
                const btns = ['btnPlaySnack','btnStopReset','btnSpeedNormal','btnSpeedFast','btnBond30'].map(id => {
                    const r = document.getElementById(id).getBoundingClientRect();
                    return { id, top: r.top, bottom: r.bottom, visible: r.top >= 0 && r.bottom <= vh && r.left >= 0 && r.right <= vw };
                });
                return {
                    vw, vh,
                    scrollWidth: document.documentElement.scrollWidth,
                    stageVisible: stage.top >= 0 && stage.bottom <= vh,
                    allPrimaryVisible: btns.every(b => b.visible),
                    auxCollapsed: !document.getElementById('auxControlsDetails').open,
                    compareCollapsed: !document.getElementById('compareDetails').open
                };
            }""")
            check(
                f"r3_mobile_layout_{vw}x{vh}",
                layout["scrollWidth"] <= vw and layout["stageVisible"] and layout["allPrimaryVisible"] and layout["auxCollapsed"] and layout["compareCollapsed"],
                json.dumps(layout),
            )
            if vw == 390:
                mpage.screenshot(path=str(ART_DIR / "10-mobile-390x844.png"))
                results["screenshots"].append("10-mobile-390x844.png")
            mctx.close()

        browser.close()

    results["passed"] = len(failures) == 0
    results["failures"] = failures
    out_json = ART_DIR / "qa_result.json"
    out_json.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(results, indent=2, ensure_ascii=False))
    if failures:
        sys.exit(1)


if __name__ == "__main__":
    run()
