"""Real IndexedDB, rollback round-trip, and visual QA for BOND30-PHASE1 (v0.2.90-candidate.1)."""
import json
import os
import sys
import tempfile
from pathlib import Path

from io import BytesIO
from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright

from ocr_release_qa import serve

CANDIDATE = "0.2.90-candidate.1"
CACHE_NAME = f"household-asset-manager-v{CANDIDATE}"
SPECIES = ["animal", "fantasy", "fairy", "yokai", "dino"]
DIRS = ["front", "left", "back", "right"]


def diff_px(png_a: bytes, png_b: bytes) -> int:
    a = Image.open(BytesIO(png_a)).convert("RGBA")
    b = Image.open(BytesIO(png_b)).convert("RGBA")
    if a.size != b.size:
        return a.size[0] * a.size[1]
    d = ImageChops.difference(a, b)
    px = list(d.getdata())
    return sum(1 for p in px if p[0] > 4 or p[1] > 4 or p[2] > 4 or p[3] > 4)


def run_qa(dir_v0288: Path | None, dir_v0289: Path | None, dir_cand: Path):
    checks = []
    visual = {"baby": {}, "teen": {}, "animal_baby_sleep_fixed": {}}
    errors = []

    def ck(label: str, cond: bool, detail=None):
        ok = bool(cond)
        if not ok:
            raise AssertionError(f"FAIL: {label} ({detail})")
        checks.append(label)
        print(f"PASS {label}", flush=True)

    with tempfile.TemporaryDirectory() as tmp_root:
        root = Path(tmp_root)
        # Copy served trees under isolated subpaths on the same origin
        import shutil
        def copy_tree(src: Path, dst: Path):
            shutil.copytree(src, dst, ignore=shutil.ignore_patterns(".git", "artifacts", "__pycache__", "node_modules"))

        copy_tree(dir_cand, root / "cand")
        has_288 = dir_v0288 is not None and dir_v0288.exists()
        has_289 = dir_v0289 is not None and dir_v0289.exists()
        if has_288:
            copy_tree(dir_v0288, root / "v0288")
        if has_289:
            copy_tree(dir_v0289, root / "v0289")

        with serve(root) as (_server, base):
            base = base.rstrip("/")
            cand_url = f"{base}/cand/index.html"
            with sync_playwright() as pw:
                browser = pw.chromium.launch()
                ctx = browser.new_context(viewport={"width": 390, "height": 844})
                page = ctx.new_page()
                page.on("pageerror", lambda e: errors.append(f"pageerror:{e}"))
                page.on("console", lambda m: errors.append(f"console:{m.text}") if m.type == "error" else None)

                def wait_ready(p, version=None):
                    p.wait_for_function("() => !!window.HAM?.DB && !document.body.classList.contains('app-booting')")
                    p.evaluate("() => HAM.DB.open()")
                    if version:
                        v = p.evaluate("() => HAM.DB.APP_VERSION")
                        assert v == version, f"Expected version {version}, got {v}"

                def row(p, key):
                    return p.evaluate("k => HAM.DB.get('settings', k)", key)

                def all_stores(p):
                    return p.evaluate("() => HAM.DB.readAllStores()")

                def open_pet_room(p):
                    if not p.locator("[data-screen=pet]").evaluate("e => e.classList.contains('active')"):
                        p.locator("#petNav").click()
                        p.locator("[data-screen=pet].active").wait_for(state="visible")
                    else:
                        p.evaluate("() => HAM.PetGame.render()")
                    p.wait_for_function("() => !!document.querySelector('#petBondJournal')")

                def seed_state(p, pet_id="qa-pet-1", species="animal", stage="baby", days=29, carry_days=0, bond30=None, gift=None):
                    level_pts = 0 if stage == "baby" else (300 if stage == "teen" else 1000)
                    p.evaluate(
                        """async ({petId, species, stage, levelPts, days, carryDays, bond30, gift}) => {
                          const d = HAM.DB;
                          await HAM.PetGame.replaceStoredData(async () => {
                            const pet = { ...HAM.PetGame._test.newPet(species), id: petId, name: 'QAテスト', bornAt: '2026-10-01T00:00:00Z', affection: 60 };
                            const awards = levelPts > 0 ? { '2026-11': { month: '2026-11', total: levelPts, items: [{ category: '食費', type: 'saving', points: levelPts, label: '黒字' }] } } : {};
                            await d.put('settings', { key: 'petGameStateV1', value: { version: 2, enabled: true, activePet: pet, startedMonth: d.currentMonth(), collection: [], categories: ['食費','日用品'], awards } });
                            if (stage === 'teen' || stage === 'adult') {
                              await d.put('settings', { key: 'petGrowthStageV1:' + petId, value: { version: 1, stage, deferred: false, teenAt: '2026-11-15T00:00:00Z', adultAt: stage === 'adult' ? '2026-12-01T00:00:00Z' : null } });
                            }
                            if (days > 0) {
                              const milestones = {};
                              for (const n of [7,30,90,180,365]) if (days >= n) milestones[n] = '2026-12-20';
                              await d.put('settings', { key: 'petBondJournalV1:' + petId, value: { version: 1, days, firstDay: '2026-08-01', lastDay: '2026-12-20', milestones } });
                            }
                            if (carryDays > 0) {
                              await d.put('settings', { key: 'petBondCarryV1:' + petId, value: { version: 1, cutoff: '2026-12-03', days: carryDays, maxDays: 64, recordedAtImport: days, importDay: '2026-12-04', milestones: {} } });
                            }
                            if (bond30 === 'DELETE') {
                              await d.del('settings', 'petBond30V1:' + petId);
                            } else if (bond30 !== null && bond30 !== undefined) {
                              await d.put('settings', { key: 'petBond30V1:' + petId, value: bond30 });
                            }
                            if (gift !== null && gift !== undefined) {
                              await d.put('settings', { key: 'petBondGiftV1:' + petId, value: gift });
                            }
                          });
                        }""",
                        {"petId": pet_id, "species": species, "stage": stage, "levelPts": level_pts, "days": days, "carryDays": carry_days, "bond30": bond30, "gift": gift},
                    )

                # 1. Boot & Schema checks
                page.goto(cand_url)
                wait_ready(page, CANDIDATE)
                ck("app version matches candidate", page.evaluate("() => HAM.DB.APP_VERSION") == CANDIDATE)
                ck("DB name unchanged", page.evaluate("() => HAM.DB.DB_NAME") == "householdAssetManagerDB_v2")
                ck("schemaVersion unchanged", page.evaluate("() => HAM.DB.SCHEMA_VERSION") == 3)
                ck("11 stores unchanged", len(page.evaluate("() => HAM.DB.STORES")) == 11)

                # Add anonymous synthetic transaction to prove finance invariance
                page.evaluate("""async () => {
                  await HAM.DB.put('transactions', {
                    id: 'qa-tx-1', date: '2026-12-10', month: '2026-12', kind: 'expense',
                    amount: 1234, category: '食費', merchant: 'QA店', merchantNormalized: 'qa店',
                    paymentMethod: 'cash', sourceRowKey: 'qa-row-1'
                  });
                }""")
                tx_before = page.evaluate("() => HAM.DB.getAll('transactions')")

                # 2. Pure validator checks
                ck("validBond30 accepts v1 true/false", page.evaluate("() => HAM.PetGame._test.validBond30({version:1,equipped:true}) && HAM.PetGame._test.validBond30({version:1,equipped:false})"))
                ck("validBond30 rejects extra/future/bad", page.evaluate("""() => {
                  const v = HAM.PetGame._test.validBond30;
                  return !v({version:2,equipped:true}) && !v({version:1,equipped:'yes'}) && !v({version:1,equipped:true,extra:1}) && !v(null) && !v([]);
                }"""))

                # 3. 29 days locked, no write on read
                seed_state(page, "qa-29", "animal", "baby", days=29, bond30="DELETE")
                open_pet_room(page)
                page.wait_for_function("() => document.querySelector('#petBondDays').textContent === '29日'")
                ck("29 days locked", "あと1日" in page.locator("#petBond30Summary").text_content())
                ck("29 days has no bond30 buttons", page.locator("#petBond30Actions button").count() == 0)
                ck("read does not create petBond30V1 row", row(page, "petBond30V1:qa-29") is None)

                # 4. 29 -> 30 real save transition (next day interaction)
                page.locator("[data-pet-action=pet]").click()
                page.wait_for_function("() => document.querySelector('#petBondDays').textContent === '30日'")
                page.evaluate("() => HAM.PetGame.flushPendingSave()")
                ck("30 days unlocks via real interaction", page.locator("#petBond30Actions [data-bond30-equip='true']").count() == 1)
                ck("first unlock stays unequipped until selected", row(page, "petBond30V1:qa-29") is None)

                # Same-day duplicate interaction stays 30
                page.locator("[data-pet-action=pet]").click()
                page.evaluate("() => HAM.PetGame.flushPendingSave()")
                ck("same day interaction stays 30", row(page, "petBondJournalV1:qa-29")["value"]["days"] == 30)

                # Equip ON -> verify persistence & DOM -> reload -> home direct boot
                page.locator("#petBond30 > summary").click()
                page.locator("[data-bond30-equip='true']").click()
                page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.bond30 === 'on'")
                ck("equip ON saved in IDB", row(page, "petBond30V1:qa-29")["value"] == {"version": 1, "equipped": True})
                ck("room baby layer visible", page.locator("#petAvatar .bond30-layer").is_visible())

                # Direct home boot (fresh page landing on default home screen)
                home_p = ctx.new_page()
                home_p.goto(cand_url)
                wait_ready(home_p, CANDIDATE)
                home_p.wait_for_function("() => document.querySelector('#petVisitor .pet-character')?.dataset.bond30 === 'on'")
                ck("home direct boot shows equipped bond30", home_p.locator("#petVisitor .bond30-layer").is_visible())
                home_p.close()

                # Reload room & verify persistence
                page.reload()
                wait_ready(page, CANDIDATE)
                open_pet_room(page)
                page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.bond30 === 'on'")
                ck("reload preserves equipped bond30", page.locator("#petAvatar .bond30-layer").is_visible())

                # Equip OFF -> verify persistence & reload
                page.locator("#petBond30 > summary").click()
                page.locator("[data-bond30-equip='false']").click()
                page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.bond30 === 'off'")
                ck("equip OFF saved in IDB", row(page, "petBond30V1:qa-29")["value"] == {"version": 1, "equipped": False})
                ck("room baby layer hidden when OFF", not page.locator("#petAvatar .bond30-layer").is_visible())

                # 5. Carry + journal >= 30, 31, 90
                seed_state(page, "qa-carry30", "animal", "baby", days=20, carry_days=10, bond30={"version": 1, "equipped": True})
                open_pet_room(page)
                page.wait_for_function("() => document.querySelector('#petBondDays').textContent === '30日' && document.querySelector('#petBond30')?.dataset.owner === 'qa-carry30'")
                ck("carry+journal 30 unlocks & shows equipped", page.evaluate("() => document.querySelector('#petAvatar .pet-character')?.dataset.bond30 === 'on'"))

                seed_state(page, "qa-90", "dino", "baby", days=90, bond30={"version": 1, "equipped": True})
                open_pet_room(page)
                page.wait_for_function("() => document.querySelector('#petBondDays').textContent === '90日'")
                ck("90 days unlocked & equipped", page.evaluate("() => document.querySelector('#petAvatar .pet-character')?.dataset.bond30 === 'on'"))

                # 6. Per-pet isolation (same species)
                seed_state(page, "qa-same-b", "dino", "baby", days=5, bond30="DELETE")
                open_pet_room(page)
                page.wait_for_function("() => document.querySelector('#petBondDays').textContent === '5日'")
                ck("same-species second pet isolated", page.evaluate("() => document.querySelector('#petAvatar .pet-character')?.dataset.bond30 === 'off'") and row(page, "petBond30V1:qa-same-b") is None)
                ck("first pet record untouched", row(page, "petBond30V1:qa-90")["value"] == {"version": 1, "equipped": True})

                # 7. Adult keeps record, renders NO bond30 layer, shows notice
                seed_state(page, "qa-adult", "animal", "adult", days=31, bond30={"version": 1, "equipped": True})
                open_pet_room(page)
                page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.growth === 'adult'")
                page.wait_for_function("() => document.querySelector('#petBondDays').textContent === '31日'")
                ck("adult keeps existing render (no bond30-layer)", page.locator("#petAvatar .bond30-layer").count() == 0)
                ck("adult shows preparation notice", "成体向け表示は準備中" in page.locator("#petBond30Note").text_content())
                ck("adult preserves equipped record", row(page, "petBond30V1:qa-adult")["value"] == {"version": 1, "equipped": True})

                # 8. 7-day gift ball coexistence
                seed_state(page, "qa-coexist", "animal", "baby", days=30, bond30={"version": 1, "equipped": True}, gift={"version": 1, "ballColor": "blue"})
                open_pet_room(page)
                page.wait_for_function("() => document.querySelector('#petRoom')?.dataset.bondBall === 'blue'")
                ck("7-day ball color coexists with bond30", page.evaluate("() => document.querySelector('#petAvatar .pet-character')?.dataset.bond30 === 'on' && document.querySelector('#petRoom').dataset.bondBall === 'blue'"))

                # 9. Invalid / future record fail-closed without overwrite
                bad_val = {"version": 99, "equipped": True, "future": "keep"}
                seed_state(page, "qa-future", "animal", "baby", days=30, bond30=bad_val)
                open_pet_room(page)
                page.wait_for_function("() => document.querySelector('#petBond30Summary').textContent.includes('確認できません')")
                ck("future bond30 fails closed (off)", page.evaluate("() => document.querySelector('#petAvatar .pet-character')?.dataset.bond30 === 'off'"))
                ck("future bond30 row preserved untouched", row(page, "petBond30V1:qa-future")["value"] == bad_val)

                # 10. Pet game OFF/ON clears memory/layer cleanly
                page.evaluate("() => HAM.PetGame.setEnabled(false)")
                ck("disable pet clears visitor", page.locator("#petVisitor").count() == 0)
                page.evaluate("() => HAM.PetGame.setEnabled(true)")

                # 11. Two-tab CAS conflict protection
                seed_state(page, "qa-race", "animal", "baby", days=30, bond30={"version": 1, "equipped": False})
                open_pet_room(page)
                page.wait_for_function("() => document.querySelector('#petBondDays').textContent === '30日'")
                tab2 = ctx.new_page()
                tab2.goto(cand_url)
                wait_ready(tab2, CANDIDATE)
                open_pet_room(tab2)
                tab2.wait_for_function("() => document.querySelector('#petBondDays').textContent === '30日'")
                page.evaluate("""() => {
                  const d = HAM.DB, real = d.atomicChanges;
                  window.qaRaceHeld = false;
                  d.atomicChanges = async function(puts, ...args) {
                    if (puts.settings?.some(x => x.key === 'petBond30V1:qa-race')) {
                      window.qaRaceHeld = true;
                      await new Promise(r => window.qaRaceRelease = r);
                    }
                    return real.call(d, puts, ...args);
                  };
                }""")
                page.locator("#petBond30 > summary").click()
                page.locator("[data-bond30-equip='true']").click()
                page.wait_for_function("() => window.qaRaceHeld === true")
                tab2.evaluate("() => HAM.DB.put('settings', { key: 'petBond30V1:qa-race', value: { version: 1, equipped: true } })")
                page.evaluate("() => window.qaRaceRelease()")
                page.wait_for_function("() => document.querySelector('#petBond30Status').textContent.includes('保存できません')")
                ck("two-tab CAS prevents stale overwrite", row(page, "petBond30V1:qa-race")["value"] == {"version": 1, "equipped": True})
                tab2.close()

                # Finance transactions invariant
                ck("finance transactions unchanged", page.evaluate("() => HAM.DB.getAll('transactions')") == tx_before)

                # 12. Visual check: 5 species x 2 stages x 4 dirs + sleep (fixed frame for animal baby sleep!)
                for sp in SPECIES:
                    # Baby
                    seed_state(page, f"qa-vis-baby-{sp}", sp, "baby", days=30, bond30={"version": 1, "equipped": True})
                    open_pet_room(page)
                    page.wait_for_function("() => document.querySelector('#petAvatar .pet-character')?.dataset.bond30 === 'on'")
                    page.evaluate("""() => {
                      let st = document.getElementById('qaFreezeAnim');
                      if (!st) { st = document.createElement('style'); st.id = 'qaFreezeAnim'; document.head.appendChild(st); }
                      st.textContent = '#petAvatar, #petAvatar *, #petAvatar *::before, #petAvatar *::after { animation: none !important; transition: none !important; }';
                    }""")
                    visual["baby"][sp] = {}
                    for d in DIRS:
                        page.evaluate(f"() => {{ const ch = document.querySelector('#petAvatar .pet-character'); delete ch.dataset.sleepState; ch.dataset.facing = '{d}'; const art = ch.querySelector('.pet-illustration'); art.className = art.className.replace(/pet-art-(front|left|back|right)/g, 'pet-art-{d}'); HAM.PetGame._test.syncBond30Dom(); }}")
                        page.evaluate("() => { document.querySelector('#petAvatar .bond30-layer').hidden = false; }")
                        page.wait_for_timeout(80)
                        on_png = page.locator("#petAvatar").screenshot(animations="disabled")
                        page.evaluate("() => { document.querySelector('#petAvatar .bond30-layer').hidden = true; }")
                        page.wait_for_timeout(40)
                        off_png = page.locator("#petAvatar").screenshot(animations="disabled")
                        px = diff_px(on_png, off_png)
                        exp_zero = (sp == "animal" and d == "back") or (sp == "fairy" and d in ("back", "right")) or (sp == "yokai" and d == "back")
                        visual["baby"][sp][d] = {"diff_px": px, "expected_zero": exp_zero}
                        ck(f"baby {sp} {d} diff ({px})", (px == 0) if exp_zero else (px > 0), px)

                    # Baby sleep
                    page.evaluate("""() => {
                      const ch = document.querySelector('#petAvatar .pet-character');
                      ch.dataset.facing = 'front';
                      ch.dataset.sleepState = 'sleep';
                      const art = ch.querySelector('.pet-illustration');
                      art.className = art.className.replace(/pet-art-(front|left|back|right)/g, 'pet-art-front');
                      HAM.PetGame._test.syncBond30Dom();
                    }""")
                    page.wait_for_timeout(120)
                    vis = page.evaluate("() => getComputedStyle(document.querySelector('#petAvatar .bond30-layer')).visibility")
                    on_s = page.locator("#petAvatar").screenshot(animations="disabled")
                    page.evaluate("() => { document.querySelector('#petAvatar .bond30-layer').hidden = true; }")
                    page.wait_for_timeout(60)
                    off_s = page.locator("#petAvatar").screenshot(animations="disabled")
                    px_s = diff_px(on_s, off_s)
                    if sp == "animal":
                        visual["animal_baby_sleep_fixed"] = {"visibility": vis, "diff_px": px_s}
                        ck("animal baby sleep computed visibility hidden", vis == "hidden", vis)
                        ck("animal baby sleep fixed-frame diff_px == 0", px_s == 0, px_s)
                        # Wake restore check
                        page.evaluate("() => { delete document.querySelector('#petAvatar .pet-character').dataset.sleepState; HAM.PetGame._test.syncBond30Dom(); }")
                        vis_wake = page.evaluate("() => getComputedStyle(document.querySelector('#petAvatar .bond30-layer')).visibility")
                        ck("animal baby wake restores visibility visible", vis_wake == "visible", vis_wake)
                    else:
                        visual["baby"][sp]["sleep"] = {"diff_px": px_s, "visibility": vis}
                        ck(f"baby {sp} sleep overlay visible ({px_s})", px_s > 0, px_s)

                # Teen (5 species: check overlay loads & draws on canvas)
                for sp in SPECIES:
                    seed_state(page, f"qa-vis-teen-{sp}", sp, "teen", days=30, bond30={"version": 1, "equipped": True})
                    open_pet_room(page)
                    page.wait_for_function("() => document.querySelector('#petAvatar .teen-live')?.dataset.bond30 === 'on'", timeout=15000)
                    visual["teen"][sp] = {"bond30_loaded": page.evaluate("() => HAM.PetTeen._test.bond30Loaded()")}
                    ck(f"teen {sp} bond30 overlay loaded & active", visual["teen"][sp]["bond30_loaded"])

                # 13. Check all 28 bond30 assets return HTTP 200
                asset_urls = sorted(
                    f"./{p.relative_to(dir_cand).as_posix()}?v=0290c1"
                    for p in (dir_cand / "assets" / "bond30").rglob("*")
                    if p.is_file()
                )
                ck("28 bond30 assets exist on disk", len(asset_urls) == 28, len(asset_urls))
                statuses = page.evaluate(
                    """async urls => {
                      const out = [];
                      for (const u of urls) {
                        const r = await fetch(u);
                        out.push([u, r.status]);
                      }
                      return out;
                    }""",
                    asset_urls,
                )
                ck("all 28 bond30 assets HTTP 200", all(s == 200 for _, s in statuses), [x for x in statuses if x[1] != 200])

                # 14. Backup / real v0.2.88 & v0.2.89 round-trip on same origin
                backup = page.evaluate("() => HAM.DB.buildBackup()")
                stores_before = all_stores(page)
                ck("backup contains petBond30V1:qa-90", any(r["key"] == "petBond30V1:qa-90" for r in backup["stores"]["settings"]))

                roundtrip_results = {}
                for label, exists, sub, ver in [("v0.2.88", has_288, "v0288", "0.2.88"), ("v0.2.89", has_289, "v0289", "0.2.89")]:
                    if not exists:
                        roundtrip_results[label] = "NOT_RUN_DIR_MISSING"
                        continue
                    q = ctx.new_page()
                    q.goto(f"{base}/{sub}/index.html")
                    wait_ready(q, ver)
                    ck(f"{label} validates candidate backup", q.evaluate("b => HAM.DB.validateBackup(b)", backup))
                    q.evaluate("b => HAM.DB.restoreBackup(b)", backup)
                    reexp = q.evaluate("() => HAM.DB.buildBackup()")
                    ck(f"{label} retains petBond30V1:qa-90 on re-export", any(r["key"] == "petBond30V1:qa-90" and r["value"] == {"version": 1, "equipped": True} for r in reexp["stores"]["settings"]))
                    q.close()
                    # Reopen candidate & verify restore
                    page.goto(cand_url)
                    wait_ready(page, CANDIDATE)
                    page.evaluate("b => HAM.DB.restoreBackup(b)", reexp)
                    stores_after = all_stores(page)
                    ck(f"{label} round-trip keeps all non-meta stores identical", all(stores_after[k] == stores_before[k] for k in stores_before if k != "meta"))
                    roundtrip_results[label] = "PASS"

                ck("zero console/page errors", len(errors) == 0, errors)
                browser.close()

    out_path = dir_cand / "artifacts" / "pet_bond30_idb_qa.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    report = {
        "task": "BOND30-PHASE1-IMPL-R1",
        "candidate": CANDIDATE,
        "passed_count": len(checks),
        "checks": checks,
        "visual": visual,
        "roundtrip": roundtrip_results,
        "errors": errors,
    }
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"ALL_PASSED={len(checks)} report={out_path}")


if __name__ == "__main__":
    a1 = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    a2 = Path(sys.argv[2]) if len(sys.argv) > 2 else None
    a3 = Path(sys.argv[3]) if len(sys.argv) > 3 else Path(".")
    run_qa(a1, a2, a3)
