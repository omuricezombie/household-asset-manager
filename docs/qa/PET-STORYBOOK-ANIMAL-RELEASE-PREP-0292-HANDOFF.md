# PET-STORYBOOK-ANIMAL-RELEASE-PREP-0292-HANDOFF

- `task_id`: `PET-STORYBOOK-ANIMAL-RELEASE-PREP-0292`
- `status`: `DONE_SELF_QA`
- `updated_at`: `2026-12-27 14:51:30 JST`
- `candidate_branch`: `candidate-pet-storybook-animal-r1`
- `candidate_head`: `4c96d75b6060f763f5fd2f0bb73084b38834e38b` (`v0.2.92-candidate.1`)
- `base_main_sha`: `edac0c551c68fc41b38678d7edef2ba375afc753` (`v0.2.91`, rollback `v0.2.90` `ec1bfe960b758fc8a1af8d320fd980b3fca8bf95`)
- `release_branch`: `release-v0292-pet-storybook-animal-r1`
- `ci_tested_head`: `1cf79652eaf2e93fc918cdca9192b8ff5c580e89` (正式 CI 3本合格地点)
- `pr_url`: https://github.com/omuricezombie/household-asset-manager/pull/77 (open / 未マージ)
- `target_version`: `v0.2.92`
- `note_on_head_after_ci`: 本 HANDOFF 更新コミットのみ `ci_tested_head` (`1cf79652eaf2e93fc918cdca9192b8ff5c580e89`) の後続（文書差分のみ、コード/資産/テスト無変更）。

## 1. 正式版変更ファイル（`v0.2.92`、実行資産・主要ファイル）
| File | Bytes | SHA-256 | Role |
| --- | ---: | --- | --- |
| `index.html` | 174499 | `4335e3de5470a8085faca9a9902cc64470482f6ec60b14d6170bf1bf0417d860` | `v0.2.92` 表記、`db.js?v=0292`・`pet-storybook.css?v=0292`・`pet-illustration.js?v=0292`・`pet-game.js?v=0292` 読込 |
| `db.js` | 35383 | `5b4e4d9d3bd74bab230a3f53de2aed23b45bcce44a4d7389f50ff2fc63bc27b2` | `APP_VERSION='0.2.92'` のみ整合（`DB_NAME='householdAssetManagerDB_v2'`, `DB_VERSION=2`, `SCHEMA_VERSION=3`, `11 stores` 無変更） |
| `pet-game.js` | 110786 | `172af12ef912d046802d9ded0686ee32273e59c1bf1d109d02b160c0eee36f84` | 候補 `4c96d75b` から無変更（`animal:baby` 正面読書統合） |
| `pet-illustration.js` | 4542 | `2248fb4269be247bd2ab79d141b2459332a2f642dd1a68d37ed1c4d5077aedd3` | 候補 `4c96d75b` から無変更（`animal:baby` `front` 時のみ `.pet-care-storybook` 付与） |
| `pet-storybook.css` | 6824 | `dcaaa61ab5ca7441c320d66c1a3bc40cfe755f987d5f244998695202b8e51f77` | 候補 `4c96d75b` から無変更 |
| `service-worker.js` | 24002 | `9f6552865b0f7de52056a183cc987205b73759596d9395722869e3a8b67a55a8` | `CACHE='household-asset-manager-v0.2.92'`、`./db.js?v=0292`・`./pet-storybook.css?v=0292`（`FILES` 347件、OCR遅延資産は従来通り precache 対象外） |

- テスト期待値整合: `tests/` 29ファイルの `0.2.91`→`0.2.92`、および `tests/pet_bond30_independent_qa.py`・`tests/ocr_release_qa.py` の実 SW 件数 `346`→`347` / `db: '0292'`、ならびに `tests/card_other_expense_release_qa.py`・`tests/hq_browser_qa.py`・`tests/wallet_transfer_browser_qa.py`・`tests/sw_cache_priority_qa.cjs` の `?v=0292` 整合（検証弱体化なし）。
- ワークフロー: `.github/workflows/{hq-integration-qa,pet-care-r12-qa,wallet-transfer-qa}.yml` に `release-v0292-pet-storybook-animal-r1` を追加し、`pet-care-r12-qa.yml` に `python tests/pet_storybook_animal_integration_qa.py` を追加。Cloudflare 配信コード（`qa-publish/`, `scripts/`）は混入なし。

## 2. 正式 CI 結果（対象 HEAD: `1cf79652eaf2e93fc918cdca9192b8ff5c580e89`）
- **Wallet transfer PWA QA**: `52064318715` — **success**
  - URL: https://github.com/omuricezombie/household-asset-manager/actions/runs/52064318715
- **Pet care r12 QA**: `52064318671` — **success**（`pet_bond30_idb_qa.py`, `pet_bond30_independent_qa.py` 347件, `pet_snack_animal_integration_qa.py`, `pet_storybook_animal_integration_qa.py` 含む）
  - URL: https://github.com/omuricezombie/household-asset-manager/actions/runs/52064318671
- **Teen integration and existing baby / HQ regression QA**: `52064318619` — **success**（OCR release upgrade/rollback, Card other-expense, HQ browser QA, IDB 回帰含む全項目）
  - URL: https://github.com/omuricezombie/household-asset-manager/actions/runs/52064318619

## 3. 本番配信照合準備案（既存 `qa/release-observer-r1` 再利用）
- 既存ブランチ: `qa/release-observer-r1` (`57c5fe4560a68ee1ef0658c90b30a4bf9385239e`, `.github/workflows/release-observer-qa-r1.yml` + `tests/release_observer_r1.py`)
- `main` マージおよび Pages デプロイ完了後、以下を対象として実配信照合を実施可能:
  - 対象 version: `v0.2.92` / origin: `https://omuricezombie.github.io/household-asset-manager/`
  - 照合対象ファイル: `index.html`, `db.js`, `pet-illustration.js`, `pet-game.js`, `pet-storybook.css`, `service-worker.js`（上記 SHA-256・bytes と GitHub `main` 原本の一致、SW `FILES` 347件・`CACHE='household-asset-manager-v0.2.92'` 確認）

## 4. 未確認・注意事項
- **認証後 Cloudflare 実配信 body SHA**: プレビュー認証後の実配信ボディ SHA-256 照合は未実施（独立QA `52056363520`・Access 検証 `52060365300`・Android Human QA は合格済み）。
- **OCR 遅延資産**: `receipt-ocr/assets/` は従来通り SW precache（347件）対象外として保持。
- **未実施（禁止事項）**: `main` へのマージ、tag `v0.2.92` / Release 作成、GitHub Pages 本番反映（PR #77 は未マージで停止）。
