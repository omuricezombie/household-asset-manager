# AI-COMPLETION-NOTIFY-R1-HANDOFF

- `task_id`: `AI-COMPLETION-NOTIFY-R1`
- `status`: `DONE_SELF_QA`
- `updated_at`: `2026-12-27 15:58:00 JST`
- `base_main_sha`: `ed58c91aa4de3101423d5fb4ef3825284fd612b3` (`v0.2.92`)
- `branch`: `qa/ai-completion-notify-r1`
- `workflow_name`: `AI Completion Gate R1` (`.github/workflows/ai-completion-gate-r1.yml`)
- `scope`: 最終完了通知集約の独立 PoC。既存 CI・`main`・tag・Release・Pages・Cloudflare・製品コード・Gmail 設定・Notion は一切無変更。

## 1. 既存 Actions 発火条件の事前確認
- `.github/workflows/hq-integration-qa.yml`、`pet-care-r12-qa.yml`、`wallet-transfer-qa.yml` はすべて明示的な `branches:` 列挙（`qa/ai-completion-notify-r1` を含まない）であるため、`qa/ai-completion-notify-r1` への push で不要な既存 CI は一切起動しない。
- 新規ワークフロー `.github/workflows/ai-completion-gate-r1.yml` は `branches: [qa/ai-completion-notify-r1]` かつ `paths: ['docs/qa/completion-events/*.json']` のみに限定し、最小権限 `contents: read` / `actions: read` で動作する。

## 2. 成果物一覧（単一コミットで push）
| File | Bytes | SHA-256 | Role |
| --- | ---: | --- | --- |
| `.github/workflows/ai-completion-gate-r1.yml` | 1014 | `72679d3eca4d3e48c20e3b42269f6d673bf5d2f3b85bbce58f04344abd31790d` | `AI Completion Gate R1` ワークフロー（`contents: read`, `actions: read`） |
| `scripts/verify_ai_completion_gate.py` | 11203 | `939e23739df91df1c7da41544979604305a479d28d7bc7793908aad8bd6fb41b` | 汎用・読み取り専用イベント/証跡/CI照合スクリプト |
| `tests/test_ai_completion_gate.py` | 5895 | `1cb463abbb5078e51527f43a5a3321a6d2c6f39b1866cc139bafb2b008b06ef0` | 匿名 fixture 単体テスト（6項目） |
| `docs/qa/completion-events/v0292-final.json` | 1843 | `77dd513bbaf115de0081bd9c5f5ae72fdb420686664e7004a64e2af904418478` | `v0.2.92` 本番最終完了イベント JSON |
| `docs/qa/AI-COMPLETION-NOTIFY-R1-HANDOFF.md` | - | - | 本運用・設計・移植・Gmail フィルタ案文書 |

## 3. ローカル事前検証結果
- `python3 -m unittest -v tests/test_ai_completion_gate.py`: **6/6 OK**
  - `DONE_SELF_QA` / `QA_READY` / `DONE` / `PARTIAL` / `BLOCKED` 受理
  - 非 terminal (`STARTED`, `IN_PROGRESS`, `RUNNING`, 空文字) 拒否
  - HANDOFF 欠落・不正 SHA 拒否
  - `main` / tag 不変条件不一致拒否
  - 失敗 (`failure`) / 取消 (`cancelled`) / 未完了 (`in_progress`) / `head_sha`・`branch` 不一致 CI 拒否
  - 複数ファイル間での重複 `event_id` 拒否、および `run_attempt > 1` 再実行拒否
- `python3 scripts/verify_ai_completion_gate.py --event docs/qa/completion-events/v0292-final.json --repo omuricezombie/household-asset-manager`: **PASS**
  - `handoff_ref`: `ca943fb618ce65c4d3cb4d85b9dbfd1594f06282` / `docs/qa/PET-STORYBOOK-ANIMAL-RELEASE-0292-FINAL-HANDOFF.md` 実在確認
  - `invariants`: `main` == `ed58c91aa4de3101423d5fb4ef3825284fd612b3`, `v0.2.92` == `ed58c91aa4de3101423d5fb4ef3825284fd612b3`
  - `expected_runs`: `52068875982`, `52068876035`, `52068876070`, `52068874930`, `52069854243`（`0e6c6136b1ed7ecece637e5e88696385153b3883`）すべて `completed` / `success`

## 4. 重複検知・メール配送限界・未観測状態の扱い
- **永続的な重複排除は保証しない**:
  - 1イベント＝1新規ファイル push を前提とし、`check_duplicate_event_ids()` で同ディレクトリ内の `event_id` 重複を拒否、また `GITHUB_RUN_ATTEMPT > 1` で手動再実行時の二重 `PASS` を拒否する。
  - ただし GitHub Actions の再実行失敗時は「失敗通知メール」が別途飛び得るほか、GitHub → Gmail 間のメール配送そのものの再送や複数受信経路の完全重複排除は GitHub Actions 側では保証できない。
- **権限レビュー待ち・ハング**:
  - 本ゲートは `completed` な実測 run のみを検証する。実行中・承認待ち・応答停止（ハング）は代理報告せず、別途 `stale` / 不明扱いとし、未観測を `success` 扱いしない。

## 5. 他リポジトリへの移植手順 & Gmail フィルタ案
- **移植手順**:
  1. `scripts/verify_ai_completion_gate.py` と `tests/test_ai_completion_gate.py` をそのままコピー（リポジトリ固有のハードコードなし）。
  2. `.github/workflows/ai-completion-gate-r1.yml` の `branches`（例: `qa/ai-completion-notify-*`）を設定（`name: AI Completion Gate R1` を維持）。
  3. 完了時に `docs/qa/completion-events/<task>.json` へ `repo`, `task_id`, `terminal_result`, `handoff_ref`, `invariants`, `expected_runs` を書いて 1 回 push する。
- **Gmail フィルタ案（途中 CI 成功メールと区別し他 repo のメールを失わない）**:
  - 対象外（途中 CI のみを抑制したい場合）:
    - 条件例: `from:(notifications@github.com) subject:("[omuricezombie/household-asset-manager]") -subject:("AI Completion Gate R1") ("All checks have passed" OR "Run succeeded")` → ラベル付与＋アーカイブ（受信トレイを汚さず、失敗メールや他リポジトリのメールは受信トレイに残す）。
  - 最終完了通知（Webhook / 重要ラベル連携用）:
    - 条件例: `from:(notifications@github.com) subject:("[omuricezombie/household-asset-manager]") subject:("AI Completion Gate R1") "Run succeeded"` → 重要マーク / 専用ラベル付与 / 将来の 1 枠 Webhook トリガー対象。
