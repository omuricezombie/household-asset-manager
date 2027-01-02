"""Verify wallet reconciliation through the PWA and real IndexedDB."""
import argparse
import json
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from ocr_release_qa import CACHE_EXPECT, VERSION_KEYS, boot, serve, switch

CANDIDATE = '0.2.99-candidate.1'
STABLE = '0.2.85'
VERSION_KEYS[CANDIDATE] = '0298'
CACHE_EXPECT[CANDIDATE] = {'app': '0299c1', 'db': '0299c1', 'styles': '0299c1', 'count': 351}
MONTH = '2026-12'
CLOCK = '2026-12-17T04:00:00Z'


def run(page, server, url, args, checks):
    def check(label, result):
        assert result, label
        checks.append(label)
        print('PASS', label, flush=True)

    def snapshot(account, value, date, month=MONTH, actual=False):
        return page.evaluate("""async ({account,value,date,month,actual}) => {
          const row = {accountId: account, month, value, confirmed: true,
            confirmedAt: date + 'T01:00:00Z', updatedAt: date + 'T01:00:00Z'};
          if (actual) row.updatedAt = row.confirmedAt = HAM.DB.now();
          return actual ? HAM.TransferUI.store.saveBalanceSnapshot(row) : HAM.DB.put('assetSnapshots', row);
        }""", dict(account=account, value=value, date=date, month=month, actual=actual))

    def state(month=MONTH):
        return page.evaluate("""async month => {
          const a = await HAM.Analysis.summary(month);
          const home = HAM.Analysis.homeAssetSummary(month, a.assets, a.transactions);
          const rows = Object.fromEntries(a.assets.rows.map(r => [r.account.id,r.value]));
          return {wallet: rows['cash-wallet'], bank: home.bank.value, total: home.total,
            liquid: home.liquid, held: home.bank.transferHeld, saving: a.saving, income: a.income,
            expense: a.expense, live: a.assets.rows.find(r => r.account.id==='cash-wallet').liveCash};
        }""", month)

    def move(id, date, amount, source='bank-a', target='cash-wallet', settlement=None, plan=False):
        return page.evaluate("""async ({id,date,amount,source,target,settlement,plan}) => {
          const s = HAM.TransferUI.store, ledger = await s.read();
          const input = {id,from:source,to:target,sent:date,amount,received:settlement||date};
          return plan ? s.savePlan(ledger,id,input,{confirmRepeat:true})
            : s.add(ledger,input,{confirmRepeat:true});
        }""", dict(id=id, date=date, amount=amount, source=source, target=target, settlement=settlement, plan=plan))

    def open_transfer():
        page.locator('.transfer-entry[data-go=transfer]:not([data-transfer-mode])').click()
        expect(page.locator('#trNew')).to_be_enabled()

    def go_home_from_transfer():
        page.locator('#trBack').click()
        expect(page.locator('#homeAssetSummary')).to_be_visible()

    page.clock.set_fixed_time(CLOCK)
    page.goto(url)
    boot(page, STABLE)
    page.evaluate("""async () => {
      const db=HAM.DB;
      await db.bulkPut('accounts',[
        {id:'bank-a',name:'架空銀行A',category:'bank',active:true,sortOrder:1},
        {id:'bank-b',name:'架空銀行B',category:'bank',active:true,sortOrder:2},
        {id:'stock-test',name:'架空株式',category:'stock',active:true,sortOrder:3}]);
      await db.put('transactions',{id:'cash-expense',kind:'expense',paymentMethod:'cash',category:'食費',
        amount:100,date:'2026-12-17',month:'2026-12',createdAt:'2026-12-17T02:00:00Z'});
      await db.put('settings',{key:'internalTransferV1',value:{version:1,revision:1,rows:[
        {id:'legacy-actual',from:'bank-a',to:'cash-wallet',fromLabel:'架空銀行A',toLabel:'財布現金',
         sent:'2026-12-14',received:'2026-12-14',amount:2000}
      ]}});
    }""")
    snapshot('cash-wallet', 1000, '2026-12-13')
    snapshot('bank-a', 20000, '2026-12-13')
    snapshot('bank-b', 10000, '2026-12-17')
    snapshot('stock-test', 5000, '2026-12-13')
    old_backup = page.evaluate('HAM.DB.buildBackup()')
    check('stable does not add old transfer to wallet', state()['wallet'] == 900)

    switch(page, server, args.candidate, CANDIDATE)
    current = state()
    check('same-origin PWA update applies legacy actual exactly once',
          (current['wallet'], current['bank'], current['total'], current['liquid']) == (2900, 28000, 35900, 30900))
    check('old JSON is accepted and transfer ledger stays byte-equivalent on read',
          page.evaluate("""async old => await HAM.DB.validateBackup(old) &&
            HAM.DB.stableStringify((await HAM.DB.buildBackup()).stores.settings.find(r=>r.key==='internalTransferV1'))
            === HAM.DB.stableStringify(old.stores.settings.find(r=>r.key==='internalTransferV1'))""", old_backup))
    check('monthly cashflow excludes ledger transfers', (current['income'],current['expense'],current['saving']) == (0,100,-100))

    move('before-wallet', '2026-12-12', 500)
    check('withdrawal already in both snapshots adds nothing', state()['wallet'] == 2900 and state()['bank'] == 28000)
    move('scheduled', '2026-12-16', 800, plan=True)
    move('future', '2026-12-20', 850, plan=True)
    move('outgoing', '2026-12-16', 400, source='cash-wallet', target='bank-a')
    check('scheduled, future and wallet-to-bank ledger rows do not add cash', state()['wallet'] == 2900)
    move('history-shortcut', '2026-12-12', 250, plan=True)
    open_transfer()
    page.locator('#trHistoryPanel > summary').click()
    history = page.locator('#trHistory [data-transfer-id="history-shortcut"]')
    history.get_by_role('button', name='ATM出金済みを記録').click()
    editor = history.locator('#trExceptionPanel')
    expect(editor).to_be_visible()
    expect(editor.get_by_role('heading', name='実績を修正')).to_be_in_viewport()
    expect(editor.locator('#trActualReceived')).to_have_value('250')
    expect(editor.locator('#trActualDate')).to_have_value('2026-12-12')
    editor.get_by_role('button', name='修正を保存').click()
    expect(history.get_by_role('button', name='ATM出金済みを記録')).to_have_count(0)
    check('recent transfer shortcut opens the editor in its own row and saves the existing record',
          state()['wallet'] == 2900 and page.evaluate("""async () => {
            const row=(await HAM.TransferUI.store.read()).rows.find(r=>r.id==='history-shortcut');
            return row.events.length===1 && row.events[0].id==='corrected-receipt';
          }"""))
    go_home_from_transfer()
    page.evaluate("""async () => {
      const db=HAM.DB;await db.put('transactions',{id:'old-mirror',kind:'transfer',paymentMethod:'cash',
        fromAccountId:'bank-a',toAccountId:'cash-wallet',date:'2026-12-14',month:'2026-12',
        amount:2000,createdAt:'2026-12-14T02:00:00Z'});
    }""")
    check('legacy cash transaction matching ledger is represented once', state()['wallet'] == 2900)

    open_transfer()
    expect(page.locator('#trWalletPanel')).to_be_hidden()
    page.locator('#trNew').click()
    page.locator('#trFrom').select_option('bank-b')
    page.locator('#trTo').select_option('cash-wallet')
    page.locator('#trAmount').fill('1200')
    page.locator('#trAtmDone').check()
    expect(page.locator('#trDateLabel')).to_have_text('出金日')
    page.locator('#trSubmit').click()
    expect(page.locator('#trNotice')).to_have_text('保存しました。')
    go_home_from_transfer()
    current = state()
    check('ATM form directly records an actual receipt and wallet increases', current['wallet'] == 4100)
    check('same-day bank inclusion unknown keeps both totals flat',
          (current['bank'],current['total'],current['liquid'],current['held']) == (28000,35900,30900,1200))
    expect(page.locator('[data-asset-breakdown=wallet]')).to_contain_text('ATM出金')
    page.locator('[data-asset-breakdown=total]').click()
    expect(page.get_by_text('ATM出金の重複防止調整',exact=True)).to_be_visible()

    move('ambiguous-included', '2026-12-13', 300)
    move('ambiguous-add', '2026-12-13', 600)
    check('wallet same day remains uncounted before confirmation', state()['wallet'] == 4100 and len(state()['live']['transfers']['pending']) == 2)
    page.reload()
    boot(page, CANDIDATE)
    page.get_by_role('button',name='財布へのATM出金を確認（2件）').click()
    expect(page.locator('#trWalletPanel')).to_be_visible()
    included = page.locator('#trWalletReviews .tr-item').filter(has_text='300円')
    included.get_by_role('button',name='含まれている',exact=True).click()
    expect(included).to_have_count(0)
    add = page.locator('#trWalletReviews .tr-item').filter(has_text='600円')
    add.get_by_role('button',name='含まれていない・加算する').click()
    expect(page.locator('#trWalletPanel')).to_be_hidden()
    go_home_from_transfer()
    check('ambiguity answers persist and only excluded receipt adds', state()['wallet'] == 4700)
    after_answers = page.evaluate('HAM.DB.buildBackup()')
    page.reload()
    boot(page, CANDIDATE)
    check('reload will not ask again or re-add', state()['wallet'] == 4700 and not state()['live']['transfers']['pending'])
    page.context.set_offline(True)
    page.reload()
    boot(page, CANDIDATE)
    check('offline PWA reload retains the estimate and answers', state()['wallet'] == 4700 and not state()['live']['transfers']['pending'])
    page.context.set_offline(False)
    check('recorded answers cannot be applied twice',
          page.evaluate("""async () => {
            const s=HAM.TransferUI.store,live=await HAM.Analysis.liveCashBalance();
            try{await s.answerWallet(await s.read(),live.transfers.snapshotKey,live.transfers.applied[0].key,false);return false}
            catch(e){return e.code==='STALE_LEDGER'}
          }"""))
    check('reported estimates never overwrite the stored actual balances', page.evaluate("""async () =>
      (await HAM.DB.get('assetSnapshots',['2026-12','cash-wallet'])).value===1000 &&
      (await HAM.DB.get('assetSnapshots',['2026-12','bank-a'])).value===20000"""))

    total_before_partial = state()['total']
    page.evaluate("""async () => {
      const s=HAM.TransferUI.store;
      await s.correctPlan(await s.read(),'scheduled',{received:350,returned:450,date:'2026-12-16'});
    }""")
    check('a confirmed partial receipt adds only the cash received', state()['wallet'] == 5050 and state()['total'] == total_before_partial)
    page.evaluate("""async () => {
      const s=HAM.TransferUI.store;
      await s.saveEvent(await s.read(),'scheduled',{id:'corrected-receipt',type:'receipt',date:'2026-12-16',amount:250},{edit:true});
    }""")
    check('correction re-derives wallet value, clearing prior contribution', state()['wallet'] == 4950)
    page.evaluate("""async () => {
      const s=HAM.TransferUI.store;
      await s.removeEvent(await s.read(),'scheduled','corrected-receipt');
    }""")
    check('receipt cancellation removes only its projection', state()['wallet'] == 4700)
    check('prior months show stored actuals only', state('2026-11')['wallet'] == 0)

    page.locator('[data-go=monthend]').first.click()
    expect(page.locator('#confirmWalletActual')).to_be_visible()
    page.locator('#confirmWalletActual').click()
    expect(page.locator('#confirmWalletActual')).to_have_count(0)
    check('recount absorbs all known receipts without losing older bank debit',
          state()['wallet'] == 4700 and not state()['live']['transfers']['pending'] and state()['bank'] == 28000)
    snapshot('bank-b', 8800, '2026-12-17', actual=True)
    check('bank recount recognizes same-day debit and drops related hold', state()['held'] == 900 and state()['wallet'] == 4700)

    page.evaluate('backup => HAM.DB.restoreBackup(backup)', after_answers)
    check('candidate JSON restores the earlier wallet decisions and exact balances', state()['wallet'] == 4700 and not state()['live']['transfers']['pending'])
    switch(page, server, args.stable, STABLE)
    check('stable rollback opens same DB and validates candidate JSON',
          page.evaluate('backup => HAM.DB.validateBackup(backup)', after_answers) and state()['expense'] == 100)
    stable_roundtrip = page.evaluate('HAM.DB.buildBackup()')
    check('rollback JSON preserves decisions for subsequent re-upgrade',
          any(r['key']=='walletTransferAnswersV1' for r in stable_roundtrip['stores']['settings']))
    switch(page, server, args.candidate, CANDIDATE)
    check('re-upgrade restores the same one-time wallet result', state()['wallet'] == 4700 and not state()['live']['transfers']['pending'])

    page.evaluate('backup => HAM.DB.restoreBackup(backup)', old_backup)
    check('old JSON restore clears new decisions and derives old actual moves', state()['wallet'] == 2900)
    snapshot('cash-wallet', 900, '2026-11-29', '2026-11')
    page.evaluate("HAM.DB.del('assetSnapshots',['2026-12','cash-wallet'])")
    move('cross-month', '2026-11-30', 500, settlement='2026-12-01')
    check('cross-month receipt appears only in the live month',
          state()['wallet'] == 3300 and state('2026-11')['wallet'] == 900)
    page.evaluate("HAM.DB.del('assetSnapshots',['2026-11','cash-wallet'])")
    check('a receipt does not create a wallet estimate without a recorded baseline', state()['live']['value'] is None)
    snapshot('cash-wallet', 1000, '2026-12-17')
    move('competing-answers', '2026-12-17', 500)
    check('only one concurrent answer can commit for the same receipt', page.evaluate("""async () => {
      const s=HAM.TransferUI.store,l=await s.read(),live=await HAM.Analysis.liveCashBalance();
      const receipt=live.transfers.pending[0];
      const results=await Promise.allSettled([true,false].map(included=>
        s.answerWallet(l,live.transfers.snapshotKey,receipt.key,included)));
      return results.filter(r=>r.status==='fulfilled').length===1 &&
        (await HAM.Analysis.liveCashBalance()).transfers.pending.length===0;
    }"""))
    page.evaluate("HAM.DB.put('settings',{key:'internalTransferV1',value:{version:99}})")
    check('invalid ledger leaves confirmed assets and cashflow available',
          state()['wallet'] == 900 and state()['live']['transfers']['unavailable'] and state()['expense'] == 100)



def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('stable', type=Path)
    parser.add_argument('candidate', type=Path)
    parser.add_argument('--output', type=Path, default=Path('artifacts/wallet_transfer_browser_result.json'))
    parser.add_argument('--chrome', default=os.environ.get('CHROMIUM_BIN'))
    args = parser.parse_args()
    args.stable, args.candidate = args.stable.resolve(), args.candidate.resolve()
    checks, errors = [], []
    with serve(args.stable) as (server, url), sync_playwright() as playwright:
        options = {'executable_path': args.chrome} if args.chrome else {}
        browser = playwright.chromium.launch(args=['--no-sandbox','--no-proxy-server'], **options)
        page = browser.new_context(timezone_id='Asia/Tokyo', viewport={'width':390, 'height':844}, is_mobile=True, has_touch=True).new_page()
        page.on('pageerror', lambda error: errors.append(str(error)))
        run(page, server, url, args, checks)
        browser.close()
    assert not errors, errors
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps({'checks':checks,'pageErrors':errors}, ensure_ascii=False, indent=2)+'\n')
    print(f'TOTAL {len(checks)}')


if __name__ == '__main__':
    main()
