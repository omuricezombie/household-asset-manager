# PET-STORYBOOK-ANIMAL-R1-HANDOFF

- `task_id`: `PET-STORYBOOK-ANIMAL-R1`
- `status`: `STARTED`
- `updated_at`: `2026-12-27 10:11:01 JST`
- `base_main_sha`: `edac0c551c68fc41b38678d7edef2ba375afc753` (`v0.2.91`, rollback `v0.2.90` `ec1bfe960b758fc8a1af8d320fd980b3fca8bf95`)
- `branch`: `prototype-pet-storybook-animal-r1`
- `scope`: 動物風幼体（`animal:baby`）の絵本遊び（`storybook` Lv1/`calm`/gain2）独立試作 r1。既存4方向採用素材・描画・状態処理を再利用し、全身再生成なしで自然な短い絵本動作（開いた絵本に視線を落とす→小さなページめくり→穏やかな反応→通常姿へ復帰、目安2〜4秒）を独立HTMLで提案・実装。本体・`main`・tag・Release・Pages・実データ・Notion無変更。

## Plan
1. `pet-game.js` / `pet-game.css` の既存 `storybook`（`calm`）・`animal:baby` 4方向（front/left/back/right）・`bond30`・`sleep`・`snack` 構成を照合し、各方向の手・顔・胸元リボン・接地座標を確認する。
2. 独立HTML（`prototype/pet-storybook-animal-r1/index.html`）および単体HTMLビルドスクリプトを作成し、前後左右の自然な描画順・ページめくり・穏やかな反応・短縮/通常時間切替・旧 `calm` 対照・他種族フォールバック（`yokai:baby`）・ホーム相当表示を実装する。
3. Playwright で通常完走/待機復帰、連打、途中切替・取消、睡眠起床競合、方向変更、非表示/復帰、画面移動、`prefers-reduced-motion`、ホーム相当表示、装飾/重なり、他操作復帰、変更対象外一致を検証し、比較PNG・QAログを保存する。
4. 単体HTML・比較PNG・必要証跡を承認済 Drive 受け渡しフォルダ `1FUzNujRDlCKGxImSops0f08ikKs_ol_x` へ保存し、本 HANDOFF を `DONE_SELF_QA`（または `PARTIAL` / `BLOCKED`）へ更新して GitHub 試作ブランチへ push する。
