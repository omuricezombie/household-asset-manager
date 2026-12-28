# WALLET-HISTORY-UI-0294-R1-HANDOFF

- `task_id`: `WALLET-HISTORY-UI-0294-R1`
- `status`: `STARTED`
- `updated_at`: `2026-12-28T21:16:00Z`
- `base_main_sha`: `b8bedbdccebd61bdb5ebede3a9b76be6d378755a` (`v0.2.93`)
- `rollback_sha`: `ed58c91aa4de3101423d5fb4ef3825284fd612b3` (`v0.2.92`)
- `old_candidate_branch`: `candidate-wallet-history-r1`
- `old_candidate_sha`: `c6919ef45586155b35d3ec9c3202629b523c76d7`
- `candidate_branch`: `candidate-wallet-history-rebase-r1`
- `candidate_version`: `v0.2.94-candidate.1`
- `scope`:
  1. 旧候補 `c6919ef45586155b35d3ec9c3202629b523c76d7` の `transfer-ui.js` `showEditor` 局所修正のみを現行 `main` (`b8bedbdccebd61bdb5ebede3a9b76be6d378755a`) へ最小限移植し、「最近の移動」の「ATM出金済みを記録」ボタン押下時に編集欄が該当ボタン直下に出るよう修正（ATM出金計算・保存・DB構造・内部資金移動集計・キャラ・OCRは無変更）。
  2. 版表記 (`v0.2.94-candidate.1`)・SW cache・変更資産参照・テスト期待値整合。
  3. 匿名 fixture によるスマホ幅 360/390px 実ブラウザ検証＋既存財布回帰・JS構文・版/SW/オフラインゲート確認。
