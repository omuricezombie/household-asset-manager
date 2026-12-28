# PET-DANCE-ANIMAL-RELEASE-PREP-0293-HANDOFF

- `task_id`: `PET-DANCE-ANIMAL-RELEASE-PREP-0293`
- `status`: `DONE_SELF_QA`
- `updated_at`: `2026-12-28 20:51:00 JST`
- `candidate_branch`: `candidate-pet-dance-animal-r1`
- `candidate_head`: `fd9ce4214fd2b594554a23fb3c38ef0c0f537c93` (`v0.2.93-candidate.1`)
- `base_main_sha`: `ed58c91aa4de3101423d5fb4ef3825284fd612b3` (`v0.2.92`, rollback `v0.2.91` `edac0c551c68fc41b38678d7edef2ba375afc753` / tag object `3093426d820748d1415c29e5aa7c091c31f9e3aa`)
- `release_branch`: `release-v0293-pet-dance-animal-r1`
- `ci_tested_head`: `591210d77668c98a9193a988c5eb8fd331d8cb76`（`Wallet transfer PWA QA` は同一コード/テストツリーの直前コミット `99120f9f94710080ccf3123ac84c0fff6fcb81b9` で合格、`591210d7` は `.github/workflows/hq-integration-qa.yml` のクォート1行修正のみ）
- `pr_url`: https://github.com/omuricezombie/household-asset-manager/pull/78 (open / 未マージ)
- `target_version`: `v0.2.93`
- `note_on_head_after_ci`: 本 HANDOFF 追加コミットのみ `ci_tested_head` (`591210d77668c98a9193a988c5eb8fd331d8cb76`) の後続（文書差分のみ、コード/資産/テスト無変更）。

## 1. 正式版変更ファイル（`v0.2.93`、実行資産・主要ファイル）
| File | Bytes | SHA-256 | Role |
| --- | ---: | --- | --- |
| `index.html` | 174551 | `01eda4ccb6596ba314d454246ba34379b442e8587d3b93d5460647fbfa8c4fb9` | `v0.2.93` 表記、`db.js?v=0293`・`pet-dance.css?v=0293`・`pet-game.css?v=0293`・`pet-illustration.js?v=0293`・`pet-game.js?v=0293` 読込（`pet-storybook.css?v=0292` は維持） |
| `db.js` | 35383 | `b081536c309cfcb403adf2fad2c208327dd1808d5a2a4edd321a74aafaf0fe3f` | `APP_VERSION='0.2.93'` のみ整合（`DB_NAME='householdAssetManagerDB_v2'`, `DB_VERSION=2`, `SCHEMA_VERSION=3`, `11 stores` 無変更） |
| `pet-game.js` | 112790 | `9f282453ee9262a5dd33d380ec25abac2248bd663b9985d9889dc67a1356fed` | 候補 `fd9ce421` から無変更（差分 0 byte） |
| `pet-illustration.js` | 5324 | `2ff2bb02c7521e8e5d3de4929f327c0f933e07a108432e706bd4dbc265b8dbc8` | 候補 `fd9ce421` から無変更（差分 0 byte） |
| `pet-game.css` | 84854 | `405fd3e56449b02055dc7f6753dee065749e30167b446d009dbfb77bb5778cfc` | 候補 `fd9ce421` から無変更（差分 0 byte） |
| `pet-dance.css` | 7701 | `9e6bcb7197496ce6c7b95cf2d94748259acbebe51b539f2ffa9d13a18a5f8b43` | 候補 `fd9ce421` から無変更（差分 0 byte） |
| `service-worker.js` | 24030 | `0d54db79ef0cf0f658f17023cfa41478f6823b1be9470e85eb00291b7a82c2e9` | `CACHE='household-asset-manager-v0.2.93'`、`./db.js?v=0293`（`FILES` 348件、`./pet-storybook.css?v=0292` は維持） |

- 候補 `fd9ce421` → 正式版 `99120f9` の実行ファイル差分は `db.js` / `index.html` / `service-worker.js` の版識別のみ（`+5 / -5`）。実質コード・素材・DB構造・報酬・成長・OCR の変更なし。
- テスト期待値整合: `tests/` 31ファイルの `0.2.92` / `0292` / `0.2.93-candidate.1` → `0.2.93` / `0293`、SW `FILES` 件数 `347` → `348`（`tests/ocr_release_qa.py`, `tests/pet_bond30_independent_qa.py`）、`tests/hq_browser_qa.py` の `pet-game.css` / `pet-dance.css` `0293` 整合（`pet-storybook.css?v=0292` は維持）。
- ワークフロー: `.github/workflows/{hq-integration-qa,pet-care-r12-qa,wallet-transfer-qa}.yml` に `release-v0293-pet-dance-animal-r1` を追加し、`pet-care-r12-qa.yml` に `python tests/pet_dance_animal_integration_qa.py` を追加。

## 2. 候補段階の合格証跡（再利用）
- 本人 Android Human QA: **4 / 4 合格**・正式化明示承認済み
- 独立 CI: `52280561825` / job `161679554738`（6 PASS・候補 SHA 一致）、独立 HANDOFF `2954a2b28f1e8f23082ee2a954bc6705fb026d2c`
- 配信検証: HEAD `4bfc88c2a27c8e89caf99b3daa87a3e2db79ef39`、CI `52283465890` 成功、受領 `52283733031` PASS（認証後 body SHA は未確認）

## 3. 正式 CI 結果
- **Wallet transfer PWA QA**: `52286865303` / job `161700390539` — **success**（`99120f9f94710080ccf3123ac84c0fff6fcb81b9`）
  - URL: https://github.com/omuricezombie/household-asset-manager/actions/runs/52286865303
- **Pet care r12 QA**: `52287037856` / job `161700986120` — **success**（`591210d77668c98a9193a988c5eb8fd331d8cb76`、`pet_dance_animal_integration_qa.py` 含む）
  - URL: https://github.com/omuricezombie/household-asset-manager/actions/runs/52287037856
- **Teen integration and existing baby / HQ regression QA**: `52287037885` / job `161700985888` — **success**（`591210d77668c98a9193a988c5eb8fd331d8cb76`、全項目完了）
  - URL: https://github.com/omuricezombie/household-asset-manager/actions/runs/52287037885

## 4. 保護対象・未確認事項・次工程
- **保護対象（不変）**: `main` (`ed58c91aa4de3101423d5fb4ef3825284fd612b3`)、tag `v0.2.92` (`ed58c91a`)、rollback `v0.2.91` (`edac0c55`)、`candidate-pet-dance-animal-r1` (`fd9ce421`)、既存枝、Cloudflare、Notion、実データ。
- **未確認事項**: 認証後 Cloudflare プレビュー実配信 body SHA-256 照合。
- **次工程**: 司令塔が PR #78 の差分と正式 CI 3本を独立確認後、`main` 反映 → tag `v0.2.93` / GitHub Release（Latest）作成 → GitHub Pages 実配信 SHA 照合（既存 `qa/release-observer-r1` / `qa/release-observer-v0292` 経路を再利用）へ進む。
