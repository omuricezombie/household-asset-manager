# PET-STORYBOOK-ANIMAL-INTEGRATION-R1-HANDOFF

- `task_id`: `PET-STORYBOOK-ANIMAL-INTEGRATION-R1`
- `status`: `STARTED`
- `updated_at`: `2026-12-27 11:58:15 JST`
- `base_main_sha`: `edac0c551c68fc41b38678d7edef2ba375afc753` (`v0.2.91`, rollback `v0.2.90` `ec1bfe960b758fc8a1af8d320fd980b3fca8bf95`)
- `source_r2_sha`: `0846eeab972a7fbc67fca4b661d0703f7a5d329e` (`prototype-pet-storybook-animal-r2`)
- `candidate_branch`: `candidate-pet-storybook-animal-r1`
- `candidate_version`: `v0.2.92-candidate.1`
- `cloudflare_prep_branch`: `qa/pet-storybook-animal-cloudflare-r1` (scheduled after candidate HEAD is fixed)
- `scope`: 絵本R2（`animal:baby` 正面読書・開始時正面転換・1150+1100+950=3200ms）を本体候補 `candidate-pet-storybook-animal-r1`（`v0.2.92-candidate.1`）へ統合し、差分限定 Playwright 自己QA＋代表回帰を実施。続けて固定 candidate HEAD から `qa/pet-storybook-animal-cloudflare-r1` に Cloudflare 実製品候補配信用 packager・allowlist・匿名 fixture 準備ページを構築・ローカル検証する（`human-qa-*` push/実配信・main変更・PR・tag/Release は禁止）。

## Plan
1. `edac0c55` の `pet-game.js` / `pet-game.css` / `pet-snack.css` / `index.html` / `service-worker.js` / `pet-illustration.js` のおやつ統合パターン・版表記・SW キャッシュを確認し、R2 正面絵本演出を `animal:baby` 限定で統合する（`v0.2.92-candidate.1`、DB名/DB_VERSION/schemaVersion 不変）。
2. 差分限定 Playwright 自己QA（キャンセル、reduced motion、ホーム/部屋、一度だけ報酬、匿名実 IDB、SW/版資産整合、他種族/段階 fallback）＋代表回帰を実行し、HANDOFF を更新して `candidate-pet-storybook-animal-r1` を push・固定する。
3. 固定 candidate HEAD から `qa/pet-storybook-animal-cloudflare-r1` を作成し、明示 allowlist・匿名 fixture 準備ページ・`scripts/build_qa_publish.py` を実装・ローカル実行検証し、結果を HANDOFF へ記録して push する。
