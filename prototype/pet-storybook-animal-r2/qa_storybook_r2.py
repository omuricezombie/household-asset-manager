#!/usr/bin/env python3
"""Diff-scoped Playwright self-QA for PET-STORYBOOK-ANIMAL-R2."""

from __future__ import annotations

import functools
import hashlib
import http.server
import json
import os
import socketserver
import subprocess
import threading
import time
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[2]
PROTO_DIR = Path(__file__).resolve().parent
EVIDENCE_DIR = PROTO_DIR / "evidence"
REPORT_PATH = PROTO_DIR / "qa_report.json"
STANDALONE_PATH = REPO_ROOT / "artifacts" / "pet-storybook-animal-r2-human-qa.html"

MAIN_SHA = "edac0c551c68fc41b38678d7edef2ba375afc753"
R1_SHA = "632a4fbe76b4bf738d20e3ac27ab54cc6775e633"

PROTECTED_FILES = [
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


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:  # noqa: A002
        pass


def start_server(root: Path):
    handler = functools.partial(QuietHandler, directory=str(root))
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd, port


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def check_protected_identity() -> list[dict]:
    results = []
    for rel in PROTECTED_FILES:
        local_path = REPO_ROOT / rel
        local_data = local_path.read_bytes()
        expected_data = subprocess.check_output(
            ["git", "show", f"{MAIN_SHA}:{rel}"], cwd=REPO_ROOT
        )
        if local_data != expected_data:
            raise AssertionError(f"Protected file modified vs {MAIN_SHA}: {rel}")
        results.append(
            {
                "file": rel,
                "bytes": len(local_data),
                "sha256": sha256_bytes(local_data),
            }
        )

    # Also verify R1 prototype files remain untouched vs R1_SHA
    r1_diff = subprocess.check_output(
        ["git", "diff", "--name-only", R1_SHA, "--", "prototype/pet-storybook-animal-r1"],
        cwd=REPO_ROOT,
        text=True,
    ).strip()
    if r1_diff:
        raise AssertionError(f"R1 prototype files modified: {r1_diff}")
    return results


def diff_pixels(img_a: Path, img_b: Path) -> int:
    with Image.open(img_a) as a, Image.open(img_b) as b:
        pa = a.convert("RGBA").getdata()
        pb = b.convert("RGBA").getdata()
        return sum(1 for ca, cb in zip(pa, pb) if ca != cb)


def attach_error_listeners(page, errors: list[str]) -> None:
    page.on("pageerror", lambda exc: errors.append(f"pageerror: {exc}"))
    page.on(
        "console",
        lambda msg: errors.append(f"console.{msg.type}: {msg.text}")
        if msg.type == "error"
        else None,
    )
    page.on(
        "response",
        lambda res: errors.append(f"http.{res.status}: {res.url}")
        if res.status >= 400
        else None,
    )


def get_book_visibility(page) -> dict:
    return page.evaluate(
        """() => {
            const dirs = ['front', 'left', 'back', 'right'];
            const out = {};
            for (const d of dirs) {
                const art = document.querySelector(`.pet-art-${d}`);
                const book = art ? art.querySelector('.pet-care-storybook') : null;
                if (!book) {
                    out[d] = { exists: false, display: 'missing', visible: false };
                } else {
                    const cs = getComputedStyle(book);
                    const rect = book.getBoundingClientRect();
                    out[d] = {
                        exists: true,
                        display: cs.display,
                        visible: cs.display !== 'none' && rect.width > 0 && rect.height > 0,
                    };
                }
            }
            return out;
        }"""
    )


def wait_idle(page, timeout_ms: int = 7000) -> dict:
    page.wait_for_function(
        "() => { const s = window.__PET_STORYBOOK_R2__.getState(); return s.visualAction === '' && s.sbPhase === '' && s.snackPhase === '' && !s.frozen; }",
        timeout=timeout_ms,
    )
    return page.evaluate("() => window.__PET_STORYBOOK_R2__.getState()")


def run_qa() -> dict:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    for old_png in EVIDENCE_DIR.glob("*.png"):
        old_png.unlink()

    protected_info = check_protected_identity()

    httpd, port = start_server(REPO_ROOT)
    url = f"http://127.0.0.1:{port}/prototype/pet-storybook-animal-r2/index.html"
    checks: dict[str, str] = {
        "T0_protected_identity": f"PASS ({len(protected_info)} files identical to {MAIN_SHA[:8]}; R1 untouched)",
    }
    errors: list[str] = []

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            context = browser.new_context(viewport={"width": 390, "height": 844})
            page = context.new_page()
            attach_error_listeners(page, errors)

            page.goto(url, wait_until="networkidle")
            page.wait_for_function(
                "() => Boolean(window.__PET_STORYBOOK_R2__ && window.__PET_STORYBOOK_R2__.getState().lastEvent === 'init')"
            )

            # Screenshot 01: idle front with bond30
            page.locator("#petRoom").screenshot(
                path=str(EVIDENCE_DIR / "01_idle_front_bond30.png")
            )

            # Screenshot 02: old calm rest freeze
            page.click("#btnFreezeOldCalm")
            page.wait_for_timeout(120)
            page.locator("#petRoom").screenshot(
                path=str(EVIDENCE_DIR / "02_old_calm_rest.png")
            )
            page.click("#btnUnfreeze")
            wait_idle(page)

            # Screenshot 03-05: frozen phases on front
            for btn_id, fname in [
                ("#btnFreezeRead", "03_storybook_front_read.png"),
                ("#btnFreezePage", "04_storybook_front_page.png"),
                ("#btnFreezeReact", "05_storybook_front_react.png"),
            ]:
                page.click(btn_id)
                page.wait_for_timeout(120)
                vis = get_book_visibility(page)
                assert vis["front"]["visible"] is True, f"front book not visible for {btn_id}: {vis}"
                for side in ("left", "back", "right"):
                    assert vis[side]["exists"] is False or vis[side]["display"] == "none", (
                        f"unexpected book on {side}: {vis}"
                    )
                page.locator("#petRoom").screenshot(path=str(EVIDENCE_DIR / fname))
            page.click("#btnUnfreeze")
            wait_idle(page)

            # T2: old calm vs storybook diff
            px_diff = diff_pixels(
                EVIDENCE_DIR / "02_old_calm_rest.png",
                EVIDENCE_DIR / "03_storybook_front_read.png",
            )
            assert px_diff > 500, f"Expected significant visual diff, got {px_diff}"
            checks["T2_old_calm_vs_storybook_diff"] = f"PASS (diff_px={px_diff})"

            # T1: 4-direction start -> front turn before book shown + normal 3.2s + fast 0.64s
            # Normal timing from front
            t0 = time.monotonic()
            page.click("#btnStorybook")
            st = page.evaluate("() => window.__PET_STORYBOOK_R2__.getState()")
            assert st["direction"] == "front", st
            assert st["visualAction"] == "storybook", st
            assert st["sbPhase"] == "read", st
            wait_idle(page, timeout_ms=6000)
            elapsed_normal = time.monotonic() - t0
            assert 2.8 <= elapsed_normal <= 4.8, f"Unexpected normal duration: {elapsed_normal:.2f}s"

            # Fast mode for left, back, right start
            page.click('[data-speed="fast"]')
            for d, fname in [
                ("left", "06_start_left_turned_front_read.png"),
                ("back", "07_start_back_turned_front_read.png"),
                ("right", "08_start_right_turned_front_read.png"),
            ]:
                page.click(f'[data-dir="{d}"]')
                st_before = page.evaluate("() => window.__PET_STORYBOOK_R2__.getState()")
                assert st_before["direction"] == d, st_before
                page.click("#btnStorybook")
                st_start = page.evaluate("() => window.__PET_STORYBOOK_R2__.getState()")
                assert st_start["direction"] == "front", f"Did not turn front from {d}: {st_start}"
                assert st_start["visualAction"] == "storybook", st_start
                assert st_start["sbPhase"] == "read", st_start
                vis = get_book_visibility(page)
                assert vis["front"]["visible"] is True, vis
                for side in ("left", "back", "right"):
                    assert not vis[side]["visible"], vis
                page.locator("#petRoom").screenshot(path=str(EVIDENCE_DIR / fname))
                wait_idle(page, timeout_ms=3000)
            checks["T1_4dir_front_turn_and_timing"] = (
                f"PASS (normal={elapsed_normal:.2f}s, fast 4-dir front-turn verified)"
            )

            # T3: mid-action direction change cancels storybook, no book on side/back
            page.click('[data-speed="normal"]')
            for side in ("left", "back", "right"):
                page.click('[data-dir="front"]')
                page.click("#btnStorybook")
                page.wait_for_timeout(200)
                page.click(f'[data-dir="{side}"]')
                st_mid = page.evaluate("() => window.__PET_STORYBOOK_R2__.getState()")
                assert st_mid["direction"] == side, st_mid
                assert st_mid["visualAction"] == "", st_mid
                assert st_mid["sbPhase"] == "", st_mid
                vis = get_book_visibility(page)
                for d_chk in ("front", "left", "back", "right"):
                    assert not vis[d_chk]["visible"], f"Book remained visible after dir={side}: {vis}"
                if side == "left":
                    page.locator("#petRoom").screenshot(
                        path=str(EVIDENCE_DIR / "09_mid_dir_cancel_left_idle.png")
                    )
            checks["T3_mid_dir_cancel_no_book_side_back"] = "PASS"

            # T4: rapid tap + other actions + snack preserved
            page.click('[data-speed="fast"]')
            page.click('[data-dir="front"]')
            for _ in range(5):
                page.click("#btnStorybook")
            wait_idle(page, timeout_ms=3000)

            for other_btn in ("#btnSnack", "#btnFeed", "#btnRest", "#btnIdle"):
                page.click("#btnStorybook")
                page.wait_for_timeout(40)
                page.click(other_btn)
                st_int = page.evaluate("() => window.__PET_STORYBOOK_R2__.getState()")
                assert st_int["sbPhase"] == "", f"sbPhase not cleared on {other_btn}: {st_int}"
                wait_idle(page, timeout_ms=3000)

            # Snack from left turns front and preserves snack motion
            page.click('[data-dir="left"]')
            page.click("#btnSnack")
            st_snack = page.evaluate("() => window.__PET_STORYBOOK_R2__.getState()")
            assert st_snack["direction"] == "front", st_snack
            assert st_snack["visualAction"] == "snack", st_snack
            page.wait_for_timeout(80)
            page.locator("#petRoom").screenshot(
                path=str(EVIDENCE_DIR / "10_snack_preserved.png")
            )
            wait_idle(page, timeout_ms=3000)
            checks["T4_rapid_and_snack_preserved"] = "PASS"

            # T5: sleep -> storybook wake + cancel during wake
            page.click('[data-force-sleep="sleep"]')
            st_sleep = page.evaluate("() => window.__PET_STORYBOOK_R2__.getState()")
            assert st_sleep["sleepState"] == "sleep", st_sleep
            page.click("#btnStorybook")
            page.wait_for_function(
                "() => window.__PET_STORYBOOK_R2__.getState().sleepState === '' && window.__PET_STORYBOOK_R2__.getState().visualAction === 'storybook'",
                timeout=3000,
            )
            wait_idle(page, timeout_ms=3000)

            # Cancel during wake
            page.click('[data-force-sleep="sleep"]')
            page.click("#btnStorybook")
            page.wait_for_timeout(40)
            page.click('[data-dir="right"]')
            st_wake_cancel = page.evaluate("() => window.__PET_STORYBOOK_R2__.getState()")
            assert st_wake_cancel["visualAction"] == "", st_wake_cancel
            assert st_wake_cancel["sbPhase"] == "", st_wake_cancel
            assert st_wake_cancel["direction"] == "right", st_wake_cancel
            vis = get_book_visibility(page)
            assert not any(v["visible"] for v in vis.values()), vis
            checks["T5_sleep_wake_and_cancel"] = "PASS"

            # T6: home view & visibility hidden/visible recovery
            page.click('[data-dir="front"]')
            page.click('[data-view="home"]')
            page.click("#btnStorybook")
            page.wait_for_timeout(80)
            vis_home = get_book_visibility(page)
            assert vis_home["front"]["visible"] is True, vis_home
            page.locator("#petRoom").screenshot(
                path=str(EVIDENCE_DIR / "11_home_view_storybook.png")
            )
            wait_idle(page, timeout_ms=3000)
            page.click('[data-view="room"]')

            page.click('[data-speed="normal"]')
            page.click("#btnStorybook")
            page.wait_for_timeout(120)
            page.evaluate(
                """() => {
                    Object.defineProperty(document, 'hidden', { configurable: true, get: () => true });
                    document.dispatchEvent(new Event('visibilitychange'));
                }"""
            )
            page.wait_for_timeout(80)
            st_hidden = page.evaluate("() => window.__PET_STORYBOOK_R2__.getState()")
            assert st_hidden["paused"] is True, st_hidden
            assert st_hidden["lastEvent"] == "visibility-hidden", st_hidden
            page.evaluate(
                """() => {
                    Object.defineProperty(document, 'hidden', { configurable: true, get: () => false });
                    document.dispatchEvent(new Event('visibilitychange'));
                }"""
            )
            st_resumed = wait_idle(page, timeout_ms=5000)
            assert st_resumed["paused"] is False, st_resumed
            checks["T6_home_view_and_visibility"] = "PASS"

            # T7: yokai:baby fallback
            page.click('[data-species="yokai"]')
            st_yokai = page.evaluate("() => window.__PET_STORYBOOK_R2__.getState()")
            assert st_yokai["species"] == "yokai", st_yokai
            page.click('[data-speed="fast"]')
            page.click("#btnStorybook")
            st_fb = page.evaluate("() => window.__PET_STORYBOOK_R2__.getState()")
            assert st_fb["mood"] == "calm", st_fb
            assert st_fb["lastEvent"] == "storybook-fallback-calm", st_fb
            vis_fb = get_book_visibility(page)
            assert not any(v["visible"] for v in vis_fb.values()), vis_fb
            page.locator("#petRoom").screenshot(
                path=str(EVIDENCE_DIR / "13_yokai_fallback_calm.png")
            )
            wait_idle(page, timeout_ms=3000)
            page.click('[data-species="animal"]')
            checks["T7_yokai_fallback"] = "PASS"

            context.close()

            # T8: prefers-reduced-motion: reduce
            rm_ctx = browser.new_context(
                viewport={"width": 390, "height": 844},
                reduced_motion="reduce",
            )
            rm_page = rm_ctx.new_page()
            attach_error_listeners(rm_page, errors)
            rm_page.goto(url, wait_until="networkidle")
            rm_page.click('[data-speed="fast"]')
            rm_page.click("#btnStorybook")
            rm_page.wait_for_timeout(80)
            anim_name = rm_page.evaluate(
                """() => {
                    const el = document.querySelector('.pet-art-front .pet-care-storybook');
                    return el ? getComputedStyle(el).animationName : 'missing';
                }"""
            )
            assert anim_name == "none", f"Expected reduced-motion animation none, got {anim_name}"
            rm_page.locator("#petRoom").screenshot(
                path=str(EVIDENCE_DIR / "12_reduced_motion_read.png")
            )
            wait_idle(rm_page, timeout_ms=3000)
            rm_ctx.close()
            checks["T8_reduced_motion"] = "PASS"

            # T9: standalone file:// URI check
            if not STANDALONE_PATH.exists():
                raise AssertionError(f"Missing standalone HTML: {STANDALONE_PATH}")
            sa_ctx = browser.new_context(viewport={"width": 390, "height": 844})
            sa_page = sa_ctx.new_page()
            attach_error_listeners(sa_page, errors)
            sa_page.goto(STANDALONE_PATH.as_uri(), wait_until="load")
            sa_page.wait_for_function(
                "() => Boolean(window.__PET_STORYBOOK_R2__ && window.__PET_STORYBOOK_R2__.getState().lastEvent === 'init')"
            )
            sa_page.click('[data-speed="fast"]')
            sa_page.click('[data-dir="left"]')
            sa_page.click("#btnStorybook")
            st_sa = sa_page.evaluate("() => window.__PET_STORYBOOK_R2__.getState()")
            assert st_sa["direction"] == "front", st_sa
            assert st_sa["visualAction"] == "storybook", st_sa
            wait_idle(sa_page, timeout_ms=3000)
            sa_ctx.close()
            checks["T9_standalone_file_uri"] = "PASS"

            browser.close()
    finally:
        httpd.shutdown()

    if errors:
        raise AssertionError(f"Runtime errors detected: {errors}")
    checks["zero_runtime_errors"] = "PASS"

    evidence_pngs = []
    for png_path in sorted(EVIDENCE_DIR.glob("*.png")):
        data = png_path.read_bytes()
        evidence_pngs.append(
            {
                "file": png_path.relative_to(REPO_ROOT).as_posix(),
                "bytes": len(data),
                "sha256": sha256_bytes(data),
            }
        )

    report = {
        "url": url,
        "checks": checks,
        "protected_files": protected_info,
        "evidence_pngs": evidence_pngs,
    }
    REPORT_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    run_qa()
