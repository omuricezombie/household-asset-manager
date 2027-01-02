# PET-ANIMAL-TEEN-NEXT-R1-HANDOFF

## 1. 調査概要・基準

- 対象リポジトリ: `omuricezombie/household-asset-manager`
- 正式 stable: `v0.2.99`
- 基準固定 SHA: `5388f82ea848e6138c7d310bc88dcf57ae1e85bf`
- 作業ブランチ: `qa/pet-animal-teen-next-r1`（調査・設計ドキュメントのみ追加、製品コード・素材・保存形式・報酬・成長条件・本番配信は未変更）
- 目的: 動物風幼体（`animal:baby`）の全12交流アクション実装完了を受け、次の成長段階である動物風中間体（`animal:teen`）の全12交流アクションを実コードから棚卸しし、次に開発すべき1機能と最小独立試作範囲・QA要件を決定する。

---

## 2. 全12交流アクション棚卸し（`animal:teen`）

実コード根拠:
- `ACTIONS` 定義: `pet-game.js` L13-26
- 解放条件: `actionAvailable(action)`（`pet-game.js` L756-759）、`stageForLevel(lv)`（`pet-game.js` L300: `lv>=MATURITY_LEVEL?'adult':lv>=3?'teen':'baby'`、すなわち通常 `teen` は **Lv3以上**で到達。ただし成長延期時はLv3未満にならないが、Lv6以上でも `teen` 滞在可能）
- `teenAction` 判定: `pet-game.js` L932
  ```js
  teenAction=liveStage()&&['pet','feed','rest','brush','ball'].includes(id)?id:'';
  ```
- 所要時間: `pet-game.js` L1016
- CSSフォールバック: `pet-game.css` L670-672（`.pet-mood-play .pet-illustration`）、`pet-teen.css` L89（`[data-teen-live=true] > :not(.teen-live){display:none!important}`）

| # | ID | 表示名 | `type` | 愛情度 | 解放条件 (`actionAvailable`) | `animal:teen` での現状 (`teenAction` / 演出) | フォールバック挙動・所要時間 |
|---|---|---|---|---:|---|---|---|
| 1 | `pet` | なでる | `pet` | +2 | Lv1 | **専用演出あり** (`teenAction='pet'`) | `pet-teen.js`: 目アニメ (`0→2→0→-1`) + `mouthClosed` + Canvas `♥` (`190..1550ms`)、`1700ms` |
| 2 | `feed` | ごはん | `food` | +2 | Lv1 | **専用演出あり** (`teenAction='feed'`) | `pet-teen.js`: CSS `.teen-animal-food` (`animal-food.svg` 肉枠、`t<480ms` で提示) + `mouthChew/Closed` 交互 (`650..1450ms`)、`1700ms` |
| 3 | `rest` | 見守る | `calm` | +1 | Lv1 | **専用演出あり** (`teenAction='rest'`) | `pet-teen.js`: 目アニメ + `mouthClosed` + CSS `teen-care-rest` 浮遊、`3200ms` (`teenAction==='rest'`) |
| 4 | `brush` | お手入れ | `pet` | +2 | Lv2 または `affection>=20` | **専用演出あり** (`teenAction='brush'`) | `pet-teen.js` + `pet-teen.css`: ブラシCSSスパン (`.teen-brush-prop`, `.teen-brush-heart`) + 目/口静止、`2700ms` (`visualAction==='brush'`) |
| 5 | `ball` | ボール | `play` | +3 | Lv2 または `affection>=50` | **専用演出あり** (`teenAction='ball'`) | `pet-teen.js` + `pet-teen.css`: 4方向追跡 (`front→right→front→left→front`) + `.teen-ball`/`.teen-ball-shadow`/`.teen-ball-heart`、`4100ms` (`visualAction==='ball'`) |
| 6 | `snack` | おやつ | `food` | +2 | Lv3 | **未実装 (`teenAction=''`)** | `.teen-live[data-action="idle"]` のまま1700ms経過（`pet-game.css` に `.pet-mood-food` 汎用アニメなし。台詞と愛情度+2のみ動作） |
| 7 | `dance` | ダンス | `play` | +3 | Lv4 | **未実装 (`teenAction=''`)** | Canvasは `idle` のまま、外枠 `.pet-mood-play .pet-illustration` のみ `pet24-play`（7px上下バウンド2回）で1700ms動作 |
| 8 | `hide` | かくれんぼ | `play` | +3 | Lv5 | **未実装 (`teenAction=''`)** | 同上（Canvas `idle` + 外枠 `pet24-play` 1700ms。`pet-hide-screen` は `baby` 限定生成のため存在しない） |
| 9 | `blanket` | おふとん | `calm` | +1 | Lv5 | **未実装 (`teenAction=''`)** | `.teen-live[data-action="idle"]` のまま **1700ms** 経過（`L1016` で `teenAction==='rest'` でないため `3200ms` にならず） |
| 10 | `feast` | ごちそう | `food` | +2 | Lv6 | **未実装 (`teenAction=''`)** | `.teen-live[data-action="idle"]` のまま1700ms経過（台詞と愛情度+2のみ） |
| 11 | `fruit` | くだもの | `food` | +2 | Lv1 かつ カテゴリ実績 `['食費']` | **未実装 (`teenAction=''`)** | `.teen-live[data-action="idle"]` のまま1700ms経過（台詞と愛情度+2のみ） |
| 12 | `storybook` | 絵本遊び | `calm` | +2 | Lv1 かつ カテゴリ実績 `['趣味費','漫画・本','娯楽費']` | **未実装 (`teenAction=''`)** | `.teen-live[data-action="idle"]` のまま **1700ms** 経過（台詞と愛情度+2のみ） |

### 集計
- **実装済み（5件）**: `pet`, `feed`, `rest`, `brush`, `ball`
- **未対応（7件）**:
  - 食事系 (`food`): `fruit` (Lv1+食費), `snack` (Lv3), `feast` (Lv6)
  - 遊び系 (`play`): `dance` (Lv4), `hide` (Lv5)
  - 休息系 (`calm`): `blanket` (Lv5), `storybook` (Lv1+趣味系)

---

## 3. `animal:teen` 固有の描画方式・素材・制約

### 3.1 描画アーキテクチャ（`pet-teen.js` / `pet-teen.css` / `teen-art-data.js`）
- **Canvas + DOMオーバーレイ併用**:
  - `pet-teen.js` が `.pet-illustration` 内に `.teen-live`（`canvas[width=640][height=720]` + `.teen-ball-shadow` + `.teen-ball` + `.teen-ball-heart` + `.teen-brush-prop` + `.teen-brush-heart` + `.teen-animal-food`）を生成する。
  - `pet-teen.css` L89 により `.pet-character[data-growth="teen"] .pet-illustration[data-teen-live=true] > :not(.teen-live){display:none!important}` が適用され、幼体向けの `.pet-unified` や `.pet-art-image` は完全に非表示になる。
- **所有素材（`teen-art-data.js` L2 / `assets/hq-teen/`）**:
  - 基本全身: `assets/hq-growth/animal-teen.webp`
  - 4方向パーツ: `animal-front-ears.webp`, `animal-left-ears.webp`, `animal-left-tail.webp`, `animal-back-ears.webp`, `animal-back-tail.webp`, `animal-right-ears.webp`, `animal-right-tail.webp`
  - 表情差分（パーツのみ）: `animal-half.webp`（半目）, `animal-closed.webp`（閉じ目・にっこり代用）, `animal-mouthClosed.webp`（閉じ口）, `animal-mouthChew.webp`（もぐもぐ口）
  - 睡眠ポーズ: `animal-sleep.webp`
  - 食べ物SVG: `assets/hq-teen/animal-food.svg`（`feed` では先頭24px領域のみ表示、実は `24x120` 縦連結で他アイコンも内包）
  - 30日絆装飾: `assets/bond30/teen/animal-{front,left,back,right,sleep}.png`（Canvas最前面に重ね描き）
- **制約事項**:
  1. **幼体のような満面の笑顔スプライトシート（`animal-face.webp` 等）が存在しない**: 笑顔・満足表現は `closed`（閉じ目）+ `mouthClosed`（または Canvas 描画ハート/エフェクト）の組み合わせで表現する必要がある。
  2. **向き・家具移動・ホーム抱っこ・睡眠との競合制御**: `pet-game.js` L170 の `getState()` により、`travelling`（家具移動中）や `current!=='pet'` の場合は `action` が `''` に抑止される。また `L802-825` でケア開始時に `facing='front'` へ強制向き直しが行われる。
  3. **省モーション (`prefers-reduced-motion: reduce`)**: `pet-teen.js` は `matchMedia('(prefers-reduced-motion: reduce)')` を参照し、CSSとJSの両面で移動・回転アニメーションを停止し静止状態にする必要がある。
  4. **他種族（`fantasy`, `fairy`, `yokai`, `dino`）との分離**: `pet-teen.js` は5種族共通モジュールであるため、`animal` 限定演出は `d.key === 'animal'`（またはDOM属性 `[data-type="animal"][data-growth="teen"]`）で厳密にガードし、他4種族へ波及させないこと。

---

## 4. `animal:baby` 採用済み資産・制御の再利用可否

| 対象資産・仕組み | 再利用可否 | 詳細・移植時の留意点 |
|---|---|---|
| `MEAL_R2_PROPS` の SVGデータ（`snack`, `fruit`, `feast`） (`pet-game.js` L46-50) | **そのまま再利用可能** | ドーナツ (`snack`)、りんご (`fruit`)、盛り合わせ＋皿 (`feast`) はベクターSVG定義のため、`animal:teen` の `.teen-live` 内専用ホスト（または `.teen-animal-food` 拡張）にそのまま描画できる。 |
| `petMealBiteMask` による段階的摂食マスク (`pet-game.js` L55-80) | **そのまま再利用可能** | 食べ物形状を一口ごとに `<mask>` の黒丸で削り、皿（`.feast-plate`）を食事中〜食後まで残すロジックはDOM/SVG共通で流用可能。 |
| `pet-game.js` の食事フェーズ制御 (`mealPhase`, `mealTimer`, `clearMealPhase`) | **流用・一般化可能** | 現状 `mealSupportedFor`（`L54`）が `stage==='baby'` 固定。これを対象ステージ・アクション単位に拡張すれば、タイマー・連打・割り込み・非表示復帰時のクリーンアップ構造を再利用できる。 |
| `animal:baby` 用の食べこぼし/顔スプライト (`pet-care-chew`, `pet-meal.css` の `.pet-unified` セレクタ) | **再利用不可（代替必要）** | `pet-teen.css` L89 で `.pet-unified` が非表示になるため、CSSスプライト座標は使えない。代わりに `pet-teen.js` 既存の `mouthChew` / `mouthClosed` / `closed` 描画と `.teen-live` 内オーバーレイ座標を使う。 |
| `dance` / `hide` / `blanket` / `storybook` の幼体専用CSS/画像 | **再利用不可** | 幼体固有の縦横比・スプライト前提、または幼体専用DOM（`.pet-hide-screen`, `.pet-blanket-r3-quilt`）に依存しており、中間体（640x720 Canvas + 頭身違い）へそのまま流用できない。 |

---

## 5. 未対応7機能の比較（利用価値・実装負担・QA負担）

| 機能 | 解放条件 / リーチ | 利用価値 | 実装負担 | QA負担 | 新規ラスター素材 | 総合評価 |
|---|---|---|---|---|---|---|
| **`snack`（おやつ）** | **Lv3（無条件）** | **高**: `teen` 到達と同時に全員がすぐ使える主軸アクション | **小**: `MEAL_R2_PROPS.snack` SVG + マスク減算 + `pet-teen.js` 既存の口/目差分のみ | **小**: 幼体食事R2の検証軸を流用可能 | **不要** | **◎ 最有力** |
| **`fruit`（くだもの）** | Lv1 + 食費実績 | **中〜高**: 家計連携の象徴だが、食費実績ありユーザー限定 | **小**: `snack` と同一の食事基盤で `bites:3` 切替のみ | **小**: カテゴリ実績ON/OFF確認を追加 | **不要** | ○ 次点（横展開向き） |
| **`feast`（ごちそう）** | Lv6（成長延期 or 高Lv） | **中**: 特別感は強いが、成長延期なしではLv6前に成体化またはLv6到達が必要（※Lv6は通常成熟手前〜成長延期帯） | **小〜中**: 4口摂食・皿保持・1650ms満足表情の再現が必要 | **中**: 4口・皿位置・満足表情・Lv6条件確認 | **不要** | ○ 次点（食事系第2弾） |
| **`dance`（ダンス）** | Lv4（無条件） | **中**: 遊び系の見栄えが良い | **大**: 笑顔/ステップ用の中間体ポーズまたは複雑なCanvasパーツ変形が必要 | **中〜大**: 4方向・揺れ酔い/省モーション・30日装飾干渉 | 要検討 | △ 中長期 |
| **`storybook`（絵本遊び）** | Lv1 + 趣味費等実績 | **中**: 家計連携だが条件付き | **中〜大**: 絵本プロップ＋ページめくり＋読み表情・座りポーズ設計が必要 | **中**: 3200ms系タイマー・睡眠遷移との整合 | プロップ要 | △ 中長期 |
| **`blanket`（おふとん）** | Lv5（無条件） | **中**: 夜間・休息時の需要あり | **大**: 幼体R3相当の布団オーバーレイ＋中間体寝顔/睡眠連動設計が必要 | **大**: `sleepState` / `paused` / 起床遷移との競合検証 | 布団素材/調整要 | △ 中長期 |
| **`hide`（かくれんぼ）** | Lv5（無条件） | **低〜中**: 演出は楽しいが解放Lvが高め | **大**: 遮蔽物・覗きポーズ・4方向復帰・座標調整の工数が大きい | **大**: 隠れ中のタップ/割込み/画面切替検証 | 遮蔽演出要 | × 後回し |

---

## 6. 次に開発すべき1機能と最小独立試作範囲の提案

### 6.1 推奨機能: `animal:teen`「おやつ R1」（`snack`）
**選定理由**:
1. **最速でユーザー価値が出る**: `teen` は Lv3 で到達し、`snack` も Lv3 で無条件解放されるため、中間体へ成長した全ユーザーが即座に違いを体感できる。
2. **新規ラスター素材ゼロ・基盤再利用**: `animal:baby` で採用済みの `MEAL_R2_PROPS.snack`（ドーナツSVG＋2口マスク減算＋満足表情遷移）と、`pet-teen.js` 既存の `mouthChew` / `mouthClosed` / `closed` 描画を接続するだけで完結する。
3. **後続の食事系（`fruit`, `feast`）への布石になる**: `.teen-live` 上に食事R2用SVGホストを1つ整備すれば、同じ設計で `fruit` と `feast` を低コストで横展開できる。

### 6.2 最小独立試作範囲
- 隔離ブランチ（例: `qa/pet-snack-animal-teen-r1`）上に、`v0.2.99` の `pet-teen.js` / `pet-teen.css` / `teen-art-data.js` / `MEAL_R2_PROPS.snack` を再利用した **単体HTML試作** を作成する。
- **対象限定**: `animal:teen`（`type==='animal'` かつ `stage==='teen'`）のみ。
- **演出仕様案**:
  1. 提示フェーズ: `.teen-live` 内に配置したSVG（ドーナツ）を表示（`pet-teen.css` の `.teen-animal-food` 付近、`left:43.4%; top:45.52%` を基準に中間体の口元座標にフィット調整）。
  2. 摂食フェーズ（2口）: `petMealBiteMask` で 1口目・2口目とドーナツを欠けさせ、`pet-teen.js` の `mouth` を `chew`/`closed` 交互で動かす。
  3. 満足フェーズ: ドーナツ消去後、`closed`（閉じ目・にっこり）+ `mouthClosed` + ハート粒子で満足表情を表示し、自然に `idle` へ復帰する。
- **比較・検証UI（試作限定）**: 現行 `idle` フォールバックとの比較、通常/短縮再生切替、4方向確認、30日装飾ON/OFF切替。

---

## 7. 技術QA・Human QA 必要項目

### 技術QA（Playwright / 自動検証）
1. **描画・DOM整合**: `animal:teen` で `snack` 実行時、`.teen-live` の `data-action` とSVGホストの表示/非表示・2口マスク減算が正しく遷移し、終了後に `idle` へ復帰すること。
2. **4方向対応**: `front` / `left` / `back` / `right` 開始時に正面へ向き直って摂食し、待機復帰後も破綻しないこと。
3. **割込み・連打・状態遷移**: 連打、別アクション途中切替、`sleep` 遷移・起床、`visibilitychange`（非表示・復帰）でタイマーやSVG残留が起きないこと。
4. **省モーション (`prefers-reduced-motion: reduce`)**: CSSアニメーション・不要な移動が停止し、静止状態で開始・完了・復帰すること。
5. **30日装飾 (`bond30`)**: `data-bond30="on"` 時も料理・口元・ハートが30日装飾と重なって破綻しないこと。
6. **非対象保護**: `feed` / `pet` / `rest` / `brush` / `ball`、`animal:baby`、`animal:adult`、および他4種族（`fantasy`, `fairy`, `yokai`, `dino`）の `teen` に回帰がないこと。
7. **ゲーム仕様不変**: Lv3解放条件、愛情度+2、報酬・成長・保存形式（`DB_VERSION` / `SCHEMA_VERSION`）が変わらないこと。

### Human QA（目視確認4項目想定）
1. **料理サイズ・配置**: ドーナツが `animal:teen` の口元・手元に対して自然なサイズと位置にあるか。
2. **2口摂食の視認性**: 1口目・2口目で食べて減る感覚が自然に見えるか（`mouthChew` とのタイミング整合）。
3. **満足表情の説得力**: 笑顔専用スプライトが無い制約下で、`closed` + `mouthClosed` + ハートで「おいしかった」満足感が伝わるか。
4. **30日装飾との調和**: 絆30日装飾ON時に見た目上の干渉・違和感がないか。

---

## 8. 未確認事項・推奨次工程

### 未確認事項
- `animal:teen` の実画面上で `MEAL_R2_PROPS.snack` を `.teen-animal-food`（`top:45.52%`, `width:13.2%`）基準で配置した際の視覚的バランス（独立試作とHuman QAで確認予定）。
- `animal:teen` で `closed` + `mouthClosed` のみで満足表情として十分か、あるいは軽量な頬染め/ハート追加が必要か（独立試作で評価）。
- 調査対象外とした `adult` 段階および他4種族の `teen` における未対応アクションの優先順位。

### 推奨次工程
1. **次工程1（独立試作制作）**: 隔離ブランチ `qa/pet-snack-animal-teen-r1` を作成し、`animal:teen` 限定「おやつ R1」の単体HTML試作と技術QAを実施する。
2. **次工程2（Human QA）**: 料理サイズ・位置・2口摂食・満足表情・30日装飾を人間が確認する。
3. **次工程3（本体統合 or 横展開判断）**: 合格後、同じ `.teen-live` 食事SVGホスト基盤を使って `fruit` / `feast` も同方式で追加するか、まず `snack` を本体統合するかを決定する。
