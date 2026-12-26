# PET-SNACK-ANIMAL-INTEGRATION-R1-INDEPENDENT-HANDOFF

- `task_id`: `PET-SNACK-ANIMAL-INTEGRATION-R1`
- `qa_role`: `INDEPENDENT_TECHNICAL_QA`
- `status`: `STARTED`
- `started_at`: `2026-12-26T13:35:00Z`
- `target_branch`: `candidate-pet-snack-animal-r1`
- `target_sha`: `ec14321f85e54a9f0fb1ad51f7a8f035d53eea80`
- `target_version`: `v0.2.91-candidate.1`
- `stable_sha`: `ec1bfe960b758fc8a1af8d320fd980b3fca8bf95`
- `evidence_branch`: `qa/pet-snack-animal-integration-r1`
- `producer_handoff_ref`: `docs/qa/PET-SNACK-ANIMAL-INTEGRATION-R1-HANDOFF.md` (`DONE_SELF_QA`, reused as producer self-QA reference only)

## 進捗状況
- `STARTED`: 固定HEAD `ec14321f85e54a9f0fb1ad51f7a8f035d53eea80` から独立技術QA専用ブランチ `qa/pet-snack-animal-integration-r1` を作成し、検証を開始しました。
- これから以下を実施し、結果を本ドキュメントに追記して再pushします：
  1. 差分8ファイルおよび `HANDOFF` 記載の SHA-256 / bytes の実ファイル照合
  2. R2仕様（花形クッキー・咀嚼1150ms＋喜び1100ms、`animal:baby` のみ、Lv3 food gain 2、他種族/段階 fallback、SW/版付き参照/新CSS組込整合、既存給餌/報酬/保存/DB仕様）の確認
  3. 未確認リスク中心の独立 Playwright 実行QA（通常・連打・snack/feed/brush競合、起床キュー取消、画面非表示/復帰、家具移動中/画面遷移、ホーム/相棒部屋、無効化/成長/データ復元/ロックによる残留タイマー・余分な保存の有無、匿名fixture＋実IndexedDB）
  4. 必要に応じた代表回帰確認、実行結果・証跡・未確認項目・採否案の記録
