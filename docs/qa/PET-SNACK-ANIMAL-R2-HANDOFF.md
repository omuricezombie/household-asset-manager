# PET-SNACK-ANIMAL-R2-HANDOFF

- `task_id`: `PET-SNACK-ANIMAL-R2`
- `status`: `STARTED`
- `updated_at`: `2026-12-26 21:08:49 JST`
- `base_sha`: `cb295256c9a7fcde9a1cd8aacb1882a6910d2b40` (`prototype-pet-snack-animal-r1`)
- `branch`: `prototype-pet-snack-animal-r2`
- `scope`: R1完了成果からの局所修正（起床遷移中キャンセル・方向切替・待機復帰・非表示復帰境界、`prefers-reduced-motion` 時おやつアニメ停止・小物消失、Human QA用単体HTMLビルドスクリプト追加とローカル `file://` 動作確認）。既存R1ブランチ・`main`・candidate・tag・Release・Pages・実データ・Notion無変更。

## Plan
1. 実Playwrightで「睡眠→おやつ→起床中に方向変更」「睡眠→おやつ→起床中に待機へ戻す」を再現する。
2. `prototype/pet-snack-animal-r1/index.html` に対し、起床遷移キャンセル・方向切替・待機復帰・非表示復帰境界と `prefers-reduced-motion: reduce` 時のおやつ咀嚼/喜びhop停止・小物消失の局所修正を行う。
3. 影響範囲のみを対象とした追加Playwright QAを実行する。
4. Human QA用全参照素材埋め込み単体HTMLビルドスクリプト（`prototype/pet-snack-animal-r1/build_human_qa_standalone.py`）を作成し、ローカル `file://` 起動・動作・外部参照なしを実ブラウザで確認した上で、本HANDOFFを `DONE_SELF_QA` に更新してpushする。
