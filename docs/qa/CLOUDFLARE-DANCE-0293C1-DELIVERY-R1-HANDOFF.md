# CLOUDFLARE-DANCE-0293C1-DELIVERY-R1-HANDOFF

- `task_id`: `CLOUDFLARE-DANCE-0293C1-DELIVERY-R1`
- `status`: `DELIVERED_AND_ACCESS_VERIFIED`
- `updated_at`: `2026-12-28T11:17:00Z`
- `candidate_branch`: `candidate-pet-dance-animal-r1`
- `candidate_sha`: `fd9ce4214fd2b594554a23fb3c38ef0c0f537c93`
- `candidate_version`: `v0.2.93-candidate.1`
- `independent_qa_handoff`: `docs/qa/PET-DANCE-ANIMAL-INTEGRATION-R1-INDEPENDENT-HANDOFF.md` (`2954a2b28f1e8f23082ee2a954bc6705fb026d2c`, CI `52280561825` / job `161679554738` `success`)
- `main_sha`: `ed58c91aa4de3101423d5fb4ef3825284fd612b3` (`v0.2.92`)
- `rollback_sha`: `edac0c551c68fc41b38678d7edef2ba375afc753` (`v0.2.91`)

## 1. 配信ブランチ・パッケージ実体（`human-qa-pet-dance-0293c1`）
- `delivery_branch`: `human-qa-pet-dance-0293c1`
- `delivery_commit`: `4bfc88c2a27c8e89caf99b3daa87a3e2db79ef39`（`fd9ce4214fd2b594554a23fb3c38ef0c0f537c93` 基点、1回のみ push）
- `output_directory`: `qa-publish/`（repo root 直下の `qa-publish/` に格納、既存 Cloudflare Pages 設定に一致）
- **パッケージ検証結果**：
  - `sw_urls`: `348`（`service-worker.js` `FILES` 全件、`pet-dance.css?v=0293` 含む）
  - `runtime_file_count`: `344`（SW正規化 `343` + `service-worker.js`）
  - `total_packaged_files`: `345`（`+ qa-fixture.html`）
  - `total_bytes`: `75,227,632` / `max_file_bytes`: `3,255,068`（25MiB/ファイル上限内）
  - `all_runtime_sha256_verified`: `true`（`qa-fixture.html` 以外の全344実行ファイルは `fd9ce421` と SHA-256/bytes 完全一致、実データなし）

## 2. Cloudflare Pages Preview デプロイ結果（GitHub Check）
- **GitHub Check**：`Cloudflare Pages` — `Deployed successfully`（https://github.com/omuricezombie/household-asset-manager/runs/161688666736）
- **Cloudflare Dashboard**：https://dash.cloudflare.com/?to=/4ad50b13c88e5a917e6e5c3c112cf991/pages/view/household-asset-manager/6cb9c8ca-1be6-422b-b9c0-36acfc8c8bad
- **Hash Preview URL**：https://6cb9c8ca.household-asset-manager.pages.dev
- **Branch Preview URL**：https://human-qa-pet-dance-0293c1.household-asset-manager.pages.dev
- **匿名 Fixture URL**：https://human-qa-pet-dance-0293c1.household-asset-manager.pages.dev/qa-fixture.html

## 3. 未認証アクセス拒否検証（GitHub Actions）
- **検証ブランチ**：`qa/cloudflare-dance-0293c1-delivery-r1`（非配信・証跡専用、`paths-ignore: ['docs/qa/**']`、`permissions: contents: read`）
- **検証スクリプト / ワークフロー**：`scripts/verify_cloudflare_dance_access_lock.py` / `.github/workflows/cloudflare-dance-0293c1-delivery-verify.yml`
- **CI Run URL**：https://github.com/omuricezombie/household-asset-manager/actions/runs/52283465890
- **Head SHA**：`fc9bcaba158b77c178f93eff20a5c7885a92bcc6` / Job ID: `161689099150` (`verify-access-lock`)
- **結論**：`completed` / `success`（所要 `29s`）
- **検証根拠**：リダイレクト非追従（`NoRedirect`）・認証トークン非保存で、Hash URL・Branch URL 双方の主要12パス（計24件）および `qa-publish/` 全345パスへの未認証 `GET` がすべて Cloudflare Access の正当な `302`（`Location: *.cloudflareaccess.com`）または明示的 `401/403` で拒否され、`200`/`404`/タイムアウト/非Accessエラーは **0件** であることを確認。

## 4. 匿名 Fixture 操作手順（本人限定 Human QA）
1. Cloudflare Access 認証済みブラウザで https://human-qa-pet-dance-0293c1.household-asset-manager.pages.dev/qa-fixture.html を開く（プレビュー専用オリジン、実家計データなし）。
2. 目的に応じてボタンを押下：
   - **「匿名 Fixture 投入 (成長保留済み)」**：`animal:baby`・Lv4/500pt（ダンス解放）・30日リボン・`deferred: true` を投入（お世話ボタン下に成長保留UIが表示される状態）。
   - **「匿名 Fixture 投入 (初回成長選択)」**：同条件で `deferred: false` を投入（お世話ボタン上に初回成長選択パネルが表示される状態）。
   - 既にデータが存在する場合は `REFUSED_EXISTING_DATA` で上書きを拒否する。
3. 「アプリを開く (./index.html)」から相棒画面へ進み、ダンス（`animal:baby`・4方向→正面・左900→右900→hop800ms・リボン）および成長保留UIを確認する。

## 5. 未確認項目・保護確認
- **未確認**：Cloudflare Access 認証後の実配信ボディ SHA-256 / bytes（所有者認証が必要なため未確認）、実機 Android / 本人目視 Human QA、`receipt-ocr/assets/*.gz` 遅延資産（対象外）、`db.js` `APP_VERSION` の正式化時 `0.2.93` 更新（候補時点では `0.2.92`）。
- **保護確認**：`main`・`candidate-pet-dance-animal-r1`・tag・Release・rollback・本番・実データ・Cloudflare設定・Notion・既存CI/既存イベントは無変更。Request Review 維持。
