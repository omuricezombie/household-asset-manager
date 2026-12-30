# PET-MEAL-ANIMAL-BABY-R2-INDEPENDENT-HANDOFF

- `task_id`: `PET-MEAL-ANIMAL-BABY-R2-INDEPENDENT`
- `qa_role`: `INDEPENDENT_TECHNICAL_QA`
- `status`: `PASS`
- `terminal`: `QA_READY`
- `updated_at`: `2026-12-30T07:41:45Z`
- `target_branch`: `qa/pet-meal-compare-r2`
- `target_sha`: `2a104ac9b679eb5504d94fcbfe830a16df4b4a39`
- `target_file`: `qa/pet-meal-compare-r2.html`
- `producer_ci_runs`:
  - `52675086587` (`Meal comparison R2 browser QA`, head `2a104ac9b679eb5504d94fcbfe830a16df4b4a39`, `success`)
  - `52691289691` (`Meal R2 visual sampling`, head `90b2b1d31ff8dd5d93718ef99bd29d2138814a2c`, `success`)
- `stable_main_sha`: `a72284ed4f357b1514f773449c99c68805b14a8c`
- `evidence_branch`: `qa/pet-meal-animal-baby-r2-independent`

## 1. 原本照合・埋込公式素材・既存CI照合
- **原本 `qa/pet-meal-compare-r2.html`**：`2,053,615` bytes / SHA-256 `6763b818a0a892977aa9cadb20bc22e8c6a3d6af03db7deaa5ffae12ef2bdb9b`（一致）。
- **埋込公式素材3点（`main` `a72284ed` とバイト・SHA-256 完全一致）**：
  - `assets/hq-baby/animal-base.webp`: `895,812` bytes / `517fe333a3e10cff0d43536774a9b26d29482ad925eaf2a6965fdec2506cb20f`
  - `assets/hq-baby/animal-food.webp`: `267,780` bytes / `92d25d912654b14d47d1727d10991a5a8367d41ea1b44f268973ee7b212a03d3`
  - `assets/hq-baby/animal-face.webp`: `370,356` bytes / `b8038068d0d6d6205d300452c05c9e5743a150e2a796852eeadbfc2d86064ef6`
- **SVG・既存動作整合**：`meal`（骨付き肉）、`snack`（`pet-snack.css` と同一花形クッキー + `snack290-happy-face/hop/emote-pop`）、`fruit`（`qa/pet-fruit-r1.html` と同一リンゴ）を使用。
- **既存CI**：`52675086587` (`success`) および `52691289691` (`success`) を確認。

## 2. 独立 Playwright 評価結果（`qa/pet-meal-compare-r2.html`）
- **実行環境**：`http://localhost:<port>/qa/pet-meal-compare-r2.html`、Chromium `390x844`、console/pageerror 各 **0件**。
- **3食種の段階的咀嚼・残留なし・食後反応（改善版 `mode='new'`）**：**PASS**
  - `meal`（ごはん）：`offer preview`(700ms) → `chew eating` 3口（400+400+360ms、`#holes` 1→2→3、3口目で肉部 `paths[1..2]` 非表示・骨のみ残存） → `happy`(950ms, `✦`) → `待機`（`prop.innerHTML=''`, `bite='0'`, 残留なし）。
  - `snack`（おやつ）：`offer preview`(700ms) → `chew eating` 2口（400+360ms、`#holes` 1→2、2口目で `#foodShape` `hidden`） → `happy`(1050ms, `✿`) → `待機`（残留なし）。
  - `fruit`（くだもの）：`offer preview`(700ms) → `chew eating` 3口（400+400+360ms、`#holes` 1→2→3、3口目で `#foodShape` `hidden`） → `happy`(950ms, `✦`) → `待機`（残留なし）。
- **4方向→正面転換（`dir=0..3`）**：**PASS**（全4方向から開始時に即座に `dir=0` 正面へ転換）。
- **連打 / `#stop` 中止 / `#mode` 切替**：**PASS**（`meal→snack→fruit` 連続押下、`#stop` 押下、`mode` 切替で旧タイマー無効化・`待機` 復帰・遅延遷移なし）。
- **模擬 `visibilitychange`**：**PASS**（`document.hidden=true` で即時 `reset()`、復帰後の遅延再発火なし。**注記**：模擬イベントであり実OSバックグラウンド遷移とは区別）。
- **`prefers-reduced-motion: reduce`**：**PASS**（`animationName` 空、JSタイマーによるフェーズ完了・`待機` 復帰）。

## 3. 本体 `main`（`a72284ed`）統合時の回帰要件（単体未実装）
1. **既存報酬・保存・満腹規約維持**：`feed`/`snack`/`fruit`（および `feast`）の `type:'food'`、`gain:2`、`categories` 解放条件、`persistInteraction`、`writeCare('feed', p.id)`、`mealSleepOwner=p.id`、成長判定を変更しないこと。
2. **対象限定・フォールバック**：`animal:baby` のみに段階的咀嚼演出を適用し、他種族・成長後（`teen`/`adult`）は既存 `food` へフォールバックすること。既存 `pet-snack.css` との二重描画・タイマー競合を防ぐこと。
3. **状態機械・睡眠（`sleep-controller.js`）・キャンセル経路**：`caringBaby` 正面転換、睡眠中 `sleepQueued` 実行/取消、`onScreen`・`visibilitychange`・`app-locked`・`setEnabled(false)`・`changeGrowth`・`replaceStoredData` でのタイマー・SVGマスク要素清掃、`[data-sleep-state]`/`[data-care-face="hungry"]`/`#petAlbum`/`#petVisitor` 非表示、SW/版整合。

## 4. 判定・未確認項目・次工程
- **判定**：**`PASS`**（`qa/pet-meal-compare-r2.html` 単体試作の独立技術QA合格）
- **未確認**：実機 Android / 本人目視による自然さ・視認性評価（**Human QA**）、実OSバックグラウンド遷移、本体統合後の実IDB・睡眠・報酬・SWオフライン動作。
- **次工程**：本人 Human QA による目視確認後、承認されれば本体統合フェーズへ進行。試作原本・`main`・`candidate`・`rollback`・配信・権限・既存CI・実データは無変更、Request Review 維持。
