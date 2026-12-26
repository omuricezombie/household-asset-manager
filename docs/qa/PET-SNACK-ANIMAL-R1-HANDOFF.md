# PET-SNACK-ANIMAL-R1-HANDOFF

- `task_id`: `PET-SNACK-ANIMAL-R1`
- `status`: `STARTED`
- `updated_at`: `2026-12-26 20:13:09 JST`
- `base_sha`: `ec1bfe960b758fc8a1af8d320fd980b3fca8bf95` (`stable v0.2.90`)
- `branch`: `prototype-pet-snack-animal-r1`
- `scope`: 動物風幼体（`animal` baby）のおやつ独立試作（r1）および代表1種フォールバック検証用独立HTML・Playwright QA・静止比較PNG/manifest保全（本体コード・`main`・tag・Release・Pages・既存candidate・実データ・Notion変更なし）

## Plan
1. 現行 `pet-game.js` の `snack`（Lv3 / `food`）・食事描画・動物風幼体の実採用原画・方向・口/表情・30日リボン（`bond30`）・睡眠・お手入れの素材とコードを実取得して調査する。
2. 独立HTML（試作 r1、本体変更なし）を作成し、通常ごはんとおやつの明確な差、自然な食べ方・喜び・待機復帰、既存原画/顔/輪郭/リボン維持、既存食事口差分優先、代表1種での未対応時フォールバックを実装する。
3. 独立HTMLの切替・強制状態を用いて実Playwright QA（待機→食事→復帰、連打/途中切替、睡眠/起床、方向変更、装飾ON/OFF、スマホ幅、非表示復帰、既存素材同一性、透明/端切れ）および静止比較PNG/動作QA証跡を作成する。
4. 試作HTML/QAスクリプト/比較PNG/manifestを同ブランチ内に保全し、本ハンドオフを更新して `DONE_SELF_QA`（または `PARTIAL` / `BLOCKED`）としてpushする。
