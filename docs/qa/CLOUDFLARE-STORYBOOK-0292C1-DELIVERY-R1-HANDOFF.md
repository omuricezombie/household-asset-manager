# CLOUDFLARE-STORYBOOK-0292C1-DELIVERY-R1-HANDOFF

- `task_id`: `CLOUDFLARE-STORYBOOK-0292C1-DELIVERY-R1`
- `status`: `DELIVERED_AND_ACCESS_VERIFIED`
- `updated_at`: `2026-12-27T05:05:30Z`
- `candidate_branch`: `candidate-pet-storybook-animal-r1`
- `candidate_sha`: `4c96d75b6060f763f5fd2f0bb73084b38834e38b`
- `candidate_version`: `v0.2.92-candidate.1`
- `delivery_prep_sha`: `22b1d306eaef0f1a93030b99dec3488738a7f7bf` (`qa/pet-storybook-animal-cloudflare-r1`)
- `main_sha`: `edac0c551c68fc41b38678d7edef2ba375afc753` (`v0.2.91`)
- `rollback_sha`: `ec1bfe960b758fc8a1af8d320fd980b3fca8bf95` (`v0.2.90`)
- `independent_qa_ci`: `https://github.com/omuricezombie/household-asset-manager/actions/runs/52056363520` (`PASS_TECHNICAL_QA`)

## 1. 配信ブランチ・パッケージ実体（`human-qa-storybook-0292c1`）
- `delivery_branch`: `human-qa-storybook-0292c1`
- `delivery_commit`: `1e2dcbe44ffabb5ddf1891283b1b50c9aeceb9b5`（`22b1d306eaef0f1a93030b99dec3488738a7f7bf` 基点、1回のみ push）
- `output_directory`: `qa-publish/`（repo root 直下の `qa-publish/` に格納、既存 Cloudflare Pages 設定に一致）
- **生成コマンド**：`python3 scripts/build_qa_publish.py --out qa-publish --candidate-sha 4c96d75b6060f763f5fd2f0bb73084b38834e38b`
- **パッケージ検証結果**：
  - `runtime_file_count`: `343` / `total_packaged_files`: `344`（`+ qa-fixture.html`）
  - `total_bytes`: `75,216,099` / `max_file_bytes`: `3,255,068`（25MiB上限内）
  - `all_runtime_sha256_verified`: `true`（`qa-fixture.html` 以外の原本ファイルは `4c96d75b` と完全同一、実データなし）

## 2. Cloudflare Pages Preview デプロイ結果（GitHub Check）
- **GitHub Check**：`Cloudflare Pages` — `Deployed successfully`（https://github.com/omuricezombie/household-asset-manager/runs/160971425848）
- **Cloudflare Dashboard**：https://dash.cloudflare.com/?to=/4ad50b13c88e5a917e6e5c3c112cf991/pages/view/household-asset-manager/6285d8ba-7631-48fc-9b89-3b25ce4c3d0d
- **Hash Preview URL**：https://6285d8ba.household-asset-manager.pages.dev
- **Branch Preview URL**：https://human-qa-storybook-0292c1.household-asset-manager.pages.dev
- **匿名 Fixture URL**：https://human-qa-storybook-0292c1.household-asset-manager.pages.dev/qa-fixture.html

## 3. 未認証アクセス拒否検証（GitHub Actions）
- **検証ブランチ**：`qa/cloudflare-storybook-0292c1-delivery-r1`（非配信・証跡専用、`paths-ignore: ['docs/qa/**']`、`permissions: contents: read`）
- **検証スクリプト / ワークフロー**：`scripts/verify_cloudflare_access_lock.py` / `.github/workflows/cloudflare-storybook-delivery-verify.yml`
- **CI Run URL**：https://github.com/omuricezombie/household-asset-manager/actions/runs/52060365300
- **Head SHA**：`bc1136b4944593a1588ab96919ab3bfe037b27e0` / Job ID: `160971749662` (`verify-access-lock`)
- **結論**：`completed` / `success`（所要 `41s`）
- **検証根拠**：
  - リダイレクト非追従（`NoRedirect`）・認証トークン非保存で未認証 `GET` を送信。
  - Hash URL（`6285d8ba...`）および Branch Alias URL（`human-qa-storybook-0292c1...`）双方の主要11エンドポイント（計22件：`/, /index.html, /qa-fixture.html, /pet-game.js?v=0292, /pet-storybook.css?v=0292, /pet-illustration.js?v=0292, /db.js?v=0291, /service-worker.js, /manifest.webmanifest, /icon-192.png, /assets/hq-baby/animal-base.webp?v=0280`）および `qa-publish/` 全344パス（allowlist 343 + `qa-fixture.html`）すべてが、Cloudflare Access の正当な `302`（`Location` が `*.cloudflareaccess.com`）または明示的 `401/403` で拒否され、`200`/`404`/タイムアウト/非Accessエラーは **0件** であることを確認（exit 0）。

## 4. 明確な区別・未確認項目・留意事項
- **GitHub tree/原本一致 vs 実配信Check vs 実配信レスポンス**：
  - GitHub `human-qa-storybook-0292c1` (`1e2dcbe`) の `qa-publish/`（344ファイル / 75,216,099 B）は `4c96d75b` 原本と SHA-256 完全一致。
  - Cloudflare Pages Check（`1e2dcbe`）は `Deployed successfully`。
  - Cloudflare Access 認証後の実配信ボディ SHA-256 / bytes は所有者認証が必要なため **未確認**。
- **対象外・版表記の留意**：
  - `receipt-ocr/assets/*.gz` 等の遅延ロードOCR資産は `qa_publish_allowlist.json` の対象外。
  - `db.js` の `APP_VERSION` は旧値 `'0.2.91'` のまま無変更（候補画面表示 `v0.2.92-candidate.1` および SW キャッシュ名 `household-asset-manager-v0.2.92-candidate.1` は正しく更新済み）。
- **保護確認**：`main`・tag・Release・候補ブランチ・既存ブランチ・本番・DB・Notion・Cloudflare設定は無変更。Request Review 維持。
