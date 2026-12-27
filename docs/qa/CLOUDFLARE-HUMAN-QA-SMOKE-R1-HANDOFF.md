# CLOUDFLARE-HUMAN-QA-SMOKE-R1-HANDOFF

- `task_id`: `CLOUDFLARE-HUMAN-QA-SMOKE-R1`
- `status`: `PARTIAL` (Cloudflare Pages 配信・GitHub Check・ローカル自己QAはすべて完了。ただし VM サンドボックスの `allowed_hosts` 制約により `*.pages.dev` への直接 HTTP 疎通・未認証 302/401/403 ヘッダ確認のみ外部環境/本人確認待ち)
- `updated_at`: `2026-12-27 11:43:00 JST`
- `base_main_sha`: `edac0c551c68fc41b38678d7edef2ba375afc753` (`v0.2.91`)
- `deploy_branch`: `human-qa-cloudflare-smoke-r1`
- `deploy_head_sha`: `06f0bcecc82feeb8b7e48877ae1dd8a472a04931` (1回のみ push)
- `handoff_branch`: `qa/cloudflare-human-qa-smoke-r1` (`human-qa-*` に該当しないため再配信を起こさない)

## 1. Delivered Files (`human-qa-cloudflare-smoke-r1` @ `06f0bcecc82feeb8b7e48877ae1dd8a472a04931`)
`git diff --name-only edac0c551c68fc41b38678d7edef2ba375afc753` は以下の2ファイルのみ（`qa-publish/` 外のソース・`main`・既存ブランチ・タグ・Release・本番は無変更）:

| File | Bytes | 25 MiB Limit | SHA-256 |
| --- | ---: | --- | --- |
| `qa-publish/index.html` | 7187 | OK (< 25 MiB) | `eede7c6a499f57486ab6f29da3df6190e0dea4c53802ed06b804d00663ddafe4` |
| `qa-publish/smoke-asset.json` | 206 | OK (< 25 MiB) | `90ac85229c3b45d2a8379776c06f46e5028893e3113868765093cdc79ee6181d` |

- `qa-publish/index.html` 機能:
  - 識別子表示 (`CLOUDFLARE-HUMAN-QA-SMOKE-R1`, `human-qa-cloudflare-smoke-r1`)
  - `window.location.origin` 表示
  - ボタン操作 (`#btnSmokeAction`: 合成カウンタ更新)
  - 匿名テスト専用 `localStorage` (`cf_qa_smoke_r1_storage`) および `IndexedDB` (`cf_qa_smoke_r1_idb` / store `smoke_kv`) の読み書き確認（本番 DB 名は一切不使用）
  - 同一オリジン `./smoke-asset.json` fetch 確認、外部通信なし

## 2. Local Playwright Self-QA (Pre-Push on `qa-publish/`)
- 結果: `PASS`
  - `smokeId`: `CLOUDFLARE-HUMAN-QA-SMOKE-R1`
  - `actionCount`: `1`
  - `localStorageOk`: `true`
  - `indexedDbOk`: `true`
  - `assetFetchOk`: `true`
  - 外部リクエスト: `0` 件、console/page/HTTP>=400 エラー: `0` 件

## 3. Cloudflare Pages Deployment & GitHub Check
- GitHub Check-run: `Cloudflare Pages`
  - Status / Conclusion: `completed` / `success` (`Deployed successfully!`)
  - Check-run URL: https://github.com/omuricezombie/household-asset-manager/runs/160923310950
  - Cloudflare Dashboard Logs: https://dash.cloudflare.com/?to=/4ad50b13c88e5a917e6e5c3c112cf991/pages/view/household-asset-manager/c584b869-2a20-4bcc-9cd8-47c97060870e
  - Hash Preview URL: https://c584b869.household-asset-manager.pages.dev
  - Branch Preview URL: https://human-qa-cloudflare-smoke-r1.household-asset-manager.pages.dev

## 4. Unauthenticated Access Protection Check Evidence
- **VM サンドボックス内 `curl`**:
  - `https://c584b869.household-asset-manager.pages.dev/`、`/smoke-asset.json`、`https://human-qa-cloudflare-smoke-r1.household-asset-manager.pages.dev/`、`/smoke-asset.json` の4件すべて `curl: (6) Could not resolve host`（VM の `allowed_hosts` 制限により `*.pages.dev` 名前解決・疎通不可）。
- **`google:browse` ツール確認**:
  - 上記4 URL すべて `"not able to access ... login requirements or sensitive information"` を返し、スモーク本文は一切取得不可（Access ログインゲートと整合するが、生 HTTP ステータス `302`/`401`/`403` や `Location` ヘッダ自体は非表示）。
- **未確認（外部環境/本人確認待ち）**:
  - `allowed_hosts` 外の端末/環境からの `curl -I` による未認証 HTTP `302` (`Location: *.cloudflareaccess.com/cdn-cgi/access/login/...`) または `401`/`403` の実ヘッダ確認。
  - 所有者メールでの Access 認証通過後、Android 等実機ブラウザでのボタン・`origin`・`localStorage`/`IndexedDB` 動作確認。

## 5. 将来の候補配信に向けた構成案（提案）
大容量の単体生成 HTML 等を毎回 Git にコミットせず、既存の Cloudflare Pages ネイティブ push 配信＋GitHub Actions 整合性チェックと両立させるための共通パッケージ案:

1. **ビルド時生成 / Allowlist 方式（Git 肥大化防止）**:
   - `qa-publish/` には**マニフェスト（`qa-manifest.json`: 対象候補ブランチ/SHA、allowlist ファイル一覧、期待 SHA-256・bytes）**または軽量エントリのみを置く。
   - **案A（Cloudflare Pages Build command 利用時）**: Build command を `python3 scripts/build_qa_publish.py` 等にし、リポジトリ内の軽量原画/ソース（例: `assets/hq-baby/*.webp` + 試作/候補 HTML）からビルド時に `qa-publish/` を組み立てる（単体HTMLの毎回コミット不要、25 MiB 上限チェックも同スクリプト内で実施）。
   - **案B（Build command なし維持時）**: `qa-publish/` へ allowlist で必要な静的ファイルのみを配置し、生成済み大容量単体 HTML は Git に含めず（引き続き Drive 受け渡し、または Pages 上では分割静的アセットとして配信）。1アセット 25 MiB 未満をスクリプトで事前検証する。
2. **既存 GitHub Actions 整合性チェックの再利用**:
   - `qa/*` ブランチ（`human-qa-*` パターン外）で `storybook-r1/r2-artifact-integrity.yml` と同様に、`qa-publish/` のファイル一覧・bytes・SHA-256・25 MiB 上限・保護対象（`main` 本番コード/DB/資産）無変更を検証する。
3. **共通配信パッケージ手順案**:
   1. 対象候補コミットから `human-qa-<feature>-r<N>` を切り、`qa-publish/` のみを 1 回 push（Cloudflare ネイティブ Preview 自動配信を発火）。
   2. 別ブランチ `qa/<feature>-r<N>` に `HANDOFF`（STARTED → 結果）と必要なら軽量整合性チェックを置き、証跡追記で `human-qa-*` の再ビルドを起こさない。
   3. GitHub `Cloudflare Pages` check-run から Preview URL / Branch URL を取得し、未認証 Access 保護確認後に本人へ共有する。
