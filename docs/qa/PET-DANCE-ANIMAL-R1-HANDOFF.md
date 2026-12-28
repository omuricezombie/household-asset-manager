# PET-DANCE-ANIMAL-R1-HANDOFF

- `task_id`: `PET-DANCE-ANIMAL-R1`
- `status`: `DONE_SELF_QA`
- `updated_at`: `2026-12-28 13:25:00 JST`
- `base_main_sha`: `ed58c91aa4de3101423d5fb4ef3825284fd612b3` (`main` / `v0.2.92`, rollback `v0.2.91` `edac0c551c68fc41b38678d7edef2ba375afc753`)
- `source_design_sha`: `1fb7692224708f3c3d1cdd5d3038e8ab5f160e9a` (`qa/pet-animal-baby-next-r1` / `docs/qa/PET-ANIMAL-BABY-NEXT-R1-HANDOFF.md`)
- `branch`: `prototype-pet-dance-animal-r1`
- `scope`: `animal:baby` 限定の「ダンス（Lv4 / 450pt / play / gain 3）」独立 HTML 試作。本体コード・採用画像13件・報酬/解放/成長/保存は一切無変更。

## 1. 実装概要
- `prototype/pet-dance-animal-r1/index.html`:
  - `animal:baby` 限定で、`front`/`left`/`back`/`right` いずれから開始してもダンス開始前に正面（`direction = 'front'`）へ向き直る（`caringBaby` 統一、追加転換アニメなし）。
  - 全身再生成なし・音声追加なしで、既存 `animal-base.webp` / `animal-face.webp`（表情切替）＋左右ステップ（`step-l` 900ms → `step-r` 900ms）＋中央ジャンプ締め（`hop` 800ms）＋軽量 SVG 視覚音符（`♪`/`♫`）による計 2600ms（短縮モード `0.2x = 520ms`）演出を実装。
  - 途中方向転換・他操作割込・連打・睡眠/起床・`visibilitychange`・`prefers-reduced-motion`・他種族フォールバック（`yokai:baby` は汎用 `play`）・30日リボン ON/OFF・部屋/ホーム表示切替・旧汎用 `play` 比較に対応。
- `prototype/pet-dance-animal-r1/build_human_qa_standalone.py`:
  - 全参照素材をインライン埋め込みした単体 HTML（`artifacts/pet-dance-animal-r1-human-qa.html`）を生成。
- `prototype/pet-dance-animal-r1/qa_dance_r1.py`:
  - 実 Playwright 自己QA スクリプト。

## 2. 自己QA結果 (`python3 prototype/pet-dance-animal-r1/qa_dance_r1.py`)
- `T0_protected_identity`: `PASS (13 files identical to ed58c91a)`
- `T1_4dir_front_turn_and_timing`: `PASS (normal=2.66s, fast 4-dir front-turn verified)`
- `T2_old_play_vs_dance_diff`: `PASS (diff_px=15386)`
- `T3_mid_dir_cancel_no_notes`: `PASS`（途中方向転換で即キャンセル・音符/タイマー残留なし）
- `T4_rapid_and_competing_actions`: `PASS`（5連打・`ball`/`snack`/`storybook`/`rest`/`idle` 割込）
- `T5_sleep_wake_and_cancel`: `PASS`（睡眠→ダンスで起床後正面ダンス、起床中方向転換キャンセルで残留なし）
- `T6_home_visibility_bond30_mobile`: `PASS`（ホーム表示、非表示復帰、リボン ON/OFF、390px オーバーフローなし）
- `T7_yokai_fallback`: `PASS`（`yokai:baby` は汎用 `play` へフォールバック、音符レイヤー非表示）
- `T8_reduced_motion`: `PASS`（`prefers-reduced-motion: reduce` でアニメ停止）
- `T9_standalone_file_uri`: `PASS`（`file://` 起動・左開始→正面転換完走、外部参照なし）
- `zero_runtime_errors`: `PASS`（console/page/HTTP>=400 エラー 0件）

## 3. 成果物一覧（Git ブランチ `prototype-pet-dance-animal-r1`）
| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `prototype/pet-dance-animal-r1/index.html` | 33675 | `76ed16593c12fe71faf096cc303cdd3a0d8cd60b4f0d22d8edad6d5609c9d5f3` |
| `prototype/pet-dance-animal-r1/build_human_qa_standalone.py` | 3870 | `bec3692e83011ba54c3f92d1315301b1fb1fd0a0ad8e46bda41cb2dae5489b0e` |
| `prototype/pet-dance-animal-r1/qa_dance_r1.py` | 16927 | `1c13729e00aec7e9631914d1617387bba698d02b914fae772115443c99d4691a` |
| `prototype/pet-dance-animal-r1/qa_report.json` | 5322 | `ba1b65cced8d51a4d3933c2632e465c22b50653871349fc3a450c69200e155b2` |

- 比較 PNG 13枚（`prototype/pet-dance-animal-r1/evidence/01..13_*.png`）も同ブランチに保全。

## 4. Google Drive 受け渡し（`kmndouasaki@gmail.com`, フォルダ `1FUzNujRDlCKGxImSops0f08ikKs_ol_x`, 非共有）
- `pet-dance-animal-r1-human-qa.html`
  - Drive ID: `1-f5FDzCvKgPxhTzxiI9Cf9FbXgQFIyFM`
  - Link: https://drive.google.com/file/d/1-f5FDzCvKgPxhTzxiI9Cf9FbXgQFIyFM/view
  - Bytes: `19940028`
  - SHA-256: `e97ffd31a3ba35de450a698acc3ad3a56524c382c05c0e6945e9574bf6266116`
- `pet-dance-animal-r1-qa-evidence.zip`
  - Drive ID: `1d6UWHYkOB4-PhaFL2m4ZDnoBVK5cU1TI`
  - Link: https://drive.google.com/file/d/1d6UWHYkOB4-PhaFL2m4ZDnoBVK5cU1TI/view
  - Bytes: `463580`
  - SHA-256: `c16c8770b90ca2dfbd2c521558f0bd8079c430c08cca8a230723b70ce1a5192b`

## 5. 再現コマンド & Human QA 要点
- 単体 HTML 再生成: `python3 prototype/pet-dance-animal-r1/build_human_qa_standalone.py <out.html>`（期待出力: `19940028` bytes, SHA-256 `e97ffd31a3ba35de450a698acc3ad3a56524c382c05c0e6945e9574bf6266116`）
- 自己QA 実行: `python3 prototype/pet-dance-animal-r1/qa_dance_r1.py`
- 未確認: 実 Android 端末での単体 HTML 目視・操作確認、および本番統合（別工程）。
- Human QA 要点:
  1. 「ダンス」と「旧汎用 play（pet-hop）」「ボール」との差別化（左右ステップ・小ジャンプ・表情・視覚音符）が自然で可愛いか。
  2. 左/後ろ/右から「ダンス」を押した際、開始前に正面へ向き直って自然に待機復帰するか。
  3. 30日リボン ON/OFF 両方で音符・顔・体が崩れないか。
