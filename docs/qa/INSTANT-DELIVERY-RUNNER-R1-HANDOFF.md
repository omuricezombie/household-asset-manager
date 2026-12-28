# INSTANT-DELIVERY-RUNNER-R1-HANDOFF

- `task_id`: `INSTANT-DELIVERY-RUNNER-R1`
- `status`: `DONE_SELF_QA`
- `updated_at`: `2026-12-28T22:32:30Z`
- `base_main_sha`: `b8bedbdccebd61bdb5ebede3a9b76be6d378755a` (`v0.2.93`)
- `rollback_sha`: `ed58c91aa4de3101423d5fb4ef3825284fd612b3` (`v0.2.92`)
- `runner_branch`: `qa/instant-delivery-runner-r1`
- `code_commit_head`: `427db5abe08be94d6e5d28771bf779ce89e211a2`
- `target_candidate_branch`: `candidate-wallet-history-rebase-r1`
- `target_candidate_sha`: `4f34b373eaa82bf9db1e2d6ded42358f9350b687` (`v0.2.94-candidate.1`)
- `independent_qa_run_id`: `52394771526` (`PASS`)
- `independent_qa_receipt_run_id`: `52395071275` (`WAIT_HUMAN_QA`)
- `reference_delivery_handoff`: `08e0036bbf1d9f3e8af004ad44cbef76fc104114` (`docs/qa/CLOUDFLARE-DANCE-0293C1-DELIVERY-R1-HANDOFF.md`, delivery `4bfc88c2a27c8e89caf99b3daa87a3e2db79ef39`, verify `fc9bcaba158b77c178f93eff20a5c7885a92bcc6`)

## 1. 実装ファイル一覧（`qa/instant-delivery-runner-r1` @ `427db5abe08be94d6e5d28771bf779ce89e211a2`）
| File | Bytes | SHA-256 | Role |
| --- | ---: | --- | --- |
| `.github/workflows/instant-delivery-runner.yml` | 2991 | `c4baa28eef01ecfc5663182d12f2a56932bad55993ec83478db1a4f59fd03808` | 固定 workflow（`contents: read`, `persist-credentials: false`, 公式 actions 固定, `retention-days: 14`, HANDOFF docs-only 変更除外） |
| `scripts/instant_delivery_config.json` | 642 | `020f88bf890cddcf648f9767b5b1a29ba0298022a506880d9628547b8dad6fc8` | 分離設定（許可 repo/branch/operation=`package-preview`、承認済み `source_sha` `4f34b373` のみ許可、25MiB 上限） |
| `scripts/instant_delivery_runner.py` | 16417 | `427e96a81cfcd78fb2ad731220663820c8a0bae890ca9ab8547a598882776994` | fail-closed 検証（`attempt=1`、fast-forward、単一親、単一 `A` 差分、`docs/qa/delivery-requests/<id>.json` 限定、重複 ID 拒否）＋ `package-preview`（blob SHA-1/SHA-256/SW/manifest/ZIP CRC 照合） |
| `scripts/wallet_qa_fixture_template.html` | 6221 | `00772d8e90cf38bf1567922ba0415ea26f7edf21ccd894db0807463c6cfecbe9` | 匿名財布・ATM 履歴 QA fixture（既存データ検出時は `REFUSED_EXISTING_DATA` で上書き拒否） |
| `tests/test_instant_delivery_runner.py` | 11541 | `05aa169aa1d38a7ed00976b9f715e78b343ebec3faa31a454d2bcd949388c71d` | 8件の単体テスト（未承認 SHA・重複 ID・範囲外パス・複数差分・既存依頼変更・`attempt!=1`・`ZERO_SHA`・不許可 operation・実候補 `4f34b373` `package-preview` ドライラン） |

## 2. セットアップ CI・Dry-Run 検証結果
- **GitHub Actions Run**：https://github.com/omuricezombie/household-asset-manager/actions/runs/52399554673
  - `runner-self-test` (Job `162084233447`): `completed` / `success` (`10s`) — `python -m unittest tests/test_instant_delivery_runner.py -v` **8/8 OK**
  - `package-preview-request` (Job `162084384389`): `completed` / `success` (`12s`) — 実依頼 JSON 未投入のため期待どおりスキップ
- **ローカル `package-dry-run` 実測値（`4f34b373eaa82bf9db1e2d6ded42358f9350b687`）**：
  - `runtime_file_count`: `344` / `total_packaged_files`: `345`（`+ qa-fixture.html`）
  - `total_bytes`: `75,227,130` / `max_file_bytes`: `3,255,068`（`under_25mib_limit: true`）
  - `zip_bytes`: `74,236,086` / `zip_sha256`: `293566335d0a1a5b76c8e9fa0f52cf27a9cbc8b6c73ac99ea20f0d69e9726988`
  - `crc_verified`: `true` / `artifact_retention_days`: `14`

## 3. ChatGPT 即時からの実依頼 JSON 例（未送信・1回のみ投入可能）
ChatGPT 即時（GitHub connector）から `qa/instant-delivery-runner-r1` へ以下 **1ファイルのみ**（`docs/qa/delivery-requests/req-wallet-0294c1-r1.json`）を新規追加 push すると、`instant-delivery-qa-publish` artifact（`qa-publish.zip`, `qa-publish-manifest.json`, `package_summary.json`、保持期限 14 日）が生成される。**本工程では未送信のまま停止（配信禁止遵守）。**

```json
{
  "request_id": "req-wallet-0294c1-r1",
  "repo": "omuricezombie/household-asset-manager",
  "target_branch": "qa/instant-delivery-runner-r1",
  "operation": "package-preview",
  "source_sha": "4f34b373eaa82bf9db1e2d6ded42358f9350b687",
  "candidate_version": "v0.2.94-candidate.1",
  "delivery_branch": "human-qa-wallet-0294c1"
}
```

## 4. GitHub API tree/commit による既存 blob 再利用手順・制約
- **手順（Git Data API）**：
  1. `qa-publish-manifest.json` の `files[]` から `path`（→ `qa-publish/<path>`）、`mode: "100644"`、`type: "blob"`、`sha: git_blob_sha1` を取得し、既存の 344 blob を再アップロードなしで再利用する。
  2. 新規生成された `qa-publish/qa-fixture.html` のみ `POST /repos/{owner}/{repo}/git/blobs` で 1 件作成する。
  3. `POST /repos/{owner}/{repo}/git/trees`（`base_tree` には基点 `main` または候補 commit の tree を指定し、`qa-publish/*` エントリを追加）→ `POST /git/commits` → `POST /git/refs`（`refs/heads/human-qa-wallet-0294c1` 作成）で 1 回のみ配信 push する。
- **入出力・制約**：
  - Git Data API を使えば 75 MB（344 ファイル）のローカル再転送が不要。単一ファイル 25 MiB 上限は `package-preview` で事前検証済み。
  - **コネクタ制約**：ChatGPT GitHub connector が単一ファイル書込（Contents API）や PR/読取のみを提供し `git/trees`・`git/refs` 書込を公開していない場合は、connector 単体では 344 ファイル一括 tree 作成ができない。その場合は従来どおり別実行環境（`git` / `gh api`）から `build_qa_publish`＋1回 push する経路へフォールバックする。

## 5. Cloudflare 現行構成 Access 保護（事実 vs 未確認）
- **既知事実（前回検証証跡）**：`CLOUDFLARE-DANCE-0293C1-DELIVERY-R1`（`fc9bcaba158b77c178f93eff20a5c7885a92bcc6`, CI `52283465890`）で `*.household-asset-manager.pages.dev`（Preview Include `human-qa-*`, `qa-publish` 出力, `main` 自動配信 OFF）に対する無認証 `GET` 345 パス全件拒否を確認済み。
- **未確認**：VM 環境の DNS 制限（`*.pages.dev` 疎通不可）および Cloudflare API トークン非保有のため、本セッションでのライブ Cloudflare 設定・実応答の直接再照会は **未確認**（設定無変更）。

## 6. 汎用 AI 委託の限界・次の一手の設計レビュー
- **前提（再実行なし）**：共通正本の限定 SDK 成功（`private ai-development-sandbox qa/ag-sdk-delegation-r1`, setup `84eb176dee63a04973abfcd1da2cb2115886e8a7`, `gemini-3.1-flash-lite`, `google-antigravity==0.1.24`, 1 call / 2048 tokens, `optional-refund` のみ, tools/subagents なし, R4 自動受領 `52203688514`）。一時 secret の恒久利用には別承認が必須、既存 Remote Agents API/CLI 制御は未確立。
- **将来の設計/コード修正候補（`固定ソース + 許可ファイル + パッチ artifact + 独立 QA`）への拡張評価**：
  - **現実的判断**：本定型 runner（`package-preview` 決定論的処理）とは分離し、AI 呼び出しは「許可ファイル限定・unified diff `.patch` artifact 出力のみ（ブランチへ直接コミットしない）」に留め、適用・テストは別の独立 QA ゲートへ渡す設計が現実的。
  - **工数**：中規模（`allowed_files` / `patch_max_bytes` スキーマ拡張、パッチ適用＋構文/単体テスト検証ステップ、独立 QA 連携の整備）。
  - **リスク**：`tools/subagents` なし・2048 tokens 上限では複数ファイル横断修正や文脈不足による壊れたパッチ生成リスクが高い。また、パッチ生成成功と独立 QA 合格を混同するリスクがある。
  - **他プロジェクト適用条件・無権限拡大の代替**：単一モジュール・決定的テスト完備の課題に限定適用し、権限拡大の代替として `contents: read`・`persist-credentials: false`・artifact-only 出力・人間/独立 QA 承認ゲートを維持する。

## 7. 保護確認・次工程
- **保護確認**：`main`（`b8bedbd`）・`v0.2.93`・`v0.2.92`・`candidate-wallet-history-rebase-r1`（`4f34b373`）・`human-qa-*`（未作成/未push）・Release・Pages・Cloudflare 設定・過去イベント・Notion・実データは無変更。Request Review 維持。
- **次工程**：本人または ChatGPT 即時からの `req-wallet-0294c1-r1.json` 1件投入（`package-preview` 実行確認）、および別指示による限定配信・実機 Human QA。
