# PET-FRUIT-ANIMAL-BABY-R1-INDEPENDENT-HANDOFF

- `task_id`: `PET-FRUIT-ANIMAL-BABY-R1-INDEPENDENT`
- `qa_role`: `INDEPENDENT_TECHNICAL_QA`
- `status`: `PASS`
- `terminal`: `QA_READY`
- `updated_at`: `2026-12-30T01:38:00Z`
- `target_branch`: `qa/pet-fruit-animal-baby-r1`
- `original_prototype_sha`: `99ecadf322f81604bd37f2c52c9183a72fbbff48`
- `self_qa_head`: `3a813ae90ff167bc859c77b3e54c6934780c2810`
- `producer_ci_runs`:
  - `52649886949` (`Fruit R1 browser QA`, head `af91afc916b32640152b7af16f7501c6870a4e0e`, `success`)
  - `52651354064` (`Fruit R1 extra QA`, head `3a813ae90ff167bc859c77b3e54c6934780c2810`, `success`)
- `stable_main_sha`: `a72284ed4f357b1514f773449c99c68805b14a8c`
- `rollback_sha`: `b8bedbdccebd61bdb5ebede3a9b76be6d378755a`
- `candidate_sha`: `b4ca55dbb70ac2fdb8ef5607ae7917fdfa88da39`
- `evidence_branch`: `qa/pet-fruit-animal-baby-r1-independent`

## 1. 原本 bytes/SHA-256・埋込公式画像3点・既存CI証跡の照合
- **原本 `qa/pet-fruit-r1.html`**：`99ecadf...` と `3a813ae...` で完全同一（`2,048,652` bytes / SHA-256 `51d4e718e681d4013d204db9e5b5761fba8cb33b19cd7426c10b6582ad2132dc`）。`99ecadf..3a813ae` の差分は `.github/workflows/fruit-r1-browser-qa.yml` と `.github/workflows/fruit-r1-extra-qa.yml` のみ。
- **埋込公式画像3点（`main` `a72284ed` とバイト・SHA-256 完全一致）**：
  - `assets/hq-baby/animal-base.webp`: `895,812` bytes / `517fe333a3e10cff0d43536774a9b26d29482ad925eaf2a6965fdec2506cb20f`（4方向スプライト `400% 100%`: 正面 `0%` / 左 `33.3333%` / 後ろ `66.6667%` / 右 `100%`）
  - `assets/hq-baby/animal-food.webp`: `267,780` bytes / `92d25d912654b14d47d1727d10991a5a8367d41ea1b44f268973ee7b212a03d3`（`offer`/`chew` 用 `300% 100%`: `0%` 待機 → `50%`/`100%` 咀嚼）
  - `assets/hq-baby/animal-face.webp`: `370,356` bytes / `b8038068d0d6d6205d300452c05c9e5743a150e2a796852eeadbfc2d86064ef6`（`happy` 用 `500% 100%`: `50% 0`）
- **既存CI照合**：`52649886949` (`success`) および `52651354064` (`success`) を確認。

## 2. 独立 Playwright 評価結果（`qa/pet-fruit-r1.html` 単体試作）
- **実行環境**：`http://localhost:<port>/qa/pet-fruit-r1.html`、Chromium `390x844`、console/pageerror 各 **0件**。
- **4方向（`dir=0..3`）およびフェーズ遷移**：**PASS**
  - `0`(正面 `0%`), `1`(左 `33.3333%`), `2`(後ろ `66.6667%`), `3`(右 `100%`) いずれの開始向きでも `くだもの` 押下で即座に正面 (`dir=0`) へ向き直り、`offer`(800ms) → `chew`(1200ms) → `happy`(950ms) → `待機`(計2950ms) へ遷移。
  - リンゴ（`32x32` SVG、`left:104px; top:132px`）は `offer` 中盤 `(~123, ~163, ~27x27)` から終盤 `(~118, ~146, ~5.6-7.2px)` へ口元方向へ接近・縮小し、`chew`/`happy`/`待機` では `display: none` で残留なし。`happy` で `✦`（`.spark`）表示、終了時非表示。
- **連打 / 中止**：**PASS**（`fruit()` 冒頭 `reset()` で `clearTimeout(timer)` + `seq++` により旧タイマー無効化、`#stop` で即時 `待機` 復帰・遅延遷移なし）
- **模擬 `visibilitychange`**：**PASS**（`Object.defineProperty(document, 'hidden', ...)` + `visibilitychange` 発火で即時 `reset()`、復帰後の遅延再発火なし。**注記**：これは模擬イベントであり、実OSバックグラウンド遷移とは区別する）
- **`prefers-reduced-motion: reduce`**：**PASS**（`animationName` 空、`.offer .apple` `opacity: 1` 静的表示、JSタイマーによるフェーズ完了と `待機` 復帰を確認）

## 3. 本体 `main`（`a72284ed`）との比較・統合時回帰要件（未実装動作は未検証）
単体試作には睡眠・報酬・保存・他種族分岐は未実装であり、本体統合時には以下が回帰要件となる：
1. **既存 `fruit` 定義と報酬/保存規約維持**：`ACTIONS` の `{id:'fruit', label:'くだもの', icon:'♧', level:1, type:'food', gain:2, categories:['食費']}`、`hasCategoryAward(['食費'])` 解放条件、`persistInteraction`、`writeCare('feed', p.id)`（満腹回復）、`bondGain`/`bondDailyCap`、成長判定（`petGrowthStageV1`）を一切変更しないこと。
2. **対象限定・フォールバック・既存おやつ共存**：`fruitSupportedFor(id, pet, stage)` を `id==='fruit' && pet?.type==='animal' && stage==='baby'` に限定し、他種族（`yokai`/`dino`/`fairy`/`fantasy`）および `teen`/`adult` は既存 `food`（1700ms・`.pet-care-food`）へフォールバックすること。既存 `snack`（`pet-snack.css` / `snackPhase`）と CSS/タイマーが競合・干渉しないこと。
3. **状態機械・睡眠（`sleep-controller.js`）・キャンセル経路**：
   - `caringBaby`（`mood==='food'` 含）による `faceStep=0` 正面転換、`.pet-care-food` 非表示、終了時 `mealSleepOwner=p.id` と `syncSleep()` 接続。
   - 睡眠中（`sleepState`）の `sleepQueued='fruit'` → `wakeOnly()` → 起床完了時実行および画面遷移/タッチ/ドラッグ/ホームクリックでのキュー取消。
   - `interact` 連打・他アクション競合、`onScreen`、`visibilitychange`、`app-locked`、`setEnabled(false)`、`changeGrowth(advance)`、`replaceStoredData`、`selectPet`/`restartPet`/`retirePet` でのタイマー・`fruitPhase` 完全清掃。
   - `[data-sleep-state]`・`[data-care-face="hungry"]`・`#petAlbum`・ホーム `#petVisitor` でのリンゴ/エフェクト非表示。
   - `service-worker.js`（`CACHE` 版更新、`FILES` 網羅）と `index.html` 版付き参照の整合。

## 4. 判定・未確認項目・次工程
- **判定**：**`PASS`**（`qa/pet-fruit-r1.html` 単体試作の独立技術QA合格）
- **未確認項目**：
  - 実機 Android / 本人目視による自然さ・視認性評価（**Human QA 工程**）。
  - 実OSバックグラウンド化での `visibilitychange` 挙動（今回は模擬のみ）。
  - 本体統合後の実 IndexedDB・睡眠・報酬・競合・SWオフライン動作（単体未実装のため統合工程で検証）。
- **次工程**：本人 Human QA による `qa/pet-fruit-r1.html` 目視確認後、承認されれば本体統合フェーズへ進行。本タスクでは原本・`main`・`candidate`・`rollback`・tag/Release・既存CI・Cloudflare・Pages・Notion・実データは無変更、Request Review 維持。
