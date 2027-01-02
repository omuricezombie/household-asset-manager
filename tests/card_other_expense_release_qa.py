"""Check batch exclusion on the real PWA with synthetic CSV, persistence, and rollback."""
import argparse
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from ocr_release_qa import NEW, boot, serve, switch

STABLE = '0.2.84'
MONTH = '2026-11'
CSV = """ご利用年月日,利用店名,利用金額,支払い金額,支払区分,今回回数,摘要
2026/11/10,架空セブンまとめ買い,8000,8000,1回,,
2026/11/12,架空吉野家外食,6000,6000,1回,,
2026/11/14,架空ローソン昼食,1200,1200,1回,,
2026/11/19,架空模試教材,28000,28000,1回,,
2026/11/16,d払い/架空受講料,14000,14000,1回,,
2026/11/06,架空セブン返品,-300,-300,1回,,
2026/12/02,架空ローソン翌月,4200,4200,1回,,
"""


def run(context, page, server, url, stable, candidate, checks):
    def check(label, passed):
        assert passed, label
        checks.append(label)
        print('PASS', label, flush=True)

    def summary(month=MONTH):
        return page.evaluate('month => HAM.Analysis.summary(month)', month)

    def tx(merchant):
        return page.evaluate(
            "async name => (await HAM.DB.getAll('transactions')).find(row => row.merchantNormalized === name)",
            merchant,
        )

    def select_month():
        field = page.locator('#globalMonth')
        field.fill(MONTH)
        expect(field).to_have_value(MONTH)

    def open_correction():
        page.locator('[data-nav=correction]').click()
        expect(page.locator('#repairTop')).to_be_visible()
        select_month()
        page.locator('[data-repair-mode=advance]').click()
        wrapper = page.locator('#historyOtherExpenseWrap')
        expect(wrapper).to_be_visible()
        if wrapper.get_attribute('open') is None:
            wrapper.locator('summary').click()
        expect(wrapper.locator('#historyOtherExpenseList [data-other-expense-row]')).to_have_count(5)
        return wrapper

    errors, routes = [], []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('request', lambda request: routes.append(request.url))
    page.clock.set_fixed_time('2026-12-14T14:00:00Z')
    answers = []

    def resolve_dialog(dialog):
        response = answers.pop(0) if answers else True
        if response is False:
            dialog.dismiss()
        elif dialog.type == 'prompt':
            dialog.accept(str(response))
        else:
            dialog.accept()

    page.on('dialog', resolve_dialog)
    check('identical manifest and 192/512 icons', all(
        (stable / p).read_bytes() == (candidate / p).read_bytes()
        for p in ('manifest.webmanifest', 'icon-192.png', 'icon-512.png')
    ))
    page.goto(url, wait_until='domcontentloaded')
    boot(page, STABLE)
    check('previous production version is running with an active worker', True)
    page.evaluate("""async month => {
      const db = HAM.DB, at = db.now();
      await db.put('settings', {key:'householdProfileV1',value:{version:1,
        policies:[{from:'2026-10',mode:'dcard',required:[]}],display:{priority:['食費','教育費'],exclude:[]}}});
      const common={sourceType:'manual',month,createdAt:at,updatedAt:at};
      await db.atomicChanges({transactions:[
        {...common,id:'qa-cash',date:month+'-07',kind:'expense',amount:1500,category:'食費',
          merchantNormalized:'架空夕食材料',paymentMethod:'cash'},
        {...common,id:'qa-advance',date:month+'-16',kind:'advance_pending',amount:14000,category:'教育費',
          ownShare:5000,advanceShare:9000,advanceStatus:'unpaid',merchantNormalized:'架空受講料',paymentMethod:'dbarai'}
      ]});
    }""", MONTH)
    page.reload(wait_until='domcontentloaded')
    boot(page, STABLE)
    page.locator('[data-go=input][data-subview=csv]').click()
    page.locator('#dcardFile').set_input_files({
        'name': 'qa_20261210.csv', 'mimeType': 'text/csv', 'buffer': CSV.encode('utf-8'),
    })
    match = page.locator('#csvAdvanceMatches [data-advance-match]')
    expect(match).to_be_visible()
    match.select_option('qa-advance')
    page.locator('#csvImportButton').click()
    expect(page.locator('#csvPreview')).to_contain_text('7件を登録しました')
    check('old app imports and links a real synthetic CSV file', tx('架空受講料')['ownShare'] == 5000)
    check('stable pre-update category totals', summary()['categories'] == {'食費': 16400, '教育費': 33000})
    old_backup = page.evaluate('HAM.DB.buildBackup()')
    switch(page, server, candidate, NEW)
    check('same origin, production IndexedDB identity and schema', page.evaluate("""async () => {
      const db = await HAM.DB.open();
      return [db.name, db.version, HAM.DB.SCHEMA_VERSION, db.objectStoreNames.length];
    }""") == ['householdAssetManagerDB_v2', 2, 3, 11])
    check('all stored transactions survive the stable to candidate update', page.evaluate(
        'async () => (await HAM.DB.buildBackup()).stores.transactions'
    ) == old_backup['stores']['transactions'])
    check('old JSON accepted and no test hooks in the candidate', page.evaluate(
        'async backup => await HAM.DB.validateBackup(backup) && !window.cardBatchQA', old_backup
    ))
    check('candidate HTML and active cache use its three versioned runtime assets', page.evaluate("""async () => {
      const cache = await caches.open('household-asset-manager-v' + HAM.DB.APP_VERSION);
      const refs = [...document.querySelectorAll('script[src],link[href]')]
        .map(node => new URL(node.src || node.href));
      const keys = {'app.js': '?v=0299c1', 'db.js': '?v=0299c1', 'styles.css': '?v=0299c1'};
      for (const name of ['app.js','db.js','styles.css']) {
        const relevant = refs.filter(url => url.pathname.endsWith('/'+name));
        const expected = keys[name];
        if (relevant.length !== 1 || relevant[0].search !== expected ||
            !(await cache.match(relevant[0].href))?.ok) return false;
      }
      return true;
    }"""))
    wrap = open_correction()
    groceries = wrap.get_by_role('checkbox', name='架空セブンまとめ買い ￥8,000を全額他人負担にする')
    school = wrap.get_by_role('checkbox', name='架空模試教材 ￥28,000を全額他人負担にする')
    linked = wrap.get_by_role('checkbox', name='架空受講料 ￥14,000を全額他人負担にする')
    check('old linked advance is locked after replacement', linked.is_disabled())
    wrap.locator('#otherExpenseCategory').select_option('食費')
    wrap.locator('#otherExpenseMinimum').fill('３，０００')
    expect(wrap.locator('#otherExpenseCount')).to_have_text('2件・高い金額順')
    groceries.check()
    expect(wrap.locator('#otherExpenseCategoryTotal')).to_have_text(
        '食費の登録済み自己負担 ￥16,400 → ￥8,400'
    )
    check('candidate filters and previews using the retained old records', summary()['categories']['食費'] == 16400)
    wrap.locator('#otherExpenseCategory').select_option('教育費')
    school.check()
    expect(wrap.locator('#otherExpenseImpact')).to_contain_text('表示されていない変更 1件')
    answers.append(False)
    wrap.locator('#otherExpenseSave').click()
    expect(wrap.locator('#otherExpenseSave')).to_be_enabled()
    check('dismissed real dialog does not write', not tx('架空模試教材').get('isOtherPersonExpense'))
    wrap.locator('#otherExpenseSave').click()
    expect(wrap.locator('#otherExpenseMessage')).to_contain_text('2件の自己負担設定を保存しました。')
    check('one save persists both exclusions and correct category totals',
          summary()['categories'] == {'食費': 8400, '教育費': 5000})
    check('native CSV fields and other-month records are unchanged',
          tx('架空セブンまとめ買い')['amount'] == 8000 and summary('2026-12')['expense'] == 4200)
    wrap.locator('#otherExpenseCategory').select_option('食費')
    answers.append(4000)
    wrap.locator('[data-other-expense-row]').filter(has_text='架空吉野家外食').get_by_role(
        'button', name='立替額を入力'
    ).click()
    expect(wrap.get_by_role('checkbox', name='架空吉野家外食 ￥6,000を全額他人負担にする')).to_be_disabled()
    check('partial advance retains only the 2,000 yen own share',
          tx('架空吉野家外食')['ownShare'] == 2000 and summary()['categories']['食費'] == 4400)
    candidate_backup = page.evaluate('HAM.DB.buildBackup()')
    context.set_offline(True)
    page.reload(wait_until='domcontentloaded')
    boot(page, NEW)
    check('candidate boots offline and stored exclusions survive full page load',
          summary()['categories'] == {'食費': 4400, '教育費': 5000})
    context.set_offline(False)
    switch(page, server, stable, STABLE)
    check('rollback to stable reads the exclusions and partial advance',
          summary()['categories'] == {'食費': 4400, '教育費': 5000})
    page.evaluate('backup => HAM.DB.restoreBackup(backup)', candidate_backup)
    legacy_round_trip = page.evaluate('HAM.DB.buildBackup()')
    check('stable restores candidate JSON without dropping any transaction',
          legacy_round_trip['stores']['transactions'] == candidate_backup['stores']['transactions'])
    switch(page, server, candidate, NEW)
    page.evaluate('backup => HAM.DB.restoreBackup(backup)', legacy_round_trip)
    check('re-update and stable JSON round trip preserve balances and keep the app origin',
          summary()['categories'] == {'食費': 4400, '教育費': 5000}
          and urlsplit(page.url).netloc == urlsplit(url).netloc)
    page.locator('[data-nav=home]').click()
    page.locator('[data-go=input][data-subview=csv]').click()
    follow_up_csv = CSV.splitlines()[0] + (
        '\n2026/10/22,架空松屋追加分,1800,1800,1回,,'
        '\n2026/11/22,架空ローソン追加分,430,430,1回,,\n'
    )
    page.locator('#dcardFile').set_input_files({
        'name': 'qa_20270110.csv', 'mimeType': 'text/csv', 'buffer': follow_up_csv.encode('utf-8'),
    })
    page.locator('#csvImportButton').click()
    expect(page.locator('#csvPreview')).to_contain_text('2件を登録しました')
    check('candidate CSV completion offers a shortcut per usage month',
          page.locator('[data-other-expense-month]').evaluate_all(
              'nodes => nodes.map(node => node.dataset.otherExpenseMonth)') == ['2026-10', '2026-11'])
    page.locator('[data-other-expense-month="2026-10"]').click()
    expect(page.locator('#globalMonth')).to_have_value('2026-10')
    expect(page.locator('#historyOtherExpenseWrap')).to_have_attribute('open', '')
    expect(page.locator('#historyOtherExpenseList')).to_contain_text('架空松屋追加分')
    check('CSV shortcut opens the matching usage month without changing other records',
          page.locator('#historyOtherExpenseList [data-other-expense-row]').count() == 1
          and summary()['categories']['食費'] == 4830)
    check('no receipt-engine download on ordinary operation', not any('/receipt-ocr/assets/' in u for u in routes))
    check('no uncaught application errors', not errors)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stable', type=Path)
    parser.add_argument('candidate', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    checks = []
    with serve(args.stable.resolve()) as (server, url), sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path=os.environ.get('CHROMIUM_BIN') or None,
            args=['--no-sandbox', '--disable-dev-shm-usage'],
        )
        context = browser.new_context(viewport={'width': 390, 'height': 844})
        try:
            run(context, context.new_page(), server, url, args.stable, args.candidate.resolve(), checks)
        finally:
            context.close()
            browser.close()
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps({'passed': len(checks), 'checks': checks}, indent=2) + '\n')
    print('CARD_OTHER_EXPENSE_RELEASE_PASS', len(checks))


if __name__ == '__main__':
    main()
