# kirimasim-formal-tests

[English](README.md) · [入門実習](docs/getting-started.ja.md) · [資料案内](docs/README.ja.md) · [FAQ](docs/faq.ja.md) · [用語集](docs/glossary.ja.md)

[![Formal regression](https://github.com/kurochan001/kirimasim-formal-tests/actions/workflows/regression.yml/badge.svg?branch=main)](https://github.com/kurochan001/kirimasim-formal-tests/actions/workflows/regression.yml)
[![License](https://img.shields.io/badge/license-Apache--2.0%20WITH%20LLVM--exception-blue)](LICENSE)

同じ SystemVerilog 回路を2つの検証器に渡し、**どの入力で、何サイクル目に、どのプロパティが破れるか**を調べます。Python で仕様から期待値を求めます。反例が見つかったら、同じ入力列を kirimasim で不具合版と正常版の両方に与え、挙動を比べます。

[まず試す](#まず試す) · [通常回帰を実行する](#ビルド済みの検証器を使う) · [検証結果](docs/results.ja.md) · [過去の記録](docs/history.ja.md)

## 回帰の規模

**2026年12月30日**　[Linux CI（`7c8abd9`）](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/52651800322) で単体試験181件と通常の13試験群がすべて合格しました。

| 検査 | 確認した結果 |
|---|---|
| [固定版の有界検査](docs/results.ja.md#通常の回帰) | 1,560件、証拠7,013件、反例の再生707組。`FAILED` の681件はすべて意図した不具合を検出 |
| 通常回帰で別に数える検査 | [変数を除数に使う式の拒否](docs/operators.ja.md)22件、[階層ラベルのシェル調査](docs/hierarchy.ja.md)12件、[時間予算](docs/budget.ja.md)876件 |
| `--all` の後に CI が実行する検査 | [式の分割](docs/properties.ja.md#見落としを分割して再検査する)30件と[検証計画](docs/formal-plan.ja.md)3項目。不変条件の独立検査で52件の assert を証明し、反例22組を再生 |

**新版フォークでの比較**　`38d1670` を使った [macOS の実測](docs/results.ja.md#12月30日新版フォークの階層ラベル) では、階層ラベル12件も CLI で判定でき、有界検査は1,572件でした。通常の CI は [versions.json](versions.json) の固定版を使います。

### 判定を読むときの注意

- 固定版のフォークは `generate` の条件に `inside` があると分岐を見落とし、誤って `BOUNDED_SAFE` を返す場合があります。新版 `38d1670` はその入力を拒否します。[再現例と更新計画 #2](https://github.com/kurochan001/kirimasim-formal-tests/issues/2)
- 両版のフォークで、結果の確定後に `disable iff` が成立すると、違反7件と cover 到達3件が消えることを確認しました。[対象の7形式と回避策](docs/properties.ja.md#見落としを分割して再検査する)を参照してください。
- 有界検査で反例が見つからなくても、指定した深さより先は未確認です。[`FAILED` でも回帰が合格する理由](docs/faq.ja.md#failed-でも回帰が合格するのはなぜですか)も参照してください。

## まず試す

Linux または macOS で、リポジトリのルートから実行します。次の2コマンドには Bash と Python 3.10 以上の標準ライブラリだけを使います。

```bash
./check.sh --self-test
python3 run.py --extended --depths 3..4 --plan
```

`--plan` は検証器を起動せず、期待値を表示します。立ち上がり検出器の不具合版 `edge_repeat` では、深さを3から4に増やすと、パルスが下がるはずのサンプル3が初めて観測範囲に入ります。

```text
edge_repeat       3    BOUNDED_SAFE    cp_flush=2 cp_high=2
edge_repeat       4    FAILED          ap_quiet=3 cp_flush=2 cp_high=2
```

[波形と RTL でこの例を追う](docs/regression.ja.md) · [割り込み回路で最初の反例を読む](docs/getting-started.ja.md)

## 検証の流れ

[![共通の回路を両検証器に渡して、Python の期待値と各方式の判定・証拠を照合し、反例を不具合版と正常版で再生する](docs/diagrams/verification-flow.ja.svg)](docs/diagrams/verification-flow.ja.svg)

両方式の反例は異なる入力列でも構いません。[参照モデル](oracle.py)で仮定、状態遷移、違反と到達を1サンプルずつ検算します。

## 関連リポジトリ

通常回帰では [InFormal フォーク](https://github.com/kurochan001/kirimasim-formal) `97fcdeb`、[独自版](https://github.com/kurochan001/kirimasim-formal-native) `ea9a90e`、[kirimasim](https://github.com/kurochan001/kirimasim) 0.7.5 を使います。[各ツールの役割・固定版と開発版の違い](docs/related-repositories.ja.md)も確認してください。

### ビルド済みの検証器を使う

同じ親ディレクトリにある各リポジトリで[固定版](versions.json)をビルドした場合の例です。`INFORMAL` と同じディレクトリに `informal` も必要です。ローカルでは指定したバイナリをそのまま使います。

```bash
export INFORMAL="$PWD/../kirimasim-formal/target/release/kirimasim-formal"
export NATIVE="$PWD/../kirimasim-formal-native/build/kirimasim-formal-native"
export KIRIMASIM="$PWD/../kirimasim/build/src/driver/kirimasim"
./check.sh --all runs/ci-local
```

出力先には新しいディレクトリ名を指定します。省略すると `runs/` 以下に自動作成します。`--all` には4値シミュレータが必要です。

### 個別の試験を選ぶ

`python3 run.py --fifo --plan` で FIFO の期待値を確認し、`./check.sh --fifo` で実測できます。[実行ガイド](docs/running.ja.md)に13試験群のコマンド、検証器の対応範囲、CI の実行条件をまとめました。

## 結果を調べる

まず `runs/ci-local/summary.md` で試験群の合否を確認します。`summary.json` には実行ファイルの SHA-256 と集計があります。`edge_repeat` の深さ4での判定は、出力先の `extended/edge_repeat-d4/native/report.json` で確認できます。

### 保存した結果を再検査する

信頼できるローカルの保存結果を、同じ試験コードと Python で検算できます。

```bash
python3 audit_results.py extended runs/ci-local/extended
python3 hierarchy.py --audit runs/ci-local/hierarchy
python3 budget.py --audit runs/ci-local/budget
```

[出力ファイルと再検査の手順](docs/running.ja.md#結果を調べる) · [共通仕様 0.2](docs/spec.ja.md) · [0.3 案](docs/spec-0.3.ja.md) · [開発引き継ぎ](HANDOFF.ja.md)

## 開発範囲

照合対象は単一クロックの同期回路で、1ビットと packed の多ビット信号を扱います。本リポジトリの新規部分は [Apache-2.0 WITH LLVM-exception](LICENSE) です。外部エンジンのソースと実行ファイルは含みません。
