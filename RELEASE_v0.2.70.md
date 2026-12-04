# v0.2.70 — 資産分析

- 総資産・流動資産の6か月推移と選択月の資産構成を追加。過去月の同月確認済み残高のみを確定値とし、欠損・繰越・当月参考を区別。
- 新カードの表示設定は独立settingsキー、旧版の家計管理設定と互換。口座・資産残高のみの同一readonly transaction、非表示時は読取省略。
- 家計集計・報酬・相棒素材・DB名/DB_VERSION 2/schemaVersion 3を維持。
- r1 Human QA合格、candidate CI 89/89 (47273648665)、資産実IndexedDB 22/22、新旧JSON/旧版往復合格。正式版準備CI・main/Pagesは別途確認。
- rollback: v0.2.69 fd524fb3f16b8cb3138d2b987f41f9070ccc2d69。
