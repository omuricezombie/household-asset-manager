# PET-SNACK-ANIMAL-TEEN-R1-HANDOFF

## 1. 基準・作業ブランチ
- **対象リポジトリ**: `omuricezombie/household-asset-manager`
- **正式 stable**: `v0.2.99`（固定 SHA: `5388f82ea848e6138c7d310bc88dcf57ae1e85bf`）
- **調査成果物**: `docs/qa/PET-ANIMAL-TEEN-NEXT-R1-HANDOFF.md`（SHA: `7abb940b452fd9133f8bb9807d20fc82b58673b6`）
- **隔離ブランチ**: `qa/pet-snack-animal-teen-r1`
- **保護条件**: 本体コード・既存素材・保存形式・報酬・成長条件・本番配信・他種族・幼体・成体・合格済み中間体演出は未変更。

---

## 2. 成果物一覧（サイズ・SHA-256）

| 種別 | パス | bytes | SHA-256 |
|---|---|---:|---|
| 単体動作HTML | `qa/pet-snack-animal-teen-r1.html` | `4,536,872` | `5df88724766bc9f65676d3ed822455d18c2487d4a0daf04ec0e000dd4221c9e1` |
| 技術QAスクリプト | `tests/pet_snack_animal_teen_r1_qa.py` | `11,403` | `3d1a0fdd3ee442438f594ba2a48d3a9e0f528db306d8aba933d0efe12d40b479` |
| 隔離CIワークフロー | `.github/workflows/pet-snack-animal-teen-r1-qa.yml` | - | - |
| QA結果JSON | `artifacts/pet-snack-animal-teen-r1/qa_result.json` | - | - |
| スクリーンショット | `artifacts/pet-snack-animal-teen-r1/`（全8枚） | - | `01-idle.png` 〜 `08-compare-full.png` |

---

## 3. 試作実装内容（`animal:teen` 限定）
- **素材・描画再利用**: `assets/hq-growth/animal-teen.webp`、`assets/hq-teen/animal-*.webp`、`assets/bond30/teen/animal-*.png` および `pet-teen.css` / `pet-teen.js` の 640x720 Canvas + `.teen-live` 描画をHTML単体に埋め込み再利用（`file://` 単体動作可能、全身画像再生成なし）。
- **食事R2再利用**: 幼体 `MEAL_R2_PROPS.snack` のドーナツSVG（`viewBox="0 0 24 24"`）および `petMealBiteMask` による2口減算マスクを `.teen-meal-prop` へ適用。
- **将来拡張構造**: `TEEN_MEAL_R2_PROPS` にパラメータ分離し、後続の `fruit` / `feast` を同一ホスト構造で追加可能（今回は `snack` のみ実装）。
- **フェーズ設計（通常速度 1.0x）**:
  1. `offer`（`480ms`）: ドーナツを口元下（`left: 39.5%; top: 50.5%; width: 21%`）に提示（開いた口を覆わない配置）。
  2. `bite-1`（`500ms`）: マスク穴1つ目（`cx=7, cy=8, r=7`）で半欠け表示＋半目（`f=0`）＋`mouthChew`/`mouthClosed` 交互咀嚼。
  3. `bite-2`（`500ms`）: マスク穴2つ目＋形状非表示で完食表現＋咀嚼継続。
  4. `happy`（`1050ms`）: ドーナツ消去後、既存 `animal-closed.webp`（閉じ目 `f=2`）＋`animal-mouthClosed.webp`＋浮遊ハート `♥`（`.teen-meal-heart`）で満足表情。
  5. `idle`: SVGホスト・フェーズ属性をクリアし待機へ自動復帰。
- **比較・検証UI（試作限定）**: 現行 `v0.2.99`（`teenAction=''` による `idle` フォールバック1700ms）との並列比較、通常（1.0x）/ 短縮（0.4x）、4方向開始、30日装飾ON/OFF、省モーション切替、既存5アクション（`feed`, `pet`, `rest`, `brush`, `ball`）および睡眠/起床の比較ボタンを実装。

---

## 4. 自己技術QA結果（Playwright 実ブラウザ検証）

実行コマンド: `python3 tests/pet_snack_animal_teen_r1_qa.py`（Chromium headless、`file://` 単体起動）

| # | 検証項目 | 結果 | 確認内容 |
|---|---|---|---|
| 1 | 描画・DOM整合 (`1a`〜`1e`) | **PASS** | `offer` → `bite-1`（`holeCount=1`）→ `bite-2`（`holeCount=2`, `visibility:hidden`）→ `happy`（`face=2`, `mouth=closed`, SVGクリア）→ `idle` 復帰 |
| 2 | 4方向開始・短縮速度 (`2`) | **PASS** | `front` / `left` / `back` / `right` から `0.4x` で開始し、実行中は `front` へ向き直り、終了後に元の向きへ復帰 |
| 3 | 連打・途中切替・睡眠起床 (`3a`, `3b`) | **PASS** | 4連打後に `feed` へ途中切替してもSVG残留なし、`sleep` / `wake` 遷移で破綻なし |
| 4 | 省モーション (`4`) | **PASS** | Chromium `reduced_motion="reduce"` で `.teen-meal-prop` と `canvas` の `animationName` が `"none"`、静止のまま `happy` → `idle` 完了 |
| 5 | 30日装飾 ON (`5`) | **PASS** | `bond30="on"` 時に青いリボンと満足表情・ハートが重なり破綻なく表示 |
| 6 | 既存中間体演出の保護 (`6`) | **PASS** | `feed`, `pet`, `rest`, `brush`, `ball` すべて正常に `.teen-live[data-action]` へ遷移 |
| 7 | コンソール・ランタイムエラー (`7`) | **PASS** | `pageerror` / `console.error` 0件 |

### 保全スクリーンショット（`artifacts/pet-snack-animal-teen-r1/`）
- `01-idle.png`: 初期待機
- `02-offer.png`: ドーナツ提示（口元下に配置、笑顔を隠さないことを確認）
- `03-bite-1.png`: 1口目（ドーナツ半欠け＋半目＋咀嚼）
- `04-bite-2.png`: 2口目（完食＋咀嚼）
- `05-happy.png`: 満足表情（閉じ目＋閉じ口＋ハート）
- `06-bond30-happy.png`: 30日装飾ON時の満足表情
- `07-reduced-motion.png`: 省モーション時の静止表示
- `08-compare-full.png`: 現行フォールバックとの比較UI全体

---

## 5. 未確認事項・次工程
- **未確認事項**:
  - Human QA（実機目視での料理サイズ・口元距離・2口摂食テンポ・満足表情の主観評価）は未実施。
  - 本体（`pet-game.js`, `pet-teen.js`, `pet-teen.css`, `service-worker.js` 等）への統合、実IndexedDB・Lv3解放・愛情度+2・成長延期・保存互換の本番同等統合テストは未実施（本体統合フェーズで実施）。
- **推奨次工程**:
  1. Human QA にて `qa/pet-snack-animal-teen-r1.html`（またはスクリーンショット8枚）の4項目（料理サイズ・2口摂食・満足表情・30日装飾）を評価。
  2. 合格後、本体統合（または `fruit` / `feast` への同構造展開）へ進む。
