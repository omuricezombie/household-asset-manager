# PET-ANIMAL-BABY-NEXT-R1-HANDOFF

- `task_id`: `PET-ANIMAL-BABY-NEXT-R1`
- `status`: `DONE_SELF_QA`
- `updated_at`: `2026-12-27 18:03:00 JST`
- `base_main_sha`: `ed58c91aa4de3101423d5fb4ef3825284fd612b3` (`main` / `v0.2.92`)
- `rollback_v0291_sha`: `edac0c551c68fc41b38678d7edef2ba375afc753` (`v0.2.91`)
- `branch`: `qa/pet-animal-baby-next-r1`
- `scope`: 実コードに基づく動物風幼体（`animal:baby`）の既存交流・専用演出・解放条件・フォールバックの完全棚卸しと、次の1機能の選定・最小試作範囲・技術QA/Human QA案の設計（コード・素材の製作および本番・既存ブランチ・CI・Notion・Gmail変更なし）。

## 1. 実コード棚卸し（`animal:baby` 全12アクション）
根拠ファイル: `pet-game.js` (L12-37, L701-705, L850-888), `pet-hq.css`, `pet-brush.css`, `pet-ball.css`, `pet-snack.css`, `pet-storybook.css`, `pet-game.css` (L56-75, L345-356, L1134-1164)

| # | `id` (`label`) | 解放条件 (`actionAvailable` L702-705) | `type` / `gain` | 現行 `animal:baby` 描画・フォールバック | 区分 |
|---|---|---|---|---|---|
| 1 | `pet` (なでる) | Lv1 (常時) | `pet` / `+2` | 汎用 `pet-mood-pet`（目細め・`♥` エモート） | 既存基本 |
| 2 | `feed` (ごはん) | Lv1 (常時) | `food` / `+2` | 汎用 HQ 食事（`pet-hq.css` L19 `animal-food.webp` 3コマ咀嚼 + `pet-game.css` L1134 `pet-baby-food-types.svg`） | 既存基本 |
| 3 | `rest` (見守る) | Lv1 (常時) | `calm` / `+1` | 汎用 `pet-mood-calm`（`pet-sway` 3200ms + `☾` エモート） | 既存基本 |
| 4 | `brush` (お手入れ) | Lv2（または愛情度 `>= 20`） | `pet` / `+2` | **専用**: `visualAction='brush'`（`pet-brush.css` L2-92 `pet-care-brush-down.svg` 2700ms） | 既採用 |
| 5 | `ball` (ボール) | Lv2（または愛情度 `>= 50`） | `play` / `+3` | **専用**: `visualAction='ball'`（`pet-ball.css` L3-20 `pet-ball.svg` 追いかけ・くわえ戻り 4100ms） | 既採用 |
| 6 | `snack` (おやつ) | Lv3 (`250pt`〜) | `food` / `+2` | **専用（v0.2.91）**: `visualAction='snack'`（`pet-snack.css` 花形クッキー 1150+1100=2250ms） | 既採用 |
| 7 | `storybook` (絵本遊び) | Lv1 + カテゴリ報酬(`趣味費`/`漫画・本`/`娯楽費`) | `calm` / `+2` | **専用（v0.2.92）**: `visualAction='storybook'`（`pet-storybook.css` 正面転換+読書 1150+1100+950=3200ms） | 既採用 |
| 8 | `fruit` (くだもの) | Lv1 + カテゴリ報酬(`食費`) | `food` / `+2` | **フォールバック**: `visualAction=''`、`mood='food'` 汎用食事（`feed` と同一描画・1700ms） | **残候補①** |
| 9 | `dance` (ダンス) | Lv4 (`450pt`〜) | `play` / `+3` | **フォールバック**: `visualAction=''`、`mood='play'` 汎用ホップ（`pet-hop` + `♪`・1700ms） | **残候補②（推奨）** |
| 10 | `hide` (かくれんぼ) | Lv5 (`700pt`〜) | `play` / `+3` | **フォールバック**: `visualAction=''`、`mood='play'` 汎用ホップ（`dance` と同一描画・1700ms） | **残候補③** |
| 11 | `blanket` (おふとん) | Lv5 (`700pt`〜) | `calm` / `+1` | **フォールバック**: `visualAction=''`、`mood='calm'` 汎用揺れ（`rest` と同一描画・3200ms） | **残候補④** |
| 12 | `feast` (ごちそう) | Lv6 (`MATURITY_LEVEL=6`, `1000pt`〜) | `food` / `+2` | **フォールバック**: `visualAction=''`、`mood='food'` 汎用食事（`feed`/`fruit` と同一描画・1700ms） | **残候補⑤** |

## 2. 既存素材・再利用可能性
- `assets/hq-baby/animal-base.webp` (`2560x720`, 4方向: front/left/back/right)
- `assets/hq-baby/animal-face.webp` (`3200x720`, 正面5表情フレーム: 0%〜100%)
- `assets/hq-baby/animal-motion.webp` (`1920x1440`, 3x2)
- `assets/hq-baby/animal-food.webp` (`1920x720`, 正面食事3コマ)
- 全候補とも全身イラスト再生成なしで、既存スプライトシート＋CSSモーション＋軽量SVG小物のみで差別化可能。

## 3. 残候補の評価・推奨する次の1機能
### 推奨第1位: **`dance` (ダンス / Lv4 / `play` / `gain: 3`)**
- **選定理由**:
  1. `food` 系（`snack`）・`calm` 系（`storybook`）が直近で専用化されたのに対し、`play` 系で専用演出があるのは Lv2 `ball` のみ。Lv4 `dance` は `gain: 3` で育成上も利用価値が高い。
  2. `fruit`（Lv1+`食費`）は解放しやすいが、直近の `snack` と同じ `food` 系・咀嚼演出が連続するため体験の広がりは `dance` が上。
  3. `hide`（Lv5）は遮蔽物/背景依存が強く、`blanket`（Lv5, `gain: 1`）は `sleep`/`rest` と近く、`feast`（Lv6）は `MATURITY_LEVEL=6`（成体到達Lv）と重なるため幼体優先に合致しない。
- **最小試作範囲（R1 独立試作案）**:
  - `animal:baby` 限定、開始時正面転換（`caringBaby` 統一、追加転換アニメなし）、`animal-face.webp` 表情切替＋リズミカルな左右ステップ・小ジャンプ＋軽量 SVG 音符エフェクト（`♪`/`♫`）、2.4〜3.0秒程度で自然復帰。
  - `pet-game.js` 本体・報酬・他種族フォールバック（`yokai:baby` 等は既存 `pet-mood-play`）・成体30日装飾は変更しない。
- **技術QA / Human QA 案**:
  - 技術QA: 4方向開始→正面転換、通常/短縮完走、連打・途中方向操作・別操作割り込み・睡眠/起床・`visibilitychange`・`prefers-reduced-motion`、他種族フォールバック、30日リボン共存、保護ファイル無変更。
  - Human QA: `ball` や汎用 `play`（`pet-hop`）との明確な違い、ステップと音符の自然さ、30日リボンとの重なり確認（独立HTML / Cloudflare Preview）。

### 次点候補
- 第2位: `fruit` (くだもの / Lv1 + `食費` 報酬 / `food` / `gain: 2`) — `食費` ユーザーが多く解放頻度は高いが、`snack` と `food` 系が連続するため次点。

## 4. 未確認事項 & AI Completion Gate R1/R2 適合判定
- **未確認事項**: 本人の現在の実際の Lv・解放済みカテゴリ報酬・所持相棒状態（仕様上推測しない）、および `dance` 試作の実際の見た目（本工程は調査/設計のみ）。
- **AI Completion Gate R1/R2 通知見送り理由**:
  - `qa/ai-completion-notify-r1` (`9512f92e6f5fabe2093f0e8c70f5ff056865361b`) の `scripts/verify_ai_completion_gate.py` L279-281 は `expected_runs` に **1件以上の実在・完了済み GitHub Actions run (`run_id`) を必須**（`expected_runs must be a non-empty list`）としている。
  - 本工程はコード変更なしの調査/設計のみであり不要 CI を実行していないため、無関係な CI run を流用・偽装せずに terminal event の追加 push は行わず、ここで停止する。
