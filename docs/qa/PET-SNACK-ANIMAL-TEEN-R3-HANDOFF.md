# PET-SNACK-ANIMAL-TEEN-R3-HANDOFF

## 1. 修正起点・隔離ブランチ
- **対象リポジトリ**: `omuricezombie/household-asset-manager`
- **修正起点 (R2固定SHA)**: `3a2c76feb4a90bd775e1a62b858af4f10c6a4228`（`qa/pet-snack-animal-teen-r2`）
- **隔離ブランチ**: `qa/pet-snack-animal-teen-r3`
- **保全対象**: R2 成果物一式（`qa/pet-snack-animal-teen-r2.html`, `tests/build_pet_snack_animal_teen_r2.py`, `tests/pet_snack_animal_teen_r2_qa.py`, `artifacts/pet-snack-animal-teen-r2/`）および本体コード・既存素材・幼体・他の動作・報酬・成長条件・保存形式は未変更。

---

## 2. 成果物一覧（サイズ・SHA-256）

| 種別 | パス | bytes | SHA-256 |
|---|---|---:|---|
| 単体動作HTML (R3) | `qa/pet-snack-animal-teen-r3.html` | `4,539,543` | `336c09b97e36916d8c8c9123f43b6641d32fecbaeadbf728592dc899b50e1086` |
| 生成スクリプト | `tests/build_pet_snack_animal_teen_r3.py` | `39,455` | `d555e3486a22d896746b7df615fe17cf02aaab9db65756dc54249100d685f278` |
| 技術QAスクリプト | `tests/pet_snack_animal_teen_r3_qa.py` | `18,739` | `5210681286b23b113d14cbd957b4553848b4d76d7a211a400d45e48f338f8e13` |
| 隔離CIワークフロー | `.github/workflows/pet-snack-animal-teen-r3-qa.yml` | - | - |
| QA結果JSON | `artifacts/pet-snack-animal-teen-r3/qa_result.json` | - | - |
| スクリーンショット | `artifacts/pet-snack-animal-teen-r3/`（全10枚） | - | `01-idle.png` 〜 `10-mobile-390x844.png` |

---

## 3. R3 修正内容（1口1開閉・食物減少同期）
1. **連続咀嚼ループの廃止**: R2 の `140ms` 周期ループを廃止し、1口につき **開口→閉口の1回のみ** 実行する設計へ変更しました。
2. **食物減少と閉口の原子同期**:
   - `offer` (`480ms`): `mouth='closed'`, `holeCount=0`
   - `bite-1` (`open`: `240ms`): `mouth='open'`, `holeCount=0`（1口目を開口）
   - `bite-1` (`close`: `320ms`): `mouth='closed'` と同時に `applyTeenMealBite(..., 1)`（`holeCount=1`）を実行し、口を閉じる瞬間にドーナツを半減
   - `bite-2` (`open`: `240ms`): `mouth='open'`, `holeCount=1`（2口目を開口）
   - `bite-2` (`close`: `320ms`): `mouth='closed'` と同時に `applyTeenMealBite(..., 2)`（`holeCount=2`, `shapeVisibility='hidden'`）を実行し、完食＋自然な間を確保
   - `happy` (`1050ms`): 満足表情（閉じ目 `f=2` + 閉じ口 + ハート `♥`）→ `idle` 復帰
3. **R2ボタン配置・非表示復帰維持**: スマホ視認性改善済みレイアウトと `visibilitychange` 時の `resetToIdle()` 修正を維持しています。

---

## 4. 技術QA結果（Playwright 実ブラウザ検証：全20項目 PASS）

実行コマンド: `python3 tests/pet_snack_animal_teen_r3_qa.py`（Chromium headless、`passed: true`, 失敗 0件）

- **`r3_exact_two_mouth_cycles`**: 通常速度（1.0x）での口遷移ログが `["closed", "open", "closed", "open", "closed"]` となり、2口に対して **開口2回・閉口2回のみ** であることを確認。
- **`r3_bite1_sync_and_canvas` / `r3_bite2_sync_and_canvas`**:
  - `bite-1`: `open` 時は `holeCount=0` かつ Canvas 口周辺 `pinkCount=179 (sumR=1645711)`、`close` 時は `holeCount=1` かつ `pinkCount=0 (sumR=1788121)` で完全同期。
  - `bite-2`: `open` 時は `holeCount=1` かつ `pinkCount=179`、`close` 時は `holeCount=2`, `shapeVisibility='hidden'` かつ `pinkCount=0` で完全同期。
- **既存回帰・Gap QA**: `1a_offer_phase`, `1d_happy_phase`, `1e_return_idle`, `2_four_directions_and_fast_speed` (短縮0.4x), `3a_rapid_and_switch_cleanup`, `3b_sleep_and_wake`, `4_reduced_motion`, `5_bond30_on`, `6_existing_teen_actions`, `fixed_html_sha256_nonempty`, `gap_direct_sleep`, `gap_wake_no_stale_timer`, `gap_hidden_event_cleanup`, `gap_visible_no_stale_timer`, `7_zero_console_errors` すべて PASS。
- **スマホ配置 QA**: `r3_mobile_layout_360x640` / `r3_mobile_layout_390x844` ともに横はみ出しなし・ステージと主要5ボタン同時視認・補助パネル初期折りたたみ PASS。

### 保全スクリーンショット（`artifacts/pet-snack-animal-teen-r3/`）
- `01-idle.png`: 初期待機
- `02-offer.png`: 提示（閉口・ドーナツ全形）
- `03-bite-1-open.png`: 1口目・開口（ドーナツ全形）
- `04-bite-1-close.png`: 1口目・閉口（ドーナツ半減と同期）
- `05-bite-2-open.png`: 2口目・開口（ドーナツ半減）
- `06-bite-2-close.png`: 2口目・閉口（完食と同期）
- `07-happy.png`: 食後の満足表情
- `08-bond30-happy.png`: 30日装飾 ON 時
- `09-reduced-motion.png`: 省モーション時
- `10-mobile-390x844.png`: スマホ画面（390×844）配置

---

## 5. 未確認事項
- Human QA（R3実機での1口1開閉リズム・視認性評価）は未実施。
- 本体統合・正式化は未実施。
