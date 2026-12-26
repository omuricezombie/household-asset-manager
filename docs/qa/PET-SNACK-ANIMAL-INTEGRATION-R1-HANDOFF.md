# PET-SNACK-ANIMAL-INTEGRATION-R1-HANDOFF

- `task_id`: `PET-SNACK-ANIMAL-INTEGRATION-R1`
- `status`: `DONE_SELF_QA`
- `updated_at`: `2026-12-26 22:16:20 JST`
- `base_sha`: `ec1bfe960b758fc8a1af8d320fd980b3fca8bf95` (`stable v0.2.90`)
- `source_prototype`: `prototype-pet-snack-animal-r2` (`97d7078eafae22e89daba560226a375658a798c0`, `docs/qa/PET-SNACK-ANIMAL-R2-HANDOFF.md`)
- `branch`: `candidate-pet-snack-animal-r1`
- `target_version`: `v0.2.91-candidate.1` (asset query key `0291c1`)
- `ci_status`: `NOT_CONFIGURED_FOR_BRANCH` (`.github/workflows/pet-care-r12-qa.yml` は `release-*` / `candidate-bond30-phase1-r1` / `main` のみトリガ。ローカル実ブラウザ + 回帰テストは実行済み)

## 1. 変更ファイル一覧（本体統合＋新規QA）
| パス | 変更内容 | bytes | SHA-256 |
|---|---|---:|---|
| `pet-snack.css` | 新規追加：R2確定の `animal:baby` おやつレイヤー（花形クッキーSVG data URI・咀嚼1150ms＋喜び1100ms・`prefers-reduced-motion`・睡眠/空腹/図鑑非表示） | 6,231 | `9c18647f48acd0054f74b839648baaf9f207cb137fad7368a0e8287dca639c3c` |
| `pet-illustration.js` | `PetIllustration.draw()` に `<span class="pet-care-snack" aria-hidden="true"></span>` を追加（通常時 `display:none`） | 3,411 | `639c9fda63ae304068fbf31f54133b6132e3d60efeaee6d36b74f8872ea56ee8` |
| `pet-game.js` | `snackPhase` / `snackTimer` / `clearSnackPhase` / `snackSupportedFor` 追加。`interact()` で `animal:baby` のみ `visualAction='snack'` + `chew(1150ms)→happy(1100ms)→idle(2250ms)` 接続（他種族/成長は既存 `feed` へフォールバック）。`onScreen`/`visibilitychange`/`app-locked`/`replaceStoredData`/`setEnabled(false)`/成長/リセット等でタイマー・状態クリーンアップ | 109,224 | `4027c4fb8def5df07e5fd95bb9cdb2859d481076f3c49efd7c7c84d6d3171621` |
| `index.html` | `pet-snack.css?v=0291c1` 読込、版表記 `v0.2.91-candidate.1`、`db.js`/`pet-illustration.js`/`pet-game.js` クエリキー `?v=0291c1` 更新 | 174,463 | `94d9afa162ce6e8c190573b52c34bafa9b4af4298aa00e5e066e73591cd5f551` |
| `db.js` | `APP_VERSION='0.2.91-candidate.1'` のみ変更（`DB_NAME='householdAssetManagerDB_v2'`, `DB_VERSION=2`, `SCHEMA_VERSION=3`, 11 stores, `backupFormatVersion=1` 無変更） | 35,395 | `0e21c9c2843fc4a85148b5a14d58029cdd98a50c225db81d3d033d16a21dd41e` |
| `service-worker.js` | `CACHE='household-asset-manager-v0.2.91-candidate.1'`、`FILES`（346件重複なし・全実在）に `./pet-snack.css?v=0291c1` 追加と `?v=0291c1` 同期 | 23,990 | `26eb6fe2a457aa3b5f25040876be95dd84463b2931b9864c02a954bc3aa02262` |
| `tests/pet_snack_animal_integration_qa.py` | 新規追加：対象限定 Playwright + 実 IndexedDB QA | 15,931 | `dac9cf38c78849926e739e7a8e2db684bffb8dc94c33b023eba274c2c3deaadb` |

## 2. 実行コマンドと実ブラウザ / 回帰QA結果
- `python3 tests/pet_snack_animal_integration_qa.py` → **全8項目 PASS**（console error / page error / HTTP 4xx-5xx 各0件、`artifacts/pet_snack_integration_qa.json`）:
  - `T1_version_and_db_invariants`: **PASS**（`APP_VERSION='0.2.91-candidate.1'`, `DB_NAME='householdAssetManagerDB_v2'`, `dbVersion=2`, `schemaVersion=3`, SW `FILES=346` 全実在・重複なし）
  - `T2_animal_snack_vs_feed_and_bond30`: **PASS**（`animal:baby` Lv3 おやつで `data-action="snack"`, `data-snack-phase="chew"→"happy"→idle`、`.pet-care-snack` 表示/非表示、`.pet-art-emote` 表示、30日リボン `.bond30-layer` 維持、通常 `feed` との明確な差異を確認）
  - `T3_idb_affection_persistence`: **PASS**（匿名 IndexedDB で既存食事 `bondGain` 規約どおり愛情度加算 `80→81`・リロード永続一致・二重加算なし）
  - `T4_cleanup_nav_and_lock`: **PASS**（おやつ中の画面遷移 `pet→home→pet` および `body.app-locked` でタイマー・`data-action`・`data-snack-phase` 残留なし）
  - `T5_mobile_390_no_overflow`: **PASS**（`390×844` で横溢れなし）
  - `T6_yokai_fallback`: **PASS**（`yokai:baby` Lv3 おやつで `data-action=""`・`.pet-care-food` 表示の既存 `feed` フォールバック）
  - `T7_reduced_motion`: **PASS**（`prefers-reduced-motion: reduce` でおやつアニメ停止・`.pet-care-snack` `opacity: 0`）
- 既存関連回帰テスト:
  - `node tests/pet_care_model_qa.cjs` → **PET CARE MODEL PASS 22**
  - `node tests/sleep_controller_qa.cjs` → **STATE QA PASS 30**
  - `node tests/sleep_integration_qa.cjs` → **INTEGRATION DOM/DB MOCK PASS 149**

## 3. 保護確認
- 無変更：`main`、tag、`v0.2.90` Release、Pages、既存 `prototype-pet-snack-animal-r1` / `prototype-pet-snack-animal-r2`、既存画像/SVG原画、`DB_NAME`/`DB_VERSION`/`SCHEMA_VERSION`/11 stores、Notion、実データ。絵本は未着手。
- `interact` 経路・`persistInteraction`・`writeCare('feed', p.id)`・報酬/成長/解放/満腹仕様・花形クッキー暫定意匠はそのまま維持。

## 4. 未確認・本人限定QA向け配信資産（本体一式）
- **未確認**：
  - 独立QAセッションによる検証、実機 Android / 本人目視（Home `#petVisitor` / 部屋 / 家具移動との実機確認）。
  - 既存 `tests/ocr_release_qa.py` 等の固定バージョン `0.2.90` アサーション（本ブランチでは既存テストを無闇に書き換えていない）。
- **本人限定QA向け配信資産（単体HTMLではなく本体一式）**：
  - GitHub ブランチ `candidate-pet-snack-animal-r1` の全 `FILES`（346エントリ＋`service-worker.js`）一式を既存保全方式（静的配信 / candidate プレビュー）で配信可能。主要変更ファイルの bytes / SHA-256 は上記表のとおり。
