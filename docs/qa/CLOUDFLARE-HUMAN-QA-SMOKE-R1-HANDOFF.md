# CLOUDFLARE-HUMAN-QA-SMOKE-R1-HANDOFF

- `task_id`: `CLOUDFLARE-HUMAN-QA-SMOKE-R1`
- `status`: `STARTED`
- `updated_at`: `2026-12-27 11:34:50 JST`
- `base_main_sha`: `edac0c551c68fc41b38678d7edef2ba375afc753` (`v0.2.91`)
- `deploy_branch`: `human-qa-cloudflare-smoke-r1` (single-push target for Cloudflare Pages Preview `human-qa-*`, Build output `qa-publish`)
- `handoff_branch`: `qa/cloudflare-human-qa-smoke-r1` (kept separate from `human-qa-*` so evidence updates do not trigger redundant Cloudflare Pages builds)
- `scope`: 合成データのみの小型静的スモーク（`qa-publish/index.html` + `qa-publish/smoke-asset.json`）を `human-qa-cloudflare-smoke-r1` へ1回のみ push し、Cloudflare Pages Preview 配信・GitHub deployment/check・未認証アクセスの Cloudflare Access 保護・25MiB上限・既存保護対象無変更を検証する。将来の候補配信におけるビルド時生成/allowlist方式・整合性チェック再利用案も記録する。

## Plan
1. `edac0c551c68fc41b38678d7edef2ba375afc753` から `human-qa-cloudflare-smoke-r1` を作成し、`qa-publish/index.html` と `qa-publish/smoke-asset.json` を作成してローカル Playwright で動作（識別子・ボタン・origin表示・匿名テスト用 localStorage/IndexedDB・外部通信なし）を確認する。
2. 成果物 SHA-256 / bytes / 25MiB未満 / `qa-publish/` 外のソース非混入 / `main` 等無変更を確認した上で、`human-qa-cloudflare-smoke-r1` を 1 回だけ push する。
3. GitHub deployments / check-runs から Cloudflare Pages Preview 配信結果・URL を確認し、未認証 HTTP アクセスが Cloudflare Access へリダイレクトまたは拒否されること（index・任意資産、hash URL / branch alias）を検証する。
4. 結果および将来候補配信手順案を本 HANDOFF（`DONE_SELF_QA` / `PARTIAL` / `BLOCKED`）へ記録し、`qa/cloudflare-human-qa-smoke-r1` へ push する。
