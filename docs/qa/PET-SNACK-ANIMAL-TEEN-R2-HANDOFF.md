# PET-SNACK-ANIMAL-TEEN-R2-HANDOFF

## 1. 修正起点・隔離ブランチ
- **対象リポジトリ**: `omuricezombie/household-asset-manager`
- **修正起点**: `0aafbd3161d000854b8c4d9451972d1df3afd45f`（`qa/pet-snack-animal-teen-r1-fix` / `visibilitychange` 修正反映済み）
- **隔離ブランチ**: `qa/pet-snack-animal-teen-r2`
- **保護条件**: 本体コード・既存素材・保存形式・報酬・成長条件・本番配信・他種族・幼体・成体・R1HTML（`qa/pet-snack-animal-teen-r1.html`）は未変更。

---

## 2. 成果物一覧（サイズ・SHA-256）

| 種別 | パス | bytes | SHA-256 |
|---|---|---:|---|
| 単体動作HTML (R2) | `qa/pet-snack-animal-teen-r2.html` | `4,538,329` | `3e9171fe4db027bd52904c67276783faa68cbe22079caa3e920f60a2923c86da` |
| 生成スクリプト | `tests/build_pet_snack_animal_teen_r2.py` | `38,080` | `f82a167200883c5a639a97c743445690205e9a2f0c509a9bf9616ed7a87f6ac7` |
| 技術QAスクリプト | `tests/pet_snack_animal_teen_r2_qa.py` | `17,802` | `74ba4109f874ce8e86cff335ade3d33014f43d660f3ee6b50f930bab2450da10` |
| 隔離CIワークフロー | `.github/workflows/pet-snack-animal-teen-r2-qa.yml` | - | - |
| QA結果JSON | `artifacts/pet-snack-animal-teen-r2/qa_result.json` | - | - |
| スクリーンショット | `artifacts/pet-snack-animal-teen-r2/`（全9枚） | - | `01-idle.png` 〜 `09-mobile-390x844.png` |

---

## 3. 原因調査と修正内容

### 3.1 口が最初の1回しか動かなかった原因
- 実画像（`assets/hq-teen/animal-mouthChew.webp` と `assets/hq-teen/animal-mouthClosed.webp`）をピクセル比較（PIL `ImageChops.difference`）した結果、**両画像のRGBA差分が `None`（完全同一の閉じ口線）** であることを確認しました。
- そのため R1 では `offer`（ベース画像の開いた口）→ `bite-1`（閉じ口へ切替）で **最初の1回だけ口が閉じたように見えた後、`chew` と `closed` が同じ画像のため見た目上の咀嚼動作が発生していませんでした**。
- **R2 修正**:
  - `bite-1`（`560ms`）・`bite-2`（`560ms`）それぞれにおいて、`140ms * speedFactor` 間隔で **ベース画像の開いた口（`mouth='open'`、ピンクの舌が見える開口状態）** と **既存の閉じ口（`mouth='closed'` / `animal-mouthClosed.webp`）** を交互に描画するように修正しました。
  - これにより新規ラスター素材を追加せず、1口目・2口目の両方で明確な「もぐもぐ」咀嚼動作が視認できるようになりました。

### 3.2 スマホ画面での視認性・操作配置の改善
- **R2 レイアウト**:
  - `試作 R2: おやつ (snack)` ステージ直下に頻用ボタン群（`おやつを再生` / `停止` / `通常 1.0x` / `短縮 0.4x` / `30日装飾: OFF`）を配置し、360×640 および 390×844 のスマホ画面で **キャラクターと主要操作ボタンがスクロール無しで同時に視認可能** な構成にしました。
  - 補助操作（4方向・省モーション・既存5演出・睡眠/起床・テレメトリ）と `現行比較 (v0.2.99 teenAction='')` は `<details>` で初期折りたたみとし、必要時のみ展開できるようにしました。
- `0aafbd31` の `visibilitychange` における `resetToIdle()` クリーンアップ修正はそのまま維持しています。

---

## 4. 技術QA結果（Playwright 実ブラウザ検証：全21項目 PASS）

実行コマンド: `python3 tests/pet_snack_animal_teen_r2_qa.py`（Chromium headless、`passed: true`, 失敗 0件）

1. **既存17項目の回帰・Gap QA**:
   - `1a_offer_phase` 〜 `1e_return_idle`: 提示 → 2口摂食 → 満足表情 → `idle` 復帰まで全合格
   - `2_four_directions_and_fast_speed`: `front` / `left` / `back` / `right` 開始・正面向き直り・復帰
   - `3a_rapid_and_switch_cleanup`, `3b_sleep_and_wake`: 連打・途中切替・睡眠/起床
   - `4_reduced_motion`: `prefers-reduced-motion: reduce` でアニメーション停止・完走
   - `5_bond30_on`: 30日装飾 ON 時の共存表示
   - `6_existing_teen_actions`: `feed`, `pet`, `rest`, `brush`, `ball` 正常動作
   - `fixed_html_sha256_nonempty`, `gap_direct_sleep`, `gap_wake_no_stale_timer`, `gap_hidden_event_cleanup`, `gap_visible_no_stale_timer`（`visibilitychange` 修正維持確認）
   - `7_zero_console_errors`: エラー 0件
2. **Canvas 口元実描画差分 QA**:
   - `r2_bite1_mouth_canvas_diff`: `bite-1` 中の口周辺 Canvas ピクセル（`270..370, 310..385`）で開口時 `pinkCount=179 (sumR=1645711)` ↔ 閉口時 `pinkCount=0 (sumR=1788121)` の実描画変化を確認。
   - `r2_bite2_mouth_canvas_diff`: `bite-2` 中も同様に開口時 `pinkCount=179` ↔ 閉口時 `pinkCount=0` の実描画変化を確認。
3. **スマホ画面配置 QA**:
   - `r2_mobile_layout_360x640`: 横はみ出しなし（`scrollWidth=360`）、ステージ（`y: 141..321`）と主要5ボタン（`y: 335..415`）が初期画面に全収容、補助・比較パネル初期折りたたみ。
   - `r2_mobile_layout_390x844`: 同様に全収容・初期折りたたみを確認。

### 保全スクリーンショット（`artifacts/pet-snack-animal-teen-r2/`）
- `01-idle.png`: 初期待機
- `02-offer.png`: ドーナツ提示
- `03-bite-1-open.png`: 1口目（開口・半欠けドーナツ）
- `04-bite-1-closed.png`: 1口目（閉口・半欠けドーナツ）
- `05-bite-2-open.png`: 2口目（開口・完食）
- `06-happy.png`: 満足表情（閉じ目＋閉じ口＋ハート）
- `07-bond30-happy.png`: 30日装飾 ON 時
- `08-reduced-motion.png`: 省モーション時
- `09-mobile-390x844.png`: スマホ画面（390×844）全体配置

---

## 5. 未確認事項
- Human QA（R2実機での咀嚼視認性・スマホ操作性の再評価）は未実施。
- 本体統合・正式化は未実施。
