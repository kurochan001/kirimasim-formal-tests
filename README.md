# kirimasim-formal-tests

[![Formal regression](https://github.com/kurochan001/kirimasim-formal-tests/actions/workflows/regression.yml/badge.svg?branch=main)](https://github.com/kurochan001/kirimasim-formal-tests/actions/workflows/regression.yml)
[![License](https://img.shields.io/badge/license-Apache--2.0%20WITH%20LLVM--exception-blue)](LICENSE)

同じ SystemVerilog 回路を2つの有界モデル検査器に渡し、**どの入力で、何サイクル目に、どのプロパティが破れるか**を検査します。たとえば立ち上がり検出器に High を2クロック続けて入力したとき、パルスが2サイクル続く不具合は、深さ3では見えず深さ4で初めて検出できます。

[15条件の期待値と反例の読み方](docs/regression.ja.md) ・ [共通仕様と開発計画](docs/spec.ja.md) ・ [初期検証の記録](docs/validation.ja.md) ・ [固定版](versions.json)

**2026年12月15日の[拡張回帰](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/49419457007)** では、単体試験30件が通り、両方式の120実行がすべて期待値と一致しました。証拠164件を検算し、反例36件をそれぞれ不具合版と正常版で再生しました。

[多ビット試験](docs/vectors.ja.md)では幅2の加算器、カウンター、1段・3段の FIFO の占有数、符号拡張、昇順のビット範囲、部分更新、65ビットの桁上がりを扱います。フォークで検証し、固定版の独自版については未対応の入力を拒否することだけを確認します。

[状態機械の生成試験](docs/machines.ja.md)では、同じ遷移表を2ビットのレジスタと1ビットのレジスタ2本で表し、各状態に到達できる時刻と1ビットの故障を比較します。

[階層ラベルの調査](docs/hierarchy.ja.md) は、子回路の同名ラベルをインスタンスごとに検査します。上流のシェルの結果を調べる独立の試験で、両 CLI は階層ラベルに未対応です。

## まず試す

リポジトリのルートで実行します。Linux、Bash、Python 3.10 以上の標準ライブラリだけで、ランナーの動作と各条件の期待値を確認できます。

```bash
./check.sh --self-test
python3 run.py --extended --plan
python3 run.py --vectors --plan
```

`--plan` は検証器を起動せず、全列挙で求めた期待値を表示します。たとえば `edge_repeat` の深さ4で `ap_quiet=3` と表示されたら、最初の違反はサンプル3です。サンプルは0から数えます。

## 検証の流れ

```mermaid
flowchart TD
    SV["共通の design.sv"] --> F["kirimasim-formal / svlang と CaDiCaL"]
    SV --> N["kirimasim-formal-native / slang と Z3"]
    F -->|report.json と VCD| C["結果と証拠を照合"]
    N -->|report.json と trace| C
    O["Python で状態と入力を全列挙"] -->|期待値| C
    C -->|反例の入力列| S["kirimasim で4値再生"]
    S --> M["不具合版の違反ラベル・時刻と波形を確認"]
    S --> G["正常版の波形と違反がないことを確認"]
```

[InFormal フォーク](https://github.com/kurochan001/kirimasim-formal)と[独自版](https://github.com/kurochan001/kirimasim-formal-native)が、それぞれ別の反例を返しても構いません。[参照モデル](oracle.py)が仮定、状態遷移、該当する違反・到達を1サンプルずつ検算します。[kirimasim](https://github.com/kurochan001/kirimasim) による再生では、反例ごとに不具合版と正常版へ同じ入力を与えます。

## 回帰の規模

| コマンド | 回路と条件 | 深さ | 両方式の合計 | 期待する証拠 | 再生する反例 |
|---|---|---|---:|---:|---:|
| `./check.sh` | IRQ・1段バッファの7条件 | 2・3・5 | 42実行 | 26件 | 6組 |
| `./check.sh --extended` | 上記に書き込みレジスタ・立ち上がり検出器を加えた15条件 | 2・3・4・5 | 120実行 | 164件 | 36組 |

別に `./check.sh --vectors` で20条件を深さ2〜6で検査します。有界検査100件、独自版の拒否試験100件、証拠269件、再生34組です。独自版での多ビットの正しさは未確認です。

拡張回帰には初期の42実行も含まれます。証拠は反例と cover 到達例の合計です。再生1組につきシミュレーションを2回実行します。**意図して入れた不具合を期待どおり検出すれば、その試験は合格**です。

### ビルド済みの検証器を使う

このリポジトリと両検証器を同じ親ディレクトリに置き、[固定版](versions.json)のソースを各リポジトリの手順でビルドします。別の場所にある場合は、次の環境変数で実行ファイルを指定します。

| 環境変数 | 既定の場所・動作 |
|---|---|
| `INFORMAL` | `../kirimasim-formal/target/release/kirimasim-formal`。同じ場所に上流の `informal` も必要です。 |
| `NATIVE` | `../kirimasim-formal-native/build/kirimasim-formal-native` |
| `KIRIMASIM` | 省略すると反例の4値再生をスキップします。 |

```bash
./check.sh runs/initial-01
export KIRIMASIM="$PWD/../kirimasim/build/src/driver/kirimasim"
./check.sh --extended runs/extended-01
./check.sh --vectors runs/vectors-01
```

出力先は新しいディレクトリを指定します。省略すると `runs/` 以下に毎回新しい名前を作ります。ローカルでは実行ファイルの版を自動で切り替えません。

### GitHub Actions で実行する

[Formal regression](https://github.com/kurochan001/kirimasim-formal-tests/actions/workflows/regression.yml) の **Run workflow** から実行できます。`main` に試験コード、RTL、固定版、基準結果、ワークフローの変更をプッシュした場合も、両検証器とシミュレータをビルドして拡張回帰、多ビット試験と状態遷移表8種類の生成試験を実行します。プルリクエストでは Python の単体試験を実行します。

## 結果を調べる

| 出力先 | 確認できること |
|---|---|
| `summary.json` | 合否、期待値、最初の違反・到達サンプル、終了値、証拠数、再生数、エラー |
| `junit.xml` | 条件・方式・深さ別の合否 |
| `条件名-d深さ/design.sv` | 不具合や仮定の切り替えを埋め込んだ共通入力 |
| `informal/report.json`、`native/report.json` | 実際の判定とプロパティ別の結果。フォークは `work/*.vcd`、独自版は JSON 内の `trace` に証拠を保存します。 |
| 各方式の `mutant/`、`control/` | 再生時のテストベンチ、ログ、波形 |

[反例を読む例と切り分け手順](docs/regression.ja.md)では、深さの境界、過剰な仮定、`INCONCLUSIVE` の読み方も扱います。ログと波形には設計情報が含まれるため、`runs/` は Git の追跡対象外です。

## 開発範囲

両方式で照合済みの範囲は単一クロック、各信号が1ビットの同期回路です。先の例の「深さ3まで安全」から、その先も安全とは結論できません。多ビットや非有界証明の計画は[共通仕様](docs/spec.ja.md)、開発時の注意点は[引き継ぎ](HANDOFF.md)にまとめています。

本リポジトリの新規部分は [Apache-2.0 WITH LLVM-exception](LICENSE) です。外部エンジンのソースと実行ファイルは含みません。
