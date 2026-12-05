# v0.2.76-candidate.1

未確定dカードCSV r7（Human QA採用済み）を統合。途中CSVをやりくり速報から取込み、確定CSVと分離。月次収支・通常/シンプル分析の参考額は正式収支に加算しない。速報は当月・未確定の前月・active途中明細が残る過去月のみ。仮記録・途中CSV・正式明細の削除なし。

DB名・DB_VERSION・schemaVersion不変。新設定 dcardPendingV1 は確定CSVとの競合検出・バックアップ検証を含む。PWA cache version 0276c1、追加4スクリプトをprecache。正式v0.2.75を維持し、実IDB/全回帰/配信前QAを完了するまでmainへ昇格しない。
