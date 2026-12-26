# PET-SNACK-ANIMAL-R2-HANDOFF

- `task_id`: `PET-SNACK-ANIMAL-R2`
- `status`: `DONE_SELF_QA`
- `updated_at`: `2026-12-26 21:11:58 JST`
- `base_sha`: `cb295256c9a7fcde9a1cd8aacb1882a6910d2b40` (`prototype-pet-snack-animal-r1`)
- `branch`: `prototype-pet-snack-animal-r2`
- `scope`: R1完了成果からの局所修正のみ（起床遷移中キャンセル・方向切替・待機復帰・非表示復帰境界、`prefers-reduced-motion` 時おやつアニメ停止・小物消失、Human QA用単体HTMLビルドスクリプト追加とローカル `file://` 動作確認）。既存R1ブランチ・`main`・candidate・tag・Release・Pages・実データ・Notion・既存素材・花形クッキー暫定意匠は無変更。

## 1. 実Playwright再現と局所修正内容
- **再現確認（修正前 `cb295256`）**:
  - `睡眠 → おやつ → 起床中(150ms)に方向変更`: `sleepState: "wake"`, `mood: "idle"`, `direction: "left"` のまま残留。
  - `睡眠 → おやつ → 起床中(150ms)に待機へ戻す (#btnIdle)`: `sleepState: "wake"`, `mood: "idle"` のまま残留。
- **局所修正（[index.html](file:///home/antigravity/omuricezombie/household-asset-manager/prototype/pet-snack-animal-r1/index.html)）**:
  1. `returnToIdle(reason)`: `state.sequence++` と `state.sleepState = ''` を追加。
  2. `[data-dir]` クリックハンドラ: `state.sequence++` と `state.sleepState === 'wake'` 時の `state.sleepState = ''` および発話復帰を追加。
  3. `visibilitychange`（`hidden → visible`）: `(state.mood !== 'idle' || state.sleepState === 'wake') && !state.frozen` で `returnToIdle('visibility-resume-idle')` を実行し、`wake` 状態での非表示復帰固着を防止。
  4. `@media (prefers-reduced-motion: reduce)`: おやつ咀嚼・喜び中の `.pet-illustration`（`pet-art-nibble` / `snack290-happy-hop`）に `animation: none !important; transform: none !important` を追加し、咀嚼中の `> .pet-art-image:first-child` も `animation: none !important; background-position-x: 50% !important` で停止、`.pet-care-snack` は `opacity: 0 !important` で非表示。

## 2. 対象範囲限定 Playwright QA 結果（`python3 prototype/pet-snack-animal-r1/qa_snack_r2.py`）
- `R2_1_wake_cancel_dir`: **PASS**（睡眠→おやつ→起床中方向変更で `sleepState == ""` / `mood == "idle"`、900ms後も固着なし）
- `R2_2_wake_cancel_idle`: **PASS**（睡眠→おやつ→起床中待機戻しで `sleepState == ""` / `mood == "idle"`、900ms後も固着なし）
- `R2_3_wake_cancel_visibility`: **PASS**（睡眠→おやつ→起床中 `visibilitychange` hidden→visible で `sleepState == ""` / `mood == "idle"`）
- `R2_4_normal_sleep_snack_regression`: **PASS**（通常の睡眠→おやつ→完了→待機復帰が正常動作）
- `R2_5_reduced_motion`: **PASS**（`prefers-reduced-motion: reduce` で `.pet-illustration` / `.pet-art-image` / `.pet-care-snack` / `.pet-art-emote` の `animationName === "none"`、小物 `opacity === "0"`）
- `zero_runtime_errors`: **PASS**（console/page error 0件）

## 3. Human QA用単体HTMLビルドスクリプト & ローカル `file://` 検証
- ビルドスクリプト: `prototype/pet-snack-animal-r1/build_human_qa_standalone.py`
- 生成手順:
  ```bash
  python3 prototype/pet-snack-animal-r1/build_human_qa_standalone.py
  ```
  - 出力先（`.gitignore` 対象のためGitHub未コミット）: `artifacts/pet-snack-animal-r2-human-qa.html`
  - 実測: **`23,158,269 B`** / SHA-256 **`c0fb3971bf3ee8b3223b47e4d21a3edf56f930d8a0d3c61d0b0c2e123b3e16bd`**
- ローカル `file://` ブラウザ検証（Playwright Chromium）:
  - `file:///home/antigravity/omuricezombie/household-asset-manager/artifacts/pet-snack-animal-r2-human-qa.html` を直接ロードし、`non_data_requests` が HTML 本体の `file://` 1件のみ（外部参照・相対未解決0件）、`errors: []`、`animal` おやつ一連・`sleep→snack→wake-cancel`・`yokai` フォールバックのすべてが **PASS**。

## 4. R2変更・追加ファイル一覧（SHA-256 / bytes）
| パス | bytes | SHA-256 |
|---|---:|---|
| `prototype/pet-snack-animal-r1/index.html` | 31,842 | `93e7bddd79de064c72d137c1947a62bda475712f790e3d9dab1cb8b904de305b` |
| `prototype/pet-snack-animal-r1/qa_snack_r2.py` | 7,741 | `08076f2e44ec4d5aeaf67359b8ff0ee4c143f9dfc87818608ceb2eaaa2dc00bd` |
| `prototype/pet-snack-animal-r1/qa_r2_report.json` | 349 | `d1046288caa820b1079b0adc25293bd1947ae1eac06c135320c891ff5bd4b3f5` |
| `prototype/pet-snack-animal-r1/build_human_qa_standalone.py` | 4,507 | `0e73c5073d45e4c85aefd86b26adaf60422c2a7909bec532e1d2ceed7611acd2` |

## 5. 残件（別工程）
- 花形クッキー暫定意匠の採否および本体候補への統合判断（別工程）。
