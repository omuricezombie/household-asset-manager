# WALLET-HISTORY-UI-0294-R1-INDEPENDENT-HANDOFF

- `task_id`: `WALLET-HISTORY-UI-0294-R1-INDEPENDENT`
- `qa_role`: `INDEPENDENT_TECHNICAL_QA`
- `status`: `QA_READY`
- `terminal`: `QA_READY`
- `updated_at`: `2026-12-28T22:02:45Z`
- `target_candidate_branch`: `candidate-wallet-history-rebase-r1`
- `target_candidate_sha`: `4f34b373eaa82bf9db1e2d6ded42358f9350b687`
- `target_version`: `v0.2.94-candidate.1`
- `base_main_sha`: `b8bedbdccebd61bdb5ebede3a9b76be6d378755a` (`main` / tag `v0.2.93`)
- `rollback_sha`: `ed58c91aa4de3101423d5fb4ef3825284fd612b3` (`v0.2.92`)
- `old_candidate_sha`: `c6919ef45586155b35d3ec9c3202629b523c76d7`
- `producer_handoff_ref`: `docs/qa/WALLET-HISTORY-UI-0294-R1-HANDOFF.md`
- `producer_ci_run`: `52388144866` (job `162045555333`, `7b9bb0335a661f0df62fa0a0dd91f40958eaa420`)
- `evidence_branch`: `qa/wallet-history-ui-0294-r1-independent`

## 1. 実差分・SHA-256・旧候補混入なし照合
- **基点 `b8bedbd...` との差分7ファイル（`4f34b373eaa82bf9db1e2d6ded42358f9350b687`）**：
  - `transfer-ui.js`: `17,765` bytes / `2ca3466302d5853e5340ab26e1c12513e406acf6c4e7d14098ce97c02400acdf`（一致・`showEditor(id, anchor)` のみ局所改修、旧候補 `c6919ef4` の `transfer-ui.js` と同一で旧版他ファイルの混入なし）
  - `db.js`: `35,395` bytes / `dcf2a55b1cbabb8555a8498bae156f6c40a805e57f760069acb940621ade2372`（一致・`APP_VERSION='0.2.94-candidate.1'` のみ変更、`DB_NAME`/`DB_VERSION=2`/`SCHEMA_VERSION=3`/`11 stores` 不変）
  - `index.html`: `174,567` bytes / `d316e4c5769c6abd64db3be6c536614158bbb3f6654cfcd7722159ab6184a50f`（一致・`v0.2.94-candidate.1`、`db.js?v=0294c1`、`transfer-ui.js?v=0294c1`）
  - `service-worker.js`: `24,046` bytes / `9b5514885300255e4babe3603c3b6e93267c05c71ce65fc8b678560b86a8ac53`（一致・`CACHE='household-asset-manager-v0.2.94-candidate.1'`、`FILES=348` unique）
  - `tests/wallet_transfer_browser_qa.py`: `15,400` bytes / `cce6a8d7efb17c72ae0aaa73e78bad47a1eaf300642ae72e17c8c75dad18cab5`（一致）
  - `tests/wallet_history_ui_0294_qa.py`: `10,967` bytes / `f2d4155bc78a50c5714d92bcf47355db466b565ff1bfddd0c715d65775f01b4b`（一致）
  - `docs/qa/WALLET-HISTORY-UI-0294-R1-HANDOFF.md`: `3,996` bytes / `4f9f0ad8325d4e4a2c4818625d6d2d02f9aa417584541965844854055ea865b`（一致）

## 2. 独立 Playwright + 匿名実IDB + 現行 v0.2.93 PWA更新/ロールバック検証
- **テスト / ワークフロー**：`tests/wallet_history_independent_qa.py` / `.github/workflows/wallet-history-independent-qa.yml`（`qa/wallet-history-ui-0294-r1-independent` 限定、`permissions: contents: read`、`paths-ignore: ['docs/qa/**']`）
- **独立CI Run URL**：https://github.com/omuricezombie/household-asset-manager/actions/runs/52394771526
- **独立CI Job URL**：https://github.com/omuricezombie/household-asset-manager/actions/runs/52394771526/job/162068042989 （`independent-qa` / `success` / `53s` / Head SHA `5e1128bfd082b4d58286e0acdd54bc682f5e71e1`）
- **ローカル実測**：`python3 tests/wallet_history_independent_qa.py` → **全4スイート PASS（console/pageerror/HTTP 4xx-5xx 各0件）**

| 項目 | 結果 | 検証内容 |
| --- | --- | --- |
| `W1_static_and_sw_invariants` | **PASS** | `CACHE='household-asset-manager-v0.2.94-candidate.1'`、`FILES=348`（重複0・全実在）、`./db.js?v=0294c1`・`./transfer-ui.js?v=0294c1` 整合 |
| `W2_mobile_360` | **PASS** | 360x740：「ATM出金済みを記録」押下でボタン直下に `#trExceptionPanel` 配置・h2へfocus・reveal・横溢れなし、別行切替、取消で閉鎖＆focus復帰、詳細画面(`.tr-detail .tr-actions`)編集、1回保存(`settings` put=1)、再読込後も財布 `5000→7500`（重複加算なし、未確定 `1500` 未加算、内部移動は収支除外で `expense=1200` / `income=0`） |
| `W2_mobile_390` | **PASS** | 390x844：同上すべて検証 PASS（`wallet=7500`, `expense=1200`, `income=0`） |
| `W3_pwa_update_v0293_offline_rollback` | **PASS** | 現行安定 `v0.2.93`（`b8bedbdccebd61bdb5ebede3a9b76be6d378755a`）から `v0.2.94-candidate.1` へ実SW更新・データ維持・`ctx.set_offline(True)` 動作・`v0.2.93` ロールバック互換（`rows.length=2` 維持）を確認 |

## 3. 保護確認・未確認・次工程
- **保護確認**：候補本体（`4f34b373...`）・`main`（`b8bedbd...`）・tag・Release・Pages・Cloudflare設定・rollback（`ed58c91...`）・旧候補（`c6919ef4...`）・既存CI・過去イベント・Notion・実データは無変更。Request Review 維持。
- **未確認**：実機 Android / 本人目視 Human QA（限定配信後）。
- **次工程**：**`QA_READY`** — 独立技術QA合格。次工程として本人限定 Cloudflare Preview 配信へ進行可能（本タスクでは配信・正式化未実施）。
