import http.server
import os
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from playwright.sync_api import sync_playwright

TESTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TESTS_DIR.parent
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))

from pet_hide_animal_integration_qa import (
    boot_and_open_pet,
    go_pet_room,
    seed_pet_js,
)

BASE_SHA = os.environ.get(
    "HAM_BASE_SHA", "51e595c5b9f841927786a78e238f8da74ecba2e0"
)
EXPECTED_CACHE = "household-asset-manager-v0.2.97-candidate.1"


class SwitchableHTTPServer(http.server.ThreadingHTTPServer):
    allow_reuse_address = True

    def __init__(self, server_address, handler_cls, initial_root: Path):
        self.doc_root = str(initial_root)
        self.req_log = []
        super().__init__(server_address, handler_cls)


class SwitchableHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, request, client_address, server, **kwargs):
        super().__init__(
            request, client_address, server, directory=server.doc_root, **kwargs
        )

    def do_GET(self):
        if self.path.split('?')[0] in ('/', '/index.html', '/service-worker.js'):
            self.server.req_log.append((Path(self.directory).name, self.path))
        super().do_GET()

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, format, *args):
        return


def start_switchable_server(initial_root: Path):
    server = SwitchableHTTPServer(("127.0.0.1", 0), SwitchableHandler, initial_root)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


def extract_base_commit(base_sha: str, dest_dir: Path) -> Path:
    check = subprocess.run(
        ["git", "cat-file", "-e", f"{base_sha}^{{commit}}"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
    )
    if check.returncode != 0:
        raise RuntimeError(
            f"Base commit {base_sha} is not available locally. "
            "Ensure actions/checkout uses fetch-depth: 0 or fetches the base commit."
        )
    tar_path = dest_dir / "base.tar"
    subprocess.run(
        ["git", "archive", "--format=tar", "-o", str(tar_path), base_sha],
        cwd=str(REPO_ROOT),
        check=True,
    )
    extract_dir = dest_dir / "base_src"
    extract_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["tar", "-xf", str(tar_path), "-C", str(extract_dir)],
        check=True,
    )
    return extract_dir


def wait_phase(page, value: str, timeout: int = 5000):
    page.wait_for_function(
        "(v) => document.querySelector('#petAvatar .pet-character')?.dataset.blanketPhase === v",
        arg=value,
        timeout=timeout,
    )


def wait_idle(page, timeout: int = 6000):
    page.wait_for_function(
        "() => !document.querySelector('#petAvatar .pet-character')?.dataset.action",
        timeout=timeout,
    )
    ch = page.locator("#petAvatar .pet-character")
    assert (
        ch.get_attribute("data-blanket-phase") is None
    ), "data-blanket-phase remained in idle"


def get_active_pet(page):
    return page.evaluate(
        "async () => (await HAM.DB.get('settings', 'petGameStateV1')).value.activePet"
    )


def attach_error_collectors(page, origin_prefix: str):
    page_errors = []
    req_failures = []
    http_errors = []

    page.on("pageerror", lambda e: page_errors.append(str(e)))
    page.on(
        "requestfailed",
        lambda req: req_failures.append(f"{req.url} ({req.failure})")
        if req.url.startswith(origin_prefix)
        else None,
    )
    page.on(
        "response",
        lambda res: http_errors.append(f"{res.status} {res.url}")
        if res.url.startswith(origin_prefix) and res.status >= 400
        else None,
    )
    return page_errors, req_failures, http_errors


def wait_persist_step(page, prev_last_action):
    try:
        page.wait_for_function(
            """async (prev) => {
                const st = await HAM.DB.get('settings', 'petGameStateV1');
                const cur = st?.value?.activePet?.lastAction;
                return cur !== undefined && cur !== prev;
            }""",
            arg=prev_last_action,
            timeout=1500,
        )
    except Exception:
        page.wait_for_timeout(350)


def test_rapid_click_and_caps(browser, port: int):
    context = browser.new_context(
        viewport={"width": 390, "height": 844}, service_workers="block"
    )
    page = context.new_page()
    origin = f"http://127.0.0.1:{port}/"
    page_errors, req_failures, http_errors = attach_error_collectors(page, origin)

    # 1) 連打と日次上限境界（start=40 < 50 のため bondDailyCap=5）
    boot_and_open_pet(page, port)
    page.evaluate(seed_pet_js("animal", affection=40))
    go_pet_room(page)

    for _ in range(3):
        page.click('[data-pet-action="blanket"]')
        page.wait_for_timeout(120)
    wait_idle(page, timeout=7000)

    pet_after_burst = get_active_pet(page)
    aff_burst = pet_after_burst["affection"]
    used_burst = pet_after_burst["daily"]["used"]
    assert 0 < used_burst <= 5, f"Expected 0 < daily.used <= 5, got {used_burst}"
    assert (
        aff_burst == 40 + used_burst
    ), f"Affection/daily.used mismatch: aff={aff_burst}, used={used_burst}"

    # 追加反復で日次上限 5 に到達し、それ以上超過しないことを確認
    prev_aff = aff_burst
    stalled = False
    for _ in range(10):
        prev_last_action = get_active_pet(page).get("lastAction")
        page.click('[data-pet-action="blanket"]')
        wait_persist_step(page, prev_last_action)
        cur = get_active_pet(page)
        assert cur["affection"] == 40 + cur["daily"]["used"], cur
        assert cur["daily"]["used"] <= 5, cur
        assert cur["affection"] <= 45, cur
        if cur["affection"] == prev_aff:
            stalled = True
            break
        prev_aff = cur["affection"]
    wait_idle(page, timeout=7000)
    assert stalled, "Daily affection cap (5) was not reached within repeated actions"

    cap_pet = get_active_pet(page)
    assert cap_pet["affection"] == 45, f"Expected affection=45 at daily cap, got {cap_pet}"
    assert cap_pet["daily"]["used"] == 5, f"Expected daily.used=5 at daily cap, got {cap_pet}"

    # 上限到達後の追加操作で増加しないこと
    page.click('[data-pet-action="blanket"]')
    wait_idle(page, timeout=7000)
    cap_pet_after = get_active_pet(page)
    assert cap_pet_after["affection"] == 45, cap_pet_after
    assert cap_pet_after["daily"]["used"] == 5, cap_pet_after

    # 2) 高愛情度帯（start=98 >= 80）の日次上限 1 の検証
    # bondGain(p, 1) = min(1, max(0, 1 - 0), max(0, 100 - 98)) = 1
    page.evaluate(seed_pet_js("animal", affection=98))
    go_pet_room(page)
    page.click('[data-pet-action="blanket"]')
    wait_idle(page, timeout=7000)
    pet_high = get_active_pet(page)
    assert pet_high["affection"] == 99, f"Expected affection=99, got {pet_high}"
    assert pet_high["daily"]["used"] == 1, f"Expected daily.used=1, got {pet_high}"

    # 同日2回目で日次上限 1 により増加しないこと
    page.click('[data-pet-action="blanket"]')
    wait_idle(page, timeout=7000)
    pet_high_after = get_active_pet(page)
    assert pet_high_after["affection"] == 99, pet_high_after
    assert pet_high_after["daily"]["used"] == 1, pet_high_after

    # 3) 愛情度 100 の絶対上限検証（到達確認 + 日次残枠 1 ありの状態での 100 超過防止）
    # 3-a) affection=99 -> blanket -> 100 到達（daily.used=1）
    page.evaluate(seed_pet_js("animal", affection=99))
    go_pet_room(page)
    page.click('[data-pet-action="blanket"]')
    wait_idle(page, timeout=7000)
    pet_reach_max = get_active_pet(page)
    assert (
        pet_reach_max["affection"] == 100
    ), f"Expected affection=100, got {pet_reach_max}"
    assert (
        pet_reach_max["daily"]["used"] == 1
    ), f"Expected daily.used=1, got {pet_reach_max}"

    # 3-b) affection=100, daily.used=0（日次残枠=1 あり）で blanket 実行 ->
    # Math.max(0, 100 - affection) = 0 により affection=100, daily.used=0 を維持すること
    page.evaluate(seed_pet_js("animal", affection=100))
    go_pet_room(page)
    page.click('[data-pet-action="blanket"]')
    wait_idle(page, timeout=7000)
    pet_at_max = get_active_pet(page)
    assert (
        pet_at_max["affection"] == 100
    ), f"Expected affection=100 (absolute cap), got {pet_at_max}"
    assert (
        pet_at_max["daily"]["used"] == 0
    ), f"Expected daily.used=0 at absolute cap 100, got {pet_at_max}"

    assert not page_errors, page_errors
    assert not req_failures, req_failures
    assert not http_errors, http_errors
    context.close()
    print("BLANKET_R3_GAP_PASS rapid_click_and_caps", flush=True)


def test_stale_timer_no_overwrite(browser, port: int):
    context = browser.new_context(
        viewport={"width": 390, "height": 844}, service_workers="block"
    )
    page = context.new_page()
    origin = f"http://127.0.0.1:{port}/"
    page_errors, req_failures, http_errors = attach_error_collectors(page, origin)

    boot_and_open_pet(page, port)
    page.evaluate(seed_pet_js("animal", affection=40))
    go_pet_room(page)
    ch = page.locator("#petAvatar .pet-character")

    # Case A: blanket 開始 300ms 後（1回目の 650ms doze 直前）に 2回目 blanket を実行
    page.click('[data-pet-action="blanket"]')
    wait_phase(page, "cover")
    page.wait_for_timeout(300)
    page.click('[data-pet-action="blanket"]')
    wait_phase(page, "cover")

    # 1回目基準では 720ms 経過（旧 doze 発火済み時刻）だが、2回目基準では 420ms のため 'cover' 維持必須
    page.wait_for_timeout(420)
    assert ch.get_attribute("data-action") == "blanket"
    assert (
        ch.get_attribute("data-blanket-phase") == "cover"
    ), "Stale timer from 1st hide overwrote 2nd hide phase"
    for v in ["doze", "wake"]:
        wait_phase(page, v)
    wait_idle(page)

    # Case B: blanket 開始 300ms 後に snack へ切替、旧 blanket タイマーが snack を上書きしないこと
    page.click('[data-pet-action="blanket"]')
    wait_phase(page, "cover")
    page.wait_for_timeout(300)
    page.click('[data-pet-action="snack"]')
    page.wait_for_function(
        "() => document.querySelector('#petAvatar .pet-character')?.dataset.action === 'snack'",
        timeout=5000,
    )
    page.wait_for_timeout(500)
    assert (
        ch.get_attribute("data-action") == "snack"
    ), "Stale hide timer disrupted snack action"
    assert (
        ch.get_attribute("data-blanket-phase") is None
    ), "Stale hide timer set data-blanket-phase during snack"
    wait_idle(page)

    assert not page_errors, page_errors
    assert not req_failures, req_failures
    assert not http_errors, http_errors
    context.close()
    print("BLANKET_R3_GAP_PASS stale_timer_no_overwrite", flush=True)


def test_app_locked_and_home_isolation(browser, port: int):
    context = browser.new_context(
        viewport={"width": 390, "height": 844}, service_workers="block"
    )
    page = context.new_page()
    origin = f"http://127.0.0.1:{port}/"
    page_errors, req_failures, http_errors = attach_error_collectors(page, origin)

    boot_and_open_pet(page, port)
    page.evaluate(seed_pet_js("animal", affection=40))
    go_pet_room(page)
    ch = page.locator("#petAvatar .pet-character")

    # 1) app-locked による中断と旧タイマー非復活
    page.click('[data-pet-action="blanket"]')
    wait_phase(page, "cover")
    assert ch.locator(".pet-blanket-r3-quilt").is_visible()

    page.evaluate("() => document.body.classList.add('app-locked')")
    wait_idle(page)
    assert not ch.locator(".pet-blanket-r3-quilt").is_visible()

    # 1200ms 経過後も旧 doze タイマーが復活しないこと
    page.wait_for_timeout(1200)
    wait_idle(page)
    assert not ch.locator(".pet-blanket-r3-quilt").is_visible()

    # ロック解除後の再実行が正常完走すること
    page.evaluate("() => document.body.classList.remove('app-locked')")
    page.click('[data-pet-action="blanket"]')
    for v in ["cover", "doze", "wake"]:
        wait_phase(page, v)
    wait_idle(page)

    # 2) ホーム画面への影響確認（掛け布団の不可視・hide属性非残留）
    page.click('[data-go="home"]')
    page.wait_for_timeout(300)
    visible_screens = page.evaluate(
        """() => Array.from(document.querySelectorAll('.pet-blanket-r3-quilt'))
            .filter((el) => {
                const st = getComputedStyle(el);
                const r = el.getBoundingClientRect();
                return st.display !== 'none' && st.visibility !== 'hidden' && (r.width > 0 || r.height > 0);
            }).length"""
    )
    assert (
        visible_screens == 0
    ), f"Visible .pet-blanket-r3-quilt leaked on home: {visible_screens}"

    home_hide_leaks = page.evaluate(
        """() => {
            const v = document.querySelector('#petVisitor .pet-character');
            if (!v) return null;
            return { action: v.dataset.action || '', blanketPhase: v.dataset.blanketPhase || '' };
        }"""
    )
    if home_hide_leaks is not None:
        assert home_hide_leaks["action"] != "blanket", home_hide_leaks
        assert home_hide_leaks["blanketPhase"] == "", home_hide_leaks

    assert not page_errors, page_errors
    assert not req_failures, req_failures
    assert not http_errors, http_errors
    context.close()
    print("BLANKET_R3_GAP_PASS app_locked_and_home_isolation", flush=True)


def test_same_origin_roundtrip_compat(
    browser, server: SwitchableHTTPServer, port: int, base_dir: Path
):
    context = browser.new_context(
        viewport={"width": 390, "height": 844}, service_workers="block"
    )
    page = context.new_page()
    origin = f"http://127.0.0.1:{port}/"
    page_errors, req_failures, http_errors = attach_error_collectors(page, origin)

    try:
        # Step 1: 旧版 (v0.2.96) で初期データ作成
        server.doc_root = str(base_dir)
        boot_and_open_pet(page, port)
        page.evaluate(seed_pet_js("animal", affection=40))
        go_pet_room(page)
        pet_v0295_init = get_active_pet(page)
        assert pet_v0295_init["affection"] == 40, pet_v0295_init
        pet_id = pet_v0295_init["id"]

        # Step 2: 同一 origin のまま候補版へ切替 → reload → おふとんR3実行
        server.doc_root = str(REPO_ROOT)
        page.reload(wait_until="domcontentloaded")
        page.wait_for_function(
            "() => window.HAM?.DB && window.HAM?.PetGame && !document.body.classList.contains('app-booting')"
        )
        go_pet_room(page)
        assert page.locator("#petAvatar .pet-character .bond30-layer").count() >= 1
        page.click('[data-pet-action="blanket"]')
        for v in ["cover", "doze", "wake"]:
            wait_phase(page, v)
        wait_idle(page)

        pet_cand = get_active_pet(page)
        assert pet_cand["id"] == pet_id, (pet_id, pet_cand)
        assert pet_cand["affection"] == 41, pet_cand

        # Step 3: 同一 origin のまま旧版 (v0.2.96) へ戻す → reload → 破損なく継続動作
        server.doc_root = str(base_dir)
        page.reload(wait_until="domcontentloaded")
        page.wait_for_function(
            "() => window.HAM?.DB && window.HAM?.PetGame && !document.body.classList.contains('app-booting')"
        )
        go_pet_room(page)
        pet_rollback = get_active_pet(page)
        assert pet_rollback["id"] == pet_id, (pet_id, pet_rollback)
        assert pet_rollback["affection"] == 41, pet_rollback
        assert page.locator("#petAvatar .pet-character .bond30-layer").count() >= 1

        # 旧版でも blanket 操作がエラーなく動作すること（旧版のため data-blanket-phase は付与されない）
        page.click('[data-pet-action="blanket"]')
        page.wait_for_timeout(400)
        assert (
            page.locator("#petAvatar .pet-character").get_attribute("data-blanket-phase")
            is None
        )
        wait_idle(page)
    finally:
        server.doc_root = str(REPO_ROOT)

    assert not page_errors, page_errors
    assert not req_failures, req_failures
    assert not http_errors, http_errors
    context.close()
    print("BLANKET_R3_GAP_PASS same_origin_roundtrip_compat", flush=True)


def sw_snapshot(page, server, label):
    print("SW_DIAG snapshot", label, page.evaluate("""async () => {
        const reg = await navigator.serviceWorker.getRegistration();
        const worker = w => w ? {url:w.scriptURL,state:w.state} : null;
        const entries = [];
        for(const name of await caches.keys()){
            const c = await caches.open(name);
            const urls = (await c.keys()).map(r=>r.url);
            entries.push({name,count:urls.length,first:urls.slice(0,5),hide:urls.some(u=>u.includes('pet-blanket.css?v=0297c1')),game:urls.some(u=>u.includes('pet-game.js?v=0297c1'))});
        }
        return {entries,controller:worker(navigator.serviceWorker.controller),active:worker(reg?.active),waiting:worker(reg?.waiting),installing:worker(reg?.installing),scopes:(await navigator.serviceWorker.getRegistrations()).map(r=>r.scope),css:!!document.querySelector('link[href*="pet-blanket.css?v=0297c1"]')};
    }"""), flush=True)
    print("SW_DIAG server history", label, list(server.req_log), flush=True)


def test_sw_upgrade_and_offline_reload(
    browser, server: SwitchableHTTPServer, port: int, base_dir: Path
):
    context = browser.new_context(viewport={"width": 390, "height": 844})
    origin = f"http://localhost:{port}/"
    has_candidate_css_js = (
        """() => !!document.querySelector('link[href*="pet-blanket.css?v=0297c1"]')"""
    )

    try:
        print("SW_DIAG base boot", flush=True)
        # Step 1: 旧版 (v0.2.96) で SW を有効化・制御開始させる
        server.doc_root = str(base_dir)
        page = context.new_page()
        page_errors, req_failures, http_errors = attach_error_collectors(page, origin)

        page.goto(origin + "index.html", wait_until="domcontentloaded")
        page.wait_for_function("() => window.HAM?.DB && window.HAM?.PetGame && !document.body.classList.contains('app-booting')")
        page.wait_for_function("async () => !!(await navigator.serviceWorker.getRegistration())?.active", timeout=90000)
        if not page.evaluate("() => !!navigator.serviceWorker.controller"):
            page.reload(wait_until="domcontentloaded")
            page.wait_for_function(
                "() => window.HAM?.DB && window.HAM?.PetGame && !document.body.classList.contains('app-booting')"
            )
            page.wait_for_function(
                "() => !!navigator.serviceWorker.controller", timeout=15000
            )
        page.evaluate(seed_pet_js("animal", affection=40))

        print("SW_DIAG base active; updating", flush=True)
        # Step 2: 候補版へ切替 → SW 更新 → インストール完了（351件キャッシュ完了）を待機
        server.doc_root = str(REPO_ROOT)
        page.evaluate(
            """async () => {
                const reg = await navigator.serviceWorker.getRegistration();
                if (reg) await Promise.race([reg.update(), new Promise((_,reject)=>setTimeout(()=>reject(new Error("SW update timeout")),60000))]);
            }"""
        )
        # Await the actual boolean result of the async predicate, not a Promise handle.
        import time
        deadline = time.monotonic() + 60
        while True:
            ready = page.evaluate("""async (expected) => {
                const reg = await navigator.serviceWorker.getRegistration();
                if (!reg || reg.installing || reg.waiting || reg.active?.state !== 'activated' || navigator.serviceWorker.controller?.state !== 'activated') return false;
                const keys = await caches.keys();
                if (!keys.includes(expected) || keys.some(k=>k.startsWith('household-asset-manager-') && k!==expected)) return false;
                const cache = await caches.open(expected);
                const reqs = await cache.keys();
                return reqs.length===351 && reqs.some(r=>r.url.includes('pet-blanket.css?v=0297c1')) && reqs.some(r=>r.url.includes('pet-game.js?v=0297c1')) && reqs.some(r=>r.url.includes('db.js?v=0297c1'));
            }""", EXPECTED_CACHE)
            if ready is True:
                break
            if time.monotonic() >= deadline:
                sw_snapshot(page, server, "activation-timeout")
                raise AssertionError("SW activation and candidate asset readiness timeout")
            page.wait_for_timeout(250)
        print("SW_DIAG candidate cache ready", flush=True)
        sw_snapshot(page, server, "before-close")
        # skipWaiting の有無に依存せず新 SW を確実に activate させるため既存タブを閉じる
        page.close()

        # 新タブを開いて候補版・新 SW 制御下で起動確認
        page = context.new_page()
        page_errors2, req_failures2, http_errors2 = attach_error_collectors(
            page, origin
        )
        page.goto(origin + "index.html", wait_until="domcontentloaded")
        page.wait_for_function("() => window.HAM?.DB && window.HAM?.PetGame && !document.body.classList.contains('app-booting')")
        page.wait_for_function("async () => !!(await navigator.serviceWorker.getRegistration())?.active", timeout=90000)
        page.wait_for_function(
            "() => !!navigator.serviceWorker.controller", timeout=15000
        )
        if not page.evaluate(has_candidate_css_js):
            page.reload(wait_until="domcontentloaded")
            page.wait_for_function(
                "() => window.HAM?.DB && window.HAM?.PetGame && !document.body.classList.contains('app-booting')"
            )

        assert page.evaluate(
            has_candidate_css_js
        ), "Candidate index.html was not served after SW upgrade"
        sw_snapshot(page, server, "new-tab")
        cache_keys = page.evaluate("async () => await caches.keys()")
        assert (
            EXPECTED_CACHE in cache_keys and not any(k.startswith('household-asset-manager-') and k != EXPECTED_CACHE for k in cache_keys)
        ), f"Expected cache {EXPECTED_CACHE}, got {cache_keys}"

        # Step 3: オフライン切替 → リロード → 404/失敗ゼロで起動＆おふとんR3完走を確認
        print("SW_DIAG candidate controlled; offline reload", flush=True)
        context.set_offline(True)
        try:
            response = page.reload(wait_until="domcontentloaded")
            print("SW_DIAG offline navigation", response.status if response else None, flush=True)
            page.wait_for_function(
                "() => window.HAM?.DB && window.HAM?.PetGame && !document.body.classList.contains('app-booting')",
                timeout=15000,
            )
        except Exception:
            print("SW_DIAG page errors", page_errors2, flush=True)
            print("SW_DIAG request failures", req_failures2, flush=True)
            print("SW_DIAG HTTP errors", http_errors2, flush=True)
            print("SW_DIAG page state", page.evaluate("""async () => ({
                url: location.href, title: document.title, bodyClass: document.body?.className,
                db: !!window.HAM?.DB, pet: !!window.HAM?.PetGame,
                controller: navigator.serviceWorker.controller?.scriptURL,
                caches: await caches.keys(),
                scripts: Array.from(document.scripts).map(s=>s.src).filter(Boolean),
                resources: performance.getEntriesByType('resource').map(r=>({name:r.name,status:r.responseStatus}))
            })"""), flush=True)
            raise
        go_pet_room(page)

        page.click('[data-pet-action="blanket"]')
        wait_phase(page, "cover")
        ch = page.locator("#petAvatar .pet-character")
        screen = ch.locator(".pet-blanket-r3-quilt")
        assert screen.is_visible(), "Blanket quilt not visible offline"
        assert screen.evaluate("(el) => getComputedStyle(el).zIndex") == "20"
        for v in ["doze", "wake"]:
            wait_phase(page, v)
        wait_idle(page)

        assert not page_errors, page_errors
        assert not req_failures, req_failures
        assert not http_errors, http_errors
        assert not page_errors2, page_errors2
        assert not req_failures2, req_failures2
        assert not http_errors2, http_errors2
    finally:
        context.set_offline(False)
        server.doc_root = str(REPO_ROOT)
        context.close()

    print("BLANKET_R3_GAP_PASS sw_upgrade_and_offline_reload", flush=True)


def run_gap_qa():
    with tempfile.TemporaryDirectory(prefix="ham_blanket_r3_gap_") as tmp:
        base_dir = extract_base_commit(BASE_SHA, Path(tmp))
        server, port = start_switchable_server(REPO_ROOT)
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch()
                try:
                    if os.environ.get('HAM_SW_ONLY') != '1':
                        test_rapid_click_and_caps(browser, port)
                    if os.environ.get('HAM_SW_ONLY') != '1':
                        test_stale_timer_no_overwrite(browser, port)
                    if os.environ.get('HAM_SW_ONLY') != '1':
                        test_app_locked_and_home_isolation(browser, port)
                    if os.environ.get('HAM_SW_ONLY') != '1':
                        test_same_origin_roundtrip_compat(browser, server, port, base_dir)
                    test_sw_upgrade_and_offline_reload(browser, server, port, base_dir)
                finally:
                    browser.close()
        finally:
            server.shutdown()


if __name__ == "__main__":
    run_gap_qa()
