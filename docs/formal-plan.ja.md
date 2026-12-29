# 帰納法の検算と kirimasim-regress 連携

[English](formal-plan.md) · [README](../README.ja.md) · [検証結果](results.ja.md) · [仕様 0.3 案](spec-0.3.ja.md)

[検証計画](../formal-plan.toml)は、同じ結果一覧に「リセット後ずっと安全」「指定した深さまで安全」「違反を再現」の3種類を記録します。通常の `./check.sh --all` とは別に実行します。初期42件は拡張回帰にも含まれるので、合算しません。

## 実行する

[実行ファイルの設定](../README.ja.md#ビルド済みの検証器を使う)に従い、`INFORMAL`、`NATIVE`、`KIRIMASIM` を絶対パスで指定します。[kirimasim-regress](https://github.com/kurochan001/kirimasim-regress/tree/33024fa04ebf0701766971a996782804075c6a15) は [versions.json](../versions.json) の版を Python 3.11 以上の仮想環境にインストールします。リポジトリのルートで、未使用の出力先を選びます。

```bash
kirimasim-regress plan validate formal-plan.toml
kirimasim-regress run formal-plan.toml --out runs/plan-01
python3 guard_proof.py --audit runs/plan-01/runs/guard_induction/unseeded/attempt-1/out
```

[12月30日の検証結果](results.ja.md#独立検査と検証計画)には必要深さと証拠の改変に対する負例を含めました。

`summary.md` で2項目の合否を、`results.jsonl` の `formal.observations` で個々の結果を確認できます。各試行の `out/formal.json` は [kirimasim-regress.formal/1](https://github.com/kurochan001/kirimasim-regress/blob/33024fa04ebf0701766971a996782804075c6a15/docs/notes/m8-formal-proposal.md) 形式です。ルールのない結果は観測記録として残ります。

| 項目 | 実行内容 | ルール |
|---|---|---|
| `guard_induction` | 正常版と不具合版を K＝1、2、3 で検査し、反例を1組再生 | 正常版の証明と不具合版の反例の2件 |
| `bounded_initial` | IRQ とバッファの初期42実行を検算し、反例を6組再生 | 深さ3までの安全性2件、違反4件、cover 到達1件 |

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
