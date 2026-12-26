#!/usr/bin/env python3
"""Self-QA script for PET-SNACK-ANIMAL-R1 independent prototype."""
import hashlib
import http.server
import json
import os
import socketserver
import subprocess
import sys
import threading
from pathlib import Path

from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[2]
PROTO_DIR = Path(__file__).resolve().parent
EVIDENCE_DIR = PROTO_DIR / "evidence"
EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(REPO_ROOT), **kwargs)

    def log_message(self, format, *args):
        pass


def start_server():
    httpd = socketserver.TCPServer(("127.0.0.1", 0), QuietHandler)
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd, port


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_base_assets_identity():
    base_sha = "ec1bfe960b758fc8a1af8d320fd980b3fca8bf95"
    protected = [
        "pet-game.js",
        "pet-game.css",
        "pet-hq.css",
        "pet-bond30.css",
        "pet-sleep.css",
        "pet-brush.css",
        "pet-illustration.js",
        "assets/hq-baby/animal-base.webp",
        "assets/hq-baby/animal-face.webp",
        "assets/hq-baby/animal-motion.webp",
        "assets/hq-baby/animal-food.webp",
        "assets/bond30/baby-animal.svg",
        "assets/pet-baby-food-types.svg",
        "assets/animal-sleep.webp",
        "assets/animal-drowsy-mouth.webp",
    ]
    results = []
    for rel in protected:
        disk_sha = sha256_file(REPO_ROOT / rel)
        git_bytes = subprocess.check_output(["git", "show", f"{base_sha}:{rel}"], cwd=REPO_ROOT)
        git_sha = hashlib.sha256(git_bytes).hexdigest()
        assert disk_sha == git_sha, f"Asset modified! {rel}: disk={disk_sha} != git={git_sha}"
        results.append({"file": rel, "sha256": disk_sha, "bytes": len(git_bytes), "identical": True})
    return results


def diff_pixels(img_a: Path, img_b: Path) -> int:
    a = Image.open(img_a).convert("RGBA")
    b = Image.open(img_b).convert("RGBA")
    diff = ImageChops.difference(a, b)
    # Count pixels where any channel differs by > 12
    px = diff.getdata()
    return sum(1 for r, g, bl, al in px if max(r, g, bl, al) > 12)


def main():
    httpd, port = start_server()
    url = f"http://127.0.0.1:{port}/prototype/pet-snack-animal-r1/index.html"
    report = {
        "url": url,
        "checks": {},
        "asset_identity": [],
        "evidence_pngs": [],
        "console_errors": [],
        "page_errors": [],
        "failed_requests": [],
    }

    try:
        report["asset_identity"] = check_base_assets_identity()
        report["checks"]["asset_identity"] = f"PASS ({len(report['asset_identity'])} files byte-identical to { 'ec1bfe96' })"

        with sync_playwright() as p:
            browser = p.chromium.launch()
            context = browser.new_context(viewport={"width": 980, "height": 820})
            page = context.new_page()

            page.on("console", lambda m: report["console_errors"].append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: report["page_errors"].append(str(e)))
            page.on("requestfailed", lambda r: report["failed_requests"].append(f"{r.url}: {r.failure}"))
            page.on("response", lambda r: report["failed_requests"].append(f"{r.status} {r.url}") if r.status >= 400 else None)

            page.goto(url, wait_until="networkidle")
            page.wait_for_selector(".pet-character")

            # Helper to capture #petRoom
            def snap(filename: str) -> Path:
                out = EVIDENCE_DIR / filename
                page.locator("#petRoom").screenshot(path=str(out))
                report["evidence_pngs"].append({
                    "file": f"prototype/pet-snack-animal-r1/evidence/{filename}",
                    "bytes": out.stat().st_size,
                    "sha256": sha256_file(out),
                })
                return out

            # T1: Idle baseline & Snack -> Happy -> Idle return
            p_idle = snap("01_idle_front_bond30.png")
            page.click("#btnSnack")
            page.wait_for_timeout(180)
            st_chew = page.evaluate("() => window.__PET_SNACK_R1__.getState()")
            assert st_chew["mood"] == "food" and st_chew["visualAction"] == "snack" and st_chew["snackPhase"] == "chew", st_chew
            snack_disp = page.locator(".pet-care-snack").evaluate("el => getComputedStyle(el).display")
            food_disp = page.locator(".pet-care-food").evaluate("el => getComputedStyle(el).display")
            assert snack_disp == "block" and food_disp == "none", f"snack={snack_disp}, food={food_disp}"
            p_snack_chew_live = snap("03_snack_offer_chew.png")

            # Wait for happy phase (~1150ms -> check at 1400ms)
            page.wait_for_timeout(1250)
            st_happy = page.evaluate("() => window.__PET_SNACK_R1__.getState()")
            assert st_happy["snackPhase"] == "happy", st_happy
            emote_disp = page.locator(".pet-art-emote").evaluate("el => getComputedStyle(el).display")
            assert emote_disp == "block", f"emote={emote_disp}"
            p_snack_happy = snap("04_snack_happy_joy.png")

            # Wait for idle return (~2250ms total -> check at 2500ms)
            page.wait_for_timeout(1200)
            st_after = page.evaluate("() => window.__PET_SNACK_R1__.getState()")
            assert st_after["mood"] == "idle" and st_after["visualAction"] == "" and st_after["snackPhase"] == "", st_after
            report["checks"]["T1_idle_snack_happy_idle"] = "PASS"

            # T2: Feed vs Snack comparison
            page.click("#btnFeed")
            page.wait_for_timeout(180)
            st_feed = page.evaluate("() => window.__PET_SNACK_R1__.getState()")
            assert st_feed["mood"] == "food" and st_feed["visualAction"] == "", st_feed
            food_disp2 = page.locator(".pet-care-food").evaluate("el => getComputedStyle(el).display")
            snack_disp2 = page.locator(".pet-care-snack").evaluate("el => getComputedStyle(el).display")
            assert food_disp2 == "block" and snack_disp2 == "none", f"food={food_disp2}, snack={snack_disp2}"
            p_feed_chew = snap("02_feed_offer_chew.png")
            page.wait_for_timeout(1800)

            diff_feed_vs_snack = diff_pixels(p_feed_chew, p_snack_chew_live)
            diff_feed_vs_happy = diff_pixels(p_feed_chew, p_snack_happy)
            assert diff_feed_vs_snack > 50, f"Feed and snack chew look too similar: diff_px={diff_feed_vs_snack}"
            assert diff_feed_vs_happy > 50, f"Feed and snack happy look too similar: diff_px={diff_feed_vs_happy}"
            report["checks"]["T2_feed_vs_snack_diff"] = f"PASS (chew_diff_px={diff_feed_vs_snack}, happy_diff_px={diff_feed_vs_happy})"

            # T3: Rapid tap / Mid-action switching
            page.click("#btnSnack")
            page.wait_for_timeout(150)
            page.click("#btnFeed")
            page.wait_for_timeout(150)
            page.click("#btnBrush")
            page.wait_for_timeout(150)
            page.click("#btnSnack")
            page.wait_for_timeout(150)
            st_rapid = page.evaluate("() => window.__PET_SNACK_R1__.getState()")
            assert st_rapid["mood"] == "food" and st_rapid["visualAction"] == "snack", st_rapid
            page.wait_for_timeout(2400)
            st_rapid_end = page.evaluate("() => window.__PET_SNACK_R1__.getState()")
            assert st_rapid_end["mood"] == "idle" and st_rapid_end["visualAction"] == "", st_rapid_end
            report["checks"]["T3_rapid_switch"] = f"PASS (seq={st_rapid_end['sequence']})"

            # T4: Sleep / Wake
            page.click('[data-force-sleep="sleep"]')
            page.wait_for_timeout(120)
            bond_vis_sleep = page.locator(".bond30-layer").evaluate("el => getComputedStyle(el).visibility")
            zzz_disp = page.locator(".pet-sleep-zzz").evaluate("el => getComputedStyle(el).display")
            assert bond_vis_sleep == "hidden" and zzz_disp == "block", f"bond={bond_vis_sleep}, zzz={zzz_disp}"
            snap("05_sleep_bond30_hidden.png")

            # Tap snack while sleeping -> wake -> snack -> idle
            page.click("#btnSnack")
            page.wait_for_timeout(150)
            st_waking = page.evaluate("() => window.__PET_SNACK_R1__.getState()")
            assert st_waking["sleepState"] == "wake", st_waking
            page.wait_for_timeout(850)
            st_woke_snack = page.evaluate("() => window.__PET_SNACK_R1__.getState()")
            assert st_woke_snack["sleepState"] == "" and st_woke_snack["visualAction"] == "snack", st_woke_snack
            page.wait_for_timeout(2400)
            st_woke_idle = page.evaluate("() => window.__PET_SNACK_R1__.getState()")
            bond_vis_awake = page.locator(".bond30-layer").evaluate("el => getComputedStyle(el).visibility")
            assert st_woke_idle["mood"] == "idle" and bond_vis_awake == "visible", (st_woke_idle, bond_vis_awake)
            report["checks"]["T4_sleep_wake"] = "PASS"

            # T5: Direction changes
            for d in ["left", "back", "right", "front"]:
                page.click(f'[data-dir="{d}"]')
                st_d = page.evaluate("() => window.__PET_SNACK_R1__.getState()")
                assert st_d["direction"] == d, st_d
            # Trigger snack from back -> auto turns front
            page.click('[data-dir="back"]')
            page.click("#btnSnack")
            st_d_snack = page.evaluate("() => window.__PET_SNACK_R1__.getState()")
            assert st_d_snack["direction"] == "front", st_d_snack
            page.wait_for_timeout(2400)
            report["checks"]["T5_direction_changes"] = "PASS"

            # T6: Bond30 ON/OFF toggle + clipping check
            page.click('[data-bond30="off"]')
            assert page.locator(".bond30-layer").evaluate("el => el.hidden") is True
            page.click("#btnFreezeHappy")
            page.wait_for_timeout(80)
            snap("06_snack_happy_bond30_off.png")
            page.click("#btnUnfreeze")
            page.click('[data-bond30="on"]')
            assert page.locator(".bond30-layer").evaluate("el => el.hidden") is False
            report["checks"]["T6_bond30_toggle"] = "PASS"

            # T7: Mobile viewport (390x844) + clipping check
            page.set_viewport_size({"width": 390, "height": 844})
            page.click("#btnFreezeHappy")
            page.wait_for_timeout(100)
            overflow = page.evaluate("() => document.documentElement.scrollWidth > document.documentElement.clientWidth")
            boxes = page.evaluate("""() => {
                const room = document.getElementById('petRoom').getBoundingClientRect();
                const ch = document.querySelector('.pet-character').getBoundingClientRect();
                const snack = document.querySelector('.pet-care-snack').getBoundingClientRect();
                return { room, ch, snack };
            }""")
            assert not overflow, "Horizontal overflow on 390px mobile!"
            assert boxes["ch"]["left"] >= boxes["room"]["left"] and boxes["ch"]["right"] <= boxes["room"]["right"], boxes
            snap("07_mobile_390_snack_happy.png")
            page.click("#btnUnfreeze")
            page.set_viewport_size({"width": 980, "height": 820})
            report["checks"]["T7_mobile_390_no_clip"] = "PASS"

            # T8: Visibility hidden -> visible recovery
            page.click("#btnSnack")
            page.wait_for_timeout(150)
            page.evaluate("""() => {
                Object.defineProperty(document, 'hidden', { configurable: true, get: () => true });
                document.dispatchEvent(new Event('visibilitychange'));
            }""")
            st_hid = page.evaluate("() => window.__PET_SNACK_R1__.getState()")
            assert st_hid["paused"] is True, st_hid
            page.evaluate("""() => {
                Object.defineProperty(document, 'hidden', { configurable: true, get: () => false });
                document.dispatchEvent(new Event('visibilitychange'));
            }""")
            st_vis = page.evaluate("() => window.__PET_SNACK_R1__.getState()")
            assert st_vis["paused"] is False and st_vis["mood"] == "idle", st_vis
            report["checks"]["T8_visibility_recovery"] = "PASS"

            # T9: Representative Fallback (yokai baby)
            page.click('[data-species="yokai"]')
            page.wait_for_timeout(100)
            page.click("#btnSnack")
            page.wait_for_timeout(180)
            st_yokai = page.evaluate("() => window.__PET_SNACK_R1__.getState()")
            assert st_yokai["species"] == "yokai" and st_yokai["visualAction"] == "" and st_yokai["lastEvent"] == "snack-fallback-feed", st_yokai
            y_food = page.locator(".pet-care-food").evaluate("el => getComputedStyle(el).display")
            y_snack = page.locator(".pet-care-snack").evaluate("el => getComputedStyle(el).display")
            assert y_food == "block" and y_snack == "none", f"yokai food={y_food}, snack={y_snack}"
            snap("08_yokai_fallback_feed.png")
            page.wait_for_timeout(1800)
            st_yokai_end = page.evaluate("() => window.__PET_SNACK_R1__.getState()")
            assert st_yokai_end["mood"] == "idle", st_yokai_end
            report["checks"]["T9_yokai_fallback"] = "PASS"

            assert len(report["console_errors"]) == 0, report["console_errors"]
            assert len(report["page_errors"]) == 0, report["page_errors"]
            assert len(report["failed_requests"]) == 0, report["failed_requests"]
            report["checks"]["zero_runtime_errors"] = "PASS"

            browser.close()
    finally:
        httpd.shutdown()

    out_json = PROTO_DIR / "qa_report.json"
    out_json.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report["checks"], ensure_ascii=False, indent=2))
    print(f"Report written to {out_json}")


if __name__ == "__main__":
    main()
