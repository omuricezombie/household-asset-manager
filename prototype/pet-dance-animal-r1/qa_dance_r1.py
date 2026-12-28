#!/usr/bin/env python3
"""Playwright self-QA for PET-DANCE-ANIMAL-R1."""

from __future__ import annotations

import functools
import hashlib
import http.server
import json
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
STANDALONE_PATH = REPO_ROOT / "artifacts" / "pet-dance-animal-r1-human-qa.html"

MAIN_SHA = "ed58c91aa4de3101423d5fb4ef3825284fd612b3"

PROTECTED_FILES = [
    "pet-game.js",
    "pet-game.css",
    "pet-snack.css",
    "pet-storybook.css",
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


def get_dance_visibility(page) -> dict:
    return page.evaluate(
        """() => {
            const dirs = ['front', 'left', 'back', 'right'];
            const out = {};
            for (const d of dirs) {
                const art = document.querySelector(`.pet-art-${d}`);
                const layer = art ? art.querySelector('.pet-care-dance') : null;
                if (!layer) {
                    out[d] = { exists: false, display: 'missing', visible: false };
                } else {
                    const cs = getComputedStyle(layer);
                    const rect = layer.getBoundingClientRect();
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
        "() => { const s = window.__PET_DANCE_R1__.getState(); return s.visualAction === '' && s.dancePhase === '' && s.snackPhase === '' && !s.frozen && s.pendingTimers === 0; }",
        timeout=timeout_ms,
    )
    return page.evaluate("() => window.__PET_DANCE_R1__.getState()")


def run_qa() -> dict:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    for old_png in EVIDENCE_DIR.glob("*.png"):
        old_png.unlink()

    protected_info = check_protected_identity()

    httpd, port = start_server(REPO_ROOT)
    url = f"http://127.0.0.1:{port}/prototype/pet-dance-animal-r1/index.html"
    checks: dict[str, str] = {
        "T0_protected_identity": f"PASS ({len(protected_info)} files identical to {MAIN_SHA[:8]})",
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
                "() => Boolean(window.__PET_DANCE_R1__ && window.__PET_DANCE_R1__.getState().lastEvent === 'init')"
            )

            # Screenshot 01: idle front with bond30
            page.locator("#petRoom").screenshot(
                path=str(EVIDENCE_DIR / "01_idle_front_bond30.png")
            )

            # Screenshot 02: old generic play (pet-hop)
            page.click("#btnFreezeOldPlay")
            page.wait_for_timeout(120)
            page.locator("#petRoom").screenshot(
                path=str(EVIDENCE_DIR / "02_old_play_hop.png")
            )
            page.click("#btnUnfreeze")
            wait_idle(page)

            # Screenshot 03-05: frozen dance phases on front
            for btn_id, fname in [
                ("#btnFreezeStepL", "03_dance_step_l.png"),
                ("#btnFreezeStepR", "04_dance_step_r.png"),
                ("#btnFreezeHop", "05_dance_hop.png"),
            ]:
                page.click(btn_id)
                page.wait_for_timeout(120)
                vis = get_dance_visibility(page)
                assert vis["front"]["visible"] is True, f"front dance layer not visible for {btn_id}: {vis}"
                for side in ("left", "back", "right"):
                    assert not vis[side]["visible"], vis
                page.locator("#petRoom").screenshot(path=str(EVIDENCE_DIR / fname))
            page.click("#btnUnfreeze")
            wait_idle(page)

            # T2: old generic play vs dance diff
            px_diff = diff_pixels(
                EVIDENCE_DIR / "02_old_play_hop.png",
                EVIDENCE_DIR / "03_dance_step_l.png",
            )
            assert px_diff > 500, f"Expected significant visual diff, got {px_diff}"
            checks["T2_old_play_vs_dance_diff"] = f"PASS (diff_px={px_diff})"

            # T1: Normal 2.6s + 4-dir start -> front turn before dance
            t0 = time.monotonic()
            page.click("#btnDance")
            st = page.evaluate("() => window.__PET_DANCE_R1__.getState()")
            assert st["direction"] == "front", st
            assert st["visualAction"] == "dance", st
            assert st["dancePhase"] == "step-l", st
            wait_idle(page, timeout_ms=5000)
            elapsed_normal = time.monotonic() - t0
            assert 2.2 <= elapsed_normal <= 4.0, f"Unexpected normal duration: {elapsed_normal:.2f}s"

            page.click('[data-speed="fast"]')
            for d, fname in [
                ("left", "06_start_left_turned_front_dance.png"),
                ("back", "07_start_back_turned_front_dance.png"),
                ("right", "08_start_right_turned_front_dance.png"),
            ]:
                page.click(f'[data-dir="{d}"]')
                st_before = page.evaluate("() => window.__PET_DANCE_R1__.getState()")
                assert st_before["direction"] == d, st_before
                page.click("#btnDance")
                st_start = page.evaluate("() => window.__PET_DANCE_R1__.getState()")
                assert st_start["direction"] == "front", f"Did not turn front from {d}: {st_start}"
                assert st_start["visualAction"] == "dance", st_start
                assert st_start["dancePhase"] == "step-l", st_start
                vis = get_dance_visibility(page)
                assert vis["front"]["visible"] is True, vis
                page.locator("#petRoom").screenshot(path=str(EVIDENCE_DIR / fname))
                wait_idle(page, timeout_ms=3000)
            checks["T1_4dir_front_turn_and_timing"] = (
                f"PASS (normal={elapsed_normal:.2f}s, fast 4-dir front-turn verified)"
            )

            # T3: mid-action direction change cancels dance cleanly
            page.click('[data-speed="normal"]')
            for side in ("left", "back", "right"):
                page.click('[data-dir="front"]')
                page.click("#btnDance")
                page.wait_for_timeout(180)
                page.click(f'[data-dir="{side}"]')
                st_mid = page.evaluate("() => window.__PET_DANCE_R1__.getState()")
                assert st_mid["direction"] == side, st_mid
                assert st_mid["visualAction"] == "", st_mid
                assert st_mid["dancePhase"] == "", st_mid
                assert st_mid["pendingTimers"] == 0, st_mid
                vis = get_dance_visibility(page)
                assert not any(v["visible"] for v in vis.values()), vis
                if side == "left":
                    page.locator("#petRoom").screenshot(
                        path=str(EVIDENCE_DIR / "09_mid_dir_cancel_left_idle.png")
                    )
            checks["T3_mid_dir_cancel_no_notes"] = "PASS"

            # T4: rapid tap + competing actions
            page.click('[data-speed="fast"]')
            page.click('[data-dir="front"]')
            for _ in range(5):
                page.click("#btnDance")
            wait_idle(page, timeout_ms=3000)

            for other_btn in ("#btnBall", "#btnSnack", "#btnStorybook", "#btnRest", "#btnIdle"):
                page.click("#btnDance")
                page.wait_for_timeout(40)
                page.click(other_btn)
                st_int = page.evaluate("() => window.__PET_DANCE_R1__.getState()")
                assert st_int["dancePhase"] == "", f"dancePhase not cleared on {other_btn}: {st_int}"
                wait_idle(page, timeout_ms=3000)
            checks["T4_rapid_and_competing_actions"] = "PASS"

            # T5: sleep -> wake -> dance + cancel during wake
            page.click('[data-force-sleep="sleep"]')
            assert page.evaluate("() => window.__PET_DANCE_R1__.getState().sleepState") == "sleep"
            page.click("#btnDance")
            page.wait_for_function(
                "() => window.__PET_DANCE_R1__.getState().sleepState === '' && window.__PET_DANCE_R1__.getState().visualAction === 'dance'",
                timeout=3000,
            )
            wait_idle(page, timeout_ms=3000)

            page.click('[data-force-sleep="sleep"]')
            page.click("#btnDance")
            page.wait_for_timeout(15)
            page.click('[data-dir="right"]')
            st_wc = page.evaluate("() => window.__PET_DANCE_R1__.getState()")
            assert st_wc["visualAction"] == "" and st_wc["dancePhase"] == "" and st_wc["pendingTimers"] == 0, st_wc
            checks["T5_sleep_wake_and_cancel"] = "PASS"

            # T6: home view, visibilitychange, bond30 ON/OFF, mobile 390px no overflow
            page.click('[data-dir="front"]')
            page.click('[data-view="home"]')
            page.click("#btnDance")
            page.wait_for_timeout(60)
            assert get_dance_visibility(page)["front"]["visible"] is True
            page.locator("#petRoom").screenshot(path=str(EVIDENCE_DIR / "10_home_view_dance.png"))
            wait_idle(page, timeout_ms=3000)
            page.click('[data-view="room"]')

            page.click('[data-bond30="off"]')
            page.click("#btnFreezeStepL")
            page.wait_for_timeout(100)
            assert page.get_attribute('#petAvatar .pet-character', 'data-bond30') == "off"
            page.locator("#petRoom").screenshot(path=str(EVIDENCE_DIR / "11_bond30_off_dance.png"))
            page.click("#btnUnfreeze")
            wait_idle(page)
            page.click('[data-bond30="on"]')

            page.click('[data-speed="normal"]')
            page.click("#btnDance")
            page.wait_for_timeout(120)
            page.evaluate(
                """() => {
                    Object.defineProperty(document, 'hidden', { configurable: true, get: () => true });
                    document.dispatchEvent(new Event('visibilitychange'));
                }"""
            )
            st_hid = page.evaluate("() => window.__PET_DANCE_R1__.getState()")
            assert st_hid["visualAction"] == "" and st_hid["dancePhase"] == "" and st_hid["pendingTimers"] == 0, st_hid
            page.evaluate(
                """() => {
                    Object.defineProperty(document, 'hidden', { configurable: true, get: () => false });
                    document.dispatchEvent(new Event('visibilitychange'));
                }"""
            )
            overflow = page.evaluate("() => document.documentElement.scrollWidth > 390")
            assert not overflow, "Horizontal overflow at 390px"
            checks["T6_home_visibility_bond30_mobile"] = "PASS"

            # T7: yokai:baby fallback
            page.click('[data-species="yokai"]')
            page.click('[data-speed="fast"]')
            page.click("#btnDance")
            st_fb = page.evaluate("() => window.__PET_DANCE_R1__.getState()")
            assert st_fb["mood"] == "play" and st_fb["visualAction"] == "" and st_fb["lastEvent"] == "dance-fallback-play", st_fb
            assert not any(v["visible"] for v in get_dance_visibility(page).values())
            page.locator("#petRoom").screenshot(path=str(EVIDENCE_DIR / "13_yokai_fallback_play.png"))
            wait_idle(page, timeout_ms=3000)
            page.click('[data-species="animal"]')
            checks["T7_yokai_fallback"] = "PASS"
            context.close()

            # T8: prefers-reduced-motion: reduce
            rm_ctx = browser.new_context(viewport={"width": 390, "height": 844}, reduced_motion="reduce")
            rm_page = rm_ctx.new_page()
            attach_error_listeners(rm_page, errors)
            rm_page.goto(url, wait_until="networkidle")
            rm_page.click('[data-speed="fast"]')
            rm_page.click("#btnDance")
            rm_page.wait_for_timeout(60)
            anim_name = rm_page.evaluate(
                "() => { const el = document.querySelector('.pet-art-front .pet-dance-note-a'); return el ? getComputedStyle(el).animationName : 'missing'; }"
            )
            assert anim_name == "none", f"Expected reduced-motion animation none, got {anim_name}"
            rm_page.locator("#petRoom").screenshot(path=str(EVIDENCE_DIR / "12_reduced_motion_dance.png"))
            wait_idle(rm_page, timeout_ms=3000)
            rm_ctx.close()
            checks["T8_reduced_motion"] = "PASS"

            # T9: standalone file:// URI
            assert STANDALONE_PATH.is_file(), f"Missing standalone HTML: {STANDALONE_PATH}"
            sa_ctx = browser.new_context(viewport={"width": 390, "height": 844})
            sa_page = sa_ctx.new_page()
            attach_error_listeners(sa_page, errors)
            sa_page.goto(STANDALONE_PATH.as_uri(), wait_until="load")
            sa_page.wait_for_function("() => Boolean(window.__PET_DANCE_R1__ && window.__PET_DANCE_R1__.getState().lastEvent === 'init')")
            sa_page.click('[data-speed="fast"]')
            sa_page.click('[data-dir="left"]')
            sa_page.click("#btnDance")
            st_sa = sa_page.evaluate("() => window.__PET_DANCE_R1__.getState()")
            assert st_sa["direction"] == "front" and st_sa["visualAction"] == "dance", st_sa
            wait_idle(sa_page, timeout_ms=3000)
            sa_ctx.close()
            checks["T9_standalone_file_uri"] = "PASS"

            browser.close()
    finally:
        httpd.shutdown()

    assert not errors, f"Runtime errors detected: {errors}"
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
