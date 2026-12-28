# INSTANT-DELIVERY-RUNNER-R1-HANDOFF

- `task_id`: `INSTANT-DELIVERY-RUNNER-R1`
- `status`: `STARTED`
- `updated_at`: `2026-12-28T22:29:00Z`
- `base_main_sha`: `b8bedbdccebd61bdb5ebede3a9b76be6d378755a` (`v0.2.93`)
- `rollback_sha`: `ed58c91aa4de3101423d5fb4ef3825284fd612b3` (`v0.2.92`)
- `runner_branch`: `qa/instant-delivery-runner-r1`
- `target_candidate_branch`: `candidate-wallet-history-rebase-r1`
- `target_candidate_sha`: `4f34b373eaa82bf9db1e2d6ded42358f9350b687` (`v0.2.94-candidate.1`)
- `independent_qa_run_id`: `52394771526` (`PASS`)
- `independent_qa_receipt_run_id`: `52395071275` (`WAIT_HUMAN_QA`)
- `scope`:
  1. 非配信専用枝 `qa/instant-delivery-runner-r1` に定型実行基盤（固定 workflow / runner / 分離 config / 匿名 QA fixture template / 失敗例含む単体テスト）を構築。
  2. 実証対象 `v0.2.94-candidate.1` (`4f34b373eaa82bf9db1e2d6ded42358f9350b687`) 向けの `package-preview`（非配信・artifact ZIP生成＋CRC/SHA256/blob照合）を自己テストで確認し、実依頼 JSON は未送信で止める。
  3. GitHub API tree/commit による配信枝 blob 再利用手順・Cloudflare Access 事前確認事実/未確認区別・汎用AI委託設計レビューを記録。
