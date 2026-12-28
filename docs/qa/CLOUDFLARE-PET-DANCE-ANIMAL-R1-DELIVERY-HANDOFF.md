# CLOUDFLARE-PET-DANCE-ANIMAL-R1-DELIVERY-HANDOFF

- `task_id`: `CLOUDFLARE-PET-DANCE-ANIMAL-R1-DELIVERY`
- `status`: `DONE_SELF_QA`
- `updated_at`: `2026-12-28T05:17:00Z`
- `source_branch`: `prototype-pet-dance-animal-r1`
- `source_head`: `553212452a7ec4203f599a609eca6025f5be2dde`
- `source_handoff`: `docs/qa/PET-DANCE-ANIMAL-R1-HANDOFF.md` (`DONE_SELF_QA`)
- `main_sha`: `ed58c91aa4de3101423d5fb4ef3825284fd612b3` (`v0.2.92`)
- `rollback_sha`: `edac0c551c68fc41b38678d7edef2ba375afc753` (`v0.2.91`)
- `drive_source_id`: `1-f5FDzCvKgPxhTzxiI9Cf9FbXgQFIyFM` (`pet-dance-animal-r1-human-qa.html`)
- `artifact_integrity_ci`: `https://github.com/omuricezombie/household-asset-manager/actions/runs/52224042270` (`success`)

## 1. 配信ブランチ・配置実体（`human-qa-pet-dance-animal-r1`）
- `delivery_branch`: `human-qa-pet-dance-animal-r1`
- `delivery_commit`: `bd885e8ee93378e59a92b3305e330933769684c6`（`main` `ed58c91aa4de3101423d5fb4ef3825284fd612b3` 基点、1回のみ push）
- `output_file`: `qa-publish/index.html`（単体HTMLのため外部参照なし、25MiB上限内）
- `bytes`: `19940028`
- `sha256`: `e97ffd31a3ba35de450a698acc3ad3a56524c382c05c0e6945e9574bf6266116`（既存原本・Drive ID `1-f5FDzCvKgPxhTzxiI9Cf9FbXgQFIyFM` と完全一致）

## 2. Cloudflare Pages Preview デプロイ結果（GitHub Check）
- **GitHub Check**：`Cloudflare Pages` — `Deployed successfully`（https://github.com/omuricezombie/household-asset-manager/runs/161515740530）
- **Cloudflare Dashboard**：https://dash.cloudflare.com/?to=/4ad50b13c88e5a917e6e5c3c112cf991/pages/view/household-asset-manager/3c7e30f0-37aa-4e27-885a-e845815363c3
- **Hash Preview URL**：https://3c7e30f0.household-asset-manager.pages.dev
- **Branch Preview URL**：https://human-qa-pet-dance-animal-r1.household-asset-manager.pages.dev

## 3. 未認証アクセス拒否検証（GitHub Actions）
- **検証ブランチ**：`qa/cloudflare-pet-dance-animal-r1`（非配信・証跡専用、`paths-ignore: ['docs/qa/**']`、`permissions: contents: read`）
- **検証スクリプト / ワークフロー**：`scripts/verify_cloudflare_access_lock.py` / `.github/workflows/cloudflare-dance-delivery-verify.yml`
- **CI Run URL**：https://github.com/omuricezombie/household-asset-manager/actions/runs/52230186812
- **Verified CI Head SHA**：`b703062357e9fa023ed7e9fd18f4092fef7c5ebf` / Job ID: `161515988543` (`verify-access-lock`)
- **結論**：`completed` / `success`（所要 `8s`）
- **検証対象と判定基準**：
  - リダイレクト非追従（`NoRedirect`）・認証トークン非保存で未認証 `GET` を送信。
  - Hash URL（`https://3c7e30f0.household-asset-manager.pages.dev`）および Branch Alias URL（`https://human-qa-pet-dance-animal-r1.household-asset-manager.pages.dev`）双方の `/` および `/index.html`（計4エンドポイント）すべてが、Cloudflare Access の正当なリダイレクト（`301/302/303/307/308` で `Location` が `*.cloudflareaccess.com`）または明示的拒否（`401/403`）となり、`200`/`404`/タイムアウト/非Accessエラーが 0 件であることを確認（`Verify unauthenticated GET is rejected by Cloudflare Access` ステップ `success`、`cloudflare-access-verify` artifact アップロード済み）。
  - 注：VM 環境のネットワーク制限（`results-receiver.actions.githubusercontent.com` / `blob.core.windows.net` 接続不可）により、artifact JSON の中身およびステップ詳細ログ本文は VM から直接ダウンロード未実施。

## 4. 明確な区別・未確認項目・保護確認
- **確認済み**：
  - GitHub `human-qa-pet-dance-animal-r1` (`bd885e8ee93378e59a92b3305e330933769684c6`) の `qa-publish/index.html`（`19940028` bytes / SHA-256 `e97ffd31a3ba35de450a698acc3ad3a56524c382c05c0e6945e9574bf6266116`）は原本と完全一致。
  - Cloudflare Pages Check（`161515740530`）は `Deployed successfully`。
  - 未認証アクセス拒否 CI（`52230186812`）は `success`。
- **未確認**：
  - Cloudflare Access 認証後の実配信レスポンス body（SHA-256 / bytes）および実機ブラウザでの動作確認は、本人認証が必要なため **未確認**（本人 Human QA 対象）。
- **保護確認**：
  - `main` (`ed58c91aa4de3101423d5fb4ef3825284fd612b3`)・tag (`v0.2.92` / `v0.2.91`)・Release・rollback・既存試作ブランチ・既存 CI/イベント・実データ・Cloudflare 設定・Notion はすべて無変更。Request Review 維持。
