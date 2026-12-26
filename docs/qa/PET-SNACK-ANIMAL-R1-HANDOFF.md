# PET-SNACK-ANIMAL-R1-HANDOFF

- `task_id`: `PET-SNACK-ANIMAL-R1`
- `status`: `DONE_SELF_QA`
- `updated_at`: `2026-12-26 20:20:08 JST`
- `base_sha`: `ec1bfe960b758fc8a1af8d320fd980b3fca8bf95` (`stable v0.2.90`)
- `branch`: `prototype-pet-snack-animal-r1`
- `scope`: 動物風幼体（`animal` baby）のおやつ独立試作 r1（本体コード・`main`・tag・Release・Pages・既存candidate・実データ・Notion無変更）

## 1. 現行調査結果（`ec1bfe96` 実取得）
- `pet-game.js`:
  - `ACTIONS` L19: `{id:'snack', label:'おやつ', icon:'✿', level:3, type:'food', gain:2, reply:'おやつに大喜び！'}`
  - `interact(id)` L845-862: `mood = item.type`（`'food'`）、`visualAction = ['brush','ball'].includes(id) ? id : ''` のため、現行の `snack` は `feed`（ごはん）と視覚的に同一（`pet-mood-food`, `data-action=""`, `duration=1700ms`）。
- 実採用描画（`pet-illustration.js` / `pet-hq.css` / `pet-game.css` / `pet-bond30.css` / `pet-sleep.css` / `pet-brush.css` / `pet-care-r12.css`）:
  - 幼体基本: `assets/hq-baby/animal-base.webp`（4方向: front/left/back/right）、側面尻尾 `assets/hq-baby/animal-motion.webp`、正面表情 `assets/hq-baby/animal-face.webp`（5コマ: `0%`開眼 / `25%`半目 / `50%`喜び閉眼 / `75%`・`100%`耳ぴく）。
  - 食事: `pet-hq.css` L19-22 により `--hq-food`（`assets/hq-baby/animal-food.webp` 1920×720 3コマ、咀嚼差分座標 160×180換算 `x=65..95, y=92.5..114.5`）＋ `.pet-care-food`（`assets/pet-baby-food-types.svg` 動物行=骨付き肉、`left:69px; top:88px`）、`.pet-art-emote` は非表示。
  - 30日リボン: `assets/bond30/baby-animal.svg`（`z-index:2`、正面胸元 `y≈117..140`、睡眠時 `visibility:hidden`）。
  - 睡眠/空腹/お手入れ: `assets/animal-sleep.webp` + `assets/animal-drowsy-mouth.webp`、`assets/pet-care-r12/animal-hungry.png`、`assets/pet-care-brush-down.svg`。

## 2. 独立試作 r1 の設計と未確定意匠
- 独立HTML: `prototype/pet-snack-animal-r1/index.html`（`<base href="../../">` で既存の `pet-*.css` / `pet-illustration.js` / `assets/` を無変更参照、永続化・報酬追加なし）。
- 共通＋差分最小構成（`SNACK_REGISTRY`）:
  - `animal:baby`（対応）: 前半（0〜1150ms）は既存 `animal-food.webp` 咀嚼＋独立レイヤー `.pet-care-snack` で食べ、後半（1150〜2250ms）は既存 `animal-face.webp` 喜び閉眼（`50%`）＋軽い喜び跳ね＋ `✿` エモートを表示し、終了後 `idle` へ復帰。既存原画の再生成・輪郭変更・リボン干渉なし。
  - `yokai:baby`（形状の異なる代表1種・未対応）: `SNACK_REGISTRY` 未登録のため既存 `feed` 動作へ安全フォールバック（専用演出の拡大制作なし）。
- **未確定の意匠（採否は本人へ）**:
  - `.pet-care-snack` の小物デザインは「小さな花形クッキー（22×22 SVG独立レイヤー）」の**暫定案**。既存の `pet-baby-food-types.svg` は未変更。

## 3. 実ファイルパス・bytes・SHA-256（保全一式: 計 350,902 B）
| パス | bytes | SHA-256 |
|---|---:|---|
| `prototype/pet-snack-animal-r1/index.html` | 31,076 | `8a8189c3d117ba596964974596f1fefeabd92937a87c25593b72de66dab5a01a` |
| `prototype/pet-snack-animal-r1/qa_snack_r1.py` | 14,304 | `1b5b7a1f506ac49b698b7b505baf59f614095cbb1b1d4b6e0babf33fb90e4da4` |
| `prototype/pet-snack-animal-r1/qa_report.json` | 5,029 | `bdd134efb977318f34109ecd307f14b1adeeebc346db1c40de501455c0253083` |
| `prototype/pet-snack-animal-r1/manifest.json` | 2,365 | `a53a1156a30305afb3bb11f54b035e53263ad2df812cadba1dc63c5ed607ecb1` |
| `prototype/pet-snack-animal-r1/evidence/01_idle_front_bond30.png` | 39,201 | `a698a0af273a087233d541ac1a9bac5617927c2a36cff1612ade2a286d76a7ee` |
| `prototype/pet-snack-animal-r1/evidence/02_feed_offer_chew.png` | 39,068 | `cd7eac94092a7ac63bf9ecfa8e6e2f27bf1668a246a56cfe1186ee37f0dee9b1` |
| `prototype/pet-snack-animal-r1/evidence/03_snack_offer_chew.png` | 38,176 | `9ad6170b1f0de9aefaba9ccae8047102c3057630f117c5a49aca933b13cb0f66` |
| `prototype/pet-snack-animal-r1/evidence/04_snack_happy_joy.png` | 38,772 | `fae09b09bb94890a277b5b69c0f6535d88aa662d88ee12cd8a0d3ee4c00b075e` |
| `prototype/pet-snack-animal-r1/evidence/05_sleep_bond30_hidden.png` | 33,000 | `f4536d2ed1d4116092d04c56ba5459886cc2b8e81f18e571dc7e633a929d1c23` |
| `prototype/pet-snack-animal-r1/evidence/06_snack_happy_bond30_off.png` | 38,698 | `79f6e2ad54b83aeec057468f6bfc0832011c4e621de35c2ee2d0d2999c0155a5` |
| `prototype/pet-snack-animal-r1/evidence/07_mobile_390_snack_happy.png` | 37,291 | `7d88654c016b38f2349ac0eef709640b057f0fb97271fdf44bec6c19e8e5503d` |
| `prototype/pet-snack-animal-r1/evidence/08_yokai_fallback_feed.png` | 33,922 | `e33c65e007e1ea50d6af0434ef03da0bc183019e4f4808a4da769d7b7b26fb1f` |

（容量が約343 KiBと軽量なため、非公開Driveではなく本GitHub試作ブランチ内に全一式を保全）

## 4. Playwright QA 実行結果（`python3 prototype/pet-snack-animal-r1/qa_snack_r1.py`）
- `asset_identity`: **PASS**（`pet-game.js` / `pet-*.css` / `animal-*.webp` / `baby-animal.svg` 等 15ファイルが `ec1bfe96` とSHA-256完全一致）
- `T1_idle_snack_happy_idle`: **PASS**（待機 → `snack-chew` → `snack-happy` → `idle` 復帰）
- `T2_feed_vs_snack_diff`: **PASS**（`chew_diff_px=5567`, `happy_diff_px=4784`、通常ごはんとおやつの明確な視覚差を確認）
- `T3_rapid_switch`: **PASS**（連打・途中切替 `snack→feed→brush→snack` 後に `idle` へ正常復帰）
- `T4_sleep_wake`: **PASS**（睡眠時 `bond30` 非表示・`Zzz` 表示、睡眠中おやつタップで `wake` 経由で実行→復帰）
- `T5_direction_changes`: **PASS**（4方向切替＋`back` からおやつ発動時の `front` 自動向き直り）
- `T6_bond30_toggle`: **PASS**（30日リボン ON/OFF 切替・干渉なし）
- `T7_mobile_390_no_clip`: **PASS**（`390×844` で横溢れなし・端切れなし）
- `T8_visibility_recovery`: **PASS**（`visibilitychange` 非表示→復帰で固着せず `idle` 復帰）
- `T9_yokai_fallback`: **PASS**（`yokai` 幼体で未対応時に既存 `feed` 動作へフォールバック）
- `zero_runtime_errors`: **PASS**（console error / page error / HTTP 4xx-5xx いずれも 0）
- 目視確認: `02`/`03`/`04`/`05`/`07`/`08` PNGを直接閲覧し、30日リボン位置・喜び閉眼・Zzz・端切れなし・フォールバック表示を確認。

## 5. 制約・未確認事項（区別）
- **試作の制約**: 本体は一切変更しておらず、`index.html` の試作ステージ上での検証（実際の `pet-game.js` 家具アプローチや IndexedDB 保存・愛情度加算・ホーム画面 `#petVisitor` 連動は対象外）。
- **未確認事項**:
  - `animal` 幼体・`yokai` 幼体以外の種族/成長段階（`fantasy`/`fairy`/`dino` や `teen`/`adult`）の個別演出。
  - 実機 Android / 本人による主観目視およびおやつ小物意匠（花形クッキー案）の採否判断。

## 6. 残件
1. 本人による試作ページ・静止比較PNGの確認およびおやつ意匠（花形クッキー案）の採否判断。
2. 本体candidateへの統合を行う場合は、別途承認後に `pet-game.js` / `pet-snack.css` 等への組み込みを実施。
