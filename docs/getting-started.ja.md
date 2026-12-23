# はじめての形式検証実習

[English](getting-started.md) · [README](../README.ja.md) · [資料案内](README.ja.md) · [用語集](glossary.ja.md) · [FAQ](faq.ja.md)

**新しい割り込みが来た瞬間に、ソフトウェアが前の割り込みを消したら、新しい通知は残るでしょうか。** この回路の仕様では、新しい通知を残します。わずか3回の観測で、優先順位を取り違えた回路を見分けてみましょう。

## 1. まず手で追う

[割り込み回路](../rtl/irq.sv)の `pending` は「処理待ちの通知あり」を表す1ビットのメモです。クロックが立ち上がるたびに、次のルールで書き換えます。

1. `rst_n=0` ならリセットし、通知を消す。
2. それ以外で `event_i=1` なら新しい通知を記録する。
3. 新しい通知がなく `w1c=1` なら消す。どちらもなければ前の値を保つ。

立ち上がりで読み取る値の組を **サンプル** と呼び、0から数えます。今の入力で書き換えた結果は、次の行で読み取れます。表のサンプル1で、通知と消去の両方が届きます。

| サンプル | `rst_n` | `event_i` | `w1c` | 正常版の `pending` | 消去を優先した版の `pending` |
|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 任意 | 任意 |
| 1 | 1 | 1 | 1 | 0 | 0 |
| 2 | 1 | 0 | 0 | **1** | **0** |

同じ3回の観測を波形で表すと次のようになります。

[![サンプル1で event_i と w1c がともに1になる。サンプル2の pending は正常版が1、消去を優先した版が0になる。](diagrams/irq-race.ja.svg)](diagrams/irq-race.ja.svg)

この入力列は「新しい通知が消える場合がある」と示す具体例です。これを **反例** と呼びます。シミュレーションでは選んだ入力列で回路を動かせます。ここで使う形式検証器は、許された入力と初期値の中から、指定した範囲内で規則を破る例を探します。

## 2. Python だけで予想を確かめる

Linux または macOS のターミナルを開きます。すでに取得済みなら、`kirimasim-formal-tests` のディレクトリに移動してください。初めて取得する場合は Git で次の2行を実行します。

```bash
git clone https://github.com/kurochan001/kirimasim-formal-tests.git
cd kirimasim-formal-tests
```

次のコマンドには Python 3.10 以上の標準ライブラリだけを使います。

```bash
python3 --version
python3 run.py --depths 2..3 --plan
```

先頭に `Expected results only (no checker executed)` と出れば正常です。`--plan` は [Python の参照モデル](../oracle.py)で期待値を計算します。ここではまだ検証器を起動していません。出力のうち次の4行を比べます。

```text
irq_ok            2    BOUNDED_SAFE    cp_both=1
irq_ok            3    BOUNDED_SAFE    cp_both=1
irq_bug           2    BOUNDED_SAFE    cp_both=1
irq_bug           3    FAILED          ap_set=2 cp_both=1
```

**深さ** は観測するサンプルの個数です。深さ2では表の0、1行目までしか見えず、どちらも `BOUNDED_SAFE` です。深さ3で2行目を観測すると、不具合版だけが `FAILED` になります。`ap_set=2` の2は最初に違反が見えたサンプル番号です。

## 3. 検査する規則を読む

```systemverilog
ap_set:   assert property (@(posedge clk) rst_n && event_i |=> pending);
cp_both:  cover property (@(posedge clk) rst_n && event_i && w1c);
```

| 記法 | この例での意味 |
|---|---|
| `@(posedge clk)` | クロックの立ち上がりで読む |
| `assert` と `\|=>` | 左側の条件が成立したら、**次の**サンプルで右側が成り立つことを要求する。ここでは通知が残ること |
| `cover` | この条件が成立する例を探す。`cp_both=1` はサンプル1で同時要求が可能という意味 |
| `assume` | 検査する入力などを制限する。この回路では最初のサンプルでリセットを要求する |

同じ行の `cp_both=1` と `ap_set=2` は別々に求めた最初の時点です。この例では表の入力列で両方を説明できます。一般にはプロパティごとに入力列が異なることがあります。

## 4. 練習問題

同じ出力で `irq_masked` を見てください。同時要求を禁止すると、バグは直ったと言えるでしょうか。

<details>
<summary>答えと、次に見る行</summary>

回路には消去優先の不具合が残ります。仮定が反例の入力を禁止し、`cp_both` にも到達できないので、全体は `INCONCLUSIVE` です。`irq_conflict` では最初にリセットする条件とリセットを禁止する条件が衝突し、最初の1行も作れません。こちらは `INCONSISTENT` です。

</details>

次は `python3 run.py --extended --depths 3..4 --plan` を試し、`edge_repeat` の違反がどの行で見えるか予想してください。[波形図と解説](regression.ja.md)で答え合わせができます。

## 5. 検証器で実測する（任意）

ここからは [実行ファイル3本](../README.ja.md#ビルド済みの検証器を使う)を設定した Bash で実行します。設定前でも `./check.sh --self-test` で Python の単体試験を実行できます。

```bash
out="runs/first-irq-$(date -u +%Y%m%dT%H%M%SZ)-$$"
./check.sh "$out" &&
  python3 audit_results.py initial "$out" &&
  python3 -m json.tool "$out/irq_bug-d3/native/report.json"
```

初期試験は7条件 × 深さ3通り × 2方式で42実行です。`42/42 expectations met` なら、意図した不具合も期待どおりに検出できました。最後に表示する JSON で `id` が `ap_set` の項目を探し、`sample` が2、`trace` の3行目で `pending` が0になっていることを確認します。反例の入力は表と違っても構いません。

[よくある質問](faq.ja.md)では、実行ファイルの探し方や反例の再生ログを読む手順を説明しています。
