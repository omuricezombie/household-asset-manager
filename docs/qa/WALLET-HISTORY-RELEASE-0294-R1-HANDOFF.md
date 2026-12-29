# WALLET-HISTORY-RELEASE-0294-R1-HANDOFF

- `task_id`: `WALLET-HISTORY-RELEASE-0294-R1`
- `status`: `DONE_SELF_QA`
- `updated_at`: `2026-12-29 22:35:00 JST`
- `candidate_branch`: `candidate-wallet-history-rebase-r1`
- `candidate_head`: `4f34b373eaa82bf9db1e2d6ded42358f9350b687` (`v0.2.94-candidate.1`)
- `base_main_sha`: `b8bedbdccebd61bdb5ebede3a9b76be6d378755a` (`v0.2.93`, rollback `v0.2.92` `ed58c91aa4de3101423d5fb4ef3825284fd612b3`)
- `release_branch`: `release-v0.2.94`
- `ci_tested_head`: `ade71be1efc4211d91a670ba19e13e6a771fdfce`
- `pr_url`: https://github.com/omuricezombie/household-asset-manager/pull/79 (open / 未マージ)
- `target_version`: `v0.2.94`
- `note_on_head_after_ci`: 本 HANDOFF 追加コミットのみ `ci_tested_head` (`ade71be1efc4211d91a670ba19e13e6a771fdfce`) の後続（文書差分のみ、コード/資産/テスト無変更）。

## 1. 正式版変更ファイル（`v0.2.94`、実行資産・主要ファイル）
| File | Bytes | SHA-256 | Role |
| --- | ---: | --- | --- |
| `index.html` | 174551 | `9f825f9f7c64359764ee89cd246df893b007b3a59e471a7371e1cc434af1103e` | `v0.2.94` 表記、`db.js?v=0294`・`transfer-ui.js?v=0294` 読込（`pet-*` `?v=0293`・`pet-storybook.css?v=0292` は維持） |
| `db.js` | 35383 | `48c4a5df5dbdc196c8fc661479c4df868d384323de8fe972f381f86fce0b3c45` | `APP_VERSION='0.2.94'` のみ整合（`DB_NAME='householdAssetManagerDB_v2'`, `DB_VERSION=2`, `SCHEMA_VERSION=3`, `11 stores` 無変更） |
| `transfer-ui.js` | 17765 | `2ca3466302d5853e5340ab26e1c12513e406acf6c4e7d14098ce97c02400acdf` | 候補 `4f34b373` から無変更（差分 0 byte） |
| `service-worker.js` | 24030 | `9161588ee678c9b7c33816174a18154f704b55232c79d6facbacbedff2dcadc6` | `CACHE='household-asset-manager-v0.2.94'`、`./db.js?v=0294`・`./transfer-ui.js?v=0294`（`FILES` 348件） |
| `manifest.webmanifest` | 477 | `d60a3cb78fedb8c41fc12c4994e5c97d75d3aaa2fe8647e568922eddf366ea47` | 無変更 |

- 候補 `4f34b373` → 正式版 `ade71be1` の実行ファイル差分は `db.js` / `index.html` / `service-worker.js` の版識別のみ（`+7 / -7`）。実質コード・素材・DB構造・報酬・成長・OCR の変更なし。
- Cloudflare fixture R2 (`ab0de113a18a966a15171f2239868a94b1f94572`) は配信用のみであり、本ブランチには未混入。
- テスト期待値整合: `tests/` 31ファイルの `0.2.93` / `0293` / `0.2.94-candidate.1` / `0294c1` → `0.2.94` / `0294`、`tests/hq_browser_qa.py` の `db.js` / `transfer-ui.js` `0294` 整合（`pet-*` の `?v=0293`・`transfer-model.js` / `transfer-store-r2.js` の `?v=0286`・`pet-storybook.css?v=0292` は維持）。
- ワークフロー: `.github/workflows/{hq-integration-qa,pet-care-r12-qa,wallet-transfer-qa}.yml` に `release-v0.2.94` を追加し、`wallet-transfer-qa.yml` に `python tests/wallet_history_ui_0294_qa.py` を追加。

## 2. 候補段階の合格証跡（再利用）
- 制作 CI: `52388144866`（合格）
- 独立 CI: `52394771526` / 受領 `52395071275`（合格）
- 配信後 CI: `52505630833`（714/714）
- 本人 Android Human QA: 合格（「問題なさそう」）・正式化承認済み

## 3. 正式 CI 結果（対象 HEAD: `ade71be1efc4211d91a670ba19e13e6a771fdfce`）
- **Wallet transfer PWA QA**: `52528546631` / job `162515746124` — **success**（`wallet_history_ui_0294_qa.py` 含む）
  - URL: https://github.com/omuricezombie/household-asset-manager/actions/runs/52528546631
- **Pet care r12 QA**: `52528546779` / job `162515746286` — **success**
  - URL: https://github.com/omuricezombie/household-asset-manager/actions/runs/52528546779
- **Teen integration and existing baby / HQ regression QA**: `52528546784` / job `162515746637` — **success**
  - URL: https://github.com/omuricezombie/household-asset-manager/actions/runs/52528546784

## 4. 保護対象・未確認事項・次工程
- **保護対象（不変）**: `main` (`b8bedbdccebd61bdb5ebede3a9b76be6d378755a`)、tag `v0.2.93` (`b8bedbd`)、rollback `v0.2.92` (`ed58c91a`)、`candidate-wallet-history-rebase-r1` (`4f34b373`)、既存枝、DB構造・報酬・成長・OCR・実データ、Cloudflare、Notion。
- **未確認事項**: 認証後 Cloudflare プレビュー実配信 body SHA-256 照合。
- **次工程**: 司令塔が PR #79 の差分と正式 CI 3本を独立確認後、`main` マージ → tag `v0.2.94` / GitHub Release（Latest）作成 → Pages 実配信 SHA 照合へ進む。
