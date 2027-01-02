#!/usr/bin/env python3
"""Playwright Technical QA for animal:teen Snack R1 standalone prototype."""

import json
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
HTML_PATH = ROOT / "qa" / "pet-snack-animal-teen-r1.html"
ART_DIR = ROOT / "artifacts" / "pet-snack-animal-teen-r1"
ART_DIR.mkdir(parents=True, exist_ok=True)


def run():
    results = {
        "target": str(HTML_PATH.relative_to(ROOT)),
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

        # 1. Rendering & DOM consistency + Normal speed lifecycle (offer -> bite-1 -> bite-2 -> happy -> idle)
        page.evaluate("() => window.__TEEN_SNACK_QA__.setSpeedFactor(1.0)")
        page.evaluate("() => window.__TEEN_SNACK_QA__.playSnack()")
        page.wait_for_timeout(180)
        st_offer = page.evaluate("() => window.__TEEN_SNACK_QA__.getProtoState()")
        check(
            "1a_offer_phase",
            st_offer["action"] == "snack"
            and st_offer["mealPhase"] == "offer"
            and st_offer["layerAction"] == "snack"
            and st_offer["hasMealSvg"]
            and st_offer["holeCount"] == 0,
            json.dumps(st_offer),
        )
        proto_stage.screenshot(path=str(ART_DIR / "02-offer.png"))
        results["screenshots"].append("02-offer.png")
        page.screenshot(path=str(ART_DIR / "08-compare-full.png"))
        results["screenshots"].append("08-compare-full.png")

        # Wait into bite-1
        page.wait_for_function("() => window.__TEEN_SNACK_QA__.getProtoState().mealPhase === 'bite-1'", polling=20, timeout=5000)
        page.wait_for_timeout(60)
        st_bite1 = page.evaluate("() => window.__TEEN_SNACK_QA__.getProtoState()")
        check(
            "1b_bite1_phase",
            st_bite1["mealPhase"] == "bite-1"
            and st_bite1["holeCount"] == 1
            and st_bite1["mouth"] in ("chew", "closed"),
            json.dumps(st_bite1),
        )
        proto_stage.screenshot(path=str(ART_DIR / "03-bite-1.png"))
        results["screenshots"].append("03-bite-1.png")

        # Wait into bite-2
        page.wait_for_function("() => window.__TEEN_SNACK_QA__.getProtoState().mealPhase === 'bite-2'", polling=20, timeout=5000)
        page.wait_for_timeout(60)
        st_bite2 = page.evaluate("() => window.__TEEN_SNACK_QA__.getProtoState()")
        check(
            "1c_bite2_phase",
            st_bite2["mealPhase"] == "bite-2"
            and st_bite2["holeCount"] == 2
            and st_bite2["shapeVisibility"] == "hidden",
            json.dumps(st_bite2),
        )
        proto_stage.screenshot(path=str(ART_DIR / "04-bite-2.png"))
        results["screenshots"].append("04-bite-2.png")

        # Wait into happy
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
        proto_stage.screenshot(path=str(ART_DIR / "05-happy.png"))
        results["screenshots"].append("05-happy.png")

        # Wait for return to idle
        page.wait_for_function("() => window.__TEEN_SNACK_QA__.getProtoState().layerAction === 'idle'", polling=50, timeout=5000)
        st_idle = page.evaluate("() => window.__TEEN_SNACK_QA__.getProtoState()")
        check(
            "1e_return_idle",
            st_idle["action"] == ""
            and st_idle["layerAction"] == "idle"
            and st_idle["mealPhase"] == ""
            and not st_idle["hasMealSvg"],
            json.dumps(st_idle),
        )

        # 2. Fast speed (0.4x) + 4-direction start (front/left/back/right -> front during snack -> return)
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
            page.wait_for_timeout(1150)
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

        # 3. Interruptions: rapid click, mid-action switch to feed, sleep/wake, visibilitychange
        page.evaluate("() => window.__TEEN_SNACK_QA__.setSpeedFactor(0.4)")
        for _ in range(4):
            page.evaluate("() => window.__TEEN_SNACK_QA__.playSnack()")
            page.wait_for_timeout(40)
        page.evaluate("() => window.__TEEN_SNACK_QA__.playExisting('feed')")
        page.wait_for_timeout(120)
        st_switch = page.evaluate("() => window.__TEEN_SNACK_QA__.getProtoState()")
        check(
            "3a_rapid_and_switch_cleanup",
            st_switch["action"] == "feed" and not st_switch["hasMealSvg"],
            json.dumps(st_switch),
        )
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

        # 4. prefers-reduced-motion: reduce (real Chromium media emulation)
        reduced_ctx = browser.new_context(viewport={"width": 1100, "height": 860}, reduced_motion="reduce")
        rpage = reduced_ctx.new_page()
        rpage.goto(HTML_PATH.as_uri(), wait_until="load")
        rpage.wait_for_function("() => document.querySelector('#petAvatar .pet-illustration')?.dataset.teenLive === 'true'", timeout=10000)
        rpage.evaluate("() => window.__TEEN_SNACK_QA__.setSpeedFactor(1.0)")
        rpage.evaluate("() => window.__TEEN_SNACK_QA__.playSnack()")
        rpage.wait_for_timeout(150)
        anim_offer = rpage.evaluate("() => getComputedStyle(document.querySelector('#petAvatar .teen-meal-prop')).animationName")
        rpage.wait_for_timeout(1450)
        st_r_happy = rpage.evaluate("() => window.__TEEN_SNACK_QA__.getProtoState()")
        anim_happy = rpage.evaluate("() => getComputedStyle(document.querySelector('#petAvatar .teen-live canvas')).animationName")
        rpage.locator("#protoStage").screenshot(path=str(ART_DIR / "07-reduced-motion.png"))
        results["screenshots"].append("07-reduced-motion.png")
        rpage.wait_for_timeout(1100)
        st_r_idle = rpage.evaluate("() => window.__TEEN_SNACK_QA__.getProtoState()")
        check(
            "4_reduced_motion",
            anim_offer == "none"
            and anim_happy == "none"
            and st_r_happy["mealPhase"] == "happy"
            and st_r_idle["layerAction"] == "idle",
            json.dumps({"anim_offer": anim_offer, "anim_happy": anim_happy, "happy": st_r_happy["mealPhase"], "idle": st_r_idle["layerAction"]}),
        )
        reduced_ctx.close()

        # 5. bond30 ON during snack
        page.evaluate("() => window.__TEEN_SNACK_QA__.setBond30(true)")
        page.evaluate("() => window.__TEEN_SNACK_QA__.setSpeedFactor(1.0)")
        page.evaluate("() => window.__TEEN_SNACK_QA__.playSnack()")
        page.wait_for_timeout(1600)
        st_b30 = page.evaluate("() => window.__TEEN_SNACK_QA__.getProtoState()")
        check("5_bond30_on", st_b30["bond30"] == "on" and st_b30["mealPhase"] == "happy", json.dumps(st_b30))
        proto_stage.screenshot(path=str(ART_DIR / "06-bond30-happy.png"))
        results["screenshots"].append("06-bond30-happy.png")
        page.evaluate("() => window.__TEEN_SNACK_QA__.resetToIdle()")
        page.evaluate("() => window.__TEEN_SNACK_QA__.setBond30(false)")

        # 6. Non-target existing teen actions (feed, pet, rest, brush, ball)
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

        # Independent gap checks: interrupt active snack directly.
        import hashlib
        check("fixed_html_sha256", hashlib.sha256(HTML_PATH.read_bytes()).hexdigest() == "3c9b77ce31ae3bec1f70287544920e98e35e99d40ef2e4682937e5b8dc9e4dd9")
        page.evaluate("() => window.__TEEN_SNACK_QA__.setSpeedFactor(1.0)")
        page.evaluate("() => window.__TEEN_SNACK_QA__.playSnack()")
        page.wait_for_function("() => window.__TEEN_SNACK_QA__.getProtoState().mealPhase === 'bite-1'")
        page.evaluate("() => window.__TEEN_SNACK_QA__.toggleSleep(true)")
        page.wait_for_timeout(100)
        st = page.evaluate("() => window.__TEEN_SNACK_QA__.getProtoState()")
        check("gap_direct_sleep", st["action"] == "" and not st["hasMealSvg"] and st["mealPhase"] == "", json.dumps(st))
        page.evaluate("() => window.__TEEN_SNACK_QA__.toggleSleep(false)")
        page.wait_for_timeout(2800)
        st = page.evaluate("() => window.__TEEN_SNACK_QA__.getProtoState()")
        check("gap_wake_no_stale_timer", st["layerAction"] == "idle" and not st["hasMealSvg"], json.dumps(st))
        page.evaluate("() => window.__TEEN_SNACK_QA__.playSnack()")
        page.wait_for_function("() => window.__TEEN_SNACK_QA__.getProtoState().mealPhase === 'bite-1'")
        page.evaluate("""() => {Object.defineProperty(document,'hidden',{configurable:true,value:true}); Object.defineProperty(document,'visibilityState',{configurable:true,value:'hidden'}); document.dispatchEvent(new Event('visibilitychange'));}""")
        page.wait_for_timeout(100)
        st = page.evaluate("() => window.__TEEN_SNACK_QA__.getProtoState()")
        check("gap_hidden_event_cleanup", st["action"] == "" and not st["hasMealSvg"], json.dumps(st))
        page.evaluate("""() => {delete document.hidden; delete document.visibilityState; document.dispatchEvent(new Event('visibilitychange'));}""")
        page.wait_for_timeout(2800)
        st = page.evaluate("() => window.__TEEN_SNACK_QA__.getProtoState()")
        check("gap_visible_no_stale_timer", st["layerAction"] == "idle" and not st["hasMealSvg"], json.dumps(st))

        # 7. Console/runtime errors check (no product code touched)
        check("7_zero_console_errors", len(console_errors) == 0, json.dumps(console_errors))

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
