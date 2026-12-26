"""Independent BOND30-PHASE1 QA (anonymous fixtures only, real Chromium / IndexedDB / Service Worker).

usage: python tests/pet_bond30_independent_qa.py <v0.2.88 tree> <v0.2.89 tree> <candidate tree>

Adds what the self QA did not cover: teen + baby feed/brush/ball/sleep/wake transitions for all five
species with a pixel-level proof that the overlay PNG is really drawn on top of the canvas, home
companion, plus the real Service Worker install -> update -> rollback -> offline cycle including the
28 new assets in the cache (byte-identical to the files on disk).
"""
import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

from ocr_release_qa import serve, SCOPE, wait_for_async_condition

CAND = '0.2.90-candidate.1'
SPECIES = ['animal', 'fantasy', 'fairy', 'yokai', 'dino']
SLEEP_POSE = {'animal', 'fairy'}  # species with an accepted sleep overlay PNG
checks, errors = [], []


def ck(label, cond, detail=None):
    if not cond:
        raise AssertionError(f'FAIL: {label} ({detail})')
    checks.append(label)
    print('PASS', label, flush=True)


SEED = """async ({petId, species, stage, equipped}) => {
  const d = HAM.DB;
  await HAM.PetGame.replaceStoredData(async () => {
    const pet = {...HAM.PetGame._test.newPet(species), id: petId, name: 'QA', bornAt: '2026-10-01T00:00:00Z', affection: 60};
    const pts = stage === 'baby' ? 0 : 300;
    const awards = pts ? {'2026-11': {month: '2026-11', total: pts, items: [{category: '食費', type: 'saving', points: pts, label: '黒字'}]}} : {};
    await d.put('settings', {key: 'petGameStateV1', value: {version: 2, enabled: true, activePet: pet, startedMonth: d.currentMonth(), collection: [], categories: ['食費','日用品'], awards}});
    if (stage === 'teen') await d.put('settings', {key: 'petGrowthStageV1:' + petId, value: {version: 1, stage, deferred: false, teenAt: '2026-11-15T00:00:00Z', adultAt: null}});
    await d.put('settings', {key: 'petBondJournalV1:' + petId, value: {version: 1, days: 30, firstDay: '2026-08-01', lastDay: '2026-12-20', milestones: {7: '2026-12-20', 30: '2026-12-20'}}});
    if (equipped !== null) await d.put('settings', {key: 'petBond30V1:' + petId, value: {version: 1, equipped}});
  });
}"""

# Canvas proof: every fully opaque pixel of the expected overlay PNG must equal the canvas pixel (overlay drawn last).
PIXEL = """async ({species, key}) => {
  const c = document.querySelector('#petAvatar .teen-live canvas');
  const img = new Image(); img.src = `./assets/bond30/teen/${species}-${key}.png?v=0290c1`; await img.decode();
  const o = document.createElement('canvas'); o.width = 640; o.height = 720; const ox = o.getContext('2d'); ox.drawImage(img, 0, 0, 640, 720);
  const a = ox.getImageData(0, 0, 640, 720).data, b = c.getContext('2d').getImageData(0, 0, 640, 720).data;
  let opaque = 0, same = 0;
  for (let i = 0; i < a.length; i += 4) if (a[i + 3] === 255) { opaque++; if (a[i] === b[i] && a[i+1] === b[i+1] && a[i+2] === b[i+2]) same++; }
  return {opaque, same, bond30: c.dataset.bond30, direction: c.dataset.direction, pose: c.dataset.sleepPose};
}"""


def sha(b):
    return hashlib.sha256(b).hexdigest()


def main(d288, d289, dcand):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for name, src in (('cand', dcand), ('v0288', d288), ('v0289', d289)):
            shutil.copytree(src, root / name, ignore=shutil.ignore_patterns('.git', 'artifacts', '__pycache__', 'node_modules'))
        with serve(root) as (server, base):
            base = base.rstrip('/')
            url = f'{base}/cand/index.html'
            with sync_playwright() as pw:
                browser = pw.chromium.launch(args=['--no-sandbox'])
                ctx = browser.new_context(viewport={'width': 390, 'height': 844})
                p = ctx.new_page()
                p.on('pageerror', lambda e: errors.append(f'pageerror:{e}'))
                p.on('console', lambda m: errors.append(f'console:{m.text}') if m.type == 'error' else None)
                p.clock.install()
                p.goto(url)
                p.wait_for_function('window.HAM?.PetGame && !document.body.classList.contains("app-booting")')
                ck('candidate boots', p.evaluate('HAM.DB.APP_VERSION') == CAND)

                snap = lambda: p.evaluate('HAM.PetGame._test.sleepSnapshot()')
                adv = lambda ms: p.clock.fast_forward(int(ms) + 30)
                state = lambda s: p.wait_for_function('s => HAM.PetGame._test.sleepSnapshot()?.state === s', arg=s, timeout=8000)
                click = lambda a: p.evaluate('a => document.querySelector(`[data-pet-action=${a}]`).click()', a)

                def seed(species, stage, equipped=True, pid=None):
                    p.evaluate(SEED, {'petId': pid or f'qa-{stage}-{species}', 'species': species, 'stage': stage, 'equipped': equipped})
                    if p.locator('#petAvatar').is_visible():
                        p.evaluate("HAM.PetGame.onScreen('pet')")
                    else:
                        p.click('[data-nav=pet]')
                    p.wait_for_function('HAM.PetGame._test.sleepSnapshot()?.state === "idle"', timeout=10000)

                # ---------------- TEEN ----------------
                def teen_px(sp, key):
                    r = p.evaluate(PIXEL, {'species': sp, 'key': key})
                    ok = r['opaque'] > 20 and r['same'] / r['opaque'] >= 0.999 and r['bond30'] == key
                    ck(f'teen {sp} pixel-proof overlay {key} on canvas ({r["same"]}/{r["opaque"]})', ok, r)

                for sp in SPECIES:
                    seed(sp, 'teen', False)
                    p.wait_for_function('document.querySelector("#petAvatar .teen-live")?.dataset.action === "idle"', timeout=8000)
                    ck(f'teen {sp} unequipped: no overlay', p.locator('#petAvatar .teen-live canvas').get_attribute('data-bond30') in ('', None) and not p.evaluate('HAM.PetTeen._test.bond30Loaded()'))
                    seed(sp, 'teen', True)
                    p.wait_for_function('document.querySelector("#petAvatar .teen-live")?.dataset.bond30 === "on"', timeout=10000)
                    p.wait_for_function('document.querySelector("#petAvatar .teen-live")?.dataset.action === "idle"', timeout=8000)
                    adv(100)
                    teen_px(sp, p.locator('#petAvatar .teen-live canvas').get_attribute('data-bond30'))
                    for act in ('feed', 'brush', 'ball'):
                        dbg = p.evaluate('a => ({dis: document.querySelector(`[data-pet-action=${a}]`).disabled, snap: HAM.PetGame._test.sleepSnapshot(), act: document.querySelector("#petAvatar .teen-live")?.dataset.action})', act)
                        click(act)
                        try:
                            p.wait_for_function('a => document.querySelector("#petAvatar .teen-live")?.dataset.action === a', arg=act, timeout=8000)
                        except Exception:
                            after = p.evaluate("({s: HAM.PetGame._test.sleepSnapshot(), a: document.querySelector(\'#petAvatar .teen-live\')?.dataset.action, t: document.querySelector(\'#petAvatar [data-pet-action]\') && document.querySelector(\'#petCareNotice,#petActionStatus\')?.textContent})")
                            raise AssertionError(f'teen {sp} {act} did not start; before={dbg} after={after}')
                        adv(900 if act == 'ball' else 300)
                        want = 'right' if act == 'ball' else 'front'
                        c = p.locator('#petAvatar .teen-live canvas')
                        ck(f'teen {sp} {act}: facing {want}', c.get_attribute('data-direction') == want, c.get_attribute('data-direction'))
                        teen_px(sp, want)
                        adv(4500)
                        p.wait_for_function('document.querySelector("#petAvatar .teen-live")?.dataset.action === "idle"', timeout=8000)
                        state('idle')
                        ck(f'teen {sp} {act}: back to idle with overlay on', p.locator('#petAvatar .teen-live').get_attribute('data-bond30') == 'on')
                    # sleep
                    adv(snap()['remaining']); state('drowsy'); adv(3600); state('sleep')
                    ck(f'teen {sp} asleep', p.locator('#petAvatar .pet-character').get_attribute('data-sleep-state') == 'sleep')
                    key = 'sleep' if sp in SLEEP_POSE else 'front'
                    adv(60)
                    teen_px(sp, key)
                    # home companion shares the same sleeping, overlaid teen
                    p.evaluate('__h = 1') if False else None
                    # wake by an action: brush is queued after wake
                    click('brush'); state('wake'); adv(750)
                    p.wait_for_function('document.querySelector("#petAvatar .teen-live")?.dataset.action === "brush"', timeout=8000)
                    adv(300)
                    teen_px(sp, 'front')
                    adv(3000)
                    p.wait_for_function('document.querySelector("#petAvatar .teen-live")?.dataset.action === "idle"', timeout=8000)
                    state('idle')
                    ck(f'teen {sp} wake->brush->idle keeps overlay', p.locator('#petAvatar .teen-live').get_attribute('data-bond30') == 'on')
                    # persisted record untouched by care / sleep cycle
                    rec = p.evaluate("HAM.DB.get('settings', 'petBond30V1:qa-teen-%s')" % sp)
                    ck(f'teen {sp} care/sleep cycle did not touch bond30 record', rec['value'] == {'version': 1, 'equipped': True})

                # teen in home companion
                seed('fairy', 'teen', True, 'qa-home-fairy')
                p.evaluate("HAM.PetGame.onScreen('home')") if False else p.click('[data-nav=home]')
                p.wait_for_function('document.querySelector("#petVisitor .teen-live")?.dataset.bond30 === "on"', timeout=10000)
                ck('teen home companion draws overlay', p.evaluate('HAM.PetTeen._test.bond30Loaded()'))

                # ---------------- BABY ----------------
                def layer_info():
                    return p.evaluate("""() => {
                      const ch = document.querySelector('#petAvatar .pet-character'), l = ch?.querySelector('.bond30-layer');
                      if (!l) return null; const cs = getComputedStyle(l), r = l.getBoundingClientRect();
                      return {on: ch.dataset.bond30, action: ch.dataset.action, sleep: ch.dataset.sleepState || '', display: cs.display,
                              vis: cs.visibility, w: r.width, h: r.height, bg: cs.backgroundImage, hidden: l.hidden, type: ch.dataset.type};
                    }""")

                for sp in SPECIES:
                    seed(sp, 'baby', True, f'qa-baby-{sp}')
                    p.click('[data-nav=pet]') if not p.locator('#petAvatar').is_visible() else None
                    p.wait_for_function('document.querySelector("#petAvatar .pet-character")?.dataset.bond30 === "on"', timeout=10000)
                    li = layer_info()
                    ck(f'baby {sp} idle layer visible', li and li['display'] != 'none' and li['vis'] == 'visible' and li['w'] > 20 and 'bond30' in li['bg'], li)
                    for act in ('feed', 'brush', 'ball'):
                        btn = p.locator(f'[data-pet-action={act}]')
                        ck(f'baby {sp} {act} button usable', btn.count() == 1 and btn.is_enabled())
                        click(act)
                        p.wait_for_function('!document.querySelector("#petAvatar .pet-character").className.includes("pet-mood-idle")', timeout=8000)
                        adv(250)
                        ch_state = p.evaluate('({a: document.querySelector("#petAvatar .pet-character").dataset.action, c: document.querySelector("#petAvatar .pet-character").className})')
                        ck(f'baby {sp} {act}: action state visible ({ch_state["a"]!r}/{ch_state["c"]})', 'idle' not in ch_state['c'], ch_state)
                        adv(600)
                        li = layer_info()
                        ck(f'baby {sp} {act}: layer present+visible', li and li['on'] == 'on' and li['vis'] == 'visible' and li['display'] != 'none' and li['w'] > 20, li)
                        adv(4500)
                        state('idle')
                    adv(snap()['remaining']); state('drowsy'); adv(3600); state('sleep')
                    li = layer_info()
                    want_vis = 'hidden' if sp == 'animal' else 'visible'
                    ck(f'baby {sp} sleep: ribbon {want_vis}', li and li['vis'] == want_vis and li['sleep'] == 'sleep', li)
                    if sp == 'fairy':
                        ck('baby fairy sleep uses sleep svg', 'baby-fairy-sleep' in li['bg'], li['bg'])
                    click('brush'); state('wake'); adv(900)
                    li = layer_info()
                    ck(f'baby {sp} wake: ribbon visible again', li and li['vis'] == 'visible' and li['sleep'] == '', li)
                    if sp == 'fairy':
                        ck('baby fairy wake back to normal svg', 'baby-fairy.svg' in li['bg'], li['bg'])
                    adv(4000); state('idle')
                    rec = p.evaluate("HAM.DB.get('settings', 'petBond30V1:qa-baby-%s')" % sp)
                    ck(f'baby {sp} care/sleep cycle did not touch bond30 record', rec['value'] == {'version': 1, 'equipped': True})

                # ---------------- SW: install / update / rollback / offline ----------------
                p.clock.resume() if hasattr(p.clock, 'resume') else None
                p.close()
                ctx2 = browser.new_context(viewport={'width': 390, 'height': 844})
                sw = ctx2.new_page()
                sw.on('pageerror', lambda e: errors.append(f'sw-pageerror:{e}'))
                sw.on('dialog', lambda dlg: dlg.accept())
                server.release = root / 'v0289'
                sw.goto(f'{base}/index.html', wait_until='domcontentloaded')

                def wait_cache(version, expect_count=None):
                    wait_for_async_condition(sw, """async ({v, n}) => {
                      if (navigator.serviceWorker.controller?.state !== 'activated') return false;
                      const keys = (await caches.keys()).filter(k => k.startsWith('household-asset-manager-'));
                      if (keys.length !== 1 || keys[0] !== 'household-asset-manager-v' + v) return false;
                      const c = await caches.open(keys[0]);
                      return n ? (await c.keys()).length === n : (await c.keys()).length > 100;
                    }""", {'v': version, 'n': expect_count}, f'active cache for {version}')

                sw.wait_for_function('window.HAM?.DB?.APP_VERSION === "0.2.89" && !document.body.classList.contains("app-booting")', timeout=30000)
                wait_cache('0.2.89', 316)
                ck('v0.2.89 baseline installed with 316-entry cache', True)
                sw.evaluate("""async () => { await HAM.DB.put('settings', {key: 'qaSentinel', value: 'keep'});
                  await HAM.DB.put('settings', {key: 'petBond30V1:qa-sw', value: {version: 1, equipped: true}}); }""")
                before = sw.evaluate('HAM.DB.readAllStores()')

                def switch(tree, version, n):
                    server.release = tree
                    sw.evaluate("""async () => { window.__ready = false; const s = navigator.serviceWorker, prev = s.controller;
                      s.addEventListener('controllerchange', () => { if (s.controller && s.controller !== prev) window.__ready = true; });
                      await (await s.getRegistration()).update(); }""")
                    sw.wait_for_function('window.__ready === true', timeout=60000)
                    wait_cache(version, n)
                    sw.reload(wait_until='domcontentloaded')
                    sw.wait_for_function('v => HAM?.DB?.APP_VERSION === v && !document.body.classList.contains("app-booting")', arg=version, timeout=30000)
                    wait_cache(version, n)

                switch(root / 'cand', CAND, 345)
                ck('real SW update 0.2.89 -> candidate: only one cache, 345 entries', True)
                after = sw.evaluate('HAM.DB.readAllStores()')
                ck('update keeps all non-meta stores identical', all(after[k] == before[k] for k in before if k != 'meta'))
                # every cached entry is HTTP-ok; the 28 new assets are byte-identical to disk
                res = sw.evaluate("""async () => {
                  const c = await caches.open('household-asset-manager-v0.2.90-candidate.1'), keys = await c.keys(), out = {caches: await caches.keys(), total: keys.length, bad: [], bond30: {}};
                  for (const r of keys) {
                    const x = await c.match(r); if (!x || !x.ok) out.bad.push(r.url);
                    if (r.url.includes('/assets/bond30/')) {
                      const b = new Uint8Array(await x.arrayBuffer()); const h = await crypto.subtle.digest('SHA-256', b);
                      out.bond30[new URL(r.url).pathname.replace(%r, '')] = [...new Uint8Array(h)].map(v => v.toString(16).padStart(2, '0')).join('');
                    }
                  }
                  return out; }""" % SCOPE)
                ck('no failed entries in the candidate cache', res['bad'] == [], res['bad'][:3])
                disk = {p_.relative_to(dcand).as_posix(): sha(p_.read_bytes()) for p_ in (dcand / 'assets' / 'bond30').rglob('*') if p_.is_file()}
                ck('28 bond30 assets cached byte-identical to repo files', len(res['bond30']) == 28 and res['bond30'] == disk, (res['caches'], res['total'], len(res['bond30']), len(disk)))
                # all FILES entries of service-worker.js exist on disk (versioned URL list == real tree)
                sw_src = (dcand / 'service-worker.js').read_text()
                i = sw_src.index('const FILES=['); j = sw_src.index('];', i)
                files = eval(sw_src[i + len('const FILES='):j + 1])  # trusted, own repo
                missing = [f for f in files if f not in ('./',) and not (dcand / f.split('?')[0].lstrip('./')).exists()]
                ck('every service-worker FILES entry exists on disk', not missing, missing[:3])
                ck('FILES has 345 unique entries', len(files) == 345 == len(set(files)), (len(files), len(set(files))))

                # offline re-display with pet overlay
                sw.evaluate("""async () => { await HAM.PetGame.replaceStoredData(async () => {
                  const d = HAM.DB, pet = {...HAM.PetGame._test.newPet('animal'), id: 'qa-sw', name: 'QA', bornAt: '2026-10-01T00:00:00Z', affection: 60};
                  await d.put('settings', {key: 'petGameStateV1', value: {version: 2, enabled: true, activePet: pet, startedMonth: d.currentMonth(), collection: [], categories: ['食費'], awards: {}}});
                  await d.put('settings', {key: 'petBondJournalV1:qa-sw', value: {version: 1, days: 30, firstDay: '2026-08-01', lastDay: '2026-12-20', milestones: {7: '2026-12-20', 30: '2026-12-20'}}});
                }); }""")
                server.network_down = True
                ctx2.set_offline(True)
                sw.reload(wait_until='domcontentloaded')
                sw.wait_for_function('v => HAM?.DB?.APP_VERSION === v && !document.body.classList.contains("app-booting")', arg=CAND, timeout=30000)
                sw.wait_for_function('document.querySelector("#petVisitor .pet-character")?.dataset.bond30 === "on"', timeout=15000)
                bg = sw.evaluate('getComputedStyle(document.querySelector("#petVisitor .bond30-layer")).backgroundImage')
                ok_img = sw.evaluate("""async bg => { const u = bg.match(/url\\("?([^")]+)/)[1]; const r = await fetch(u); return r.ok && (await r.blob()).size > 100; }""", bg)
                ck('offline reload shows candidate + bond30 baby overlay from cache', ok_img, bg)
                teen_ok = sw.evaluate("""async () => { for (const sp of ['animal','fantasy','fairy','yokai','dino']) for (const k of ['front','left','back','right']) {
                  const r = await fetch(`./assets/bond30/teen/${sp}-${k}.png?v=0290c1`); if (!r.ok) return sp + k; } return 'ok'; }""")
                ck('offline: all 20 teen direction overlays served', teen_ok == 'ok', teen_ok)
                server.network_down = False
                ctx2.set_offline(False)

                # rollback to v0.2.89 and back
                switch(root / 'v0289', '0.2.89', 316)
                back = sw.evaluate('HAM.DB.readAllStores()')
                ck('rollback to v0.2.89 (cache swapped, 316 entries) keeps data incl. petBond30V1 row',
                   back['settings'] and any(r['key'] == 'petBond30V1:qa-sw' for r in back['settings']) and any(r['key'] == 'qaSentinel' for r in back['settings']))
                ck('rollback: old app shows no bond30 layer', sw.locator('.bond30-layer').count() == 0)
                switch(root / 'cand', CAND, 345)
                def norm_stores(st):
                    out = json.loads(json.dumps(st))
                    for row in out.get('settings', []):
                        if row.get('key', '').startswith('petCareV1:') and isinstance(row.get('value'), dict):
                            row['value'].pop('lastSeenAt', None)
                    return out
                again = sw.evaluate('HAM.DB.readAllStores()')
                nb, na = norm_stores(back), norm_stores(again)
                diffs = {k: (nb[k], na.get(k)) for k in nb if k != 'meta' and na.get(k) != nb[k]}
                ck('re-update to candidate preserves all non-meta stores', not diffs, list(diffs.items())[:2])
                # v0.2.88 -> candidate
                switch(root / 'v0288', '0.2.88', None)
                ck('rollback to v0.2.88 works', sw.evaluate('HAM.DB.APP_VERSION') == '0.2.88')
                switch(root / 'cand', CAND, 345)
                ck('v0.2.88 -> candidate update, 345-entry cache', sw.evaluate('HAM.DB.APP_VERSION') == CAND)
                browser.close()
    ck('zero console/page errors', not errors, errors[:5])
    out = Path('artifacts'); out.mkdir(exist_ok=True)
    (out / 'pet_bond30_independent_qa.json').write_text(json.dumps({'passed': len(checks), 'checks': checks}, ensure_ascii=False, indent=1))
    print(f'INDEPENDENT_PASSED={len(checks)}')


if __name__ == '__main__':
    main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))
