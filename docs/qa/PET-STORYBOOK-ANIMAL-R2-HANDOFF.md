# PET-STORYBOOK-ANIMAL-R2-HANDOFF

- `task_id`: `PET-STORYBOOK-ANIMAL-R2`
- `status`: `DONE_SELF_QA`
- `updated_at`: `2026-12-27 10:49:00 JST`
- `base_r1_sha`: `632a4fbe76b4bf738d20e3ac27ab54cc6775e633` (`prototype-pet-storybook-animal-r1`)
- `base_main_sha`: `edac0c551c68fc41b38678d7edef2ba375afc753` (`v0.2.91`, rollback `v0.2.90` `ec1bfe960b758fc8a1af8d320fd980b3fca8bf95`)
- `branch`: `prototype-pet-storybook-animal-r2`
- `scope`: R1正面の目視合格・他方向未採用を受け、既存ごはん/おやつと同じ正面転換処理（`caringBaby` の `front` 転換）へ統一し、正面時のみ絵本を表示する R2 独立試作。R1四方向試作（`prototype/pet-storybook-animal-r1/` および `prototype-pet-storybook-animal-r1` ブランチ）・本体・`main`・tag・Release・Pages・実データ・Notion無変更。

## Implementation Summary
- `prototype/pet-storybook-animal-r2/index.html`:
  - `storybook` 開始時（`triggerAction`）に `front`/`left`/`back`/`right` いずれから開始しても、絵本表示前に `direction = 'front'` へ切り替えて描画（追加の転換アニメなし、既存 `pet-game.js` `caringBaby` と同一順序）。
  - `.pet-care-storybook` は `.pet-art-front` 配下のみに描画・表示し、`left`/`back`/`right` では非表示（DOM上も側面/背面に本要素を持たない）。
  - R1正面の素材・CSS・読書表現・`1150 + 1100 + 950 = 3200ms`（短縮モード `0.2x = 640ms`）を維持し、全身再生成なし。
  - 途中方向転換（`[data-dir]`）・`idle`/他操作・`visibilitychange`（`hidden` で一時停止、`visible` で復帰完走）・`sleep` からの起床遷移・`yokai:baby` フォールバック（`calm`）を実装。
- `prototype/pet-storybook-animal-r2/build_human_qa_standalone.py`:
  - 全参照素材をインライン埋め込みした R2 専用単体HTML（`artifacts/pet-storybook-animal-r2-human-qa.html`）を生成。
- `prototype/pet-storybook-animal-r2/qa_storybook_r2.py`:
  - 差分限定 Playwright 自己QAスクリプト。

## Self-QA Results (`python3 prototype/pet-storybook-animal-r2/qa_storybook_r2.py`)
- `T0_protected_identity`: `PASS (12 files identical to edac0c55; R1 untouched)`
- `T1_4dir_front_turn_and_timing`: `PASS (normal=3.25s, fast 4-dir front-turn verified)`
- `T2_old_calm_vs_storybook_diff`: `PASS (diff_px=9308)`
- `T3_mid_dir_cancel_no_book_side_back`: `PASS`（途中方向転換で即キャンセル、側面/背面に本残留なし）
- `T4_rapid_and_snack_preserved`: `PASS`（5連打・`snack`/`feed`/`rest`/`idle` 割り込み・既存おやつ維持）
- `T5_sleep_wake_and_cancel`: `PASS`（睡眠→絵本で起床後正面読書、起床中方向転換キャンセルで本残留なし）
- `T6_home_view_and_visibility`: `PASS`（ホーム表示、非表示一時停止→復帰完走）
- `T7_yokai_fallback`: `PASS`（`yokai:baby` は `calm` へフォールバック、本非表示）
- `T8_reduced_motion`: `PASS`（`prefers-reduced-motion: reduce` でアニメ停止）
- `T9_standalone_file_uri`: `PASS`（`file://` 起動で外部通信なし・左開始→正面転換完走）
- `zero_runtime_errors`: `PASS`（console/page/HTTP>=400 エラー 0件）

## File Inventory (Git Branch `prototype-pet-storybook-animal-r2`)
| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `prototype/pet-storybook-animal-r2/index.html` | 35846 | `a82911a75957339511e721afe975c64ef5f075aff902186024b26220d2b7ddbf` |
| `prototype/pet-storybook-animal-r2/build_human_qa_standalone.py` | 3877 | `224c909ba54d68641dbbe5675aaf2e7d7300c2c334b8e300f1d281f8a77041b3` |
| `prototype/pet-storybook-animal-r2/qa_storybook_r2.py` | 18814 | `abb8892a376b4efdc930f0df1e936c51e1caeb8be1ab7b4ddc4a36fa0d95f734` |
| `prototype/pet-storybook-animal-r2/qa_report.json` | 5273 | `ca95cc5c9662a8e908c06e30c219d37a88f9e5d2ff5ad0be8515af30cdf3222a` |

## Evidence PNGs (`prototype/pet-storybook-animal-r2/evidence/`)
- `01_idle_front_bond30.png`: 37761 bytes, `fcaf9e4dd63b42ed072d3cf3c3aaa79db9ded650207a9da296ec1613cf43584d`
- `02_old_calm_rest.png`: 37656 bytes, `c522e591e4f47c8bf75f379500c8a71dc3c548324bfa73438b9ab2b1d3d2ff0f`
- `03_storybook_front_read.png`: 37105 bytes, `556b47cd1924fb7d7aa228085eb433d85512f13aa07204206a7261eefde7309b`
- `04_storybook_front_page.png`: 37070 bytes, `273403e13ddba8c7deb600983dbf7c246bc456e8169be991662e677dcc5cd98b`
- `05_storybook_front_react.png`: 37715 bytes, `a3447167b79bc31dd5022ebc9f727a50fdf20dda37151da7774dd10b4e4ee49e`
- `06_start_left_turned_front_read.png`: 37429 bytes, `c9f1c0b67610ebc777d60082fa318ca2c5d8502906bd732e8fc369e9400f8ae3`
- `07_start_back_turned_front_read.png`: 37429 bytes, `c9f1c0b67610ebc777d60082fa318ca2c5d8502906bd732e8fc369e9400f8ae3`
- `08_start_right_turned_front_read.png`: 37429 bytes, `c9f1c0b67610ebc777d60082fa318ca2c5d8502906bd732e8fc369e9400f8ae3`
- `09_mid_dir_cancel_left_idle.png`: 37975 bytes, `c57df9bc206fc1b3c8a1e8405769c27abaf65c47bba4ca9bb2a2a807a59bfedf`
- `10_snack_preserved.png`: 36932 bytes, `c02a4923a97b0a56fc10e35e8239d251f6803246edfb88742fc939b78065680f`
- `11_home_view_storybook.png`: 20494 bytes, `45ab366a483355dea4806e1e64428933311c02cc6b1661e92aaff11b084e0890`
- `12_reduced_motion_read.png`: 37526 bytes, `2afb0711fb96bdd6606449f93e59e04d1d4503aef29d90151352fdeeeddc5d5e`
- `13_yokai_fallback_calm.png`: 33022 bytes, `b9634f175fa5b371d0238077126cc6d6db65a84ff24636a4577aeb52b7e6e4ab`

## Google Drive Deliverables (`kmndouasaki@gmail.com`, folder `1FUzNujRDlCKGxImSops0f08ikKs_ol_x`)
- `pet-storybook-animal-r2-human-qa.html`
  - Drive ID: `11FTlFmmKmjrDtZJtO21vp_IMgp8HLwCv`
  - Link: https://drive.google.com/file/d/11FTlFmmKmjrDtZJtO21vp_IMgp8HLwCv/view
  - Bytes: `23168553`
  - SHA-256: `acb2a898c5f50fb3df67b119ad6dba79a8a395c23a47f086b37f2ff267cc6189`
- `pet-storybook-animal-r2-qa-evidence.zip`
  - Drive ID: `1FpBEH6MuUgzrxNd2ecSinH-09AbHNtaN`
  - Link: https://drive.google.com/file/d/1FpBEH6MuUgzrxNd2ecSinH-09AbHNtaN/view
  - Bytes: `468817`
  - SHA-256: `800df9f0502ca8717e2df3408c501679443c93689ce7e38cc08521c546083897`

## Standalone Build Reproducibility
- Command: `python3 prototype/pet-storybook-animal-r2/build_human_qa_standalone.py <out.html>`
- Expected output: `23168553` bytes, SHA-256 `acb2a898c5f50fb3df67b119ad6dba79a8a395c23a47f086b37f2ff267cc6189`

## Unverified / Remaining
- 実Android端末での Human QA（単体HTMLでの視覚・操作確認）。
- 本番 `pet-game.js` / `index.html` への統合実装（別工程、本試作では対象外）。

## Human QA Points
1. 左・後ろ・右を向いた状態で「絵本」を押したとき、本が出る前に自然なタイミングで正面へ向き直り、正面のみ本が表示されること。
2. 読書中に左・後ろ・右ボタンを押したとき、即キャンセルされて本が側面/背面に残らないこと。
3. 睡眠状態から「絵本」を押したとき、起床後に正面を向いて読書が始まり、通常姿へ戻ること。
4. 30日リボンや既存おやつ（花形クッキー）の見え方が崩れていないこと。
