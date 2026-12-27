#!/usr/bin/env python3
"""Self-QA script for PET-STORYBOOK-ANIMAL-R1 independent prototype + standalone file:// check."""
import hashlib
import http.server
import json
import socketserver
import subprocess
import threading
from pathlib import Path

from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[2]
PROTO_DIR = Path(__file__).resolve().parent
EVIDENCE_DIR = PROTO_DIR / "evidence"
EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
STANDALONE_HTML = REPO_ROOT / "artifacts" / "pet-storybook-animal-r1-human-qa.html"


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


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_protected_identity():
    base_sha = "edac0c551c68fc41b38678d7edef2ba375afc753"
    protected = [
        "pet-game.js",
        "pet-game.css",
        "pet-snack.css",
        "pet-illustration.js",
        "db.js",
        "index.html",
        "service-worker.js",
        "assets/hq-baby/animal-base.webp",
        "assets/hq-baby/animal-face.webp",
        "assets/hq-baby/animal-motion.webp",
        "assets/hq-baby/animal-food.webp",
        "assets/bond30/baby-animal.svg",
    ]
    out = []
    for rel in protected:
        disk_sha = sha256_file(REPO_ROOT / rel)
        git_bytes = subprocess.check_output(["git", "show", f"{base_sha}:{rel}"], cwd=REPO_ROOT)
        git_sha = hashlib.sha256(git_bytes).hexdigest()
        assert disk_sha == git_sha, f"Protected file modified! {rel}"
        out.append({"file": rel, "bytes": len(git_bytes), "sha256": disk_sha})
    return out


def diff_pixels(img_a: Path, img_b: Path) -> int:
    a = Image.open(img_a).convert("RGBA")
    b = Image.open(img_b).convert("RGBA")
    diff = ImageChops.difference(a, b)
    return sum(1 for r, g, bl, al in diff.get_flattened_data() if max(r, g, bl, al) > 12)


def main():
    httpd, port = start_server()
    url = f"http://127.0.0.1:{port}/prototype/pet-storybook-animal-r1/index.html"
    report = {
        "url": url,
        "checks": {},
        "protected_files": [],
        "evidence_pngs": [],
        "console_errors": [],
        "page_errors": [],
        "failed_requests": [],
    }

    try:
        report["protected_files"] = check_protected_identity()
        report["checks"]["T0_protected_identity"] = f"PASS ({len(report['protected_files'])} files identical to edac0c55)"

        with sync_playwright() as p:
            browser = p.chromium.launch()
            ctx = browser.new_context(viewport={"width": 980, "height": 840})
            page = ctx.new_page()
            page.on("console", lambda m: report["console_errors"].append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: report["page_errors"].append(str(e)))
            page.on("requestfailed", lambda r: report["failed_requests"].append(f"{r.url}:{r.failure}"))
            page.on("response", lambda r: report["failed_requests"].append(f"HTTP{r.status}:{r.url}") if r.status >= 400 else None)

            page.goto(url, wait_until="networkidle")
            page.wait_for_selector(".pet-character")

            def snap(name: str) -> Path:
                out = EVIDENCE_DIR / name
                page.locator("#petRoom").screenshot(path=str(out))
                report["evidence_pngs"].append({
                    "file": f"prototype/pet-storybook-animal-r1/evidence/{name}",
                    "bytes": out.stat().st_size,
                    "sha256": sha256_file(out),
                })
                return out

            # T1: Normal 3.2s storybook run -> idle return
            snap("01_idle_front_bond30.png")
            page.click("#btnStorybook")
            page.wait_for_timeout(200)
            st_read = page.evaluate("() => window.__PET_STORYBOOK_R1__.getState()")
            assert st_read["mood"] == "calm" and st_read["visualAction"] == "storybook" and st_read["sbPhase"] == "read", st_read
            assert page.locator(".pet-care-storybook").evaluate("e => getComputedStyle(e).display") == "block"
            page.wait_for_timeout(1200)
            st_page = page.evaluate("() => window.__PET_STORYBOOK_R1__.getState()")
            assert st_page["sbPhase"] == "page", st_page
            page.wait_for_timeout(1100)
            st_react = page.evaluate("() => window.__PET_STORYBOOK_R1__.getState()")
            assert st_react["sbPhase"] == "react", st_react
            page.wait_for_timeout(1100)
            st_end = page.evaluate("() => window.__PET_STORYBOOK_R1__.getState()")
            assert st_end["mood"] == "idle" and st_end["visualAction"] == "" and st_end["sbPhase"] == "", st_end
            assert page.locator(".pet-care-storybook").evaluate("e => getComputedStyle(e).display") == "none"
            report["checks"]["T1_normal_3200ms_complete_idle"] = "PASS"

            # T2: Old calm vs Storybook freeze PNG comparison
            page.click("#btnFreezeOldCalm")
            page.wait_for_timeout(80)
            p_old = snap("02_old_calm_rest.png")
            page.click("#btnFreezeRead")
            page.wait_for_timeout(80)
            p_read = snap("03_storybook_front_read.png")
            page.click("#btnFreezePage")
            page.wait_for_timeout(80)
            snap("04_storybook_front_page.png")
            page.click("#btnFreezeReact")
            page.wait_for_timeout(80)
            snap("05_storybook_front_react.png")
            page.click("#btnUnfreeze")
            diff_old_vs_sb = diff_pixels(p_old, p_read)
            assert diff_old_vs_sb > 200, f"Old calm vs storybook too similar: {diff_old_vs_sb}"
            report["checks"]["T2_old_calm_vs_storybook_diff"] = f"PASS (diff_px={diff_old_vs_sb})"

            # T3: 4-direction placement & layering
            for idx, (d, exp_z, fname) in enumerate([
                ("left", "3", "06_storybook_left.png"),
                ("back", "-1", "07_storybook_back.png"),
                ("right", "3", "08_storybook_right.png"),
            ]):
                page.click(f'[data-dir="{d}"]')
                page.click("#btnFreezeRead")
                page.wait_for_timeout(80)
                z = page.locator(".pet-care-storybook").evaluate("e => getComputedStyle(e).zIndex")
                assert z == exp_z, f"dir={d} expected zIndex={exp_z}, got {z}"
                snap(fname)
                page.click("#btnUnfreeze")
            page.click('[data-dir="front"]')
            report["checks"]["T3_4dir_layering"] = "PASS"

            # T4: Fast mode, rapid tap, mid-switch (storybook -> snack -> feed -> rest -> idle)
            page.click('[data-speed="fast"]')
            page.click("#btnStorybook")
            page.wait_for_timeout(80)
            page.click("#btnStorybook")
            page.wait_for_timeout(80)
            page.click("#btnSnack")
            page.wait_for_timeout(100)
            st_snk = page.evaluate("() => window.__PET_STORYBOOK_R1__.getState()")
            assert st_snk["visualAction"] == "snack" and st_snk["sbPhase"] == "", st_snk
            page.click("#btnFeed")
            page.wait_for_timeout(80)
            page.click("#btnRest")
            page.wait_for_timeout(80)
            page.click("#btnIdle")
            st_clr = page.evaluate("() => window.__PET_STORYBOOK_R1__.getState()")
            assert st_clr["mood"] == "idle" and st_clr["visualAction"] == "" and st_clr["sbPhase"] == "", st_clr
            report["checks"]["T4_rapid_switch_and_snack_preserved"] = "PASS"

            # T5: Sleep/wake conflict & wake-cancel
            page.click('[data-force-sleep="sleep"]')
            assert page.locator(".pet-care-storybook").evaluate("e => getComputedStyle(e).display") == "none"
            page.click("#btnStorybook")
            page.wait_for_timeout(60)
            assert page.evaluate("() => window.__PET_STORYBOOK_R1__.getState().sleepState") == "wake"
            # Cancel wake via direction change
            page.click('[data-dir="left"]')
            page.wait_for_timeout(250)
            st_wc = page.evaluate("() => window.__PET_STORYBOOK_R1__.getState()")
            assert st_wc["sleepState"] == "" and st_wc["mood"] == "idle" and st_wc["direction"] == "left", st_wc
            page.click('[data-dir="front"]')
            # Full sleep -> storybook -> wake -> storybook -> idle
            page.click('[data-force-sleep="sleep"]')
            page.click("#btnStorybook")
            page.wait_for_timeout(900)
            st_done = page.evaluate("() => window.__PET_STORYBOOK_R1__.getState()")
            assert st_done["sleepState"] == "" and st_done["mood"] == "idle", st_done
            report["checks"]["T5_sleep_wake_and_cancel"] = "PASS"

            # T6: Home view (.pet-small) & visibilitychange recovery
            page.click('[data-view="home"]')
            page.click("#btnFreezeRead")
            page.wait_for_timeout(80)
            assert page.locator(".pet-character.pet-small").count() == 1
            snap("09_home_small_storybook.png")
            page.click("#btnUnfreeze")
            page.click("#btnStorybook")
            page.wait_for_timeout(60)
            page.evaluate("""() => {
                Object.defineProperty(document, 'hidden', { configurable: true, get: () => true });
                document.dispatchEvent(new Event('visibilitychange'));
            }""")
            assert page.evaluate("() => window.__PET_STORYBOOK_R1__.getState().paused") is True
            page.evaluate("""() => {
                Object.defineProperty(document, 'hidden', { configurable: true, get: () => false });
                document.dispatchEvent(new Event('visibilitychange'));
            }""")
            st_vis = page.evaluate("() => window.__PET_STORYBOOK_R1__.getState()")
            assert st_vis["paused"] is False and st_vis["mood"] == "idle", st_vis
            page.click('[data-view="room"]')
            report["checks"]["T6_home_view_and_visibility"] = "PASS"

            # T7: Mobile 390x844 & bond30 toggle
            page.set_viewport_size({"width": 390, "height": 844})
            page.click("#btnFreezeRead")
            page.wait_for_timeout(80)
            assert not page.evaluate("() => document.documentElement.scrollWidth > document.documentElement.clientWidth")
            page.click('[data-bond30="off"]')
            assert page.locator(".bond30-layer").evaluate("e => e.hidden") is True
            page.click('[data-bond30="on"]')
            assert page.locator(".bond30-layer").evaluate("e => e.hidden") is False
            page.click("#btnUnfreeze")
            page.set_viewport_size({"width": 980, "height": 840})
            report["checks"]["T7_mobile_390_and_bond30"] = "PASS"

            # T8: Representative fallback (yokai:baby)
            page.click('[data-species="yokai"]')
            page.click("#btnStorybook")
            page.wait_for_timeout(80)
            st_yk = page.evaluate("() => window.__PET_STORYBOOK_R1__.getState()")
            assert st_yk["lastEvent"] == "storybook-fallback-calm" and st_yk["visualAction"] == "", st_yk
            assert page.locator(".pet-care-storybook").evaluate("e => getComputedStyle(e).display") == "none"
            snap("10_yokai_fallback_calm.png")
            page.wait_for_timeout(700)
            assert page.evaluate("() => window.__PET_STORYBOOK_R1__.getState().mood") == "idle"
            report["checks"]["T8_yokai_fallback"] = "PASS"
            ctx.close()

            # T9: prefers-reduced-motion: reduce
            rm_ctx = browser.new_context(viewport={"width": 980, "height": 840}, reduced_motion="reduce")
            rm_page = rm_ctx.new_page()
            rm_page.on("console", lambda m: report["console_errors"].append(m.text) if m.type == "error" else None)
            rm_page.on("pageerror", lambda e: report["page_errors"].append(str(e)))
            rm_page.goto(url, wait_until="networkidle")
            rm_page.click("#btnStorybook")
            rm_page.wait_for_timeout(120)
            rm = rm_page.evaluate("""() => ({
                ill: getComputedStyle(document.querySelector('.pet-illustration')).animationName,
                book: getComputedStyle(document.querySelector('.pet-care-storybook')).animationName,
                bookOp: getComputedStyle(document.querySelector('.pet-care-storybook')).opacity,
                leafOp: getComputedStyle(document.querySelector('.pet-storybook-page')).opacity
            })""")
            assert rm["ill"] == "none" and rm["book"] == "none" and rm["bookOp"] == "1" and rm["leafOp"] == "0", rm
            rm_ctx.close()
            report["checks"]["T9_reduced_motion"] = "PASS"

            # T10: Standalone file:// verification (zero external requests)
            sa_ctx = browser.new_context(viewport={"width": 390, "height": 844})
            sa_page = sa_ctx.new_page()
            sa_reqs = []
            sa_page.on("request", lambda r: sa_reqs.append(r.url))
            sa_page.on("console", lambda m: report["console_errors"].append(m.text) if m.type == "error" else None)
            sa_page.on("pageerror", lambda e: report["page_errors"].append(str(e)))
            f_uri = STANDALONE_HTML.resolve().as_uri()
            sa_page.goto(f_uri, wait_until="load")
            sa_page.click('[data-speed="fast"]')
            sa_page.click("#btnStorybook")
            sa_page.wait_for_function("() => window.__PET_STORYBOOK_R1__.getState().mood === 'idle'", timeout=3000)
            non_data = [u for u in sa_reqs if not u.startswith("data:")]
            assert non_data == [f_uri], f"External requests in standalone: {non_data}"
            sa_ctx.close()
            report["checks"]["T10_standalone_file_uri"] = "PASS"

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


if __name__ == "__main__":
    main()
