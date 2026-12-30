# kirimasim-formal-tests 開発引き継ぎ

[English](HANDOFF.md) · [README](README.ja.md) · [資料案内](docs/README.ja.md) · [入門実習](docs/getting-started.ja.md)

2026年12月30日更新。初期実装は `f44b73d` です。ここで2つの検証器の共通仕様、独立した期待値、初期の検証記録を管理します。

[関連リポジトリと実行環境](docs/related-repositories.ja.md) ・ [用語集](docs/glossary.ja.md) ・ [FAQ と切り分け](docs/faq.ja.md) ・ [仕様と実装状況](docs/spec.ja.md#実装状況と仕様の読み分け)

**通常回帰**　フォーク `38d1670`、svlang `6c25f24`、独自版 `ea9a90e`、kirimasim 0.7.5 が[固定版](versions.json)です。独自版とシミュレータの slang は別々にビルドします。`./check.sh --all` は階層ラベルの両 CLI 判定を `hierarchy-both` に保存します。[旧版の再検査](docs/history.ja.md)では当時のモードを使います。

**最新の実測**　[Linux CI（`b440d75`）](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/52661721217) と macOS arm64 で単体試験187件と通常の13試験群が合格しました。[有界検査1,572件、証拠7,045件、再生715組](docs/results.ja.md)です。[実行ガイド](docs/running.ja.md)に試験群のコマンドと再検査の手順をまとめました。

**一括実行**　3つの実行ファイルを指定して `./check.sh --all runs/ci-local` で CI の試験群を実行します。[regression.py](regression.py) は各方式の証拠、期待した再生数、JUnit の試験名、生成試験の範囲を照合します。個別の切り分けは下記を参照してください。

**保存結果の再検査**　`python3 audit_results.py extended runs/ci-local/extended` などで、個別の試験群の記録を読み取ります。初期42実行の試験群名は `initial` です。反例があるときは両版の再生記録が必要です。検査対象は信頼できるローカルの記録です。検査時のプロセス終了値を再現したり、ファイルの出所を認証したりする機能はありません。CI では JUnit がある各試験群を再検査します。

**最初の作業**　[共通仕様](docs/spec.ja.md) と [初期検証の記録](docs/validation.ja.md) を読み、初期の42実行を再現してください。その後、[拡張回帰](docs/regression.ja.md)で深さ4と追加の2回路を確認します。[多ビット試験](docs/vectors.ja.md)は `./check.sh --vectors-both` で実行し、両方式の証拠を要求します。`--vectors` は独自版の拒否を期待するので、多ビット対応前の独自版にだけ使います。

**過去の引き継ぎとその後の進捗**　[12月14日のノート](docs/notes/claude-code-handoff-2026-12-14.ja.md)にある多ビットの `trace`、時間予算、非有界判定の受け入れ条件は [0.3 案](docs/spec-0.3.ja.md) にまとめました。現行の共通判定は 0.2 のままです。等価性の結果の契約は後続の検討事項です。

コミットの trailer は `Assisted-by: <ツール>:<モデル>` で、`Co-Authored-By` は付けません。

## 再現方法

[README](README.ja.md) と [versions.json](versions.json) を確認します。既定では親ディレクトリの下に3リポジトリを並べます。`versions.json` は CI がビルドする版です。過去の測定で使った版は[検証結果](docs/results.ja.md)に書いています。実行時のバイナリを自動で切り替える機能はありません。

| 環境変数 | 指定する実行ファイル |
|---|---|
| `INFORMAL` | [フォーク](https://github.com/kurochan001/kirimasim-formal) の `target/release/kirimasim-formal`。同じ場所に上流の `informal` も必要です。 |
| `NATIVE` | [独自版](https://github.com/kurochan001/kirimasim-formal-native) の `build/kirimasim-formal-native` |
| `KIRIMASIM` | [シミュレータ](https://github.com/kurochan001/kirimasim) の `kirimasim`。個別の有界検査では省略時に再生をスキップし、`--all` では必須です。 |

リポジトリのルートで実行します。既定以外の場所は絶対パスで指定できます。下記は再生込みの確認です。事前に `KIRIMASIM` を設定します。例は `export KIRIMASIM="$PWD/../kirimasim/build/src/driver/kirimasim"` です。

```bash
set -eu
test -x "$KIRIMASIM"
out="runs/handoff-$(date -u +%Y%m%dT%H%M%SZ)-$$"
./check.sh "$out"
python3 - "$out" <<'PY'
import json, sys
from pathlib import Path
s = json.loads((Path(sys.argv[1]) / "summary.json").read_text())
print({k: s[k] for k in ("tests", "failures", "witnesses", "replay_pairs")})
PY
```

初期の7条件 × 深さ2・3・5 × 2方式は42実行、失敗0件が期待値です。26件の証拠を照合し、6件の反例をそれぞれ不具合版と正常版で再生します。`replay_pairs` が0なら再生の有無を確認してください。ローカルの実行入口は [check.sh](check.sh) です。GitHub Actions の夜間実行は未設定です。

拡張回帰では、上記のコマンドを `./check.sh --extended "$out"` に変えます。初期版を含む120実行、証拠164件、再生36組を見込みます。`./check.sh --self-test` は単体試験、`python3 run.py --extended --plan` は期待値の表示だけを行います。いずれも両検証器の実行ファイルは不要です。

[CI](.github/workflows/regression.yml) はプルリクエストで単体試験を行います。対象ファイルの main へのプッシュと手動実行では、固定版をビルドして generate の2例、通常の13試験群、式の分割30件、検証計画の3項目を確認します。階層ラベル、JUnit のある10試験群、generate の結果、証明実験の記録も再検査します。

### 通常回帰の試験群

`./check.sh --all` はこの表の試験群と拡張回帰を実行します。個別に実行するときのコマンドと、変更時に守る条件をまとめます。

| 試験群 | 個別のコマンド | 変更するときの注意 |
|---|---|---|
| [FIFO のデータ](docs/fifo.ja.md) | `./check.sh --fifo` | [参照キュー](fifo_model.py)で先頭から順に内容を検算する。満杯時の同時要求では読み出しだけを受け付ける。`occupancy` は入れ替え |
| [バス教材の縮小例](docs/bus.ja.md) | `./check.sh --bus` | 固定アドレス1個、データとストローブ各1ビットに絞り、書き込み要求の組み合わせ、応答保持、同時読み書き、リセットを確認する。遅延2の再生では正常版にも `DELAY2` を残す |
| [読み出しバースト](docs/burst.ja.md) | `./check.sh --burst` | 各1〜2ビートの要求を2件まで保持し、ID と最終ビートの通知を検査する。満杯だったエッジは、先頭の要求を完了しても次を受け付けない |
| [電源投入時のリセット](docs/reset.ja.md) | `./check.sh --reset` | `REPLAY_INITIAL` に入れた `boot` だけは、最初のクロック前に反例の初期状態を設定して直ちに解放する。ほかの回路は初期値が X であることを引き続き検査する |
| [深さの上限](docs/bounds.ja.md) | `./check.sh --bounds` | 1つの深さの期待値は `python3 run.py --bounds --depths 256 --plan` で確認する。範囲指定は両端を含む |
| [途中で矛盾する仮定](docs/prefix.ja.md) | `./check.sh --prefix` | 全体が INCONSISTENT でも合法な区間での反例を再生する。今の参照モデルでは、仮定がサンプル番号と当該入力だけで決まる。直前の入力や状態に依存する制約を加えるときは、次の観測が可能かを状態ごとに調べる |
| [多ビット](docs/vectors.ja.md) | `./check.sh --vectors-both` | 両方式の証拠を要求する。`--vectors` は多ビット対応前の独自版にだけ使う |
| [演算子](docs/operators.ja.md) | `./check.sh --operators` | 期待値は[評価器](expressions.py)で計算し、ツールの出力に合わせて直さない。変数を除数に使う式だけが拒否対象。生成範囲を決める `EXTENDED_OPS` は固定する。乱数の式を変えると[単体試験](test_expressions.py)のハッシュも変わる |
| [assert の書き方](docs/properties.ja.md) | `./check.sh --properties` | 期待値は [property_model.py](property_model.py) で計算する。フォークだけは、最後まで待って判定する svlang の設計と、その間の `disable iff` で違反が消える[不具合](https://github.com/mayurkubavat/svlang/issues/1)を `run.view` で扱う。書き方を追加したら `python3 properties.py` で波形を選び直す |
| [状態機械の生成](docs/machines.ja.md) | `python3 sweep.py --stop 8 --out runs/machines` | 3つの実行ファイルが必要。16か所を1つずつ反転するときは生成と集計の両方に `--all-flips` を付ける。長い検査は `--start` と `--stop` で分割する。完走前の集計は部分結果 |
| [階層ラベル](docs/hierarchy.ja.md) | `python3 hierarchy.py --both --out runs/hierarchy-01` | 両方式の判定24件とシェルの記録。`--both --audit DIR` で再検査 |
| [generate の条件](docs/running.ja.md#generate-の条件を検査する) | `python3 generate_check.py --out runs/generate-01` | `inside` の拒否と明示比較でのサンプル1の反例。`--audit DIR` で再検査 |
| [時間予算](docs/budget.ja.md) | `./check.sh --budget` | 0.3 案の範囲なので 0.2 の判定とは別に数える。未決着の件数は計算機の速さで変わるため比べず、報告の内容を1件ずつ検査する。経過時間を測る `hard-*` は、ほかの実行が終わってから始める。保存結果は `python3 budget.py --audit DIR` で再検査する |

### 不変条件と見落としの検査

- 対象は [finite.py](finite.py) に列挙しています。追加前に、電源投入時の状態、合法入力、初回リセット後の時刻非依存性、1遷移で判定できる assert と RTL の対応を確認します。[再検査](docs/formal-plan.ja.md#独自版が出力した不変条件を確かめる)では不変条件の節と実反例を検算します。
- [disable_check.py](disable_check.py) は [assert の書き方の保存結果](docs/properties.ja.md#見落としを分割して再検査する)を使い、見落としのある7種類を別に検査します。修正済みの svlang に切り替えるときは、元の試験の期待値と分割の検査を一緒に見直します。

### guard の独立検査と検証計画

通常の試験群を実行する CI では、続けて [formal-plan.toml](formal-plan.toml) を実行します。[再現手順と適用範囲](docs/formal-plan.ja.md)も参照してください。guard の RTL を変えたときは、ハッシュを更新する前に独立の遷移表、初回リセットの仮定、不変条件との対応を再確認します。`STEP_SAT` は実反例に数えません。

### 外部検査器を使う任意の実験

通常の CI では、外部検査器を必要としない単体試験だけを実行します。`INFORMAL` に加えて `PROOF_TOOLS` と `CERT_CHECK` を[準備](docs/induction.ja.md#再現手順)します。

| 実験 | コマンド | 読み取るときの注意 |
|---|---|---|
| [帰納法の独立検査](docs/induction.ja.md) | `python3 induction.py --out runs/induction-01` | `NATIVE` と `KIRIMASIM` も必要。上流シェルの結果は実験用の別スキーマに保存し、0.2 の有界判定に混ぜない |
| [状態機械の IC3](docs/ic3.ja.md) | `python3 proof_sweep.py --out runs/ic3`<br>`python3 audit_proofs.py --stop 8 --recheck runs/ic3` | 先頭8表を確認し、証明書とトレースを再検査する。IC3 のビットレベルのトレースと表示用の VCD は異なる長さになり得る。BMC では最初の観測時点を引き続き検査する |
| [前提の到達性](docs/vacuity.ja.md) | `python3 vacuity.py --out runs/vacuity-01` | 1段 FIFO の `ap_shift` と、常時リセット時の `ap_reset` 以外のすべての assert は、前提が成立しないことまで検査する |

## 不一致を調べる順序

1. `summary.json` の `passed`、`error` と `junit.xml` から対象を選びます。例えば `irq_bug-d3` の `design.sv` は両方式に渡した同一の入力です。対応する `informal.log` と `native.log` で終了値の原因を追います。
2. 各方式の `report.json` でトップ、深さ、仮定、プロパティ ID と種別、状態、最初の違反時点を比較します。`FAILED` が期待値の変異試験は、正しい違反を検出すれば試験として合格です。
3. フォークの `work/*.vcd` と独自版の `trace` は別の合法入力列を返すことがあります。各々の制約、状態遷移、最後の違反または到達を独立に検算します。未達時の `INCONCLUSIVE` と `NOT_REACHED` の意味を区別します。
4. `mutant/sim.log` と `control/sim.log` を確認します。IRQ のクリア優先バグはサンプル2、25 ns、バッファの保持漏れはサンプル3、35 ns が初期例の違反時点です。初回は0で、深さ N の観測は N−1 までです。

## 現行の試験定義と次の開発候補

- [oracle.py](oracle.py) の `CASES` は初期の7条件、`EXTRA_CASES` は追加の8条件です。入出力、assert、cover はトップ別に定義します。[rtl](rtl) と独立に遷移を記述します。状態は出力順のタプルで、`WIDTHS` に宣言したポートは幅に応じた値域を列挙します。次の1サンプルまでの検査に対応しています。
- `STATIONARY_AFTER_RESET` は初回の後で許される入力、遷移、判定が時刻に依存せず、どの時点にも合法入力がある回路用です。到達済み状態からは最初の遷移だけを調べます。新しい回路は既定の時刻ごとの全列挙から始め、両者の一致を確認してから追加してください。
- [run.py](run.py) の `matrix` と `check_inventory` が条件・深さ・検証器の組の欠落と重複を調べます。[test_regression.py](test_regression.py) は初期の [baseline.json](docs/baseline.json) と全42実行の期待値を照合します。初期記録は保存し、追加の実測は別に記録します。
- [evidence.py](evidence.py) の `vcd_rows` は固定版のスカラーとベクターの値、宣言、クロックを調べます。立ち上がりは10刻み、半周期は5、最後の空の時刻はサンプルに含めません。[test_evidence.py](test_evidence.py) で波形・JSONの破損、[test_cli.py](test_cli.py) でタイムアウト、終了値、ログ、JUnit、上書き拒否を検査します。
- `replay` は `INPUTS` と `OUTPUTS` から接続を作ります。複数の assert に違反したときはラベルごとに再生先を分けます。診断の行番号で識別できるように、ラベルと `assert property` は同じ行に書きます。
- [0.3 案](docs/spec-0.3.ja.md)の D4 は信号表と固定幅の 2 進文字列です。固定版の独自版は、多ビットの回路でこの両方を出力します。[多ビットの20条件](test_vectors.py) は両方式で実行します。単体試験では合成した独自版のデータも使い、壊れた証拠の検出を確かめます。

生の RTL や波形、再生ログを `runs/` に保持し、公開フォークへ転記する場合は公開可能な独立の最小例を作成します。先行評価での教材38課題と、このリポジトリの回帰は別の試験群です。
