# PET-STORYBOOK-ANIMAL-INTEGRATION-R1-HANDOFF

- `task_id`: `PET-STORYBOOK-ANIMAL-INTEGRATION-R1`
- `status`: `DONE_SELF_QA`
- `updated_at`: `2026-12-27 12:07:00 JST`
- `base_main_sha`: `edac0c551c68fc41b38678d7edef2ba375afc753` (`v0.2.91`, rollback `v0.2.90` `ec1bfe960b758fc8a1af8d320fd980b3fca8bf95`)
- `source_r2_sha`: `0846eeab972a7fbc67fca4b661d0703f7a5d329e` (`prototype-pet-storybook-animal-r2`)
- `candidate_branch`: `candidate-pet-storybook-animal-r1`
- `candidate_version`: `v0.2.92-candidate.1`
- `scope`: 絵本R2（`animal:baby` 正面読書・開始時正面転換・`1150+1100+950=3200ms`）を本体候補 `candidate-pet-storybook-animal-r1`（`v0.2.92-candidate.1`）へ統合。おやつ/ごはん・リボン・既存画像・DB名/DB_VERSION=2/schemaVersion=3/11 stores は無変更。

## 1. Candidate File Diff (`candidate-pet-storybook-animal-r1` vs `edac0c55`)
| File | Bytes | SHA-256 | Role |
| --- | ---: | --- | --- |
| `index.html` | 174511 | `4ff6e25d39f6f54eccc416a354c6b947e283fcd854daa0b9a586b9563f97dc5f` | `v0.2.92-candidate.1` 表記、`pet-storybook.css?v=0292`・`pet-illustration.js?v=0292`・`pet-game.js?v=0292` 読込 |
| `pet-game.js` | 110786 | `172af12ef912d046802d9ded0686ee32273e59c1bf1d109d02b160c0eee36f84` | `animal:baby` 限定 `sbPhase` (`read`/`page`/`react`) 状態遷移・`1150+1100+950=3200ms`・全キャンセル経路清掃 |
| `pet-illustration.js` | 4542 | `2248fb4269be247bd2ab79d141b2459332a2f642dd1a68d37ed1c4d5077aedd3` | `animal:baby` `front` 時のみ `.pet-care-storybook` SVG レイヤー付与 |
| `pet-storybook.css` | 6824 | `dcaaa61ab5ca7441c320d66c1a3bc40cfe755f987d5f244998695202b8e51f77` | R2 正面読書 CSS・目線(`animal-face.webp`)・ページめくり・♪エモート・`prefers-reduced-motion` |
| `service-worker.js` | 24014 | `80f6986ae958da65a58281e244b26b0cb8532425a0285e55a1b2e549eb0cd8c8` | `CACHE='household-asset-manager-v0.2.92-candidate.1'`、`./pet-storybook.css?v=0292` 追加（347件） |
| `tests/pet_storybook_animal_integration_qa.py` | 15810 | `20927e14d795a421f721205f0a28016c96e4bbe851d0ed1ed6d56c52868959e6` | 差分限定 Playwright + 匿名実 IndexedDB 自己QA |

## 2. Self-QA & Representative Regression Results
- `python3 tests/pet_storybook_animal_integration_qa.py`: **PASS**
  - `T1_version_sw_and_db_invariants`: `PASS (sw_files=347, db={'name': 'householdAssetManagerDB_v2', 'version': 2, 'stores': 11})`
  - `T2_animal_storybook_front_turn_phases_and_bond30`: `PASS (left->front, read->page->react->idle, bond30=on)`
  - `T3_idb_affection_persistence`: `PASS (80->81)`
  - `T4_cancellations_and_mobile_390`: `PASS`（画面遷移・`visibilitychange`・`app-locked`・競合`snack`・幅390pxオーバーフローなし）
  - `T5_yokai_fallback`: `PASS`（`yokai:baby` は既存 `calm` フォールバック、`.pet-care-storybook` 0件）
  - `T6_reduced_motion`: `PASS`
  - `zero_runtime_errors`: `PASS`
- `python3 tests/pet_snack_animal_integration_qa.py`: **PASS**（既存おやつ統合回帰 7項目 + `zero_runtime_errors`）
- `node tests/pet_care_model_qa.cjs`: **PASS** (`PET CARE MODEL PASS 22`)

## 3. Unverified / Next Steps
- **未実施（別工程）**: 独立技術QA（`PET-STORYBOOK-ANIMAL-INTEGRATION-R1` 候補に対する独立検証）、Cloudflare Pages 実配信（`human-qa-*` push）、実機 Android Human QA、正式 PR / merge / tag / Release。
- **次工程（Cloudflare 実製品候補配信準備）**: 本候補 HEAD を固定し、別ブランチ `qa/pet-storybook-animal-cloudflare-r1` にて `scripts/build_qa_publish.py`・明示 allowlist・匿名 fixture 準備ページを整備する。
