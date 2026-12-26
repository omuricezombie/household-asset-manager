# PET-SNACK-ANIMAL-INTEGRATION-R1-HANDOFF

- `task_id`: `PET-SNACK-ANIMAL-INTEGRATION-R1`
- `status`: `STARTED`
- `updated_at`: `2026-12-26 22:03:33 JST`
- `base_sha`: `ec1bfe960b758fc8a1af8d320fd980b3fca8bf95` (`stable v0.2.90`)
- `source_prototype`: `prototype-pet-snack-animal-r2` (`97d7078eafae22e89daba560226a375658a798c0`, `docs/qa/PET-SNACK-ANIMAL-R2-HANDOFF.md`)
- `branch`: `candidate-pet-snack-animal-r1`
- `target_version`: `v0.2.91-candidate.1` (asset query key `0291c1`)
- `scope`: `prototype-pet-snack-animal-r2` で確定・合格した `animal:baby` 専用おやつ描画（花形クッキー独立レイヤー、咀嚼 1150ms＋喜び 1100ms、他種族/成長段階は既存 `feed` へフォールバック）の本体統合。既存 `interact`/`persistInteraction`/`writeCare('feed')`/家具移動/起床待ちキュー/30日リボン/睡眠/お手入れ/ボール/DB_VERSION/schemaVersion/報酬/保存形式は厳守・無変更。絵本は対象外（次工程）。

## Plan
1. `pet-game.js` / `pet-illustration.js` / `index.html` / `service-worker.js` / `db.js` / `pet-*.css` の統合箇所と SW キャッシュ・版表記・CI 期待値を確認する。
2. `pet-snack.css`（局所CSS）と最小限の `pet-illustration.js` / `pet-game.js` / `index.html` / `db.js` / `service-worker.js` 変更で `animal:baby` の `snack` 一時的描画状態（`data-action="snack"` / `data-snack-phase="chew"|"happy"`）・`.pet-care-snack` レイヤー・タイマー・クリーンアップ（`actionSequence`/`dataEpoch`/家具移動/起床待ち/非表示/ロック/相棒変更/成長/データ置換/無効化）を接続する。
3. 対象限定 Playwright QA（本体 DOM/CSS、reduced motion、狭幅、通常/おやつ差、妖怪等フォールバック、30日リボン、匿名 IndexedDB 保存/愛情度/二重加算なし、SW cache 整合）および必要な既存回帰テストを実行する。
4. 本 HANDOFF を `DONE_SELF_QA`（または `PARTIAL` / `BLOCKED`）へ更新し、変更ファイル・HEAD・実行コマンド・実ブラウザ結果・CI状態・保護確認・未確認・本人限定QA用配信資産（本体一式、bytes/SHA）を記録して push する。
