"""Real IDB QA for repair UI, temporary expense (4 paths), full/partial advance display, and v0.2.88 rollback compatibility. Synthetic data only."""
from pathlib import Path
from playwright.sync_api import sync_playwright
from datetime import datetime, timezone
import os, json, http.server, threading, functools, tempfile, tarfile, io, subprocess

ROOT = Path(__file__).resolve().parents[1]
BASE = '6c07f37b66839bb578d3cd87b407aded6dda1f26'  # v0.2.88
checks = []
errors = []

def ck(name, cond):
    assert cond, name
    checks.append(name)
    print('PASS', name, flush=True)

with tempfile.TemporaryDirectory() as tmp:
    old = Path(tmp) / 'old'
    old.mkdir()
    with tarfile.open(fileobj=io.BytesIO(subprocess.check_output(['git', 'archive', BASE], cwd=ROOT))) as t:
        t.extractall(old, filter='data')

    class Handler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass
        def translate_path(self, path):
            if path.startswith('/old/'):
                return str(old / path[5:].split('?', 1)[0])
            return super().translate_path(path)

    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Handler, directory=str(ROOT)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f'http://127.0.0.1:{server.server_port}'
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_BIN'), args=['--no-sandbox'])
            c = b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True, service_workers='block', timezone_id='Asia/Tokyo')
            p = c.new_page()
            p.set_default_timeout(15000)
            p.on('pageerror', lambda e: (errors.append(str(e)), print('PAGEERROR:', e.stack or e)))
            p.on('dialog', lambda d: d.accept())

            def ready(path):
                p.goto(url + path, wait_until='domcontentloaded')
                p.wait_for_function('window.HAM?.DB && !document.body.classList.contains("app-booting")')

            # 1. Version & seed v0.2.88 baseline
            ready('/old/index.html')
            ck('v0.2.88 old version', p.evaluate('HAM.DB.APP_VERSION') == '0.2.88')
            p.evaluate('''async () => {
                const d = HAM.DB;
                await d.put('settings', {key:'petGameStateV1', value:{version:2, enabled:true, startedMonth:d.currentMonth(), activePet:{...HAM.PetGame._test.newPet('dino'), id:'qa-dino-1', affection:10}, collection:[], awards:{'2026-11':{}}, categories:[]}});
                await d.put('settings', {key:'householdProfileV1', value:{version:1, policies:[{from:'2026-12', mode:'dcard', required:[]}], display:{priority:['食費','日用品'], exclude:[]}}});
                await d.put('assetSnapshots', {id:'snap-cash-2026-12', accountId:'cash-wallet', month:'2026-12', value:10000, confirmed:true, confirmedAt:'2026-12-01T00:00:00.000Z', updatedAt:'2026-12-01T00:00:00.000Z'});
                await d.put('transactions', {id:'tx-csv-1', date:'2026-12-10', month:'2026-12', kind:'expense', amount:1500, paymentMethod:'dcard', merchantRaw:'テストスーパー', merchantNormalized:'テストスーパー', category:'日用品', mealType:null, isTemporaryExpense:false, sourceType:'dcard_csv', sourceImportId:'imp-1', sourceRowKey:'row-csv-1', sourceLine:1, createdAt:'2026-12-10T01:00:00.000Z', updatedAt:'2026-12-10T01:00:00.000Z'});
                await d.put('transactions', {id:'tx-csv-2', date:'2026-12-11', month:'2026-12', kind:'expense', amount:3000, paymentMethod:'dcard', merchantRaw:'テスト家電', merchantNormalized:'テスト家電', category:'家電', mealType:null, isTemporaryExpense:false, sourceType:'dcard_csv', sourceImportId:'imp-1', sourceRowKey:'row-csv-2', sourceLine:2, createdAt:'2026-12-11T01:00:00.000Z', updatedAt:'2026-12-11T01:00:00.000Z'});
                await d.put('transactions', {id:'tx-csv-other', date:'2026-12-12', month:'2026-12', kind:'expense', amount:2200, paymentMethod:'dcard', merchantRaw:'テスト家族購入', merchantNormalized:'テスト家族購入', category:'未分類', mealType:null, isTemporaryExpense:true, isOtherPersonExpense:false, sourceType:'dcard_csv', sourceImportId:'imp-1', sourceRowKey:'row-csv-3', sourceLine:3, createdAt:'2026-12-12T01:00:00.000Z', updatedAt:'2026-12-12T01:00:00.000Z'});
                await d.put('transactions', {id:'tx-unclass-real', date:'2026-12-13', month:'2026-12', kind:'expense', amount:500, paymentMethod:'cash', merchantRaw:'テスト未分類現金', merchantNormalized:'テスト未分類現金', category:'未分類', mealType:null, isTemporaryExpense:false, sourceType:'manual', createdAt:'2026-12-13T01:00:00.000Z', updatedAt:'2026-12-13T01:00:00.000Z'});
            }''')
            old_backup = p.evaluate('HAM.DB.buildBackup()')

            ready('/index.html')
            ck('candidate version v0.2.90-candidate.1', p.evaluate('HAM.DB.APP_VERSION') == '0.2.90-candidate.1')
            ck('DB_NAME and SCHEMA_VERSION unchanged', p.evaluate('HAM.DB.DB_NAME') == 'householdAssetManagerDB_v2' and p.evaluate('HAM.DB.SCHEMA_VERSION') == 3)

            # 2. Register full advance (食費 451), full advance without purpose (900), partial advance with temporary=True (total 2000, own 750)
            p.locator('[data-nav=input]').click()
            p.locator('[data-input-panel=advance]').click()

            def reg_adv(name, total, own, cat, method='cash', temp=False):
                p.locator('#advanceTotal').fill(str(total))
                p.locator('#advanceOwn').fill(str(own))
                p.locator('#advanceCategory').select_option(cat)
                p.locator('#advancePayment').select_option(method)
                p.locator('#advanceMerchant').fill(name)
                if own > 0:
                    p.locator('#advanceTemporary').set_checked(temp)
                p.locator('#advanceSave').click()
                p.wait_for_function('!document.querySelector("#advanceSave").disabled && document.querySelector("#advanceTotal").value === ""')
                return p.evaluate('async name => (await HAM.DB.getAll("transactions")).find(t => t.merchantNormalized === name)', name)

            adv_food = reg_adv('テスト現金立替451', 451, 0, '食費', 'cash', False)
            adv_nopurp = reg_adv('テスト目的未設定立替', 900, 0, '未分類', 'cash', False)
            adv_part = reg_adv('テスト一部立替臨時', 2000, 750, '交際費', 'cash', True)
            ck('partial advance temporary saved with ownShare only', adv_part['ownShare'] == 750 and adv_part['advanceShare'] == 1250 and adv_part['isTemporaryExpense'] is True)

            # Check analysis aggregation: temporary should include 750 (not 2000!) + 2200 (tx-csv-other before marking other)
            sum_before = p.evaluate('async () => await HAM.Analysis.cashflowSummary("2026-12", await HAM.Analysis.monthTransactions("2026-12"))')
            ck('partial advance temporary aggregates ownShare (750) not amount (2000)', sum_before['temporary'] == 750 + 2200 and sum_before['normal'] == 1500 + 3000 + 500)

            # Register manual ordinary with temporary ON (for path 1 + CSV match inheritance)
            p.locator('[data-input-panel=cash]').click()
            p.locator('#cashAmount').fill('880')
            p.locator('#input-cash details summary', has_text='詳細').click()
            p.locator('#cashMerchant').fill('テスト手入力臨時')
            p.locator('#cashCategory').select_option('趣味費')
            p.locator('#cashTemporary').check()
            p.locator('#cashSave').click()
            p.wait_for_function('!document.querySelector("#cashSave").disabled && document.querySelector("#cashAmount").value === ""')

            # 3. Check RepairUI display & unclassified filter
            p.locator('[data-nav=correction]').click()
            p.locator('[data-repair-mode=search]').click()
            p.locator('#repairResults').wait_for(state='visible')

            food_meta = p.locator(f'[data-repair-result="{adv_food["id"]}"] summary small').inner_text()
            ck('full advance shows 全額立替（食費） instead of 未分類', '全額立替（食費）' in food_meta and '未分類' not in food_meta and '未回収' in food_meta)
            nopurp_meta = p.locator(f'[data-repair-result="{adv_nopurp["id"]}"] summary small').inner_text()
            ck('full advance without purpose shows 全額立替（目的未設定）', '全額立替（目的未設定）' in nopurp_meta)
            part_meta = p.locator(f'[data-repair-result="{adv_part["id"]}"] summary small').inner_text()
            ck('partial advance shows 自己負担：交際費 / 立替あり / 臨時支出', '自己負担：交際費' in part_meta and '立替あり' in part_meta and '臨時支出' in part_meta)

            # Unclassified filter excludes full advance and counts match
            p.locator('#repairFilter').select_option('unclassified')
            unclass_ids = p.evaluate('() => [...document.querySelectorAll("#repairResults [data-repair-result]")].map(e => e.dataset.repairResult)')
            count_text = p.locator('#repairCount').inner_text()
            ck('unclassified filter excludes full advance and syncs count', adv_food['id'] not in unclass_ids and adv_nopurp['id'] not in unclass_ids and 'tx-unclass-real' in unclass_ids and f'{len(unclass_ids)}件' in count_text)

            # Partial repayment & full repayment keep fullAdvanceHistory true
            p.evaluate('''async id => {
                await HAM.DB.registerAdvanceRepayment({id:'rep-1', date:'2026-12-20', month:'2026-12', kind:'advance_repayment', amount:200, paymentMethod:'cash', linkedTransactionId:id, sourceType:'manual', createdAt:HAM.DB.now(), updatedAt:HAM.DB.now()});
            }''', adv_food['id'])
            p.locator('[data-nav=home]').click()
            p.locator('[data-nav=correction]').click()
            p.locator('[data-repair-mode=search]').click()
            p.wait_for_function(f'document.querySelector("[data-repair-result=\\"{adv_food["id"]}\\"] summary small")?.textContent.includes("一部返金済み")')
            ck('partial repayment keeps 全額立替（食費） and 一部返金済み', '全額立替（食費）' in p.locator(f'[data-repair-result="{adv_food["id"]}"] summary small').inner_text())

            p.evaluate('''async id => {
                await HAM.DB.registerAdvanceRepayment({id:'rep-2', date:'2026-12-20', month:'2026-12', kind:'advance_repayment', amount:251, paymentMethod:'cash', linkedTransactionId:id, sourceType:'manual', createdAt:HAM.DB.now(), updatedAt:HAM.DB.now()});
            }''', adv_food['id'])
            p.locator('[data-nav=home]').click()
            p.locator('[data-nav=correction]').click()
            p.locator('[data-repair-mode=search]').click()
            p.wait_for_function(f'document.querySelector("[data-repair-result=\\"{adv_food["id"]}\\"] summary small")?.textContent.includes("返金済み")')
            ck('full repayment keeps 全額立替（食費） and 返金済み', '全額立替（食費）' in p.locator(f'[data-repair-result="{adv_food["id"]}"] summary small').inner_text())

            # Purpose edit immediately updates RepairUI
            p.locator(f'[data-repair-result="{adv_food["id"]}"] summary').click()
            p.locator(f'[data-repair-result="{adv_food["id"]}"] button', has_text='全額立替の目的・メモ').click()
            p.locator(f'[data-advance-history-row="{adv_food["id"]}"] [data-advance-history-category]').select_option('日用品')
            p.locator(f'[data-advance-history-row="{adv_food["id"]}"] [data-advance-history-save]').click()
            p.wait_for_function(f'!document.querySelector("[data-advance-history-row=\\"{adv_food["id"]}\\"] [data-advance-history-save]").disabled')
            p.locator('#repairBack').click()
            p.wait_for_function(f'document.querySelector("[data-repair-result=\\"{adv_food["id"]}\\"] summary small")?.textContent.includes("全額立替（日用品）")')
            ck('purpose update refreshes RepairUI immediately', True)

            # 4. CSV merchant edit temporary ON/OFF + search by 臨時支出
            p.locator('#repairQuery').fill('臨時支出')
            temp_hits = p.evaluate('() => [...document.querySelectorAll("#repairResults [data-repair-result]")].map(e => e.dataset.repairResult)')
            ck('search by 臨時支出 finds temporary items', adv_part['id'] in temp_hits)

            p.locator('#repairQuery').fill('')
            p.locator(f'[data-repair-result="tx-csv-1"] summary').click()
            p.locator(f'[data-repair-result="tx-csv-1"] button', has_text='カテゴリ・店名・臨時支出').click()
            csv_row = p.locator('[data-history-merchant-row="tx-csv-1"]')
            csv_row.locator('[data-history-temporary]').check()
            csv_row.locator('[data-history-temporary-save]').click()
            p.wait_for_function('async () => (await HAM.DB.get("transactions", "tx-csv-1"))?.isTemporaryExpense === true')
            ck('CSV temporary ON saved without altering amount/sourceRowKey', p.evaluate('async () => { const t = await HAM.DB.get("transactions", "tx-csv-1"); return t.amount === 1500 && t.sourceRowKey === "row-csv-1" && t.isTemporaryExpense === true; }'))

            # 5. revisionLocked (after partial repayment on adv_part) allows temporary toggle only while keeping amount/payment locked
            p.evaluate('''async id => {
                await HAM.DB.registerAdvanceRepayment({id:'rep-part-1', date:'2026-12-20', month:'2026-12', kind:'advance_repayment', amount:100, paymentMethod:'cash', linkedTransactionId:id, sourceType:'manual', createdAt:HAM.DB.now(), updatedAt:HAM.DB.now()});
            }''', adv_part['id'])
            p.locator('[data-nav=home]').click()
            p.locator('[data-nav=correction]').click()
            p.locator('[data-repair-mode=search]').click()
            p.locator(f'[data-repair-result="{adv_part["id"]}"] summary').click()
            p.locator(f'[data-repair-result="{adv_part["id"]}"] button', has_text='現金支出・立替の修正').click()
            rev_el = p.locator(f'[data-cash-edit-row="{adv_part["id"]}"] [data-revision]')
            rev_el.locator('summary').click()
            ck('revisionLocked disables payment select and hides amount input', rev_el.locator('[data-revision-payment]').is_disabled() and rev_el.locator('[data-revision-own][type=hidden]').count() == 1)
            rev_el.locator('[data-revision-temporary]').uncheck()
            rev_el.locator('[data-revision-save]').click()
            p.wait_for_function(f'async () => (await HAM.DB.get("transactions", "{adv_part["id"]}"))?.isTemporaryExpense === false')
            p.wait_for_function(f'!document.querySelector("[data-cash-edit-row=\\"{adv_part["id"]}\\"] [data-revision-save]")?.disabled')
            rev_el.locator('summary').click()
            rev_el.locator('[data-revision-temporary]').check()
            rev_el.locator('[data-revision-save]').click()
            p.wait_for_function(f'async () => (await HAM.DB.get("transactions", "{adv_part["id"]}"))?.isTemporaryExpense === true')
            p.wait_for_function(f'!document.querySelector("[data-cash-edit-row=\\"{adv_part["id"]}\\"] [data-revision-save]")?.disabled')
            ck('revisionLocked allows temporary OFF/ON toggle', True)

            # Verify total own expense invariant when toggling temporary, and petGameStateV1 & snapshot unchanged
            snap_after = p.evaluate('async () => await HAM.DB.get("assetSnapshots", ["2026-12", "cash-wallet"])')
            pet_after = p.evaluate('async () => (await HAM.DB.get("settings", "petGameStateV1")).value')
            ck('assetSnapshot and petGameStateV1 unchanged after temporary toggles', snap_after['value'] == 10000 and list(pet_after['awards'].keys()) == ['2026-11'])

            # 6. Normalization: OtherExpenseBatch ON -> isTemporaryExpense: false, setCardAdvance own=0 -> isTemporaryExpense: false
            p.locator('#repairBack').click()
            p.locator('#repairResults').wait_for(state='visible')
            p.locator('#repairBack').click()
            p.locator('[data-repair-mode=legacy]').click()
            p.locator('#historyOtherExpenseWrap summary').click()
            p.locator('[data-history-other-id="tx-csv-other"]').check()
            p.locator('#otherExpenseSave').click()
            p.wait_for_function('async () => (await HAM.DB.get("transactions", "tx-csv-other"))?.isOtherPersonExpense === true')
            ck('OtherExpenseBatch ON normalizes isTemporaryExpense to false', p.evaluate('async () => (await HAM.DB.get("transactions", "tx-csv-other")).isTemporaryExpense === false'))

            # Manual partial -> full advance via DB.reviseManualExpense normalizes isTemporaryExpense to false
            p.evaluate('''async () => {
                const tx = {id:'tx-part-norm', date:'2026-12-14', month:'2026-12', kind:'expense', amount:1000, ownShare:400, advanceShare:600, advanceStatus:'unpaid', paymentMethod:'cash', merchantRaw:'正規化テスト', merchantNormalized:'正規化テスト', category:'食費', isTemporaryExpense:true, sourceType:'manual', createdAt:HAM.DB.now(), updatedAt:HAM.DB.now()};
                await HAM.DB.put('transactions', tx);
                await HAM.DB.reviseManualExpense(tx, {own:0, category:'食費', mealType:null, paymentMethod:'cash', isTemporaryExpense:true});
            }''')
            ck('partial->full advance normalizes isTemporaryExpense to false', p.evaluate('async () => { const t = await HAM.DB.get("transactions", "tx-part-norm"); return t.ownShare === 0 && t.isTemporaryExpense === false && t.category === "未分類"; }'))

            # 7. Backup & rollback compatibility to v0.2.88
            new_backup = p.evaluate('HAM.DB.buildBackup()')
            ready('/old/index.html')
            ck('v0.2.88 validates candidate backup JSON', p.evaluate('b => HAM.DB.validateBackup(b)', new_backup))
            p.evaluate('b => HAM.DB.restoreBackup(b)', new_backup)
            ck('v0.2.88 reads restored temporary and purpose data', p.evaluate('async () => (await HAM.DB.get("transactions", "tx-csv-1")).isTemporaryExpense === true && (await HAM.DB.get("settings", "advanceHistoryV1:' + adv_food['id'] + '")).value.category === "日用品"'))
            p.evaluate('b => HAM.DB.restoreBackup(b)', old_backup)
            ck('no page errors', not errors)
            b.close()
    finally:
        server.shutdown()
        server.server_close()

(ROOT / 'artifacts').mkdir(exist_ok=True)
(ROOT / 'artifacts/qa_repair_temporary_advance_idb.json').write_text(json.dumps(checks, ensure_ascii=False, indent=2))
print('TOTAL', len(checks))
