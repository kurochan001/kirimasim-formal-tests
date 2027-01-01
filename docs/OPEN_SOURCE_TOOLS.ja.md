# kirimasim-formal-tests が認めているオープンソースツールと用途

[English](OPEN_SOURCE_TOOLS.md) · [README](../README.ja.md) · [AI 開発方針](../AI_POLICY.ja.md)

仕様と独立に作成した Python モデルから期待値を求めます。二つの検査器の結果が一致しただけでは正否を判断できません。

表では最低要件（≥）、固定版、動作確認例を区別します。ツールは記載した用途に限って使います。

| ツール | 認められている用途 | 利用条件と制限 | 根拠 |
| --- | --- | --- | --- |
| Python ≥ 3.12 | 設計仕様から期待する判定とサイクルを求めます。 | モデルを両検査器の実装から独立させ、期待値を変える理由は別に説明します。 | [README](../README.ja.md) · [AI 開発方針](../AI_POLICY.ja.md) |
| kirimasim-formal、kirimasim-formal-native | 同一の設計とプロパティを同じ深さで検査します。 | 両方の版と仮定を記録し、未対応とアサーション違反を区別します。 | [実行手順](running.ja.md) · [結果](results.ja.md) |
| kirimasim | 対象の反例を不具合入りの設計と正しい設計で再生します。 | 反例の入力列を保存し、失敗サイクルをモデルと照合します。 | [README](../README.ja.md) |
| Cargo、CMake、Ninja、unittest、kirimasim-regress、openpyxl | 検査器のビルド、単体試験、計画との連携試験に使います。 | 回帰ワークフローの固定版を使い、連携試験の結果を分けて報告します。 | [regression.yml](../.github/workflows/regression.yml) |

## 一覧にない用途とソースコードの扱い

一覧にないツールや用途は、名前、版、目的、根拠にしたい情報を添えて事前に[保守者に確認](https://github.com/kurochan001/kirimasim-formal-tests/issues/new/choose)してください。CI で使用した実績だけで、出力を期待値の根拠にはできません。

ツールの実行許可はソースの閲覧や移植の許可を含みません。実装担当には GPL・LGPL のソースを渡しません。[商用 EDA ツールの制限と承認手順](../AI_POLICY.ja.md)に従ってください。
