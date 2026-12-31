# 証明の独立検査と kirimasim-regress 連携

[English](formal-plan.md) · [README](../README.ja.md) · [検証結果](results.ja.md) · [仕様 0.3 案](spec-0.3.ja.md)

[検証計画](../formal-plan.toml)は、同じ結果一覧に「リセット後ずっと安全」「指定した深さまで安全」「違反を再現」の3種類を記録します。通常の `./check.sh --all` とは別に実行します。初期42件は拡張回帰にも含まれるので、合算しません。

## 実行する

[実行ファイルの設定](../README.ja.md#ビルド済みの検証器を使う)に従い、`INFORMAL`、`NATIVE`、`KIRIMASIM` を絶対パスで指定します。[kirimasim-regress](https://github.com/kurochan001/kirimasim-regress/tree/33024fa04ebf0701766971a996782804075c6a15) は [versions.json](../versions.json) の版を Python 3.12 以上の仮想環境にインストールします。リポジトリのルートで、未使用の出力先を選びます。

```bash
kirimasim-regress plan validate formal-plan.toml
kirimasim-regress run formal-plan.toml --out runs/plan-01
python3 guard_proof.py --audit runs/plan-01/runs/guard_induction/unseeded/attempt-1/out
python3 invariant_proof.py --audit runs/plan-01/runs/finite_invariants/unseeded/attempt-1/out
```

[12月30日の検証結果](results.ja.md#独立検査と検証計画)には必要深さと証拠の改変に対する負例を含めました。

`summary.md` で3項目の合否を、`results.jsonl` の `formal.observations` で個々の結果を確認できます。各試行の `out/formal.json` は [kirimasim-regress.formal/1](https://github.com/kurochan001/kirimasim-regress/blob/33024fa04ebf0701766971a996782804075c6a15/docs/notes/m8-formal-proposal.md) 形式です。ルールのない結果は観測記録として残ります。

| 項目 | 実行内容 | ルール |
|---|---|---|
| `guard_induction` | 正常版と不具合版を K＝1、2、3 で検査し、反例を1組再生 | 正常版の証明と不具合版の反例の2件 |
| `finite_invariants` | 13回路の36条件で不変条件と反例を検査し、22組を再生 | IRQ、FIFO の使用量、カウンタ、状態機械の2表現で10件 |
| `bounded_initial` | IRQ とバッファの初期42実行を検算し、反例を6組再生 | 深さ3までの安全性2件、違反4件、cover 到達1件 |

## 独自版が出力した不変条件を確かめる

`NATIVE` と `KIRIMASIM` を設定して、未使用の出力先を指定します。2行目の再検査には Python と保存ファイルだけが必要です。

```bash
python3 invariant_proof.py --out runs/invariants-01
python3 invariant_proof.py --audit runs/invariants-01
```

[検査器](../invariant_proof.py)は回路内のすべての assert を独自版の `--find-invariant` に渡します。独自版の基底検査は8サンプルです。[独立モデル](../finite.py)では2値の状態グラフ全体を列挙します。状態は `at_start` と出力レジスタの組です。電源投入時は `at_start=1` とし、レジスタの全初期値を調べます。最初のエッジではリセットを必須とします。その後の入力制約と遷移規則は時刻に依存しません。

- 幅優先探索で各 assert の最初の違反を求め、どの到達状態からも合法な入力で先に進めることを確認します。`count_both` ではサンプル3と5の両方の違反を再生します。まとめて証明できなかった回路では、基底検査だけを通ったラベルを証明済みにしません。
- 証明が成功した回路では `invariant.json` に書かれた節を読み取ります。全初期状態が不変条件を満たし、条件を満たすすべての状態からの合法な遷移で条件が保たれ、どの assert にも違反しないことを確認します。不変条件が許す未到達状態も対象です。節が空なら全状態が対象になります。
- 表 `0x4444` の状態機械は、どちらの表現でも `sel` を下位ビットに写し、上位ビットを0にします。ビット12の反転が変えるのは到達できない行だけです。不変条件でその行を除外できるかを調べます。ビット4を反転するとサンプル3で実際に違反します。

[対象回路](../finite.py)は guard、IRQ、バッファ、書き込みレジスタ、立ち上がり検出、符号拡張、昇順添字、加算器、部分書き込み、カウンタ、FIFO 使用量、状態機械の2表現です。[参照モデル](../oracle.py)との対応を確認した RTL または生成器のハッシュを固定します。解釈できる節はスカラーの状態と等値比較、同じ幅の符号なし10進定数との等値・上限比較に限定し、未知の式は拒否します。任意の RTL の意味を自動で抽出する機能はありません。

実験用の `kirimasim-formal-tests/invariants/1` には状態、仮定、証明済みのラベル、初回の違反、ツールの版、証拠のハッシュを記録します。再検査には同じ版の検査器を使います。SMT ファイルはハッシュとともに保存し、独立検査は全列挙で行います。`formal.json` に渡すのは検算済みの証明と再生した違反だけです。有界 CLI の共通仕様は 0.2 のままです。

### Yices でも問い合わせを確認する場合

両実験の再検査後に、`yices-smt2` を実行できる環境で検証計画全体の保存先を指定します。今の試験群で保存する問い合わせを再計算できます。RTL から SMT への変換の正しさは、この方法では検査できません。

```bash
python3 - runs/plan-01 <<'PYTHON'
from pathlib import Path
import subprocess, sys
files = sorted((Path(sys.argv[1]) / "runs").rglob("*.smt2"))
if len(files) != 99:
    raise SystemExit(f"expected 99 queries, found {len(files)}")
for path in files:
    result = subprocess.run(["yices-smt2", path], capture_output=True, text=True, timeout=10, check=True)
    if result.stdout.strip() != "unsat":
        raise SystemExit(f"{path} returned {result.stdout.strip()}")
print(f"{len(files)} unsat")
PYTHON
```

## guard の証明を単独で調べる

`NATIVE` と `KIRIMASIM` だけで実行できます。再検査には外部の実行ファイルは不要です。

```bash
python3 guard_proof.py --out runs/guard-01
python3 guard_proof.py --audit runs/guard-01
```

[guard.sv](../rtl/guard.sv) の安全性条件 `ap_safe` は、サンプル1以降に `hi` と `lo` が同時に1にならないことです。初回だけリセットを仮定します。[独立検査](../guard_proof.py)は各段数で、初期状態からの基底と、任意状態からの帰納段階を別々に照合します。

| K | 正常版 | 不具合版（`ESCAPE`） |
|---:|---|---|
| 1 | `STEP_SAT` | `STEP_SAT` |
| 2 | `ALL_UNSAT` | `STEP_SAT` |
| 3 | `ALL_UNSAT` | `BASE_FAILED`、サンプル3 |

正常版で K＝1 の帰納段階が失敗する経路は `10 → 11` です。リセット後に到達できるのは `00` と `01` だけです。[遷移表](../induction.py)の全4状態を参照モデルと照合し、次の3点を入力の全組み合わせで確認します。

1. 初期の2ビットがどの値でも、リセット後は `hi == 0` になる。
2. その後は、`hi == 0` のどの状態からでも次の `hi` は0になる。各状態で合法な入力を選び続けられる。
3. `hi == 0` なら `ap_safe` が成立する。

不具合版では、基底の入力から実際に `00 → 01 → 11` に進むことを確認します。同じ入力を両版で再生し、診断の時刻とラベル、両方の波形を検査します。

`report.json` は実験用の `kirimasim-formal-tests/guard/1` です。対象の RTL、仮定、ラベル、各段数の結果、検査器のソースと証拠の SHA-256 を記録します。`PROVEN` の根拠はこの回路専用の全列挙です。RTL と手書きのモデルの対応はレビューに依存します。RTL のハッシュが変わると検査を停止します。`continuation.smt2` は記録用で、合法な経路が続くことは Python で直接検査します。再検査は信頼できる保存先と同じ版のコードを使います。共通仕様 0.2 の有界の判定は変わりません。

## 有界検査を別の試験群に広げる

```bash
python3 regress_bounded.py --suite operators --out runs/expr-01
```

[有界検査のランナー](../regress_bounded.py)は、JUnit を出す試験群を実行し、[保存結果の再検査](../audit_results.py)が通ったあとにだけ `formal.json` を作ります。`irq_bug-d3/native/ap_set` のように回路、深さ、方式、ラベルで結果を識別します。

- `bounded` と `unreached` を合格とするルールには `min_depth` が必要です。検査器の未決着と、[フォークの既知のずれ](properties.ja.md#フォークのずれの扱い)で最初のサンプルが一致しない項目は `unknown` にします。
- `violated` と `reached` には証拠の相対パスを付けます。フォークは VCD、独自版の違反は再生 VCD、独自版の cover はトレースを含む `report.json` です。
- 未対応として拒否された入力は JUnit と集計で確認します。プロパティの判定は出力しません。
