# PET-STORYBOOK-ANIMAL-R2-HANDOFF

- `task_id`: `PET-STORYBOOK-ANIMAL-R2`
- `status`: `STARTED`
- `updated_at`: `2026-12-27 10:41:47 JST`
- `base_r1_sha`: `632a4fbe76b4bf738d20e3ac27ab54cc6775e633` (`prototype-pet-storybook-animal-r1`)
- `base_main_sha`: `edac0c551c68fc41b38678d7edef2ba375afc753` (`v0.2.91`, rollback `v0.2.90` `ec1bfe960b758fc8a1af8d320fd980b3fca8bf95`)
- `branch`: `prototype-pet-storybook-animal-r2`
- `scope`: R1正面の目視合格・他方向未採用を受け、既存ごはん/おやつと同じ正面転換処理（`caringBaby` の `front` 転換）へ統一し、正面時のみ絵本を表示する R2 独立試作。R1四方向試作（`prototype/pet-storybook-animal-r1/` および `prototype-pet-storybook-animal-r1` ブランチ）・本体・`main`・tag・Release・Pages・実データ・Notion無変更。

## Plan
1. `pet-game.js` の既存ごはん/おやつ方向転換順序（`caringBaby` で `direction='front'` へ転換後に描画・アニメ開始、追加転換アニメなし）を確認し、`prototype/pet-storybook-animal-r2/` に R2 独立HTML・単体HTMLビルダーを作成する（R1正面の素材・CSS・読書表現・1150+1100+950=3200ms維持、正面 `.pet-art-front` 時のみ絵本表示）。
2. 差分限定 Playwright 自己QA（4方向開始→本表示前正面転換、正面時のみ本表示、通常/短縮、睡眠/起床/取消、連打/他操作、途中方向操作で本残留なし、非表示/復帰、reduced motion、タイマー残留、既存おやつとfallback保護、エラーなし）を実行し比較PNGを保存する。
3. R2専用単体HTMLとQA証跡を Drive `1FUzNujRDlCKGxImSops0f08ikKs_ol_x` へ保存し、本 HANDOFF を `DONE_SELF_QA` へ更新して `prototype-pet-storybook-animal-r2` へ push する。
4. 固定 R2 HEAD を基に `qa/pet-storybook-animal-r2` ブランチで軽量整合性CI（`.github/workflows/storybook-r2-artifact-integrity.yml`）を実行し、結果を報告する。
