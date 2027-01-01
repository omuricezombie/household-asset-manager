import hashlib
import json
import os
import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
HTML_PATH = ROOT / "qa" / "pet-feast-animal-baby-r1.html"
EVIDENCE_DIR = Path(os.environ.get("FEAST_QA_EVIDENCE_DIR", str(ROOT / "feast-qa")))


def wait_class(page, cls: str, timeout: int = 10000):
    page.wait_for_function(
        "(c) => document.querySelector('#stage').classList.contains(c)",
        arg=cls,
        timeout=timeout,
    )


def wait_idle(page, timeout: int = 10000):
    page.wait_for_function(
        "() => document.querySelector('#status').textContent === '待機'",
        timeout=timeout,
    )


def run_qa():
    assert HTML_PATH.exists(), f"Missing {HTML_PATH}"
    raw = HTML_PATH.read_bytes()
    sha256 = hashlib.sha256(raw).hexdigest()
    size_bytes = len(raw)
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)

    results = {
        "file": str(HTML_PATH.relative_to(ROOT)),
        "sha256": sha256,
        "bytes": size_bytes,
        "checks": {},
    }

    with sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(viewport={"width": 390, "height": 844})
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))

        page.goto(HTML_PATH.as_uri())
        wait_idle(page)

        # 1. 4-direction check + 30-day decoration check
        page.locator("#bond30").check()
        for i in range(4):
            page.locator(f'[data-dir="{i}"]').click()
            pos = page.locator("#pet").evaluate("e => parseFloat(e.style.backgroundPosition)")
            bpos = page.locator("#bond30Layer").evaluate("e => parseFloat(e.style.backgroundPosition)")
            bvis = page.locator("#bond30Layer").evaluate("e => getComputedStyle(e).visibility")
            bhidden = page.locator("#bond30Layer").evaluate("e => e.hidden")
            assert abs(pos - i * 100 / 3) < 0.05, f"pet dir {i} mismatch: {pos}"
            assert abs(bpos - i * 100 / 3) < 0.05, f"bond30 dir {i} mismatch: {bpos}"
            assert not bhidden and bvis == "visible", f"bond30 not visible at dir {i}"
        page.screenshot(path=str(EVIDENCE_DIR / "dir3-bond30.png"))
        results["checks"]["directions_4_and_bond30"] = "PASS"

        # 2. Existing foods regression (meal, snack, fruit) in new & old mode
        for food, count in [("meal", 3), ("snack", 2), ("fruit", 3)]:
            page.locator(f'button[data-food="{food}"]').click()
            wait_class(page, "preview")
            anim = page.locator(".apple").evaluate("e => getComputedStyle(e).animationName")
            assert anim == "mealPreview", f"{food} offer anim: {anim}"
            for i in range(1, count + 1):
                page.wait_for_function(
                    "(n) => document.querySelector('#stage').dataset.bite === String(n)",
                    arg=i,
                )
                assert page.locator("#holes circle").count() == i
            if food == "meal":
                d1 = page.locator("#foodShape path").nth(1).evaluate("e => getComputedStyle(e).display")
                assert d1 == "none", "meal meat should hide at final bite while bone stays"
                d0 = page.locator("#foodShape path").nth(0).evaluate("e => getComputedStyle(e).display")
                assert d0 != "none", "meal bone should remain visible"
            wait_class(page, "happy")
            spark = page.locator("#stage .spark").inner_text()
            assert spark == ("✿" if food == "snack" else "✦"), f"{food} spark: {spark}"
            if food == "snack":
                pet_anim = page.locator("#pet").evaluate("e => getComputedStyle(e).animationName")
                assert "snack290-happy-face" in pet_anim, f"snack anim: {pet_anim}"
                scolor = page.locator("#stage .spark").evaluate("e => getComputedStyle(e).color")
                assert scolor == "rgb(226, 109, 151)", f"snack spark color: {scolor}"
            wait_idle(page)

        page.locator("#mode").select_option("old")
        for food in ["meal", "snack", "fruit", "feast"]:
            page.locator(f'button[data-food="{food}"]').click()
            wait_class(page, "legacy")
            wait_class(page, "chew")
            assert page.locator("#stage").get_attribute("data-bite") == "0"
            wait_class(page, "happy")
            wait_idle(page)
        page.locator("#mode").select_option("new")
        results["checks"]["existing_meals_regression_and_legacy"] = "PASS"

        # 3. Feast normal completion (1x): 4 bites, plate kept visible, longer happy (>1400ms), natural idle
        page.locator("#speed").select_option("1")
        page.locator('button[data-food="feast"]').click()
        wait_class(page, "preview")
        assert page.locator("#status").inner_text() == "ごちそうをどうぞ"
        page.screenshot(path=str(EVIDENCE_DIR / "feast-offer.png"))

        for i in range(1, 5):
            page.wait_for_function(
                "(n) => document.querySelector('#stage').dataset.bite === String(n)",
                arg=i,
            )
            assert page.locator("#holes circle").count() == i, f"feast bite {i} holes mismatch"
            plate_vis = page.locator(".feast-plate").evaluate(
                "e => getComputedStyle(e).display !== 'none' && getComputedStyle(e).visibility === 'visible'"
            )
            assert plate_vis, f"feast plate disappeared at bite {i}"
            part_disp = page.locator(f'[data-feast-part="{i}"]').evaluate("e => getComputedStyle(e).display")
            assert part_disp == "none", f"feast part {i} did not hide at bite {i}"
            page.screenshot(path=str(EVIDENCE_DIR / f"feast-bite-{i}.png"))

        wait_class(page, "happy")
        t_happy_start = time.monotonic()
        assert page.locator("#status").inner_text() == "大満足"
        assert page.locator("#stage .spark").inner_text() == "★"
        page.screenshot(path=str(EVIDENCE_DIR / "feast-happy.png"))
        wait_idle(page)
        happy_elapsed_ms = (time.monotonic() - t_happy_start) * 1000
        assert happy_elapsed_ms >= 1350, f"feast happy too short: {happy_elapsed_ms:.1f}ms"
        results["checks"]["feast_normal_completion"] = f"PASS (happy={happy_elapsed_ms:.0f}ms)"

        # 4. Feast shortened completion (0.25x)
        page.locator("#speed").select_option("0.25")
        t_fast_start = time.monotonic()
        page.locator('button[data-food="feast"]').click()
        wait_class(page, "preview")
        for i in range(1, 5):
            page.wait_for_function(
                "(n) => document.querySelector('#stage').dataset.bite === String(n)",
                arg=i,
            )
        wait_class(page, "happy")
        wait_idle(page)
        fast_elapsed_ms = (time.monotonic() - t_fast_start) * 1000
        assert fast_elapsed_ms < 2000, f"fast mode took too long: {fast_elapsed_ms:.1f}ms"
        page.locator("#speed").select_option("1")
        results["checks"]["feast_shortened_completion"] = f"PASS (total={fast_elapsed_ms:.0f}ms)"

        # 5. Rapid clicks & mid-action switching & stop
        page.locator('button[data-food="feast"]').click()
        page.locator('button[data-food="feast"]').click()
        page.locator('button[data-food="snack"]').click()
        page.locator('button[data-food="feast"]').click()
        assert page.locator("#stage").get_attribute("data-food") == "feast"
        page.locator("#stop").click()
        wait_idle(page)
        page.wait_for_timeout(1200)
        assert page.locator("#status").inner_text() == "待機"
        results["checks"]["rapid_click_switch_stop"] = "PASS"

        # 6. Sleep & wake (including bond30 hidden during sleep and restored on wake)
        page.locator("#sleepBtn").click()
        page.wait_for_function("() => document.querySelector('#stage').dataset.sleepState === 'sleep'")
        assert page.locator("#status").inner_text() == "睡眠中"
        b_sleep_vis = page.locator("#bond30Layer").evaluate("e => getComputedStyle(e).visibility")
        assert b_sleep_vis == "hidden", f"bond30 should hide during sleep, got {b_sleep_vis}"
        zzz_disp = page.locator(".zzz").evaluate("e => getComputedStyle(e).display")
        assert zzz_disp == "block", "zzz should show during sleep"
        page.screenshot(path=str(EVIDENCE_DIR / "sleep-bond30.png"))

        page.locator("#wakeBtn").click()
        page.wait_for_function("() => document.querySelector('#stage').dataset.sleepState === 'wake'")
        wait_idle(page)
        b_wake_vis = page.locator("#bond30Layer").evaluate("e => getComputedStyle(e).visibility")
        assert b_wake_vis == "visible", "bond30 should restore after wake"
        results["checks"]["sleep_and_wake"] = "PASS"

        # 7. Visibility hide & restore (synthetic document.hidden + visibilitychange)
        page.locator('button[data-food="feast"]').click()
        wait_class(page, "preview")
        page.evaluate(
            """() => {
                Object.defineProperty(document, 'hidden', { configurable: true, get: () => true });
                document.dispatchEvent(new Event('visibilitychange'));
            }"""
        )
        wait_idle(page)
        page.evaluate(
            """() => {
                Object.defineProperty(document, 'hidden', { configurable: true, get: () => false });
                document.dispatchEvent(new Event('visibilitychange'));
            }"""
        )
        page.locator("#speed").select_option("0.25")
        page.locator('button[data-food="feast"]').click()
        wait_class(page, "happy")
        wait_idle(page)
        page.locator("#speed").select_option("1")
        results["checks"]["visibility_hide_and_restore"] = "PASS"

        # 8. Reduced motion
        rm_ctx = browser.new_context(viewport={"width": 390, "height": 844}, reduced_motion="reduce")
        rm_page = rm_ctx.new_page()
        rm_page.on("pageerror", lambda e: errors.append(str(e)))
        rm_page.goto(HTML_PATH.as_uri())
        rm_page.locator("#speed").select_option("0.25")
        rm_page.locator('button[data-food="feast"]').click()
        wait_class(rm_page, "happy")
        rm_anim = rm_page.locator("#pet").evaluate("e => getComputedStyle(e).animationName")
        assert rm_anim == "none", f"reduced motion pet anim: {rm_anim}"
        wait_idle(rm_page)
        rm_ctx.close()
        results["checks"]["reduced_motion"] = "PASS"

        assert not errors, f"Page errors detected: {errors}"
        results["checks"]["page_errors"] = "PASS (0 errors)"
        browser.close()

    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    run_qa()
