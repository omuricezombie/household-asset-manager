# PET-STORYBOOK-ANIMAL-RELEASE-PREP-0292-HANDOFF

- `task_id`: `PET-STORYBOOK-ANIMAL-RELEASE-PREP-0292`
- `status`: `STARTED`
- `updated_at`: `2026-12-27 14:32:30 JST`
- `candidate_branch`: `candidate-pet-storybook-animal-r1`
- `candidate_head`: `4c96d75b6060f763f5fd2f0bb73084b38834e38b` (`v0.2.92-candidate.1`)
- `base_main_sha`: `edac0c551c68fc41b38678d7edef2ba375afc753` (`v0.2.91`, rollback `v0.2.90` `ec1bfe960b758fc8a1af8d320fd980b3fca8bf95`)
- `release_branch`: `release-v0292-pet-storybook-animal-r1`
- `target_version`: `v0.2.92`
- `scope`: `candidate-pet-storybook-animal-r1` (`4c96d75b6060f763f5fd2f0bb73084b38834e38b`) から `release-v0292-pet-storybook-animal-r1` を作成し、`v0.2.92` への版表記・`db.js` `APP_VERSION`・`service-worker.js` cache/URL・テスト期待値（旧 `0.2.91`→`0.2.92`、SW件数 `346`→`347`）のみ整合する。絵本ロジック・素材・DB schema/DB_VERSION=2/報酬/成長・他機能・Cloudflare配信コード混入・main merge・tag/Release・Pages変更は禁止。

## Plan
1. `index.html`、`db.js` (`APP_VERSION='0.2.92'`)、`service-worker.js` (`CACHE='household-asset-manager-v0.2.92'`、`./db.js?v=0292`)、および版固定テスト期待値（`tests/` 内 `0.2.91`→`0.2.92`、SW件数 `346`→`347`）を整合する。
2. `.github/workflows/{hq-integration-qa,pet-care-r12-qa,wallet-transfer-qa}.yml` に `release-v0292-pet-storybook-animal-r1` を追加し、正式CI 3本を実行する。
3. `main` 向け PR を作成（未マージで停止）、正式CI結果・差分 bytes/SHA-256・既存 `qa/release-observer-r1` を再利用した本番配信照合準備案・未確認事項を本 HANDOFF（`DONE_SELF_QA`）へ記録する。
