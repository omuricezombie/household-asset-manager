# PET-STORYBOOK-ANIMAL-R1-HANDOFF

- `task_id`: `PET-STORYBOOK-ANIMAL-R1`
- `status`: `DONE_SELF_QA`
- `updated_at`: `2026-12-27 10:16:09 JST`
- `base_main_sha`: `edac0c551c68fc41b38678d7edef2ba375afc753` (`v0.2.91`, rollback `v0.2.90` `ec1bfe960b758fc8a1af8d320fd980b3fca8bf95`)
- `branch`: `prototype-pet-storybook-animal-r1`
- `scope`: 動物風幼体（`animal:baby`）の絵本遊び（`storybook` Lv1/`calm`/gain2）独立試作 r1。全身再生成なし、本体コード・`main`・tag・Release・Pages・実データ・Notion無変更。

## 1. 試作設計（既存素材再利用・4方向配置）
- **再利用した既存仕様・素材**:
  - `pet-game.js` L25 `{id:'storybook', label:'絵本遊び', icon:'▣', level:1, type:'calm', gain:2, categories:['趣味費','漫画・本','娯楽費'], reply:'物語に夢中になっている。'}`（3200ms `calm` 尺・他種族フォールバック維持）。
  - `assets/hq-baby/animal-base.webp`（4方向）、`animal-face.webp`（5コマ: `25%` 伏し目視線 / `50%` 穏やかな笑顔閉眼 / `0%` 開眼）、`animal-motion.webp`、`assets/bond30/baby-animal.svg`（胸元リボン `y≈117..140`）、`pet-snack.css`（R2維持）。
- **独立レイヤー（`.pet-care-storybook`）と3段階モーション（計 3,200ms、短縮テスト 0.2x = 640ms）**:
  1. `read`（0〜1150ms）: 開いた絵本が足元に自然に現れ、視線を落とす（正面 `animal-face.webp` `25%`、身体前傾）。
  2. `page`（1150〜2250ms）: `.pet-storybook-page` による小さなページめくり（`rotateY`）＋自然な瞬き。
  3. `react`（2250〜3200ms）: 穏やかな反応（正面 `50%` 笑顔＋`♪` エモート）後、絵本が閉じて通常 `idle` へ復帰。
- **4方向描画順序・干渉回避**:
  - `front`: 足元手前（`left:55px; top:138px; z-index:3`）、胸元30日リボン（`y≈117..140`）と非干渉。
  - `left` / `right`: 進行側足元手前（`z-index:3`, `±6deg`）。
  - `back`: 胴体輪郭の背面（`z-index:-1`）に配置し、前後関係を自然に維持。

## 2. Playwright QA 実行結果（`python3 prototype/pet-storybook-animal-r1/qa_storybook_r1.py`）
- `T0_protected_identity`: **PASS**（`pet-game.js` / `pet-game.css` / `pet-snack.css` / `pet-illustration.js` / `db.js` / `index.html` / `service-worker.js` / `animal-*.webp` / `baby-animal.svg` 計12ファイルが `edac0c55` と SHA-256 完全一致）
- `T1_normal_3200ms_complete_idle`: **PASS**（`read → page → react → idle` 3.2s完走・待機復帰）
- `T2_old_calm_vs_storybook_diff`: **PASS**（旧 `calm` 対照とのピクセル差 `diff_px=2415`）
- `T3_4dir_layering`: **PASS**（`front/left/right` `z-index:3`, `back` `z-index:-1`）
- `T4_rapid_switch_and_snack_preserved`: **PASS**（連打・途中切替 `storybook→snack→feed→rest→idle` で残留なし・おやつR2維持）
- `T5_sleep_wake_and_cancel`: **PASS**（睡眠中 `.pet-care-storybook` 非表示、起床中方向変更で `sleepState=''` キャンセル、通常起床→完走復帰）
- `T6_home_view_and_visibility`: **PASS**（ホーム相当 `.pet-small` 表示・`visibilitychange` 非表示→復帰正常）
- `T7_mobile_390_and_bond30`: **PASS**（`390×844` 横溢れなし・30日リボン ON/OFF 正常）
- `T8_yokai_fallback`: **PASS**（`yokai:baby` で既存 `calm` へ安全フォールバック）
- `T9_reduced_motion`: **PASS**（`prefers-reduced-motion: reduce` でアニメ停止・ページめくり非表示・絵本静止表示）
- `T10_standalone_file_uri`: **PASS**（`artifacts/pet-storybook-animal-r1-human-qa.html` の `file://` 直開きで外部リクエスト0件・動作確認）
- `zero_runtime_errors`: **PASS**（console/page error・HTTP 4xx/5xx 各0件）
- 目視確認：`03_storybook_front_read.png` / `05_storybook_front_react.png` / `06_storybook_left.png` / `07_storybook_back.png` / `08_storybook_right.png` を直接閲覧し、伏し目・穏やか笑顔・4方向位置と重なり・30日リボン非干渉を確認。

## 3. 成果ファイル・Drive 保全一覧
### GitHub 試作ブランチ（`prototype-pet-storybook-animal-r1`）
| パス | bytes | SHA-256 |
|---|---:|---|
| `prototype/pet-storybook-animal-r1/index.html` | 37,077 | `6aa471b172bd2b077b388de5b5a1682f527a96f66b1700c2dfd11e35f082dd34` |
| `prototype/pet-storybook-animal-r1/build_human_qa_standalone.py` | 3,877 | `5e8169d758547ea28f6e79f63f4725942b8753e4f4b1116c40ba6c7c86c9e98f` |
| `prototype/pet-storybook-animal-r1/qa_storybook_r1.py` | 14,766 | `236b862e26fb05a8cc62c0b88d8bf2e40a7a9b41ed14a050335732f1c7a4e473` |
| `prototype/pet-storybook-animal-r1/qa_report.json` | 4,655 | `a012754a50c1f9b1967be7190a587e22acde33e4c85f90de824b3cf622855369` |
| `prototype/pet-storybook-animal-r1/evidence/01_idle_front_bond30.png` | 39,347 | `ef40a86dba3b033feeffcba5c9df247d8372ca38f25ee4145050073a76d02c27` |
| `prototype/pet-storybook-animal-r1/evidence/02_old_calm_rest.png` | 39,296 | `806f08812e9781c3a88fcf60cec575531ba7450d28195553cab872f0cc5a536f` |
| `prototype/pet-storybook-animal-r1/evidence/03_storybook_front_read.png` | 38,781 | `b3959bcfed9d4194e292bff0cd8bdd3e1cd82546711fac44bf557f117df62034` |
| `prototype/pet-storybook-animal-r1/evidence/04_storybook_front_page.png` | 38,572 | `730240bbf7d77c655cdfd5299e06d31c5778b102204a0538a070667fae62d446` |
| `prototype/pet-storybook-animal-r1/evidence/05_storybook_front_react.png` | 39,225 | `a9a544f7ffceaffdbb372c4dc75e9da2c1f1a14b0c27476f32994c31f5e6adbf` |
| `prototype/pet-storybook-animal-r1/evidence/06_storybook_left.png` | 39,132 | `5bca3b74b3c0c4e89c01a7e998b32ef5b8e7deaa59e1b48e2047b57bbe4df47b` |
| `prototype/pet-storybook-animal-r1/evidence/07_storybook_back.png` | 35,336 | `886283f59926b5e672b9144b5c2eadd836ca9c94e0a45e644435bdf8626cba0c` |
| `prototype/pet-storybook-animal-r1/evidence/08_storybook_right.png` | 38,502 | `82401ce144b9d1e3930bddf19f2586fd36fd87bd16719df0887659371674ad8e` |
| `prototype/pet-storybook-animal-r1/evidence/09_home_small_storybook.png` | 20,374 | `81a401c887a40c602a6db73c6b514ce09bed16e2787a9ae76e950e8c079d06a7` |
| `prototype/pet-storybook-animal-r1/evidence/10_yokai_fallback_calm.png` | 34,101 | `9389eab0c2df59268f47ec66b63ff6596cbdb5d5734041d1aa9a0505160f1e78` |

### 承認済 Google Drive 受け渡しフォルダ（`1FUzNujRDlCKGxImSops0f08ikKs_ol_x`）
- `pet-storybook-animal-r1-human-qa.html`（`23,169,784 B`, SHA-256 `c82b728ee33962b4162fd94e4eec24bc08488e56f096f114aa80a7b56815341c`）
  - Drive ID: `1jjQaQlg4EQAiG3fUIzxzRQMSwpPn4XVU`
  - Link: https://drive.google.com/file/d/1jjQaQlg4EQAiG3fUIzxzRQMSwpPn4XVU/view?usp=drivesdk
- `pet-storybook-animal-r1-qa-evidence.zip`（`365,353 B`, SHA-256 `df6fe52df70764131e38d6b91344a78a22e81682f649fa0c`）
  - Drive ID: `1BeAoyV5lv_3fXSTBTxTjBucZR5BEeOjv`
  - Link: https://drive.google.com/file/d/1BeAoyV5lv_3fXSTBTxTjBucZR5BEeOjv/view?usp=drivesdk

## 4. 未確認事項・Human QA 要点
- **試作の制約・未確認**: 独立試作 HTML 上の検証であり、本体統合（`pet-game.js` 家具アプローチ・IndexedDB 保存・実アプリ Home `#petVisitor`）・他種族/他成長段階・独立技術QA・実機 Android Human QA は未実施。
- **Human QA 要点**:
  1. `pet-storybook-animal-r1-human-qa.html` を開き、「絵本遊び」1タップで「視線を落とす → ページめくり → 穏やかな反応 → 待機復帰」が自然に見えるか（旧 `calm` との差）。
  2. 4方向（特に `back` の重なりと `left`/`right` の接地感）・30日リボン共存・ホーム相当（`.pet-small`）サイズ・スマホ幅での視認性。
