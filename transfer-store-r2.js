(function (global) {
  'use strict';

  const Model = typeof module === 'object' ? require('./model.cjs') : global.TransferReconcile;
  const KEY = 'internalTransferV1';
  const WALLET_ANSWERS = 'walletTransferAnswersV1';
  const WALLET = 'cash-wallet';
  const PLAN = 'scheduled-receipt-v1';
  const isPlan = r => r.events.some(e => e.id === PLAN);
  const empty = () => ({version: 2, revision: 0, rows: []});
  const copy = value => JSON.parse(JSON.stringify(value));
  const text = value => typeof value === 'string' && value.length > 0 && value.length <= 256;
  const eligible = account => account && account.active !== false && account.id !== 'stock-total' &&
    ['bank', 'cash', 'stock', 'other'].includes(account.category);

  function requireCondition(ok, message, code = 'INVALID_TRANSFER') {
    if (!ok) {
      const error = new Error(message);
      error.code = code;
      throw error;
    }
  }

  function exact(value, keys) {
    return value && typeof value === 'object' && !Array.isArray(value) &&
      Object.keys(value).length === keys.length && keys.every(key => Object.hasOwn(value, key));
  }

  function validate(value) {
    requireCondition(exact(value, ['version', 'revision', 'rows']) &&
      (value.version === 1 || value.version === 2) &&
      Number.isSafeInteger(value.revision) && value.revision >= 0 && Array.isArray(value.rows),
    '移動記録の保存形式が不正です。');

    const ids = new Set();
    const rows = value.rows.map(row => {
      const fields = ['id', 'from', 'to', 'fromLabel', 'toLabel', 'amount', 'sent'];
      requireCondition(exact(row, [...fields, ...(value.version === 1 ? ['received'] : ['events', 'memo'])]) &&
        [row.id, row.from, row.to, row.fromLabel, row.toLabel].every(text) && !ids.has(row.id),
      '移動記録の項目またはIDが不正です。');
      ids.add(row.id);
      const current = value.version === 1 ? {...Model.fromR1(row), memo: ''} : Model.validate(row);
      requireCondition(typeof current.memo === 'string' && current.memo.length <= 80, 'メモは80文字以内です。');
      requireCondition(current.events.every(event => exact(event, ['id', 'type', 'date', 'amount']) &&
        text(event.id)), '着金・返戻の保存形式が不正です。');
      requireCondition(!isPlan(current) || (current.events.length === 1 && current.events[0].type === 'receipt' && current.events[0].amount === current.amount && current.events[0].date === current.sent), '移動予定の保存形式が不正です。');
      return current;
    });
    return copy({version: 2, revision: value.revision, rows});
  }

  function setting(settings) {
    const matches = settings.filter(row => row?.key === KEY);
    requireCondition(matches.length <= 1, '移動記録の設定が重複しています。');
    return matches[0];
  }

  function readSetting(row) {
    return row === undefined ? empty() : validate(row.value);
  }

  function fromBackup(payload) {
    requireCondition(Array.isArray(payload?.stores?.settings), 'バックアップに設定がありません。');
    return readSetting(setting(payload.stores.settings));
  }

  function checkDate(row, today) {
    Model.stateAt(row, today); // Validates the true calendar date and row invariants.
    requireCondition(row.sent <= today && row.events.every(event => event.date <= today),
      '実績日は今日以前を指定してください。');
  }

  function checkTransferRepeat(rows, row, confirmed) {
    const repeat = rows.some(other => other.id !== row.id && other.from === row.from &&
      other.to === row.to && other.amount === row.amount && other.sent === row.sent);
    requireCondition(!repeat || confirmed === true,
      '同日・同額の別の送金として登録する場合は確認が必要です。', 'REPEAT_TRANSFER');
  }

  function checkEventRepeat(events, event, confirmed) {
    const repeat = events.some(other => other.id !== event.id && other.type === event.type &&
      other.date === event.date && other.amount === event.amount);
    requireCondition(!repeat || confirmed === true,
      '同日・同額の別の着金・返戻として登録する場合は確認が必要です。', 'REPEAT_EVENT');
  }

  function create(db) {
    const equal = (a, b) => db.stableStringify(a) === db.stableStringify(b);
    const find = (rows, id) => {
      const row = rows.find(item => item.id === id);
      requireCondition(row, '対象の移動記録が見つかりません。');
      return row;
    };
    const replace = (rows, row) => rows.map(item => item.id === row.id ? row : item);

    async function read() {
      return readSetting(await db.get('settings', KEY));
    }

    function walletReceipts(evidence, date) {
      const ledger = readSetting(setting(evidence.settings));
      return Model.walletReceipts(ledger.rows.filter(row => !isPlan(row)), evidence.accounts, date, WALLET);
    }

    function walletProjection(evidence, month, snapshot) {
      const emptyProjection = {applied: [], included: [], pending: [], receipts: []};
      if (month !== db.currentMonth() || snapshot?.confirmed !== true ||
          !Number.isSafeInteger(snapshot.value) || snapshot.value < 0) return emptyProjection;
      let receipts;
      try {
        receipts = walletReceipts(evidence, db.ymd());
      } catch (_) {
        return {...emptyProjection, unavailable: true};
      }
      const snapshotKey = db.stableStringify(snapshot);
      const saved = evidence.settings.find(row => row.key === WALLET_ANSWERS)?.value;
      const answers = new Map(saved?.snapshotKey === snapshotKey && Array.isArray(saved.answers)
        ? saved.answers.filter(item => typeof item?.key === 'string' && typeof item.included === 'boolean')
          .map(item => [item.key, item.included]) : []);
      const result = {...emptyProjection, receipts, snapshotKey};
      for (const receipt of receipts) {
        const relation = Model.balanceRelation(snapshot, receipt, receipt.date, db.ymd, db.monthEndDate);
        if (relation === 'included' || (relation === 'unknown' && answers.get(receipt.key) === true)) {
          result.included.push(receipt);
        } else if (relation === 'after' || (relation === 'unknown' && answers.get(receipt.key) === false)) {
          result.applied.push(receipt);
        } else {
          result.pending.push(receipt);
        }
      }
      return result;
    }

    async function answerWallet(expected, snapshotKey, receiptKey, included) {
      const evidence = await db.transferBalanceEvidence();
      const current = readSetting(setting(evidence.settings));
      const month = db.currentMonth();
      const snapshot = latestBalance(evidence.assetSnapshots, WALLET, month);
      const projection = walletProjection(evidence, month, snapshot);
      requireCondition(typeof included === 'boolean' && equal(expected, current) &&
        projection.snapshotKey === snapshotKey && projection.pending.some(receipt => receipt.key === receiptKey),
      '財布残高または移動記録が変わりました。画面を開き直してください。', 'STALE_LEDGER');
      const previous = evidence.settings.find(row => row.key === WALLET_ANSWERS)?.value;
      const receiptKeys = new Set(projection.receipts.map(receipt => receipt.key));
      const answers = previous?.snapshotKey === snapshotKey && Array.isArray(previous.answers)
        ? previous.answers.filter(item => receiptKeys.has(item?.key) && item.key !== receiptKey) : [];
      answers.push({key: receiptKey, included});
      await db.atomicChanges({settings: [{key: WALLET_ANSWERS, value: {snapshotKey, answers}}]}, {}, null, {
        settings: evidence.settings, assetSnapshots: evidence.assetSnapshots, accounts: evidence.accounts,
      });
      return current;
    }

    async function saveBalanceSnapshot(snapshot) {
      if (snapshot.month !== db.currentMonth()) return db.put('assetSnapshots', snapshot);
      const evidence = await db.transferBalanceEvidence();
      const account = evidence.accounts.find(row => row.id === snapshot.accountId);
      if (snapshot.accountId !== WALLET && account?.category !== 'bank') return db.put('assetSnapshots', snapshot);
      const date = db.ymd(new Date(snapshot.confirmedAt));
      const isWallet = snapshot.accountId === WALLET;
      let receipts;
      try {
        receipts = walletReceipts(evidence, date);
      } catch (_) {
        return db.put('assetSnapshots', snapshot);
      }
      receipts = receipts.filter(receipt => isWallet
        ? receipt.date === date : receipt.from === snapshot.accountId && receipt.sent === date);
      const checked = {...snapshot, transferBalanceCheckV1: {id: db.uid('balance'), date,
        receipts: receipts.map(receipt => receipt.key)}};
      await db.atomicChanges({assetSnapshots: [checked]}, {}, null, {
        settings: evidence.settings, assetSnapshots: evidence.assetSnapshots,
      });
    }

    async function change(expected, update) {
      const evidence = await db.householdEvidence();
      const current = readSetting(setting(evidence.settings));
      requireCondition(equal(expected, current), '別の操作で変更されました。履歴を開き直してください。', 'STALE_LEDGER');
      const rows = update(current.rows, evidence.accounts);
      const next = validate({version: 2, revision: current.revision + 1, rows});
      await db.atomicChanges({settings: [{key: KEY, value: next}]}, {}, null, {
        settings: evidence.settings, accounts: evidence.accounts,
      });
      return next;
    }

    function endpoints(accounts, from, to, current) {
      requireCondition(from !== to, '移動元と移動先は別の口座を指定してください。');
      const label = (id, previousId, previousLabel) => {
        if (id === previousId) return previousLabel;
        const account = accounts.find(item => item.id === id);
        requireCondition(eligible(account), '移動元・移動先に利用中の口座または財布を指定してください。');
        return account.name;
      };
      return {from, to, fromLabel: label(from, current?.from, current?.fromLabel),
        toLabel: label(to, current?.to, current?.toLabel)};
    }

    function add(expected, {id, from, to, amount, sent, received = null, memo = ''},
      {confirmRepeat = false, today = db.ymd()} = {}) {
      return change(expected, (rows, accounts) => {
        requireCondition(text(id) && !rows.some(row => row.id === id),
          'この移動記録は登録済みです。', 'DUPLICATE_ID');
        const events = received === null ? [] : [{id: 'initial-receipt', type: 'receipt', date: received, amount}];
        const row = {id, ...endpoints(accounts, from, to), amount, sent, events, memo};
        checkDate(row, today);
        checkTransferRepeat(rows, row, confirmRepeat);
        return [...rows, row];
      });
    }

    function edit(expected, id, {from, to, amount, sent, memo}, {confirmRepeat = false, today = db.ymd()} = {}) {
      return change(expected, (rows, accounts) => {
        const current = find(rows, id);
        requireCondition(!isPlan(current), '移動予定は予定の修正から変更してください。');
        requireCondition(!current.events.length || (from === current.from && to === current.to),
          '着金・返戻がある移動は、先に該当履歴を訂正してから口座を変更してください。');
        const row = {...current, ...endpoints(accounts, from, to, current), amount, sent,
          memo: memo === undefined ? current.memo : memo};
        checkDate(row, today);
        if (from !== current.from || to !== current.to || amount !== current.amount || sent !== current.sent) {
          checkTransferRepeat(rows, row, confirmRepeat);
        }
        return replace(rows, row);
      });
    }

    // A reserved receipt ID records an assumed scheduled completion, NOT bank evidence.
    // The original row schema and month model remain readable; no write on date arrival.
    function savePlan(expected, id, {from, to, amount, sent, memo = ''}, {edit = false, confirmRepeat = false} = {}) {
      return change(expected, (rows, accounts) => {
        const current = rows.find(r => r.id === id);
        requireCondition(text(id) && (edit ? !!current && isPlan(current) : !current), '対象の移動予定が不正です。', 'DUPLICATE_ID');
        const row = {id, ...endpoints(accounts, from, to, current), amount, sent, memo,
          events: [{id: PLAN, type: 'receipt', date: sent, amount}]};
        Model.validate(row);
        if (!current || ['from','to','amount','sent'].some(k=>current[k]!==row[k])) checkTransferRepeat(rows, row, confirmRepeat);
        return edit ? replace(rows, row) : [...rows, row];
      });
    }

    function correctPlan(expected, id, {received, returned, date}, {today = db.ymd()} = {}) {
      return change(expected, rows => {
        const current = find(rows, id);
        requireCondition(isPlan(current) && current.sent <= today, '予定日以降の移動だけ実績を修正できます。');
        requireCondition(Number.isSafeInteger(received) && received >= 0 && Number.isSafeInteger(returned) && returned >= 0 && Number.isSafeInteger(received+returned) && received+returned <= current.amount, '着金額・返戻額の合計が移動額を超えています。');
        Model.stateAt(current,date);
        requireCondition(date >= current.sent && date <= today, '修正日は移動日から今日までを指定してください。');
        const events = [];
        if(received) events.push({id:'corrected-receipt',type:'receipt',date,amount:received});
        if(returned) events.push({id:'corrected-return',type:'return',date,amount:returned});
        const row = {...current,events};
        checkDate(row,today);
        return replace(rows,row);
      });
    }

    function cancelPlan(expected,id) {
      return change(expected, rows => {
        requireCondition(isPlan(find(rows,id)), '移動予定ではありません。');
        return rows.filter(row=>row.id!==id);
      });
    }

    function saveEvent(expected, id, input, {edit = false, confirmRepeat = false, today = db.ymd()} = {}) {
      return change(expected, rows => {
        const current = find(rows, id);
        requireCondition(!isPlan(current) && input?.id !== PLAN, '移動予定は実績の修正から変更してください。');
        requireCondition(exact(input, ['id', 'type', 'date', 'amount']) && text(input.id),
          '着金・返戻の項目が不正です。');
        const previous = current.events.find(event => event.id === input.id);
        requireCondition(edit ? !!previous : !previous,
          edit ? '対象の着金・返戻が見つかりません。' : 'この着金・返戻は登録済みです。', 'DUPLICATE_ID');
        const row = edit
          ? {...current, events: current.events.map(event => event.id === input.id ? input : event)}
          : Model.addEvent(current, input, today);
        checkDate(row, today);
        if (!equal(previous, input)) checkEventRepeat(current.events, input, confirmRepeat);
        return replace(rows, row);
      });
    }

    function removeEvent(expected, id, eventId) {
      return change(expected, rows => {
        const row = find(rows, id);
        requireCondition(!isPlan(row), '移動予定は実績の修正から変更してください。');
        requireCondition(row.events.some(event => event.id === eventId), '対象の着金・返戻が見つかりません。');
        return replace(rows, {...row, events: row.events.filter(event => event.id !== eventId)});
      });
    }

    function remove(expected, id) {
      return change(expected, rows => {
        requireCondition(!find(rows, id).events.length, '着金・返戻がある移動は、履歴を訂正してから取り消してください。');
        return rows.filter(row => row.id !== id);
      });
    }

    async function backup() {
      const payload = await db.buildBackup();
      fromBackup(payload);
      return payload;
    }

    async function previewRestore(input) {
      const payload = copy(input);
      await db.validateBackup(payload);
      const incoming = fromBackup(payload);
      const oldSetting = await db.get('settings', KEY);
      const current = readSetting(oldSetting);
      const nextById = new Map(incoming.rows.map(row => [row.id, row]));
      const removed = current.rows.filter(row => !nextById.has(row.id)).length;
      const changed = current.rows.filter(row => nextById.has(row.id) && !equal(row, nextById.get(row.id))).length;
      const warning = removed || changed
        ? `復元するとお金の移動の履歴 ${removed}件がなくなり、${changed}件が置き換わります。先に現在のJSONバックアップを保存できます。`
        : null;
      let committing = false;
      let committed = false;
      return {
        removed, changed, incomingCount: incoming.rows.length, oldFormat: !setting(payload.stores.settings),
        warning, backup,
        async commit({confirmLoss = false} = {}) {
          requireCondition(!warning || confirmLoss === true, warning, 'RESTORE_WOULD_REPLACE_TRANSFERS');
          requireCondition(!committing && !committed, 'この復元処理はすでに開始されています。', 'RESTORE_ALREADY_STARTED');
          committing = true;
          try {
            await db.restoreBackup(payload, {expectedSetting: {key: KEY, row: oldSetting ?? null}});
            committed = true;
          } finally {
            committing = false;
          }
        },
      };
    }

    async function balanceReview(asOf, explicitWalletCheck = null) {
      const evidence = await db.householdEvidence();
      const ledger = readSetting(setting(evidence.settings));
      const month = asOf.slice(0, 7);
      const assets = evidence.accounts.filter(account => account.active !== false).map(account => {
        const snapshot = evidence.assetSnapshots.filter(item => item.accountId === account.id && item.month <= month)
          .sort((a, b) => b.month.localeCompare(a.month))[0] ?? null;
        const valid = snapshot && Number.isSafeInteger(snapshot.value) && snapshot.value >= 0;
        return {
          id: account.id, name: account.name,
          balance: valid ? snapshot.value : null,
          snapshot: valid ? snapshot : null,
          status: !valid ? 'missing' : snapshot.month !== month ? 'carried' :
            snapshot.confirmed === true ? 'monthly-confirmed' : 'unconfirmed',
        };
      });
      const wallet = assets.find(asset => asset.id === WALLET);
      const saved = wallet?.snapshot;
      // confirmedAt and updatedAt are input timestamps. Only an explicit date,
      // tied to the current exact snapshot, can dismiss older wallet movements.
      const walletCheck = saved?.confirmed === true && explicitWalletCheck &&
        equal(saved, explicitWalletCheck.snapshot) && typeof explicitWalletCheck.date === 'string' &&
        explicitWalletCheck.date.slice(0, 7) === saved.month
        ? {kind: 'actual', date: explicitWalletCheck.date, value: saved.value}
        : null;
      const pending = ledger.rows.flatMap(row => {
        const {pending: amount} = Model.stateAt(row, asOf);
        return amount > 0 ? [{id: row.id, from: row.from, to: row.to, amount}] : [];
      });
      const pendingTotal = pending.reduce((sum, row) => {
        const value = sum + row.amount;
        requireCondition(Number.isSafeInteger(value), '移動中の合計金額が集計上限を超えています。');
        return value;
      }, 0);
      return {assets, pending, pendingTotal, wallet: Model.walletReview(ledger.rows, walletCheck, asOf),
        referenceTotal: null};
    }

    return {read, add, edit, saveEvent, removeEvent, remove, savePlan, correctPlan, cancelPlan, backup,
      previewRestore, balanceReview, walletProjection, answerWallet, saveBalanceSnapshot};
  }

  function latestBalance(snapshots, accountId, month) {
    return snapshots.filter(row => row.accountId === accountId && row.month <= month)
      .sort((a, b) => b.month.localeCompare(a.month))[0] ?? null;
  }

  const api = {KEY, create, validate, fromBackup, isPlan, latestBalance};
  if (typeof module === 'object') module.exports = api;
  else global.TransferStorageR2 = api;
})(globalThis);
