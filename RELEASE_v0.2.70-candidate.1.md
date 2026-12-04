# v0.2.70-candidate.1 — 資産分析

- 資産分析r1 Human QA合格済みの6か月推移・資産構成を統合。過去の同月確認済み残高のみ、欠損・繰越・当月参考を区別。
- 表示設定を独立キーに保存し、旧版のhiddenCards許容値と家計設定を維持。非表示時は読取省略、口座と残高だけのreadonly transaction。
- 既存家計集計・報酬・キャラクター素材・DB_VERSION 2/schemaVersion 3を維持。
- 本番未反映。実DB/旧版往復・全CI・PWAは完了結果確認後に正式化。
- rollback: v0.2.69 fd524fb3f16b8cb3138d2b987f41f9070ccc2d69
