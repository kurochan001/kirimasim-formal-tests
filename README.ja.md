# kirimasim-formal-tests

[English](README.md)

[はじめての形式検証実習](docs/getting-started.ja.md) · [資料案内](docs/README.ja.md) · [用語集](docs/glossary.ja.md) · [FAQ](docs/faq.ja.md)

[![Formal regression](https://github.com/kurochan001/kirimasim-formal-tests/actions/workflows/regression.yml/badge.svg?branch=main)](https://github.com/kurochan001/kirimasim-formal-tests/actions/workflows/regression.yml)
[![License](https://img.shields.io/badge/license-Apache--2.0%20WITH%20LLVM--exception-blue)](LICENSE)

同じ SystemVerilog 回路を2つの検証器に渡し、**どの入力で、何サイクル目に、どのプロパティが破れるか**を調べます。Python で仕様から期待値を求め、検証器が返した反例を kirimasim で再生します。

[まず試す](#まず試す) ・ [関連リポジトリ](#関連リポジトリ) ・ [検証結果](docs/results.ja.md) ・ [開発引き継ぎ](HANDOFF.ja.md)

## まず試す

初めての方は [割り込み回路の実習](docs/getting-started.ja.md) で、3回の観測から反例の読み方を学べます。

リポジトリのルートで実行します。最初の2コマンドには Linux または macOS、Bash、Python 3.10 以上の標準ライブラリを使います。検証器のビルドは後からでも構いません。

```bash
./check.sh --self-test
python3 run.py --extended --depths 3..4 --plan
```

`--plan` は、指定した条件で期待する判定と最初の観測時点を表示します。例えば立ち上がり検出器の不具合版 `edge_repeat` では、次の2行に注目してください。

```text
edge_repeat       3    BOUNDED_SAFE    cp_flush=2 cp_high=2
edge_repeat       4    FAILED          ap_quiet=3 cp_flush=2 cp_high=2
```

深さ3の観測範囲はサンプル0〜2です。深さ4にすると、パルスが下がるはずのサンプル3で違反が見えます。[タイミング図と15条件の判定表](docs/regression.ja.md)でこの例を追えます。

| 次にしたいこと | 入口 |
|---|---|
| 両検証器とシミュレータを使う | [実行ファイルを指定](#ビルド済みの検証器を使う)して `./check.sh --all runs/ci-local` |
| FIFO やバスの期待値を見る | [試験群の一覧](#回帰の規模)から選び、例えば `python3 run.py --fifo --plan` |
| 以前の実行を検算する | [保存した結果の再検査](#保存した結果を再検査する) |
| 判定の意味や対応範囲を調べる | [用語集](docs/glossary.ja.md) ・ [共通仕様 0.2](docs/spec.ja.md) ・ [0.3 案](docs/spec-0.3.ja.md) |

## 検証の流れ

[![共通の回路を両検証器に渡し、各方式の判定と証拠を Python の期待値と照合する。反例ごとに同じ入力を正常版と不具合版で再生する。](docs/diagrams/verification-flow.ja.svg)](docs/diagrams/verification-flow.ja.svg)

両方式が別の反例を返しても構いません。[参照モデル](oracle.py)に沿って仮定、状態遷移、違反・到達を1サンプルずつ検算します。**意図して入れた不具合を期待どおり検出すれば、その試験は合格**です。[判定と合否の違い](docs/faq.ja.md#failed-でも回帰が合格するのはなぜですか)も参照してください。

## 関連リポジトリ

[![このリポジトリが呼び出す2つの検証器と kirimasim、参考にした教材、証明検査器の準備、検証計画との連携](docs/diagrams/related-repositories.ja.svg)](docs/related-repositories.ja.md)

通常回帰では [InFormal フォーク](https://github.com/kurochan001/kirimasim-formal) と [独自版](https://github.com/kurochan001/kirimasim-formal-native) に同じ回路を渡し、[kirimasim](https://github.com/kurochan001/kirimasim) で反例を再生します。[各リポジトリの役割と受け渡すファイル](docs/related-repositories.ja.md)に、教材、UNR、regress、kirima-meta との関係もまとめました。

### ビルド済みの検証器を使う

各リポジトリをこのリポジトリと同じ親ディレクトリに置く場合の例です。各リポジトリの手順で [固定版](versions.json) をビルドしてください。ローカルでは指定した実行ファイルをそのまま使います。

```bash
export INFORMAL="$PWD/../kirimasim-formal/target/release/kirimasim-formal"
export NATIVE="$PWD/../kirimasim-formal-native/build/kirimasim-formal-native"
export KIRIMASIM="$PWD/../kirimasim/build/src/driver/kirimasim"
./check.sh --all runs/ci-local
```

| 環境変数 | `check.sh` で省略したとき | 注意点 |
|---|---|---|
| `INFORMAL` | 上の例と同じ相対位置 | 同じディレクトリに上流の `informal` も必要 |
| `NATIVE` | 上の例と同じ相対位置 | ビルド場所が異なるときはパスを変更 |
| `KIRIMASIM` | 個別の有界検査では再生を省略 | `--all` は4値再生が必須 |

出力先は新しいディレクトリを指定します。省略すると `runs/` 以下に毎回新しい名前を作ります。全体の合否は `runs/ci-local/summary.md`、実行ファイルの SHA-256 は `runs/ci-local/summary.json` で確認できます。

**固定版の注意点**　フォーク `97fcdeb` は generate の条件に `inside` があると、分岐を展開せずに誤って `BOUNDED_SAFE` を報告する場合があります。[再現例と固定版の更新計画](https://github.com/kurochan001/kirimasim-formal-tests/issues/2)を確認してください。

## 回帰の規模

2026年12月30日の [Linux CI](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/52651800322) で単体試験181件、通常の13試験群、式の分割30件、検証計画の3項目が通りました。[有界検査の件数](docs/results.ja.md#12月30日独自版の対応範囲)は macOS arm64 と一致しています。下表の検査範囲には重複があります。

| 範囲 | 確認した内容 |
|---|---|
| 通常の `--all` | 有界検査1,560件、独自版の拒否22件、時間予算876件、上流シェルの階層調査12件 |
| [全深さ](docs/results.ja.md#すべての深さで照合した結果) | 80条件 × 深さ2〜256 × 2方式。固定版と比較用の版で各40,800件 |
| [状態機械](docs/machines.ja.md) | 全65,536表で各1か所を変更して393,216実行。先頭4,096表の各16か所で208,896実行 |
| [IC3 の証明と到達例](docs/ic3.ja.md) | 全65,536表 × 4状態。トレース210,688件、不変条件51,456件を外部で検査 |

有界検査1,560件の[証拠7,013件と再生707組](docs/results.ja.md#12月30日独自版の対応範囲)を検算しました。`FAILED` の681件は、すべて意図して入れた不具合の検出です。

| BOUNDED_SAFE | COVERED | FAILED | INCONCLUSIVE | INCONSISTENT |
|---:|---:|---:|---:|---:|
| 505 | 6 | 681 | 338 | 30 |

### 個別の試験を選ぶ

次の表の再生数は `KIRIMASIM` を指定した場合の値です。1組につき正常版と不具合版を各1回再生します。初期の42実行は拡張回帰に含まれ、`--all` では1回だけ数えます。

| コマンド | 回路と条件 | 深さ | 両方式の合計 | 期待する証拠 | 再生する反例 |
|---|---|---|---:|---:|---:|
| `./check.sh` | IRQ・1段バッファの7条件 | 2・3・5 | 42実行 | 26件 | 6組 |
| `./check.sh --extended` | [書き込みレジスタ・立ち上がり検出器を含む15条件](docs/regression.ja.md) | 2・3・4・5 | 120実行 | 164件 | 36組 |
| `./check.sh --fifo` | [1ビットデータ、1段・3段の FIFO の11条件](docs/fifo.ja.md) | 2・3・4・5・6・8・9・10 | 176実行 | 752件 | 78組 |
| `./check.sh --bus` | [バスの独立受付と応答遅延0・2の14条件](docs/bus.ja.md) | 3・4・5・6・7・12 | 168実行 | 1,272件 | 72組 |
| `./check.sh --burst` | [読み出しバーストの応答順と最終ビートの7条件](docs/burst.ja.md) | 2・3・4・5・12 | 70実行 | 362件 | 34組 |
| `./check.sh --reset` | [電源投入時の全4状態とリセット漏れの5条件](docs/reset.ja.md) | 2・3・4・5 | 40実行 | 232件 | 40組 |
| `./check.sh --bounds` | [深さ上限で初めて違反が見えるカウンターの2条件](docs/bounds.ja.md) | 254・255・256 | 12実行 | 12件 | 2組 |
| `./check.sh --prefix` | [途中で仮定が矛盾する場合を含む6条件](docs/prefix.ja.md) | 2・3・4・5 | 48実行 | 132件 | 12組 |

通常回帰では上の `--extended` から `--prefix` までの7試験群に、次の6試験群を加えます。

### 検証器ごとの対応範囲を調べる

| 試験 | 確認できること |
|---|---|
| [多ビット](docs/vectors.ja.md) · `--vectors-both` | 加算器、カウンター、FIFO の占有数、符号拡張、添字の方向、部分更新、65ビットの桁上がり。両方式で各100件を有界検査し、合計で証拠538件、再生68組を確認します。 |
| [演算子](docs/operators.ja.md) · `--operators` | 演算子、ビット幅、符号の規則を、個別の式と乱数で組み合わせた式の全入力で調べます。両方式で判定274件、変数を除数に使う式の拒否22件、証拠1,197件、再生137組を確認します。 |
| [assert の書き方](docs/properties.ja.md) · `--properties` | `\|->`、`##N`、`disable iff` など49通りを、結果の分かっている波形で調べます。判定392件、証拠2,152件、再生196組を確認します。フォークが違反を見落とす既知の条件も、ここで管理します。 |
| [状態機械](docs/machines.ja.md) | 同じ遷移表を2ビットのレジスタと1ビットのレジスタ2本で表し、各状態への最短距離と1ビットの故障を調べます。CI は8表を使います。 |
| [階層ラベル](docs/hierarchy.ja.md) | 独自版と上流シェルで、子回路の同名ラベルをインスタンスごとに検査します。フォークの固定版は拒否します。新版 `38d1670` では `--both` で両方の判定を検査できます。 |
| [時間予算](docs/budget.ja.md) · `--budget` | 独自版が時間切れになっても、見つけた証拠を残し、未確認の範囲を「違反なし」と報告しないこと。876件を検査し、共通の有界判定とは分けて数えます。 |

多ビット試験の FIFO は、満杯時の同時要求で1件入れ替えます。データ試験では同じ条件で読み出しだけを受け付けます。[2つの FIFO の違い](docs/fifo.ja.md#受付と保持の規則)を図で確認できます。

[固定版](versions.json)の各ツールが対応する範囲は次のとおりです。

| 機能 | フォークの CLI | 上流シェル | 独自版 | このリポジトリでの検査 |
|---|---|---|---|---|
| 1ビットと packed の多ビットの有界検査 | 対応 | 対応 | 対応 | 通常回帰で両方式の判定を照合 |
| シフト、乗算、除算、剰余 | 対応 | 対応 | 除数は定数のみ | [変数を除数に使う式](docs/operators.ja.md#独自版が対応していない演算子)の拒否理由も照合 |
| 途中で結果が決まる系列（`a \|-> b ##1 c` など） | [遅れる、または見落とす](docs/properties.ja.md#フォークが見落とす違反) | 同左 | 対応 | 元のずれと[式を分割した結果](docs/properties.ja.md#見落としを分割して再検査する)を照合 |
| 子回路の同名ラベル | 未対応 | 対応 | 対応 | 通常回帰で独自版の判定と上流シェルの証拠を検査 |
| 時間予算の指定 | 未対応 | 対応 | 対応 | 通常回帰で独自版の[時間切れの報告](docs/budget.ja.md)を検査 |
| k 帰納法 | 未対応 | 対応 | 試験機能 | 独自版の guard の証明と、任意の実験で上流シェルの証明書を検査 |
| 不変条件の探索 | 未対応 | 対応 | 試験機能 | [13回路の独立検査](docs/formal-plan.ja.md#独自版が出力した不変条件を確かめる) |
| IC3 による証明 | 未対応 | 対応 | 未対応 | 任意の実験で証明書を外部検査 |

シミュレータと独自版は、それぞれ指定する版の slang を使います。[固定版と最新版の差](docs/related-repositories.ja.md#固定版と最新版の差)を参照してください。

### 帰納法と証明書を試す

`NATIVE` と `KIRIMASIM` を指定して `python3 guard_proof.py --out runs/guard-01` を実行すると、guard 回路の帰納法を検算できます。`python3 invariant_proof.py --out runs/invariants-01` では13回路の不変条件と反例を検査します。[kirimasim-regress の検証計画](docs/formal-plan.ja.md)では初期42実行の有界検査と一緒に確認できます。

[任意実行の帰納法・IC3 試験](docs/induction.ja.md)では、1段の帰納検査が到達不能な状態から失敗する例を使い、2段の証明とリセット後の実反例を区別します。上流シェルが出した証明書と反例は別途ビルドした検査器で確認します。両 CLI の判定は有界のままです。この試験は `--all` の集計には入りません。

[状態機械の到達可能性と証明書](docs/ic3.ja.md)では、各状態に到達するトレースと、到達できない状態に対する不変条件を IC3 で求めます。各表の設計、モデル、検査結果を ZIP に保存し、あとから証明書を再検査できます。

[証明した性質の前提を確かめる試験](docs/vacuity.ja.md)では、FIFO とバスの各 assert に対し、前提を満たす経路があるかを別に調べます。1段 FIFO は全 cover に到達しても、2件目の移動を検査する前提には到達できません。

### GitHub Actions で実行する

[Formal regression](https://github.com/kurochan001/kirimasim-formal-tests/actions/workflows/regression.yml) は、きっかけによって実行する範囲が変わります。

| きっかけ | 単体試験 | ビルドと通常の13試験群 | 保存結果の再検査 |
|---|---|---|---|
| プルリクエスト | 実行 | なし | なし |
| 下記の対象ファイルを変えた `main` へのプッシュ | 実行 | 実行 | JUnit がある10試験群 |
| 対象ファイル以外だけを変えた `main` へのプッシュ | なし | なし | なし |
| 画面の **Run workflow** | 実行 | 実行 | JUnit がある10試験群 |

対象ファイルは、Python の試験コード、RTL、`check.sh`、`formal-plan.toml`、`versions.json`、`docs/baseline.json`、`docs/spec-0.3.ja.md`、ワークフローです。ビルドするのは[固定版](versions.json)の両検証器とシミュレータです。

通常の13試験群を実行する CI では、続けて[フォークの見落としの回避策](docs/properties.ja.md#見落としを分割して再検査する)と[検証計画の3項目](docs/formal-plan.ja.md)を実行し、両方の証明実験の証拠を再検査します。

## 結果を調べる

`--all` の場合は全体の出力先の下に `extended/` などの試験群別ディレクトリがあります。例えば `runs/ci-local/extended/edge_repeat-d4/native/report.json` には、冒頭の例を独自版で検査した実際の結果が入ります。

| 出力先 | 確認できること |
|---|---|
| `summary.md`、`summary.json`（全体） | 試験群ごとの合否と件数。個別試験が失敗しても後続の試験を実行します。 |
| `summary.json`（個別） | 合否、期待値、最初の違反・到達サンプル、終了値、証拠数、再生数、エラー |
| `junit.xml` | 条件・方式・深さ別の合否 |
| `条件名-d深さ/design.sv` | 不具合や仮定の切り替えを埋め込んだ共通入力 |
| `条件名-d深さ/informal/report.json`、`条件名-d深さ/native/report.json` | 実際の判定とプロパティ別の結果。フォークは `work/*.vcd`、独自版は JSON 内の `trace` に証拠を保存します。 |
| 各方式の `mutant/`、`control/`（複数の違反ではラベル別） | 再生時のテストベンチ、ログ、波形 |

[反例を読む例と切り分け手順](docs/regression.ja.md)では、深さの境界、過剰な仮定、`INCONCLUSIVE` の読み方も扱います。ログと波形には設計情報が含まれるため、`runs/` は Git の追跡対象外です。

### 保存した結果を再検査する

両検証器とシミュレータを使って保存した結果は、同じ試験コードと Python だけで再検査できます。

```bash
python3 audit_results.py extended runs/ci-local/extended
python3 audit_results.py vectors-both runs/ci-local/vectors-both
python3 audit_results.py bus runs/ci-local/bus --summary-only
python3 audit_sweep.py --stop 8 runs/ci-local/machines
```

[audit_results.py](audit_results.py) は期待値を計算し直し、集計、JUnit、入力 RTL、プロパティ単位の報告と証拠、再生用 RTL とテストベンチ、診断、両波形を照合します。`--vectors` で保存した実行では、独自版の終了値の記録、拒否理由、報告がないことを確認します。`--summary-only` は集計と JUnit だけを検査します。別の深さを指定した実行は[同じ区間を指定](docs/bounds.ja.md)してください。生成試験の集計には [audit_sweep.py](docs/machines.ja.md) を使います。

## 開発範囲

両方式で照合済みの範囲は単一クロックの同期回路で、信号は1ビットまたは packed の多ビットです。有界検査で反例がない場合も、指定した深さより先は未確認です。[初期の検証記録](docs/validation.ja.md)と[現在の検証結果](docs/results.ja.md)を分けて保存しています。共通の契約と非有界証明の計画は[共通仕様](docs/spec.ja.md)、開発時の注意点は[引き継ぎ](HANDOFF.ja.md)にまとめています。

本リポジトリの新規部分は [Apache-2.0 WITH LLVM-exception](LICENSE) です。外部エンジンのソースと実行ファイルは含みません。
