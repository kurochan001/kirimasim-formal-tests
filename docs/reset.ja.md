# 電源投入時の状態を使ってリセット漏れを再生する

[English](reset.md) · [README](../README.ja.md) · [資料案内](README.ja.md) · [入門実習](getting-started.ja.md) · [用語集](glossary.ja.md) · [FAQ](faq.ja.md)

[boot.sv](../rtl/boot.sv) はデータ `q` と有効フラグ `valid` の2ビットを保持します。両方とも初期値の指定がありません。最初の立ち上がりでは必ず `rst_n=0` とし、その後は任意のサイクルで再びリセットできます。リセットが有効なら両ビットをクリアし、無効なら `en` に従って書き込むか保持します。

```bash
python3 run.py --reset --plan
# README の3つの実行ファイルを設定してから実行
./check.sh --reset runs/reset-01
```

## 初期状態と観測時点

[参照モデル](../oracle.py)は `(q, valid)` の全4通りから探索します。`cp_00` から `cp_11` はどれもサンプル0だけで成立します。それぞれの到達例が別の初期状態を示すことを確認します。`ap_q` と `ap_valid` はリセットの次のサンプルで検査します。

| 条件 | リセット時の動作 | 最初の違反 | 両ビットが1で再リセットされる最初のサンプル |
|---|---|---|---:|
| `boot_ok` | 常に両ビットをクリア | 深さ5までなし | 2 |
| `boot_q` | データが残る | `ap_q` が1 | 2 |
| `boot_valid` | 有効フラグが残る | `ap_valid` が1 | 2 |
| `boot_full` | 両ビットが1のときだけ両方残る | 両方が1 | 1 |
| `boot_once` | 最初のリセットだけが効く | 両方が3 | 2 |

`boot_full` ではサンプル0で `11` から始まり、続けてリセットしてもサンプル1で `11` が残ります。`boot_once` では一度 `00` になり、サンプル1で `en=d=rst_n=1` を与え、サンプル2で再リセットします。違反を観測できるのはサンプル3です。深さ3の結果は `BOUNDED_SAFE`、深さ4では `FAILED` です。

[![boot_full は初期値11がサンプル1でも残る。boot_once はサンプル1で00になり、書き込みと再リセットの後のサンプル3で11が残る。正常版はどちらも00に戻る。](diagrams/reset-replay.ja.svg)](diagrams/reset-replay.ja.svg)

## 同じ入力と同じ初期値で比較する

1. 各検証器の証拠から入力列とサンプル0の `q`、`valid` を読みます。参照モデルで遷移と対象の違反を検算します。
2. テストベンチで不具合版と正常版の両方に同じ初期値を `force` し、時刻0で `release` します。最初の立ち上がりは5 nsです。検証器に渡した不具合版の RTL は変更しません。
3. [波形検査](../evidence.py)で両方の `tb.dut` の初期値、入力、各立ち上がり後の状態を照合します。正常版には正常な遷移を適用します。不具合版では同時に破れたものを含めてラベルと時刻を照合します。

たとえば `runs/reset-01/boot_full-d2/native/ap_q/mutant/sim.log` では15 nsで2件の違反が出ます。`control/` では両方がクリアされます。別の反例を返せるため、`ap_valid/` でも独立に再生します。

2026年12月16日に macOS arm64 で、5条件 × 深さ2・3・4・5 × 2方式の40実行が一致しました。照合した証拠は232件で、そのうち反例40件を各2回再生しました。[固定版](https://github.com/kurochan001/kirimasim-formal-tests/blob/43058a893e97ad23bddac986e47a3037a64a9bc1/versions.json)に加えて [フォーク 8cc1215](https://github.com/kurochan001/kirimasim-formal/commit/8cc12152f4d1ff3f4ee51ffefc796ae7693ada7e) と [独自版 ccab7a2](https://github.com/kurochan001/kirimasim-formal-native/commit/ccab7a2e9ebba880eaf019edd54daff927a8ccb6) の組でも、全40実行の判定、観測点、証拠数と再生数が一致しました。シミュレータはどちらも固定版です。

ここで扱う初期値は検証器が選んだ具体的な0と1です。未初期化の全レジスタや内部メモリへの一般化、X 伝搬の証明は対象外です。ほかの回帰では未初期化の出力が時刻0で X のままかを検査します。
