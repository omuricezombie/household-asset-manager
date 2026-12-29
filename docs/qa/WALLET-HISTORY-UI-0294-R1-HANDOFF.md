# WALLET-HISTORY-UI-0294-R1-HANDOFF

- `task_id`: `WALLET-HISTORY-UI-0294-R1`
- `status`: `DONE_SELF_QA`
- `updated_at`: `2026-12-28T21:22:45Z`
- `base_main_sha`: `b8bedbdccebd61bdb5ebede3a9b76be6d378755a` (`v0.2.93`)
- `rollback_sha`: `ed58c91aa4de3101423d5fb4ef3825284fd612b3` (`v0.2.92`)
- `old_candidate_branch`: `candidate-wallet-history-r1`
- `old_candidate_sha`: `c6919ef45586155b35d3ec9c3202629b523c76d7`
- `candidate_branch`: `candidate-wallet-history-rebase-r1`
- `candidate_version`: `v0.2.94-candidate.1`
- `code_commit_head`: `90e19e5b366b4e48e7d0031de34ec618a2c54b83`

## 1. 変更ファイル一覧（`candidate-wallet-history-rebase-r1` vs `b8bedbdccebd61bdb5ebede3a9b76be6d378755a`）
| File | Bytes | SHA-256 | Role |
| --- | ---: | --- | --- |
| `transfer-ui.js` | 17765 | `2ca3466302d5853e5340ab26e1c12513e406acf6c4e7d14098ce97c02400acdf` | `showEditor(id, anchor)` に旧候補 `c6919ef4` の最小差分（`actionGroup = anchor?.closest('.tr-actions')` / `else if (anchor?.closest('#trHistory .tr-item')) anchor.after(panel)`）のみ移植（既存 focus / reveal / close 維持） |
| `db.js` | 35395 | `dcf2a55b1cbabb8555a8498bae156f6c40a805e57f760069acb940621ade2372` | `APP_VERSION='0.2.94-candidate.1'` のみ更新（`DB_NAME` / `DB_VERSION=2` / `SCHEMA_VERSION=3` / `11 stores` 不変） |
| `index.html` | 174567 | `d316e4c5769c6abd64db3be6c536614158bbb3f6654cfcd7722159ab6184a50f` | `v0.2.94-candidate.1` 表記、`db.js?v=0294c1`・`transfer-ui.js?v=0294c1` 読込 |
| `service-worker.js` | 24046 | `9b5514885300255e4babe3603c3b6e93267c05c71ce65fc8b678560b86a8ac53` | `CACHE='household-asset-manager-v0.2.94-candidate.1'`、`./db.js?v=0294c1`・`./transfer-ui.js?v=0294c1` 整合（`348` unique entries） |
| `tests/wallet_transfer_browser_qa.py` | 15400 | `cce6a8d7efb17c72ae0aaa73e78bad47a1eaf300642ae72e17c8c75dad18cab5` | `CANDIDATE='0.2.94-candidate.1'` / `0294c1` / `count=348` 整合＋`history-shortcut` 配置・保存検証追加 |
| `tests/wallet_history_ui_0294_qa.py` | 10967 | `f2d4155bc78a50c5714d92bcf47355db466b565ff1bfddd0c715d65775f01b4b` | スマホ幅 360/390px でのボタン直下配置・スクロール/フォーカス・行切替・取消/戻る・1回保存・再読込・詳細画面 QA |

## 2. 自己 QA・対象限定 CI 結果
### ローカル実行結果
- `node --check db.js && node --check transfer-ui.js && node --check service-worker.js`: **PASS**（SW `FILES=348 unique=348`）
- `python3 tests/wallet_transfer_browser_qa.py <v0.2.85> .`: **PASS (`TOTAL 31`)**（安定版更新・SWキャッシュ・オフラインPWA・財布加算/重複防止/内部移動除外/未確定額・`history-shortcut`・ロールバック/リストア）
- `python3 tests/wallet_history_ui_0294_qa.py`: **PASS**（`mobile_360x740`, `mobile_390x844`, `zero_runtime_errors`）

### 対象限定 CI（GitHub Actions）
- **Branch / Head**：`qa/wallet-history-ui-0294-r1` @ `7b9bb0335a661f0df62fa0a0dd91f40958eaa420`
- **Workflow**：`Wallet History UI 0294 Self-QA`（`.github/workflows/wallet-history-ui-0294-qa.yml`）
- **CI Run URL**：https://github.com/omuricezombie/household-asset-manager/actions/runs/52388144866
- **Job URL**：https://github.com/omuricezombie/household-asset-manager/actions/runs/52388144866/job/162045555333（`wallet-history-ui-qa` / `success` / `51s`）

## 3. 保護確認・未実施（別担当・別承認待ち）
- **保護確認**：`main`（`b8bedbdccebd61bdb5ebede3a9b76be6d378755a` / `v0.2.93`）、`v0.2.92`（`ed58c91aa4de3101423d5fb4ef3825284fd612b3`）、`candidate-wallet-history-r1`（`c6919ef45586155b35d3ec9c3202629b523c76d7`）、Release、Pages、Cloudflare 設定、DB 構造、計算ロジック、キャラ、OCR、既存 CI・過去イベント、Notion、実データはすべて無変更。Request Review 維持。
- **未実施（別担当・別指示待ち）**：別担当による独立技術 QA、Cloudflare Preview 配信、実機 Android Human QA、正式リリース準備。
