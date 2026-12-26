# PET-SNACK-ANIMAL-INTEGRATION-R1-INDEPENDENT-HANDOFF

- `task_id`: `PET-SNACK-ANIMAL-INTEGRATION-R1`
- `qa_role`: `INDEPENDENT_TECHNICAL_QA`
- `status`: `PASS_TECHNICAL_QA`
- `updated_at`: `2026-12-26T13:50:00Z`
- `target_branch`: `candidate-pet-snack-animal-r1`
- `target_sha`: `ec14321f85e54a9f0fb1ad51f7a8f035d53eea80`
- `target_version`: `v0.2.91-candidate.1` (asset query key `0291c1`)
- `stable_sha`: `ec1bfe960b758fc8a1af8d320fd980b3fca8bf95` (`stable v0.2.90`)
- `evidence_branch`: `qa/pet-snack-animal-integration-r1`
- `producer_handoff_ref`: `docs/qa/PET-SNACK-ANIMAL-INTEGRATION-R1-HANDOFF.md` (`DONE_SELF_QA`, 制作担当自己QA証跡として参照・独立QAと分離)

## 1. 差分8ファイルおよび SHA-256 / bytes 実ファイル照合結果
`git diff --stat ec1bfe960b758fc8a1af8d320fd980b3fca8bf95..ec14321f85e54a9f0fb1ad51f7a8f035d53eea80` で差分8ファイルを確認し、実ファイルの bytes / SHA-256 を再計算して `HANDOFF` 記載値と一致することを確認済み。

| パス | 実測 bytes | 実測 SHA-256 | HANDOFF照合 |
|---|---:|---|---|
| `pet-snack.css` | 6,231 | `9c18647f48acd0054f74b839648baaf9f207cb137fad7368a0e8287dca639c3c` | 一致 |
| `pet-illustration.js` | 3,411 | `639c9fda63ae304068fbf31f54133b6132e3d60efeaee6d36b74f8872ea56ee8` | 一致 |
| `pet-game.js` | 109,224 | `4027c4fb8def5df07e5fd95bb9cdb2859d481076f3c49efd7c7c84d6d3171621` | 一致 |
| `index.html` | 174,463 | `94d9afa162ce6e8c190573b52c34bafa9b4af4298aa00e5e066e73591cd5f551` | 一致 |
| `db.js` | 35,395 | `0e21c9c2843fc4a85148b5a14d58029cdd98a50c225db81d3d033d16a21dd41e` | 一致 |
| `service-worker.js` | 23,990 | `26eb6fe2a457aa3b5f25040876be95dd84463b2931b9864c02a954bc3aa02262` | 一致 |
| `tests/pet_snack_animal_integration_qa.py` | 15,931 | `dac9cf38c78849926e739e7a8e2db684bffb8dc94c33b023eba274c2c3deaadb` | 一致 |
| `docs/qa/PET-SNACK-ANIMAL-INTEGRATION-R1-HANDOFF.md` | 5,745 | `5f1e1f5ed73806e6459a64df431a68eec3f4418bccccc92a59b1f48a28bf5e8c` | 自己QA証跡 |

## 2. R2仕様・統合整合確認（静的監査）
- **R2演出仕様**：`pet-snack.css` にて花形クッキー SVG data URI（`.pet-care-snack`）、咀嚼 `1150ms`（`snack290-chew-hq-frames 1.15s` + `pet-game.js` `snackTimer` `1150ms`）＋喜び `1100ms`（`actionTimer` `2250ms`、`snackPhase='happy'`、`✿` エモート）を確認。
- **対象限定・フォールバック**：`snackSupportedFor(id, pet, stage)` が `id === 'snack' && pet?.type === 'animal' && stage === 'baby'` のみ `true` を返し、他種族・成長後（teen/adult）は既存 `feed` へフォールバック。
- **Lv3 / 報酬 / 保存 / DB仕様**：`ACTIONS` の `snack` は `level: 3`, `type: 'food'`, `gain: 2`（既存 `bondGain` / `bondDailyCap` 規約に従い加算）、`persistInteraction` および `writeCare('feed', p.id)` を維持。`db.js` は `APP_VERSION='0.2.91-candidate.1'` のみ変更で `DB_NAME='householdAssetManagerDB_v2'`, `DB_VERSION=2`, `SCHEMA_VERSION=3` 等は不変。
- **SW / 版付き参照 / 新CSS組込**：`index.html` に `pet-snack.css?v=0291c1`・`v0.2.91-candidate.1`・`?v=0291c1`（`db.js`, `pet-illustration.js`, `pet-game.js`）が組み込まれ、`service-worker.js` は `CACHE='household-asset-manager-v0.2.91-candidate.1'`、`FILES=346` 件（重複0件・実在確認済み、ルート `'./'` のみディレクトリ参照）で整合。

## 3. 独立 Playwright 実行QA（未確認リスク中心・匿名fixture＋実IndexedDB）
- 実行コマンド：`python3 .../scratch/independent_qa_r1.py`（`127.0.0.1` 静的配信 + Chromium + 実 IndexedDB、console error / page error / requestfailed / HTTP 4xx-5xx 各 **0件**）
- テスト項目別結果：
  - `R1_normal_snack_flow`: **PASS**（`animal:baby` Lv3・初期愛情度10で `chew` → `happy` → `idle` 遷移、花形クッキー SVG 表示・`.pet-care-food` 非表示・`✿` エモート表示、愛情度 `10→12`、`db_puts_count=1`）
  - `R2_rapid_snack_clicks`: **PASS**（約120ms内3連打でタイマー破綻・phase残留なく `idle` 収束、愛情度 `10→16`、`daily.used=6`）
  - `R3_snack_feed_brush_conflict`: **PASS**（`snack→feed`、`snack→brush`、`brush→snack` の各割込で旧 `snackTimer` の再発火・phase残留なし）
  - `R4_wakeup_queue_and_cancel`: **PASS**（専用コンテキスト `short` 睡眠モードで検証：睡眠中 `snack` キュー後の画面遷移で起床キュー取消・愛情度 `80` 維持・IDB書込0件、起床完了時は `chew→happy→idle` 実行・愛情度 `80→81`）
  - `R5_visibility_hidden_restore`: **PASS**（`chew` 中の `document.hidden=true` で即時クリーンアップ、復帰後も再開・追加IDB書込0件）
  - `R6_R7_furn_nav_and_home_visitor`: **PASS**（`#furnEdit` 家具移動モード中の `snack` ブロック、`bowl` 接近中の画面遷移で中断・愛情度 `80` 維持・IDB書込0件、`pet→home→pet` 遷移時の `#petVisitor` 内 `.pet-care-snack` 非表示および復帰後残留なし）
  - `R8a_disable_during_snack`: **PASS**（`setEnabled(false)` 後に追加 `snack` 書込・phase残留なし）
  - `R8b_growth_during_snack`: **PASS**（`#petGrowthAdvance` で `baby→teen` 成長時に `snackPhase` 即時解除、2400ms後も遅延 `happy` なし）
  - `R8c_data_restore_during_snack`: **PASS**（`replaceStoredData` 実行後に旧 `snack` による上書き保存0件）
  - `R8d_lock_during_snack`: **PASS**（`body.app-locked` 付与で即時解除、2400ms後も再開・追加書込0件）
  - `R9_fallback_and_lv3_gate`: **PASS**（`yokai:baby`・`animal:teen` の既存 `feed` フォールバック、Lv2時 `snack` ボタン `disabled=true`）

## 4. 代表回帰テスト結果
- `node tests/pet_care_model_qa.cjs` → **PET CARE MODEL PASS 22**
- `node tests/sleep_controller_qa.cjs` → **STATE QA PASS 30**
- `node tests/sleep_integration_qa.cjs` → **INTEGRATION DOM/DB MOCK PASS 149**

## 5. 未確認項目
- 実機 Android / 本人目視による外観・操作感確認（司令塔の別工程で配信判断）。
- `tests/ocr_release_qa.py` 等の固定バージョン `0.2.90` 参照テスト（本ブランチでは既存テストの期待値変更禁止方針に従い未変更・未実行）。

## 6. 採否案
- **採用推奨（独立技術QA合格 / Request Review維持）**：差分8ファイル・SHA-256/bytes・R2仕様・SW/CSS/DB整合・未確認リスク（連打/競合/起床キュー取消/非表示復帰/家具移動/画面遷移/無効化/成長/データ復元/ロック）および代表回帰がすべて合格。候補本体・`main`・tag・Release・PR・Pages・Notion・実データは無変更。
