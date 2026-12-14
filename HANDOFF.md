# kirimasim-formal-tests 開発引き継ぎ

2026年12月13日。初期実装は `f44b73d` です。ここで2つの検証器の共通仕様、独立した期待値、初期の検証記録を管理します。

**最初の作業**　[共通仕様](docs/spec.ja.md) と [初期検証の記録](docs/validation.ja.md) を読み、現行の42実行を再現してください。P2 では独自版の多ビット対応に合わせ、値の幅とビット順を照合する検査を追加する案です。

**2026年12月14日のハンドオフ**　シリーズ全体の調査からこのリポジトリに残った作業を、[2026年12月14日のノート](docs/notes/claude-code-handoff-2026-12-14.ja.md)にまとめました。多ビットの `trace` と非有界の判定を扱う共通仕様 0.3 の提案と、等価性の結果の契約です。コミットの trailer は `Assisted-by: <ツール>:<モデル>` で、`Co-Authored-By` は付けません（同じ日に保守者が、シリーズのすべてのリポジトリでそろえると決定）。

## 再現方法

[README](README.md) と [versions.json](versions.json) を確認します。既定では親ディレクトリの下に3リポジトリを並べます。`versions.json` は初期検証の記録です。実行時のバイナリを自動で切り替える機能はありません。

| 環境変数 | 指定する実行ファイル |
|---|---|
| `INFORMAL` | [フォーク](https://github.com/kurochan001/kirimasim-formal) の `target/release/kirimasim-formal`。同じ場所に上流の `informal` も必要です。 |
| `NATIVE` | [独自版](https://github.com/kurochan001/kirimasim-formal-native) の `build/kirimasim-formal-native` |
| `KIRIMASIM` | [シミュレータ](https://github.com/kurochan001/kirimasim) の `kirimasim`。省略すると4値シミュレーションでの再生をスキップします。 |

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

初期版はランナーの単体試験9件、7条件×深さ2・3・5×2方式の42実行、失敗0件です。26件の証拠を照合し、6件の反例をそれぞれ不具合版と正常版で再生します。`replay_pairs` が0なら再生の有無を確認してください。ローカルの実行入口は [check.sh](check.sh) です。GitHub Actions の夜間実行は未設定です。

## 不一致を調べる順序

1. `summary.json` の `passed`、`error` と `junit.xml` から対象を選びます。例えば `irq_bug-d3` の `design.sv` は両方式に渡した同一の入力です。対応する `informal.log` と `native.log` で終了値の原因を追います。
2. 各方式の `report.json` でトップ、深さ、仮定、プロパティ ID と種別、状態、最初の違反時点を比較します。`FAILED` が期待値の変異試験は、正しい違反を検出すれば試験として合格です。
3. フォークの `work/*.vcd` と独自版の `trace` は別の合法入力列を返すことがあります。各々の制約、状態遷移、最後の違反または到達を独立に検算します。未達時の `INCONCLUSIVE` と `NOT_REACHED` の意味を区別します。
4. `mutant/sim.log` と `control/sim.log` を確認します。IRQ のクリア優先バグはサンプル2、25 ns、バッファの保持漏れはサンプル3、35 ns が初期例の違反時点です。初回は0で、深さ N の観測は N−1 までです。

## 次の開発候補

- [run.py](run.py) の `CASES`、`FIELDS`、`ASSERTS`、`COVER` と [rtl](rtl) が試験定義です。`reference` は現在、1ビット状態と次の1サンプルまでの検査条件を扱います。多ビット化では幅2の加算とカウンターで全列挙を先に作り、桁あふれ、符号、保持、リセットを検査します。
- `vcd_rows` は固定版のスカラー波形を10刻みで読みます。`witness` は0と1だけを受理します。多ビット用には宣言幅、範囲方向、先頭ゼロ、未知値、信号の欠落を検査し、[test_runner.py](test_runner.py) に1ビット改変、誤ったラベル、深さのずれを加えます。
- `replay` は現在の2設計のポートとタイミングを前提とします。同期 FIFO は段数1・3の占有数から始め、満杯時書込み、同時要求、再リセットを検査します。データ配列は後続です。
- `main` 末尾に現行の42実行を確認する条件があります。追加時は欠落や重複を検出できる予定ケース一覧に更新します。基準の [baseline.json](docs/baseline.json) を実測差分だけで上書きせず、仕様から導いた理由と検証器の版を記録します。

生の RTL や波形、再生ログを `runs/` に保持し、公開フォークへ転記する場合は公開可能な独立の最小例を作成します。先行評価での教材38課題と、この共通回帰の42実行は別の試験群です。
