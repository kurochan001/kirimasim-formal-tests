# kirimasim-formal-tests

kirimasim シリーズの2つの有界モデル検査器を、同じ SystemVerilog 入力と独立の期待値で検査します。初期版は IRQ と1段バッファを扱います。

- [共通仕様と段階別の開発計画](docs/spec.ja.md)
- [初期検証の記録](docs/validation.ja.md) ・ [固定した版](versions.json)
- [InFormal フォーク](https://github.com/kurochan001/kirimasim-formal) ・ [独自版](https://github.com/kurochan001/kirimasim-formal-native)

## ローカルでの実行

Linux で Python 3.10 以上と Bash を使います。3リポジトリを同じ親ディレクトリに置き、それぞれの README に従って実行ファイルをビルドします。再現時には versions.json の各コミットを選んでください。共通試験に追加の Python パッケージは不要です。

~~~bash
cd kirimasim-formal-tests
./check.sh runs/check-01
~~~

kirimasim を使って反例を再生する場合は、シミュレータの実行ファイルを指定します。既存ディレクトリへの上書きは拒否します。出力先を省略すると毎回新しい名前になります。

~~~bash
export KIRIMASIM="$PWD/../kirimasim/build/src/driver/kirimasim"
./check.sh
~~~

独自のビルド先を指定する場合は、環境変数 INFORMAL にフォークが追加した kirimasim-formal の実行ファイル、NATIVE に kirimasim-formal-native の実行ファイルを指定します。上流の informal バイナリは kirimasim-formal と同じディレクトリに置きます。

## 回帰結果の見方

最初にランナー自身の単体試験を実行します。その後、7条件×3深さ×2方式の計42実行を検査します。期待した不具合を正しいサンプルで検出できた場合も、その試験は合格です。

| 出力先 | 内容 |
|---|---|
| summary.json | 期待値、結果、証拠数、シミュレーション対照試験数、エラー |
| junit.xml | 方式・条件・深さ別の合否。CI の結果集計用 |
| 条件別の design.sv | 定義を埋め込んだ両方式共通の入力 |
| informal、native | 各方式の report.json と証拠。フォークは VCD、独自版は JSON 内の trace |
| mutant、control | 再生を指定した場合のテストベンチ、ログ、波形 |

ログには設計情報が含まれます。runs は Git の追跡対象外です。空の実行、結果の欠落、タイムアウト、反例の不整合、予期しない差分は成功扱いしません。

本リポジトリの新規部分のライセンスは [Apache-2.0 WITH LLVM-exception](LICENSE) です。外部エンジンのソースと実行ファイルは含みません。
