# kirimasim-formal-tests

[![Formal regression](https://github.com/kurochan001/kirimasim-formal-tests/actions/workflows/regression.yml/badge.svg?branch=main)](https://github.com/kurochan001/kirimasim-formal-tests/actions/workflows/regression.yml)
[![License](https://img.shields.io/badge/license-Apache--2.0%20WITH%20LLVM--exception-blue)](LICENSE)

同じ SystemVerilog 回路を2つの有界モデル検査器に渡し、**どの入力で、何サイクル目に、どのプロパティが破れるか**を検査します。たとえば立ち上がり検出器に High を2クロック続けて入力したとき、パルスが2サイクル続く不具合は、深さ3では見えず深さ4で初めて検出できます。

[検証結果と再現手順](docs/results.ja.md) ・ [15条件の期待値と反例の読み方](docs/regression.ja.md) ・ [共通仕様と開発計画](docs/spec.ja.md) ・ [初期検証の記録](docs/validation.ja.md) ・ [固定版](versions.json)

## まず試す

リポジトリのルートで実行します。Linux または macOS で、Bash と Python 3.10 以上の標準ライブラリだけで、ランナーの動作と各条件の期待値を確認できます。

```bash
./check.sh --self-test
python3 run.py --extended --plan
python3 run.py --vectors --plan
python3 run.py --fifo --plan
python3 run.py --bus --plan
python3 run.py --burst --plan
python3 run.py --reset --plan
python3 run.py --bounds --plan
python3 run.py --prefix --plan
```

`--plan` は検証器を起動せず、全列挙で求めた期待値を表示します。たとえば `edge_repeat` の深さ4で `ap_quiet=3` と表示されたら、最初の違反はサンプル3です。サンプルは0から数えます。

実行ファイルがそろっていれば、[環境変数](#ビルド済みの検証器を使う)を設定して次の1行で CI と同じ範囲を再現できます。全体試験では反例の再生も必須です。

```bash
./check.sh --all runs/ci-local
```

`runs/ci-local/summary.md` で方式別の検査数と結果を確認できます。初期42実行は拡張回帰に含めて1回だけ数えます。10の試験群について、有界検査782件、独自版の拒否試験100件、上流シェルの調査12件を区別します。生成試験は先頭8表を含みます。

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
| `./check.sh --extended` | [書き込みレジスタ・立ち上がり検出器を含む15条件](docs/regression.ja.md) | 2・3・4・5 | 120実行 | 164件 | 36組 |
| `./check.sh --fifo` | [1ビットデータ、1段・3段の FIFO の11条件](docs/fifo.ja.md) | 2・3・4・5・6・8・9・10 | 176実行 | 752件 | 78組 |
| `./check.sh --bus` | [バスの独立受付と応答遅延0・2の14条件](docs/bus.ja.md) | 3・4・5・6・7・12 | 168実行 | 1,272件 | 72組 |
| `./check.sh --burst` | [読み出しバーストの応答順と最終ビートの7条件](docs/burst.ja.md) | 2・3・4・5・12 | 70実行 | 362件 | 34組 |
| `./check.sh --reset` | [電源投入時の全4状態とリセット漏れの5条件](docs/reset.ja.md) | 2・3・4・5 | 40実行 | 232件 | 40組 |
| `./check.sh --bounds` | [深さ上限で初めて違反が見えるカウンターの2条件](docs/bounds.ja.md) | 254・255・256 | 12実行 | 12件 | 2組 |
| `./check.sh --prefix` | [途中で仮定が矛盾する場合を含む6条件](docs/prefix.ja.md) | 2・3・4・5 | 48実行 | 132件 | 12組 |

拡張回帰には初期の42実行も含まれます。証拠は反例と cover 到達例の合計です。再生1組につきシミュレーションを2回実行します。**意図して入れた不具合を期待どおり検出すれば、その試験は合格**です。

2026年12月16日には、[80条件を深さ2〜256で個別に検査](docs/results.ja.md)しました。固定版で有界検査35,700件、独自版の拒否試験5,100件が期待どおりでした。通常の CI は上表などの深さを選んで実行します。

### 検証器ごとの対応範囲を調べる

| 試験 | 確認できること |
|---|---|
| [多ビット](docs/vectors.ja.md) | 加算器、カウンター、FIFO の占有数、符号拡張、添字の方向、部分更新、65ビットの桁上がり。フォークの有界検査100件と独自版の拒否試験100件を分けて集計し、証拠269件、再生34組を確認します。 |
| [状態機械](docs/machines.ja.md) | 同じ遷移表を2ビットのレジスタと1ビットのレジスタ2本で表し、各状態への最短距離と1ビットの故障を調べます。CI は8表を使います。 |
| [階層ラベル](docs/hierarchy.ja.md) | 上流シェルで、子回路の同名ラベルをインスタンスごとに検査します。両 CLI は階層ラベルに未対応です。 |

多ビット試験の FIFO は、満杯時の同時要求で1件入れ替えます。データ試験では同じ条件で読み出しだけを受け付けます。

### 帰納法と証明書を試す

[任意実行の帰納法・IC3 試験](docs/induction.ja.md)では、1段の帰納検査が到達不能な状態から失敗する例を使い、2段の証明とリセット後の実反例を区別します。上流シェルが出した証明書と反例は別途ビルドした検査器で確認します。両 CLI の判定は有界のままです。この試験は `--all` の集計には入りません。

[状態機械の到達可能性と証明書](docs/ic3.ja.md)では、各状態に到達するトレースと、到達できない状態に対する不変条件を IC3 で求めます。各表の設計、モデル、検査結果を ZIP に保存し、あとから証明書を再検査できます。

[証明した性質の前提を確かめる試験](docs/vacuity.ja.md)では、FIFO とバスの各 assert に対し、前提を満たす経路があるかを別に調べます。1段 FIFO は全 cover に到達しても、2件目の移動を検査する前提には到達できません。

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
./check.sh --fifo runs/fifo-01
./check.sh --bus runs/bus-01
./check.sh --burst runs/burst-01
./check.sh --reset runs/reset-01
./check.sh --bounds runs/bounds-01
./check.sh --prefix runs/prefix-01
```

出力先は新しいディレクトリを指定します。省略すると `runs/` 以下に毎回新しい名前を作ります。ローカルでは実行ファイルの版を自動で切り替えません。`--all` の summary.json には両検証器、上流シェル、シミュレータの実行ファイルの SHA-256 を記録します。

### GitHub Actions で実行する

[Formal regression](https://github.com/kurochan001/kirimasim-formal-tests/actions/workflows/regression.yml) の **Run workflow** から実行できます。`main` に試験コード、RTL、固定版、基準結果、ワークフローの変更をプッシュした場合も、両検証器とシミュレータをビルドして `./check.sh --all` を実行します。プルリクエストでは Python の単体試験を実行します。

## 結果を調べる

| 出力先 | 確認できること |
|---|---|
| `summary.md`、`summary.json`（全体） | 試験群ごとの合否と件数。個別試験が失敗しても後続の試験を実行します。 |
| `summary.json`（個別） | 合否、期待値、最初の違反・到達サンプル、終了値、証拠数、再生数、エラー |
| `junit.xml` | 条件・方式・深さ別の合否 |
| `条件名-d深さ/design.sv` | 不具合や仮定の切り替えを埋め込んだ共通入力 |
| `informal/report.json`、`native/report.json` | 実際の判定とプロパティ別の結果。フォークは `work/*.vcd`、独自版は JSON 内の `trace` に証拠を保存します。 |
| 各方式の `mutant/`、`control/` | 再生時のテストベンチ、ログ、波形 |

[反例を読む例と切り分け手順](docs/regression.ja.md)では、深さの境界、過剰な仮定、`INCONCLUSIVE` の読み方も扱います。ログと波形には設計情報が含まれるため、`runs/` は Git の追跡対象外です。

### 保存した結果を再検査する

両検証器とシミュレータを使って保存した結果は、同じ試験コードと Python だけで再検査できます。

```bash
python3 audit_results.py extended runs/ci-local/extended
python3 audit_results.py vectors runs/ci-local/vectors
python3 audit_results.py bus runs/ci-local/bus --summary-only
```

[audit_results.py](audit_results.py) は期待値を計算し直し、集計、JUnit、入力 RTL、プロパティ単位の報告と証拠、再生用 RTL とテストベンチ、診断、両波形を照合します。多ビットの拒否例では終了値の記録、拒否理由、報告がないことを確認します。`--summary-only` は集計と JUnit だけを検査します。別の深さを指定した実行は[同じ区間を指定](docs/bounds.ja.md)してください。生成試験の集計には [audit_sweep.py](docs/machines.ja.md) を使います。

## 開発範囲

両方式で照合済みの範囲は単一クロック、各信号が1ビットの同期回路です。先の例の「深さ3まで安全」から、その先も安全とは結論できません。多ビットや非有界証明の計画は[共通仕様](docs/spec.ja.md)、開発時の注意点は[引き継ぎ](HANDOFF.md)にまとめています。

本リポジトリの新規部分は [Apache-2.0 WITH LLVM-exception](LICENSE) です。外部エンジンのソースと実行ファイルは含みません。
