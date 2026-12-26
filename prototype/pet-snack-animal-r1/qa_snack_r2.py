#!/usr/bin/env python3
"""Targeted R2 Playwright QA for wake-cancel, visibility boundary, and prefers-reduced-motion."""
import http.server
import json
import socketserver
import threading
from pathlib import Path
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[2]
PROTO_DIR = Path(__file__).resolve().parent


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


def main():
    httpd, port = start_server()
    url = f"http://127.0.0.1:{port}/prototype/pet-snack-animal-r1/index.html"
    report = {"url": url, "checks": {}, "errors": []}

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()

            # 1) Wake-cancel & visibility boundary tests
            page = browser.new_page(viewport={"width": 980, "height": 820})
            page.on("console", lambda m: report["errors"].append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: report["errors"].append(str(e)))
            page.goto(url, wait_until="networkidle")

            # R2-1: sleep -> snack -> dir change during wake
            page.click('[data-force-sleep="sleep"]')
            page.click("#btnSnack")
            page.wait_for_timeout(150)
            assert page.evaluate("() => window.__PET_SNACK_R1__.getState().sleepState") == "wake"
            page.click('[data-dir="left"]')
            st1 = page.evaluate("() => window.__PET_SNACK_R1__.getState()")
            assert st1["sleepState"] == "" and st1["mood"] == "idle" and st1["direction"] == "left", st1
            page.wait_for_timeout(900)
            st1_after = page.evaluate("() => window.__PET_SNACK_R1__.getState()")
            assert st1_after["sleepState"] == "" and st1_after["mood"] == "idle" and st1_after["direction"] == "left", st1_after
            report["checks"]["R2_1_wake_cancel_dir"] = "PASS"

            # R2-2: sleep -> snack -> returnToIdle (#btnIdle) during wake
            page.click('[data-force-sleep="sleep"]')
            page.click("#btnSnack")
            page.wait_for_timeout(150)
            assert page.evaluate("() => window.__PET_SNACK_R1__.getState().sleepState") == "wake"
            page.click("#btnIdle")
            st2 = page.evaluate("() => window.__PET_SNACK_R1__.getState()")
            assert st2["sleepState"] == "" and st2["mood"] == "idle", st2
            page.wait_for_timeout(900)
            st2_after = page.evaluate("() => window.__PET_SNACK_R1__.getState()")
            assert st2_after["sleepState"] == "" and st2_after["mood"] == "idle", st2_after
            report["checks"]["R2_2_wake_cancel_idle"] = "PASS"

            # R2-3: sleep -> snack -> visibilitychange hidden->visible during wake
            page.click('[data-force-sleep="sleep"]')
            page.click("#btnSnack")
            page.wait_for_timeout(150)
            assert page.evaluate("() => window.__PET_SNACK_R1__.getState().sleepState") == "wake"
            page.evaluate("""() => {
                Object.defineProperty(document, 'hidden', { configurable: true, get: () => true });
                document.dispatchEvent(new Event('visibilitychange'));
            }""")
            page.evaluate("""() => {
                Object.defineProperty(document, 'hidden', { configurable: true, get: () => false });
                document.dispatchEvent(new Event('visibilitychange'));
            }""")
            st3 = page.evaluate("() => window.__PET_SNACK_R1__.getState()")
            assert st3["paused"] is False and st3["sleepState"] == "" and st3["mood"] == "idle", st3
            page.wait_for_timeout(900)
            st3_after = page.evaluate("() => window.__PET_SNACK_R1__.getState()")
            assert st3_after["sleepState"] == "" and st3_after["mood"] == "idle", st3_after
            report["checks"]["R2_3_wake_cancel_visibility"] = "PASS"

            # R2-4: Normal sleep -> snack -> complete -> idle regression
            page.click('[data-force-sleep="sleep"]')
            page.click("#btnSnack")
            page.wait_for_timeout(900)
            st4_mid = page.evaluate("() => window.__PET_SNACK_R1__.getState()")
            assert st4_mid["sleepState"] == "" and st4_mid["visualAction"] == "snack", st4_mid
            page.wait_for_timeout(2400)
            st4_end = page.evaluate("() => window.__PET_SNACK_R1__.getState()")
            assert st4_end["sleepState"] == "" and st4_end["mood"] == "idle", st4_end
            report["checks"]["R2_4_normal_sleep_snack_regression"] = "PASS"
            page.close()

            # 2) prefers-reduced-motion: reduce check
            rm_ctx = browser.new_context(viewport={"width": 980, "height": 820}, reduced_motion="reduce")
            rm_page = rm_ctx.new_page()
            rm_page.on("console", lambda m: report["errors"].append(m.text) if m.type == "error" else None)
            rm_page.on("pageerror", lambda e: report["errors"].append(str(e)))
            rm_page.goto(url, wait_until="networkidle")

            # Chew phase under reduced-motion
            rm_page.click("#btnSnack")
            rm_page.wait_for_timeout(120)
            chew_styles = rm_page.evaluate("""() => {
                const ill = getComputedStyle(document.querySelector('.pet-illustration'));
                const img = getComputedStyle(document.querySelector('.pet-art-image'));
                const snk = getComputedStyle(document.querySelector('.pet-care-snack'));
                return {
                    illAnim: ill.animationName,
                    imgAnim: img.animationName,
                    snkAnim: snk.animationName,
                    snkOpacity: snk.opacity
                };
            }""")
            assert chew_styles["illAnim"] == "none", chew_styles
            assert chew_styles["imgAnim"] == "none", chew_styles
            assert chew_styles["snkAnim"] == "none" and chew_styles["snkOpacity"] == "0", chew_styles

            # Happy phase under reduced-motion
            rm_page.wait_for_timeout(1250)
            happy_styles = rm_page.evaluate("""() => {
                const ill = getComputedStyle(document.querySelector('.pet-illustration'));
                const img = getComputedStyle(document.querySelector('.pet-art-image'));
                const emo = getComputedStyle(document.querySelector('.pet-art-emote'));
                return {
                    illAnim: ill.animationName,
                    imgAnim: img.animationName,
                    emoAnim: emo.animationName,
                    emoOpacity: emo.opacity
                };
            }""")
            assert happy_styles["illAnim"] == "none", happy_styles
            assert happy_styles["imgAnim"] == "none", happy_styles
            assert happy_styles["emoAnim"] == "none" and happy_styles["emoOpacity"] == "1", happy_styles
            report["checks"]["R2_5_reduced_motion"] = "PASS"
            rm_ctx.close()

            assert len(report["errors"]) == 0, report["errors"]
            report["checks"]["zero_runtime_errors"] = "PASS"
            browser.close()
    finally:
        httpd.shutdown()

    out_json = PROTO_DIR / "qa_r2_report.json"
    out_json.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report["checks"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
