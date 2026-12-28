# PET-DANCE-ANIMAL-INTEGRATION-R1-INDEPENDENT-HANDOFF

- `task_id`: `PET-DANCE-ANIMAL-INTEGRATION-R1`
- `qa_role`: `INDEPENDENT_TECHNICAL_QA`
- `status`: `STARTED`
- `started_at`: `2026-12-28T10:54:00Z`
- `target_candidate_branch`: `candidate-pet-dance-animal-r1`
- `target_candidate_sha`: `fd9ce4214fd2b594554a23fb3c38ef0c0f537c93`
- `target_version`: `v0.2.93-candidate.1`
- `stable_sha`: `ed58c91aa4de3101423d5fb4ef3825284fd612b3` (`main v0.2.92`)
- `rollback_sha`: `edac0c551c68fc41b38678d7edef2ba375afc753` (`v0.2.91`)
- `prototype_sha`: `553212452a7ec4203f599a609eca6025f5be2dde` (本人Human QA済み・再試験不要)
- `producer_handoff_ref`: `docs/qa/PET-DANCE-ANIMAL-INTEGRATION-R1-HANDOFF.md`
- `producer_ci_run`: `52277032347` (`qa/pet-dance-animal-integration-r1` @ `6782ab58882447e0b185667e53f1970b26aebd6d`)
- `evidence_branch`: `qa/pet-dance-animal-integration-r1-independent`

## 進捗状況
- `STARTED`: 固定候補HEAD `fd9ce4214fd2b594554a23fb3c38ef0c0f537c93` から独立技術QA専用ブランチ `qa/pet-dance-animal-integration-r1-independent` を新規作成し、検証を開始しました。
- 製品コードは無変更とし、以下を実施して結果を本ドキュメントに記録します：
  1. 実差分・ハッシュ照合、制作CI (`52277032347` / `6782ab58...`) の実製品ファイル同一性照合
  2. ダンス（`animal:baby` 限定、4方向→正面、左900→右900→hop800ms・リボン）、成長保留UI（360/390px・初回未選択/エラー上・保留下・再選択44px・重複なし・再起動/再選択・他種共通・新規保存キーなし）、競合/連打/睡眠起床/画面遷移/ホーム部屋/非表示復帰/データ置換/成長/ロック、reduced motion、他種/段階 fallback、Lv4/450pt・既存報酬3の一回加算/上限/永続化、既存ごはん/おやつ/絵本回帰、実匿名IndexedDB/DBスキーマ不変、SW版/キャッシュ/実オフラインの独立 Playwright + CI 検証
  3. AI Completion Gate R1 による独立QA新規完了イベントの1回通知および最終ハンドオフ記録
