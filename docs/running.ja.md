# 通常回帰の実行ガイド

[English](running.md) · [README](../README.ja.md) · [資料案内](README.ja.md) · [検証結果](results.ja.md) · [旧版の記録](history.ja.md)

[実行ファイルを設定](../README.ja.md#ビルド済みの検証器を使う)し、リポジトリのルートで `./check.sh --all runs/ci-local` を実行します。保存先は新しい名前を選んでください。`check.sh` は単体試験が成功したあとに指定した試験を実行します。

| 環境変数 | `check.sh` で省略したとき | 注意点 |
|---|---|---|
| `INFORMAL` | `../kirimasim-formal/target/release/kirimasim-formal` | 同じディレクトリに上流の `informal` も必要 |
| `NATIVE` | `../kirimasim-formal-native/build/kirimasim-formal-native` | ビルド場所が異なるときはパスを変更 |
| `KIRIMASIM` | 個別の有界検査では再生を省略 | `--all`、状態機械、階層ラベル、時間予算には必須 |

## 個別の試験を選ぶ

オプションだけを示したコマンドには `./check.sh` を付けます。次の表の再生数は `KIRIMASIM` を指定した場合の値です。1組につき正常版と不具合版を各1回再生します。初期の42実行は拡張回帰に含まれ、`--all` では1回だけ数えます。

| コマンド | 回路と条件 | 深さ | 両方式の合計 | 期待する証拠 | 再生する反例 |
|---|---|---|---:|---:|---:|
| `./check.sh` | IRQ・1段バッファの7条件 | 2・3・5 | 42実行 | 26件 | 6組 |
| `./check.sh --extended` | [書き込みレジスタ・立ち上がり検出器を含む15条件](regression.ja.md) | 2・3・4・5 | 120実行 | 164件 | 36組 |
| `./check.sh --fifo` | [1ビットデータ、1段・3段の FIFO の11条件](fifo.ja.md) | 2・3・4・5・6・8・9・10 | 176実行 | 752件 | 78組 |
| `./check.sh --bus` | [バスの独立受付と応答遅延0・2の14条件](bus.ja.md) | 3・4・5・6・7・12 | 168実行 | 1,272件 | 72組 |
| `./check.sh --burst` | [読み出しバーストの応答順と最終ビートの7条件](burst.ja.md) | 2・3・4・5・12 | 70実行 | 362件 | 34組 |
| `./check.sh --reset` | [電源投入時の全4状態とリセット漏れの5条件](reset.ja.md) | 2・3・4・5 | 40実行 | 232件 | 40組 |
| `./check.sh --bounds` | [深さ上限で初めて違反が見えるカウンターの2条件](bounds.ja.md) | 254・255・256 | 12実行 | 12件 | 2組 |
| `./check.sh --prefix` | [途中で仮定が矛盾する場合を含む6条件](prefix.ja.md) | 2・3・4・5 | 48実行 | 132件 | 12組 |

通常回帰では上の `--extended` から `--prefix` までの7試験群に、次の6試験群を加えます。

## 検証器ごとの対応範囲を調べる

| 試験 | 確認できること |
|---|---|
| [多ビット](vectors.ja.md) · `--vectors-both` | 加算器、カウンター、FIFO の占有数、符号拡張、添字の方向、部分更新、65ビットの桁上がり。両方式で各100件を有界検査し、合計で証拠538件、再生68組を確認します。 |
| [演算子](operators.ja.md) · `--operators` | 演算子、ビット幅、符号の規則を、個別の式と乱数で組み合わせた式の全入力で調べます。両方式で判定274件、変数を除数に使う式の拒否22件、証拠1,197件、再生137組を確認します。 |
| [assert の書き方](properties.ja.md) · `--properties` | `\|->`、`##N`、`disable iff` など49通りを、結果の分かっている波形で調べます。判定392件、証拠2,152件、再生196組を確認します。フォークが違反を見落とす既知の条件も、ここで管理します。 |
| [状態機械](machines.ja.md) · `python3 sweep.py --stop 8 --out runs/machines-01` | 同じ遷移表を2ビットのレジスタと1ビットのレジスタ2本で表し、各状態への最短距離と1ビットの故障を調べます。CI の先頭8表で有界検査48件、証拠168件、再生24組を確認します。 |
| [階層ラベル](hierarchy.ja.md) · `python3 hierarchy.py --both --out runs/hierarchy-01` | 子回路の同名ラベルをインスタンスごとに検査します。両方式で判定24件、証拠64件、再生16組です。フォークの台帳と生の報告も照合し、同じ証拠は1回だけ数えます。 |
| [時間予算](budget.ja.md) · `--budget` | 独自版が時間切れになっても、見つけた証拠を残し、未確認の範囲を「違反なし」と報告しないこと。876件を検査し、共通の有界判定とは分けて数えます。 |

多ビット試験の FIFO は、満杯時の同時要求で1件入れ替えます。データ試験では同じ条件で読み出しだけを受け付けます。[2つの FIFO の違い](fifo.ja.md#受付と保持の規則)を図で確認できます。

[固定版](../versions.json)の各ツールが対応する範囲は次のとおりです。

| 機能 | フォークの CLI | 上流シェル | 独自版 | このリポジトリでの検査 |
|---|---|---|---|---|
| 1ビットと packed の多ビットの有界検査 | 対応 | 対応 | 対応 | 通常回帰で両方式の判定を照合 |
| シフト、乗算、除算、剰余 | 対応 | 対応 | 除数は定数のみ | [変数を除数に使う式](operators.ja.md#独自版が対応していない演算子)の拒否理由も照合 |
| 途中で結果が決まる系列（`a \|-> b ##1 c` など） | [遅れる、または見落とす](properties.ja.md#フォークが見落とす違反) | 同左 | 対応 | 元のずれと[式を分割した結果](properties.ja.md#見落としを分割して再検査する)を照合 |
| 子回路の同名ラベル | 対応 | 対応 | 対応 | 通常回帰で両 CLI の判定と上流シェルの証拠を検査 |
| 時間予算の指定 | 未対応 | 対応 | 対応 | 通常回帰で独自版の[時間切れの報告](budget.ja.md)を検査 |
| k 帰納法 | 未対応 | 対応 | 試験機能 | 独自版の guard の証明と、任意の実験で上流シェルの証明書を検査 |
| 不変条件の探索 | 未対応 | 対応 | 試験機能 | [13回路の独立検査](formal-plan.ja.md#独自版が出力した不変条件を確かめる) |
| IC3 による証明 | 未対応 | 対応 | 未対応 | 任意の実験で証明書を外部検査 |

シミュレータと独自版は、それぞれ指定する版の slang を使います。[固定版と最新版の差](related-repositories.ja.md#固定版と最新版の差)を参照してください。

## 帰納法と証明書を試す

`NATIVE` と `KIRIMASIM` を指定して `python3 guard_proof.py --out runs/guard-01` を実行すると、guard 回路の帰納法を検算できます。`python3 invariant_proof.py --out runs/invariants-01` では13回路の不変条件と反例を検査します。[kirimasim-regress の検証計画](formal-plan.ja.md)では初期42実行の有界検査と一緒に確認できます。

[任意実行の帰納法・IC3 試験](induction.ja.md)では、1段の帰納検査が到達不能な状態から失敗する例を使い、2段の証明とリセット後の実反例を区別します。上流シェルが出した証明書と反例は別途ビルドした検査器で確認します。両 CLI の判定は有界のままです。この試験は `--all` の集計には入りません。

[状態機械の到達可能性と証明書](ic3.ja.md)では、各状態に到達するトレースと、到達できない状態に対する不変条件を IC3 で求めます。各表の設計、モデル、検査結果を ZIP に保存し、あとから証明書を再検査できます。

[証明した性質の前提を確かめる試験](vacuity.ja.md)では、FIFO とバスの各 assert に対し、前提を満たす経路があるかを別に調べます。1段 FIFO は全 cover に到達しても、2件目の移動を検査する前提には到達できません。

## generate の条件を検査する

`INFORMAL` に固定版のフォークを指定します。[再現回路](../rtl/generate_inside.sv)では `N = 2` なので、最初のクロックで `q` が 0 から 1 に変わり、サンプル1で `ap_low` が破れます。[検査スクリプト](../generate_check.py)は深さ5で条件だけを変えた2例を実行します。CI でも通常の13試験群と別に検査します。

```bash
python3 generate_check.py --out runs/generate-01
python3 generate_check.py --audit runs/generate-01
```

| 条件 | 期待する結果 |
|---|---|
| `N inside {2, 3}` | 未対応の条件を示す診断と終了値2。`report.json` と `raw.json` はどちらも出ない |
| `N == 2 \|\| N == 3` | 終了値1、`ap_low` がサンプル1で `FAILED`。VCD で `q` の変化も確認 |

旧版は分岐を落とし、元の条件で誤って `BOUNDED_SAFE` を返しました。[Issue #2](https://github.com/kurochan001/kirimasim-formal-tests/issues/2) の対策はフォークの CLI にあります。上流シェルを直接呼ぶ場合は明示比較を使います。`--audit` は入力と保存された設計、終了値、診断、判定、波形を実行ファイルなしで照合します。

## GitHub Actions で実行する

[Formal regression](https://github.com/kurochan001/kirimasim-formal-tests/actions/workflows/regression.yml) は、きっかけによって実行する範囲が変わります。

| きっかけ | 単体試験 | ビルドと通常の13試験群 | 保存結果の再検査 |
|---|---|---|---|
| プルリクエスト | 実行 | なし | なし |
| 下記の対象ファイルを変えた `main` へのプッシュ | 実行 | 実行 | JUnit がある10試験群、階層ラベル、generate、式の分割、証明実験2種 |
| 対象ファイル以外だけを変えた `main` へのプッシュ | なし | なし | なし |
| 画面の **Run workflow** | 実行 | 実行 | JUnit がある10試験群、階層ラベル、generate、式の分割、証明実験2種 |

対象ファイルは、Python の試験コード、RTL、`check.sh`、`formal-plan.toml`、`versions.json`、`docs/baseline.json`、`docs/spec-0.3.ja.md`、ワークフローです。ビルドするのは[固定版](../versions.json)の両検証器とシミュレータです。

[regression.py](../regression.py) は通常回帰の中で、階層ラベルの保存結果、生成試験の集計、時間予算の記録も検算します。通常の13試験群を実行する CI では、続けて[フォークの見落としの回避策](properties.ja.md#見落としを分割して再検査する)と[検証計画の3項目](formal-plan.ja.md)を実行し、両方の証明実験の証拠を再検査します。

## 結果を調べる

`--all` の場合は全体の出力先の下に `extended/` などの試験群別ディレクトリがあります。例えば `runs/ci-local/extended/edge_repeat-d4/native/report.json` には、[立ち上がり検出器](regression.ja.md)を独自版で検査した結果が入ります。

| 出力先 | 確認できること |
|---|---|
| `summary.md`、`summary.json`（全体） | 試験群ごとの合否と件数。個別試験が失敗しても後続の試験を実行します。 |
| `summary.json`（個別） | 合否、期待値、最初の違反・到達サンプル、終了値、証拠数、再生数、エラー |
| `junit.xml` | 条件・方式・深さ別の合否 |
| `条件名-d深さ/design.sv` | 不具合や仮定の切り替えを埋め込んだ共通入力 |
| `条件名-d深さ/informal/report.json`、`条件名-d深さ/native/report.json` | 実際の判定とプロパティ別の結果。フォークは `work/*.vcd`、独自版は JSON 内の `trace` に証拠を保存します。 |
| 各方式の `mutant/`、`control/`（複数の違反ではラベル別） | 再生時のテストベンチ、ログ、波形 |

[反例を読む例と切り分け手順](regression.ja.md)では、深さの境界、過剰な仮定、`INCONCLUSIVE` の読み方も扱います。ログと波形には設計情報が含まれるため、`runs/` は Git の追跡対象外です。

## 保存した結果を再検査する

両検証器とシミュレータを使って保存した結果は、同じ試験コードと Python だけで再検査できます。

```bash
python3 audit_results.py extended runs/ci-local/extended
python3 audit_results.py vectors-both runs/ci-local/vectors-both
python3 audit_results.py bus runs/ci-local/bus --summary-only
python3 audit_sweep.py --stop 8 runs/ci-local/machines
python3 hierarchy.py --both --audit runs/ci-local/hierarchy-both
python3 budget.py --audit runs/ci-local/budget
```

[audit_results.py](../audit_results.py) は期待値を計算し直し、集計、JUnit、入力 RTL、プロパティ単位の報告と証拠、再生用 RTL とテストベンチ、診断、両波形を照合します。`--summary-only` は集計と JUnit だけを検査します。別の深さを指定した実行は[同じ区間を指定](bounds.ja.md)してください。生成試験の集計には [audit_sweep.py](machines.ja.md) を使います。

旧版で保存した階層ラベルの結果は[当時の手順](history.ja.md)で確認します。検査対象は信頼できる保存記録です。終了値の記録を期待値と照合します。元のプロセスの再実行や出所の認証は行いません。
