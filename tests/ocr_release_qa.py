"""Exercise the stable-to-OCR release upgrade, offline paths, and rollback under a Pages-like scope."""

import argparse
from contextlib import contextmanager
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import socket
from time import monotonic
from threading import Thread
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

OLD = '0.2.82'
NEW = '0.2.99-candidate.1'
PREVIOUS_STABLE = '0.2.89'
VERSION_KEYS = {'0.2.82': '0282', '0.2.84': '0284', '0.2.85': '0285', '0.2.86': '0286',
                PREVIOUS_STABLE: '0289', '0.2.90': '0290', '0.2.91': '0291', '0.2.92': '0292', '0.2.93': '0293', '0.2.94': '0294', '0.2.95': '0295', NEW: '0298'}
# Per-version expectations for the *active* Service Worker cache (full asset list, versioned URLs).
# app/db/styles query keys differ per release; counts are the exact number of cached requests.
# v0.2.92: app.js stays 0289, styles.css stays 0288, db.js/pet-game.js/pet-illustration.js/pet-storybook.css use 0292,
# and 1 net new entry (pet-storybook.css) brings 346 -> 347.
CACHE_EXPECT = {
    PREVIOUS_STABLE: {'app': '0299c1', 'db': '0289', 'styles': '0299c1', 'count': 316},
    NEW: {'app': '0299c1', 'db': '0299c1', 'styles': '0299c1', 'count': 351},
}
SCOPE = '/household-asset-manager/'
CASH = '[data-input-panel="cash"]'
FRAME = '#receiptOCRView iframe'
CSV = 'ご利用年月日,利用店名,利用金額,支払い金額,支払区分,今回回数,摘要\n2026/12/06,架空検証書店,1250,1250,1回払い,1,\n'


class Handler(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map,
                      '.gz': 'application/octet-stream', '.webmanifest': 'application/manifest+json'}

    def __init__(self, request, address, server):
        super().__init__(request, address, server, directory=str(server.release))

    def do_GET(self):
        path = urlsplit(self.path).path
        if not path.startswith(SCOPE):
            return self.send_error(404)
        if self.server.network_down:
            self.close_connection=True
            try:
                self.connection.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            return
        if path.startswith(SCOPE + 'receipt-ocr/assets/'):
            self.server.engine_requests += 1
        return super().do_GET()

    def translate_path(self, path):
        assert path.startswith(SCOPE), path
        return super().translate_path('/' + path.removeprefix(SCOPE))

    def send_head(self):
        # Replacing release directories changes bytes independently of filesystem mtime.
        # CacheStorage below still exercises the real versioned Service Worker cache.
        if 'If-Modified-Since' in self.headers:
            del self.headers['If-Modified-Since']
        return super().send_head()

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store')
        super().end_headers()

    def log_message(self, *_):
        pass


@contextmanager
def serve(old_root):
    with ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server:
        server.daemon_threads = True
        server.release, server.engine_requests, server.network_down = old_root, 0, False
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            yield server, f'http://localhost:{server.server_port}{SCOPE}'
        finally:
            server.shutdown()


def wait_for_async_condition(page, predicate, arg, label):
    deadline = monotonic() + 30
    while monotonic() < deadline:
        if page.evaluate(predicate, arg):
            return
        page.wait_for_timeout(80)
    raise AssertionError('Timed out waiting for ' + label)


def boot(page, version):
    page.wait_for_function("""v => window.HAM?.DB?.APP_VERSION === v
      && !document.body.classList.contains('app-booting')""", arg=version, timeout=30000)
    expect(page.locator('.app-header .sub').first).to_have_text('v' + version)
    version_key = VERSION_KEYS[version]
    expect_cache = CACHE_EXPECT.get(version) or {'app': version_key, 'db': version_key,
                                                 'styles': version_key, 'count': 307}
    wait_for_async_condition(page, """async ({version, expected, scope}) => {
      if (navigator.serviceWorker.controller?.state !== 'activated') return false;
      if ((await navigator.serviceWorker.getRegistration())?.scope !== new URL(scope, location.origin).href)
        return false;
      const name = 'household-asset-manager-v' + version;
      const keys = (await caches.keys()).filter(k => k.startsWith('household-asset-manager-'));
      if (keys.length !== 1 || keys[0] !== name) return false;
      const cache = await caches.open(name);
      const all = (await cache.keys()).map(request => {
        const url = new URL(request.url);
        return url.pathname + url.search;
      });
      return all.length === expected.count &&
        !all.some(path => path.startsWith(scope + 'receipt-ocr/')) &&
        all.includes(scope + 'app.js?v=' + expected.app) &&
        all.includes(scope + 'db.js?v=' + expected.db) &&
        all.includes(scope + 'styles.css?v=' + expected.styles) &&
        !all.some(path => path.startsWith(scope + 'receipt-ocr/assets/'));
    }""", {'version':version,'expected':expect_cache,'scope':SCOPE}, f'active cache for {version}')

def switch(page, server, root, version):
    server.release = root
    page.evaluate("""
      async () => {
        const service = navigator.serviceWorker;
        const previous = service.controller;
        window.qaReplacementReady = false;
        const observe = () => {
          if (service.controller && service.controller !== previous) {
            window.qaReplacementReady = true;
            service.removeEventListener('controllerchange', observe);
          }
        };
        service.addEventListener('controllerchange', observe);
        await (await service.getRegistration()).update();
        observe();
      }
    """)
    wait_for_async_condition(page, """async v => {
      if (!window.qaReplacementReady || navigator.serviceWorker.controller?.state !== 'activated') return false;
      const expected = 'household-asset-manager-v' + v;
      const cachesForApp = (await caches.keys()).filter(key => key.startsWith('household-asset-manager-'));
      return cachesForApp.length === 1 && cachesForApp[0] === expected;
    }""", version, f'service worker replacement for {version}')
    page.reload(wait_until='domcontentloaded')
    boot(page, version)


def open_cash(page):
    page.locator('[data-nav=input]').click()
    page.locator(CASH).click()
    expect(page.locator('#cashAmount')).to_be_visible()


def get_reader(page, version):
    page.wait_for_function('!history.state?.receiptOCR')
    page.locator('#openReceiptOCR').click()
    frame = page.frame_locator(FRAME)
    picker = page.locator('#receiptOCRFile')
    expect(picker).to_be_visible(timeout=12000)
    expect(frame.locator('html')).to_have_attribute('data-receipt-ocr-ready', version)
    assert page.locator(FRAME).get_attribute('srcdoc'), 'OCR Reader must open without separate HTML navigation'
    return frame


def count(page):
    return page.evaluate("async () => (await HAM.DB.getAll('transactions')).length")


def run(page, server, base_url, args, results):
    def check(label, passed):
        assert passed, label
        results.append(label)
        print('PASS', label, flush=True)

    page.goto(base_url, wait_until='domcontentloaded')
    boot(page, OLD)
    page.on('dialog', lambda dialog: dialog.accept())
    seed = page.evaluate("""async () => {
      const db = HAM.DB;
      const now = db.now();
      const common = {month:'2026-12', sourceType:'manual', createdAt:now, updatedAt:now};
      await db.put('transactions',{...common,id:'qa-income',kind:'income',date:'2026-12-01',amount:10000,
        category:'給与',paymentMethod:'bank_transfer'});
      await db.put('transactions',{...common,id:'qa-expense',kind:'expense',date:'2026-12-02',amount:700,
        category:'日用品',paymentMethod:'cash'});
      await db.put('accounts',{id:'qa-bank',name:'架空銀行',category:'bank',active:true,createdAt:now,updatedAt:now});
      await db.put('assetSnapshots',{month:'2026-12',accountId:'qa-bank',value:20000,confirmed:true,updatedAt:now});
      return db.buildBackup();
    }""")
    check('old app and synthetic fixture available', seed['appVersion'] == OLD and count(page) == 2)
    switch(page, server, args.new, NEW)
    check('online update activated the new SW and kept both original records', count(page) == 2 and server.engine_requests == 0)
    shape = page.evaluate("""async () => {
      const d = await HAM.DB.open();
      return [d.name,d.version,HAM.DB.SCHEMA_VERSION,d.objectStoreNames.length];
    }""")
    check('same IndexedDB name, DB version, JSON schema and 11 stores', shape == ['householdAssetManagerDB_v2', 2, 3, 11])
    check('candidate accepts previous version JSON', page.evaluate('(p) => HAM.DB.validateBackup(p)', seed))

    manifest = page.evaluate("""async () => {
      const href = document.querySelector('link[rel=manifest]').href;
      const response = await fetch(href);
      return {status:response.status, body:await response.json(), href};
    }""")
    body=manifest['body']
    check('production manifest and installed app identity preserved',
          manifest['status']==200 and body==json.loads((args.old/'manifest.webmanifest').read_text())
          and body['start_url']=='./index.html' and body['scope']=='./'
          and body['display']=='standalone' and len(body['icons'])==2)

    context=page.context
    server.network_down=True
    context.set_offline(True)
    page.goto(base_url+'index.html', wait_until='domcontentloaded')
    boot(page, NEW)
    check('offline launch via PWA start URL keeps both indexed records and has no OCR asset requests',
          count(page)==2 and server.engine_requests==0)
    open_cash(page)
    frame=get_reader(page,'0284')
    page.locator('#receiptOCRFile').set_input_files(args.image)
    frame.locator('#read').click()
    expect(frame.locator('#status')).to_contain_text('通信に失敗しました', timeout=12000)
    expect(frame.locator('#transferOCR')).to_be_disabled()
    check('cold offline OCR explains connection failure and leaves records untouched',
          count(page)==2 and server.engine_requests==0)
    page.locator('#closeReceiptOCR').click()
    expect(page.locator('#cashAmount')).to_be_visible()
    check('offline manual entry remains available after declining OCR', count(page)==2)
    server.network_down=False
    context.set_offline(False)
    frame=get_reader(page,'0284')
    page.locator('#receiptOCRFile').set_input_files(args.image)
    frame.locator('#read').click()
    expect(frame.locator('#transferOCR')).to_be_enabled(timeout=25000)
    check('actual OCR in updated candidate and six engine asset requests', (
        frame.locator('#amount').input_value(), frame.locator('#date').input_value(),
        server.engine_requests,
    ) == ('300', '2026-12-05', 6))
    page.locator('#closeReceiptOCR').click()
    expect(page.locator(FRAME)).to_be_hidden()
    server.network_down=True
    context.set_offline(True)
    page.close()
    page=context.new_page()
    page.on('dialog', lambda d:d.accept())
    page.goto(base_url+'index.html',wait_until='domcontentloaded')
    boot(page, NEW)
    open_cash(page)
    frame=get_reader(page,'0284')
    expect(frame.locator('#preview')).to_be_hidden()
    page.locator('#receiptOCRFile').set_input_files(args.image)
    frame.locator('#read').click()
    expect(frame.locator('#transferOCR')).to_be_enabled(timeout=25000)
    check('warm offline OCR works after closing the tab, with zero extra engine downloads',
          frame.locator('#amount').input_value()=='300' and frame.locator('#date').input_value()=='2026-12-05'
          and server.engine_requests==6 and count(page)==2)
    server.network_down=False
    context.set_offline(False)
    frame.locator('#transferOCR').click()
    expect(page.locator(FRAME)).to_be_hidden()
    frame=get_reader(page,'0284')
    expect(frame.locator('#preview')).to_be_hidden()
    expect(frame.locator('#amount')).to_have_value('')
    expect(frame.locator('#date')).to_have_value('')
    expect(frame.locator('#read')).to_be_disabled()
    page.locator('#closeReceiptOCR').click()
    check('after transfer the retained Reader opens in initial state without creating a record', count(page)==2)
    expect(page.locator('#cashAmount')).to_have_value('300')
    expect(page.locator('#manualPaymentMethod')).to_have_value('')
    check('transcription leaves both existing rows untouched', count(page) == 2)
    page.locator('#cashSave').click()
    expect(page.locator('#toast')).to_contain_text('支払方法')
    check('saving remains blocked without payment method', count(page) == 2)
    page.locator('#manualPaymentMethod').select_option('cash')
    page.locator('#cashSave').click()
    wait_for_async_condition(page,"async () => (await HAM.DB.getAll('transactions')).length === 3",
                             None,'the explicitly saved expense')
    check('explicit save creates exactly one ordinary cash expense', page.evaluate("""async () =>
      (await HAM.DB.getAll('transactions')).filter(t => t.amount===300 && t.paymentMethod==='cash'
       && t.sourceType==='manual' && !Object.keys(t).some(k => /ocr|image/i.test(k))).length === 1"""))

    # The committed cash row can be visible before its save handler finishes refreshing.
    expect(page.locator('#cashSave')).to_be_enabled()
    page.locator('[data-nav=home]').click()
    page.locator('[data-go=input][data-subview=csv]').click()
    csv_file = {'name': 'qa_20270110.csv', 'mimeType': 'text/csv', 'buffer': CSV.encode()}
    page.locator('#dcardFile').set_input_files(csv_file)
    expect(page.locator('#csvImportButton')).to_be_visible()
    page.locator('#csvImportButton').click()
    expect(page.locator('#csvPreview')).to_contain_text('1件を登録しました')
    csv_rows = page.evaluate("""async () => (await HAM.DB.getAll('transactions')).map(
      ({amount,sourceType,date,kind}) => ({amount,sourceType,date,kind}))""")
    assert len(csv_rows) == 4, csv_rows
    assert sum(t.get('sourceType') == 'dcard_csv' and t['amount'] == 1250
               and t['date'] == '2026-12-06' for t in csv_rows) == 1, csv_rows
    check('synthetic CSV import creates the expected single row', True)
    page.locator('#dcardFile').set_input_files(csv_file)
    expect(page.locator('#csvPreview')).to_contain_text('取込済み')
    check('same CSV is rejected as already imported', count(page) == 4)

    actual = page.evaluate("""async () => {
      const db = HAM.DB;
      const transfer = TransferStorageR2.create(db);
      const original = await HAM.Analysis.summary('2026-12');
      await transfer.add(await transfer.read(),{id:'qa-transfer',from:'qa-bank',to:'cash-wallet',
        amount:5000,sent:'2026-12-02'});
      const updated = await HAM.Analysis.summary('2026-12');
      const fields = ({income,expense,saving}) => [income,expense,saving];
      return {before:fields(original),after:fields(updated),
        pending:(await transfer.balanceReview('2026-12-12')).pendingTotal};
    }""")
    check('monthly income, expense and savings exclude internal movement',
          actual == {'before': [10000, 2250, 7750], 'after': [10000, 2250, 7750], 'pending': 5000})
    page.locator('[data-nav=home]').click()
    expect(page.locator('#homeMonthlySummary')).to_contain_text('2,250')
    check('home renders the representative monthly summary without extra transactions', count(page) == 4)
    page.locator('#manageNav').click()
    page.locator('#manageMenu [data-nav=data]').click()
    with page.expect_download() as download:
        page.locator('#backupExport').click()
    candidate = json.loads(download.value.path().read_text())
    check('JSON UI preserves schema, transaction and transfer counts', candidate['appVersion'] == NEW
          and candidate['schemaVersion'] == 3 and candidate['counts']['transactions'] == 4
          and len(next(x for x in candidate['stores']['settings']
                       if x['key'] == 'internalTransferV1')['value']['rows']) == 1)

    switch(page, server, args.old, OLD)
    check('online rollback preserved records, CSV and internal transfer', count(page) == 4 and page.evaluate("""async () =>
      (await HAM.DB.getAll('cardImports')).length === 1 &&
      (await TransferStorageR2.create(HAM.DB).read()).rows[0]?.id === 'qa-transfer'"""))
    check('previous version validates new JSON', page.evaluate('(p) => HAM.DB.validateBackup(p)', candidate))
    page.evaluate("() => HAM.DB.del('transactions','qa-expense')")
    check('isolated mutation before restoration', count(page) == 3)
    page.evaluate('(p) => HAM.DB.restoreBackup(p)', candidate)
    check('actual v0.2.82 restore of v0.2.88 JSON restores all four synthetic transactions', count(page) == 4)
    rollback = page.evaluate('() => HAM.DB.buildBackup()')
    open_cash(page)
    expect(page.locator('#openReceiptOCR')).to_have_count(0)
    check('rollback restores the original cash entry and does not expose an OCR control', count(page)==4)
    switch(page, server, args.new, NEW)
    check('re-upgrade accepts the rolled back JSON and preserves all rows', count(page) == 4
          and page.evaluate('(p) => HAM.DB.validateBackup(p)', rollback))
    page.evaluate('(p) => HAM.DB.restoreBackup(p)', rollback)
    check('actual v0.2.88 restore of v0.2.82 JSON keeps all four transactions and the transfer', count(page) == 4
          and page.evaluate("async () => (await TransferStorageR2.create(HAM.DB).read()).rows.length === 1"))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('old', type=Path)
    p.add_argument('new', type=Path)
    p.add_argument('--image',type=Path,required=True)
    p.add_argument('--chrome')
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    checks, errors = [], []
    with sync_playwright() as pw, serve(args.old) as (site, base):
        browser = pw.chromium.launch(executable_path=args.chrome,
                                     args=['--no-sandbox', '--no-proxy-server', '--disable-background-networking'])
        context = browser.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True,
                                      has_touch=True, timezone_id='Asia/Tokyo', accept_downloads=True)
        context.add_init_script("""(() => { const RealDate = Date; const offset = RealDate.parse('2026-12-31T12:00:00+09:00') - RealDate.now(); class FixtureDate extends RealDate { constructor(...args) { super(...(args.length ? args : [RealDate.now() + offset])); } static now() { return RealDate.now() + offset; } } window.Date = FixtureDate; })();""")
        page = context.new_page()
        context.on('page',lambda p:p.on('pageerror',lambda e:errors.append(str(e))))
        page.on('pageerror', lambda error: errors.append(str(error)))
        network=[]
        def capture(p):
            p.on('requestfailed',lambda r:network.append(('failed', r.url, r.failure)))
            p.on('response',lambda r:network.append(('response', r.url, r.status, r.from_service_worker)) if
                 r.request.resource_type in ('script','document') else None)
            p.on('console',lambda m:network.append(('console',m.type,m.text)) if m.type=='error' else None)
        capture(page)
        context.on('page',capture)
        try:
            run(page, site, base, args, checks)
            assert not errors, errors
        except Exception:
            page=context.pages[-1]
            details = page.evaluate("""async () => ({
              version:window.HAM?.DB?.APP_VERSION,
              heading:document.querySelector('.app-header .sub')?.textContent,
              layout:document.body.className,
              caches:await caches.keys(),
              controller:navigator.serviceWorker.controller?.state,
              workerChanged:window.qaReplacementReady,
              toast:document.querySelector('#toast')?.textContent,
            })""")
            print('QA state:', details, flush=True)
            print('QA network:', json.dumps(network[-90:],ensure_ascii=False),flush=True)
            raise
        finally:
            args.output.write_text(json.dumps({'passed':len(checks),'checks':checks,'pageErrors':errors,
                                               'browser':browser.version,'scope':SCOPE,'assetRequests':site.engine_requests,
                                               'offlineMethod':'Chromium offline with the test origin also dropping connections'},
                                               ensure_ascii=False, indent=2) + '\n')
            browser.close()
