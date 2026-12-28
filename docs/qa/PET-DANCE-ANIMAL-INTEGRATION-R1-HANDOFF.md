# PET-DANCE-ANIMAL-INTEGRATION-R1-HANDOFF

- `task_id`: `PET-DANCE-ANIMAL-INTEGRATION-R1`
- `status`: `DONE_SELF_QA`
- `updated_at`: `2026-12-28T10:34:30Z`
- `base_main_sha`: `ed58c91aa4de3101423d5fb4ef3825284fd612b3` (`v0.2.92`)
- `rollback_sha`: `edac0c551c68fc41b38678d7edef2ba375afc753` (`v0.2.91`)
- `source_prototype_branch`: `prototype-pet-dance-animal-r1`
- `source_prototype_sha`: `553212452a7ec4203f599a609eca6025f5be2dde`
- `source_prototype_handoff`: `docs/qa/PET-DANCE-ANIMAL-R1-HANDOFF.md`
- `candidate_branch`: `candidate-pet-dance-animal-r1`
- `candidate_version`: `v0.2.93-candidate.1`
- `code_commit_head`: `0c88dc1`（`eca702f` ダンス統合 / `85422d8` 成長保留UI移動 / `4f19480` 版・SW整合 / `0c88dc1` 自己QAスクリプト）

## 1. 変更ファイル一覧・役割区別（`candidate-pet-dance-animal-r1` vs `ed58c91aa4de3101423d5fb4ef3825284fd612b3`）
### 1-A. ダンス R1 統合（commit `eca702f`）
| File | Bytes | SHA-256 | Role |
| --- | ---: | --- | --- |
| `pet-dance.css` | 7701 | `9e6bcb7197496ce6c7b95cf2d94748259acbebe51b539f2ffa9d13a18a5f8b43` | `animal:baby` 限定 `dance` CSS（正面限定、`step-l` 900ms→`step-r` 900ms→`hop` 800ms、視覚音符、`prefers-reduced-motion`・睡眠/空腹抑制） |
| `pet-illustration.js` | 5324 | `2ff2bb02c7521e8e5d3de4929f327c0f933e07a108432e706bd4dbc265b8dbc8` | `animal:baby` `front` 時のみ `DANCE_NOTES_SVG`（`.pet-care-dance`）を付与 |
| `pet-game.js` | 112790 | `9f282453ee9262a5dd33d5380ec25abac2248bd663b9985d9889dc67a1356fed` | `dancePhase` (`step-l`/`step-r`/`hop`)・`900+900+800=2600ms`・`caringBaby` 正面転換・全キャンセル経路清掃（既存 `dance` Lv4/450pt/`play`/gain3 維持） |

### 1-B. 成長保留 UI 改善（commit `85422d8`）
| File | Bytes | SHA-256 | Role |
| --- | ---: | --- | --- |
| `pet-game.js` | 112790 | `9f282453ee9262a5dd33d5380ec2248bd663b9985d9889dc67a1356fed` | `renderGrowth()` にて `growthRecord.deferred && !growthError` 時のみ `#petGrowthPanel` を `#petBondJournal` 直後（`#petActions` より下の部屋下部）へ移動し `.pet-growth-deferred` を付与（未保留・エラー時は元の位置、新規保存キーなし、全種族共通） |
| `pet-game.css` | 84854 | `405fd3e56449b02055dc7f6753dee065749e30167b446d009dbfb77bb5778cfc` | `.pet-growth-panel.pet-growth-deferred` の控えめな表示スタイル（タップ領域 44px 維持） |

### 1-C. 版・SW 整合＋自己 QA テスト（commits `4f19480`, `0c88dc1`）
| File | Bytes | SHA-256 | Role |
| --- | ---: | --- | --- |
| `index.html` | 174563 | `dccf0f2a920c2554a0d7e867fbd056b923243b0c00ccb4c56bf33ae542971b8f` | `v0.2.93-candidate.1` 表記、`pet-dance.css?v=0293`・`pet-game.css?v=0293`・`pet-illustration.js?v=0293`・`pet-game.js?v=0293` 読込 |
| `service-worker.js` | 24042 | `42c723bd6d2f320f9b564086d03807f60a3f8dd273b5b881566ddddb4f5cdf2e` | `CACHE='household-asset-manager-v0.2.93-candidate.1'`、`./pet-dance.css?v=0293` 追加・版整合（`348` unique entries） |
| `tests/pet_dance_animal_integration_qa.py` | 22121 | `8d5e3c96718834deb2376d851a9ee6798226d16a2aa0a507e2e88c94829e2647` | 差分限定 Playwright + 実匿名 IndexedDB 自己 QA（ダンス＋成長保留 UI 両方を検証） |

- 注：`db.js` の `APP_VERSION` は `'0.2.92'` のまま無変更（`DB_NAME='householdAssetManagerDB_v2'`, `DB_VERSION=2`, `SCHEMA_VERSION=3`, `11 stores` 不変）。正式化準備（`release-prep`）で `0.2.93` へ整合する前提（`v0.2.92-candidate.1` と同パターン）。

## 2. 自己 QA・回帰実行結果
### `python3 tests/pet_dance_animal_integration_qa.py` — **PASS**
- `T1_version_sw_and_db_invariants`: `PASS (sw_files=348, db={'name': 'householdAssetManagerDB_v2', 'version': 2, 'schema': 3, 'stores': 11})`
- `T2_animal_dance_front_turn_phases_and_bond30`: `PASS (left->front, step-l->step-r->hop->idle, bond30=on)`
- `T3_idb_affection_persistence_and_cap`: `PASS (40->43->45 across reload)`
- `T4_cancellations_snack_storybook_regression_390`: `PASS (nav, hidden, app-locked, replace, snack/storybook ok, no overflow)`
- `T5_yokai_fallback`: `PASS (fallback play mood, 0 .pet-care-dance)`
- `T6_reduced_motion`: `PASS (animationName=none, clean idle return)`
- `T7_growth_ui_initial_vs_deferred_360_390`: `PASS (360/390px initial above, deferred below, reload/reopen/advance, yokai)`
- `zero_runtime_errors`: `PASS`

### 代表既存回帰
- `python3 tests/pet_snack_animal_integration_qa.py`: **PASS**（`T1`..`T7` + `zero_runtime_errors`、`sw_files=348`）
- `node tests/pet_care_model_qa.cjs`: **PASS** (`PET CARE MODEL PASS 22`)
- `node tests/sleep_integration_qa.cjs`: **PASS** (`INTEGRATION DOM/DB MOCK PASS 149`)
- 注：`tests/pet_storybook_animal_integration_qa.py` は `v0.2.92` 固定期待値チェックで停止するため（期待どおりの版差分）、`T4` 内で `storybook` 回帰を検証。

## 3. 保護確認・未確認・次工程
- **保護確認**：`main`（`ed58c91aa4de3101423d5fb4ef3825284fd612b3` / `v0.2.92`）、`v0.2.91`（`edac0c551c68fc41b38678d7edef2ba375afc753`）、Release、Pages、Cloudflare 設定、家計/OCR/DB スキーマ、採用画像、既存試作ブランチ・既存 CI/イベント、Notion はすべて無変更。Request Review 維持。
- **未確認（別工程待ち）**：
  - 別担当による独立技術 QA（`candidate-pet-dance-animal-r1` に対する正式ゲート）。
  - Cloudflare Preview 配信・実機 Android Human QA・正式リリース準備（別指示待ち）。
