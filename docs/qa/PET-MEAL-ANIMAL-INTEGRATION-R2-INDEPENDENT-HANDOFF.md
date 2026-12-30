# PET-MEAL-ANIMAL-INTEGRATION-R2-INDEPENDENT — 独立技術QA HANDOFF

- **Task ID**: `PET-MEAL-ANIMAL-INTEGRATION-R2-INDEPENDENT`
- **判定 (Terminal Result)**: **FAIL**（1件のCSS詳細度不具合を検出。製品コードは無修正で停止）
- **採否案**: **差し戻し（HOLD / REJECT `v0.2.95-candidate.1`）** — `pet-meal.css` の `@media (prefers-reduced-motion: reduce)` 詳細度不足により、`snack` `happy` フェーズでアニメーションが停止しない不具合を修正後に再検証を推奨。

## 1. 対象・保護リファレンス・QA証跡位置
| 項目 | 値 |
|---|---|
| 対象リポジトリ | `omuricezombie/household-asset-manager` |
| 対象候補ブランチ / タグ | `candidate-pet-meal-animal-r2` / `v0.2.95-candidate.1` |
| 候補固定コード SHA | `ac928f5586e814742012769c16724040698db68c` |
| 候補ブランチ HEAD（HANDOFFのみ+1） | `ed9b06f7bfe4f4c99efe6a65eb7cab5524d816ee` |
| 保護 `main` / `v0.2.94` | `a72284ed4f357b1514f773449c99c68805b14a8c`（無変更） |
| 保護 `rollback` / `v0.2.93` | `b8bedbdccebd61bdb5ebede3a9b76be6d378755a`（無変更） |
| 独立QA専用ブランチ | `qa/pet-meal-animal-integration-r2-independent` |
| 独立QAテスト・CI実行 HEAD | `3acbe8e6091e161eb2cd40e39b7c7d366159b40d` |
| 独立QAスクリプト | `tests/pet_meal_independent_qa.py` |
| 独立QAワークフロー | `.github/workflows/pet-meal-independent-qa.yml` |
| GitHub Actions Run / Job | `52764360330` / `163312872973` (`conclusion: failure` — Step 5 テスト失敗終了 / Step 6 `pet-meal-independent-qa` artifact アップロード成功) |
| Run URL | https://github.com/omuricezombie/household-asset-manager/actions/runs/52764360330 |

## 2. 独立実行QA 結果サマリ（ローカル実Chromium & CI同一コード）
実行コマンド: `python3 tests/pet_meal_independent_qa.py`（ビューポート `390x844`、匿名fixture・実IndexedDB・実Service Worker使用）

### ① 3食種全bite・SVG/mask・残留・口元幾何・食後反応・方向変更・省モーション (`M1_3meals_bites_redraw_dirs_rm`: **FAIL**)
- **PASS項目**:
  - `feed`（肉）: 3 bites (`#petMealBiteMask .pet-meal-holes` 1→2→3)、最終biteで肉非表示・骨表示、`happy` で `mealDisplay=none` / `mealEmpty=true`、食後 `✦` 表示、`idle` で完全消去。
  - `snack`（クッキー）: 2 bites (1→2)、最終biteでシェイプ非表示、`happy` で `✿` 表示と `snack290-happy-face` / `snack290-happy-hop`、`idle` で完全消去。
  - `fruit`（リンゴ）: 3 bites (1→2→3)、最終biteでシェイプ非表示、`happy` で `✦` 表示、`idle` で完全消去。
  - `render()` 再描画保持: 3食種とも `bite-1` 中の `window.HAM.PetGame.render()` 呼び出しで `.pet-care-meal` SVG と穴マスク（`holesCount=1`）が保持されることを確認。
  - 実方向変更: `left` / `back` / `right` の各向きから食事開始時に `front` へ向き直り、`.pet-care-meal` CSS `30x30` が表示されることを確認。
  - 通常モーション & `feed` 省モーション（`reduced_motion="reduce"`）: `feed` `happy` で `emoteAnim=none`, `artAnim=none`, `imgAnim=none`、`snack` `offer` で `svgAnim=none` を確認。
- **FAIL項目（製品不具合）**:
  - **エラー**: `RM_SNACK_HAPPY_NOT_NONE: emoteAnim=none artAnim=snack290-happy-hop imgAnim=snack290-happy-face`
  - **原因**: `pet-meal.css` L79-86 のルール（`[data-action="snack"][data-meal-phase="happy"] ... animation: ... !important;`、詳細度 0,8,0 / 0,12,0）が、L106-111 `@media (prefers-reduced-motion: reduce)` のルール（`[data-meal-phase] ... animation: none !important;`、詳細度 0,7,0 / 0,11,0）より詳細度が高いため、`prefers-reduced-motion: reduce` 環境でも `snack` の `happy` フェーズで `snack290-happy-hop` および `snack290-happy-face` が動作し続ける。

### ② `bite` / `happy` 中の中断・競合・`mealSleepOwner`・起床キュー (`M2_interrupts_and_sleep_queue`: **PASS**)
- `feed` の `bite` 中（800ms時点）および `happy` 中（1600ms時点）それぞれに対して以下を実施し、残留タイマー・DOM残留・余分なDB保存がないことを確認:
  - ホーム遷移 (`[data-nav="home"]` → `#petNav` 復帰): `mealPhase=""`, `mealEmpty=true`, `dbPutCount=0`
  - 画面非表示・復帰（`document.hidden` + `visibilitychange` **模擬**）: 即時 `mealPhase=""`, `mealEmpty=true`, 復帰後 `dbPutCount=0`
  - ロック (`body.app-locked` 付与): 即時 `mealPhase=""`, `mealEmpty=true`, `dbPutCount=0`
  - 育成無効 (`PetGame.setEnabled(false)`): 余分な保存なし（設定保存1件以内）
  - 成長 (`#petGrowthAdvance`): `growth="teen"`, `mealPhase=""`, `mealEmpty=true`
  - データ置換 (`PetGame.replaceStoredData(...)`): `dbPutCount=0`
- 連打競合（`feed` → `snack` → `fruit` 40ms間隔）: 完了後に `mealPhase=""`, `mealEmpty=true` でクリーン終了。
- 睡眠起床キュー・取消（`sleep-controller.js` をルート差し替えした **`short` 睡眠モード実タイマー**）:
  - `drowsy`/`sleep` 中に `fruit` クリック → 100ms後にホーム遷移すると起床キューが取り消され `dbPutCount=0`。
  - 再度 `drowsy`/`sleep` 中に `fruit` クリック → 起床完了後に `offer` へ遷移し、完食後に `mealPhase=""` へ復帰。

### ③ 同一origin `v0.2.94` → `v0.2.95-candidate.1` → オフライン → `v0.2.94` ロールバック (`M3_v0294_upgrade_offline_rollback`: **PASS**)
- 同一ローカルorigin上で `v0.2.94` (`a72284ed...`) を起動・匿名家計/ペットデータ投入・SW有効化。
- `v0.2.95-candidate.1` へ切替・SW更新・リロード後、キャッシュ `household-asset-manager-v0.2.95-candidate.1` に **349件** 登録を確認。
- **オフライン (`set_offline(True)`)** でリロード・ペット画面遷移・`feed` 実行後、IndexedDB に `txCount=40`, `affection=52`, `careFeedAt`（非null）が永続化されることを確認。
- `v0.2.94` へロールバック後、同一origin IndexedDB の `txCount=40`, `affection=52` が維持されることを確認。

### ④ フォールバック・30日アクセサリ (`M4_fallbacks_and_feast`: **PASS**)
- `animal:baby` の `feast`、および `animal:teen`, `animal:adult`, `yokai:baby`, `dino:baby` の `feed` で `.pet-care-meal` が生成されない（`mealPhase=""`, `mealAnyCount=0`）ことを確認。
- `animal:baby` の `bond30="on"` 状態で `.bond30-layer` が `visibility: visible` であることを確認（M1内）。

## 3. 未確認・テスト条件の区別
- **実OSバックグラウンド化**: ブラウザ内 `document.hidden` / `visibilitychange` 模擬のみ確認。実OS（Android/iOS PWA）のバックグラウンド遷移は未確認（実機Human QA範囲）。
- **実時間 `normal` 睡眠モード**: `sleep-controller.js` を `short` モードへ差し替えた実タイマーで検証。長時間 `normal` モードは未確認。
- **視覚的自然さ・口元位置の主観評価**: DOM/CSS値（30x30・穴マスク・向き直り）は自動検証済みだが、目視自然さはHuman QA範囲。
- **CI生ログ取得**: 実行VMの外部通信制限により `gh run view --log-failed` (`results-receiver.actions.githubusercontent.com`) は接続不可。CI Run `52764360330` のステータス/ジョブ/Artifactアップロード成功メタデータと、同一コミット `3acbe8e6091e161eb2cd40e39b7c7d366159b40d` のローカル実行JSON結果で照合済み。

## 4. 再現手順
```bash
git fetch origin qa/pet-meal-animal-integration-r2-independent
git checkout qa/pet-meal-animal-integration-r2-independent
python3 tests/pet_meal_independent_qa.py
```
`prefers-reduced-motion: reduce` 下で `snack` をクリックし、`data-meal-phase="happy"` 時に `.pet-illustration` の `getComputedStyle(...).animationName` が `snack290-happy-hop`、`.pet-art-image:first-child` が `snack290-happy-face` になることで再現する。

## 5. 保護確認
- 製品コード、`main`、`candidate-pet-meal-animal-r2`、`rollback`、tag/Release、配信ブランチ、`qa/ai-completion-notify-r1`、Notion、実データはいずれも未変更。
