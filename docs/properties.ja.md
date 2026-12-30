# assert の書き方を照合する

[English](properties.md) · [README](../README.ja.md) · [資料案内](README.ja.md) · [入門実習](getting-started.ja.md) · [用語集](glossary.ja.md) · [FAQ](faq.ja.md)

ほかの試験群の assert は、ほぼ `|=>` と `$past` だけで書かれています。この試験群は、`|->`、`##N`、`[*N]`、`disable iff`、`$stable` など49通りの書き方を、結果の分かっている波形に当てはめます。その結果、**固定版のフォークが違反を見落とす場合がある**ことが分かりました。

```bash
export INFORMAL=/path/to/kirimasim-formal NATIVE=/path/to/kirimasim-formal-native KIRIMASIM=/path/to/kirimasim
python3 run.py --properties --plan
./check.sh --properties runs/properties-01
python3 audit_results.py properties runs/properties-01
```

1行目の `INFORMAL` と同じ場所に上流の `informal` も必要です。`./check.sh --all` にも含まれます。

## フォークが見落とす違反

次の回路では、サンプル1で `a` が1、`b` が0です。`c` の値を待つまでもなく、違反はこの時点で確定します。

```systemverilog
module lost(input logic clk, rst_n);
  logic [2:0] n = 3'd0;
  logic a, b, c;
  always_ff @(posedge clk) n <= n + 3'd1;
  assign a = n == 3'd1;
  assign b = 1'b0;
  assign c = 1'b0;
  as_rst: assume property (@(posedge clk) rst_n == (n != 3'd2));
  ap_x: assert property (@(posedge clk) disable iff (!rst_n) a |-> b ##1 c);
endmodule
```

[![サンプル1で違反が確定する。独自版とシミュレータはその時点で報告する。フォークはサンプル2まで待ち、rst_n が0になるので検査を取り消して BOUNDED_SAFE と報告する。](diagrams/property-late.ja.svg)](diagrams/property-late.ja.svg)

| ツール | 深さ2・3・5での `ap_x` |
|---|---|
| 独自版 | `FAILED`、サンプル1 |
| kirimasim | サンプル1（15 ns）で違反 |
| フォーク | `BOUNDED_SAFE` |

フォークは、検査が最も長く続く場合の最後のサンプルまで、判定を待ちます。そのため、次の3つのずれが生じます。

| ずれ | 起きる条件 | 扱い |
|---|---|---|
| 違反や到達を、確定より後のサンプルで報告する | 系列の途中で結果が決まる | svlang の設計 |
| 指定した深さの終わり近くにある違反や到達を報告しない | 判定を待つサンプルが深さに収まらない | 上の設計の影響。深さを増やすと報告する |
| 違反や到達が消える | 結果が確定したあと、待つ間に `disable iff` の条件が成り立つ | 不具合として[報告済み](https://github.com/mayurkubavat/svlang/issues/1) |

どれも、フォークが使う SystemVerilog 変換部品 svlang の動作です。遅れて報告することは、svlang のソースに意図した動作として書かれています。一方、結果が確定したあとの `disable iff` は、判定を変えないはずです。図の例はこの不具合にあたり、深さを増やしても違反は現れません。

2026年12月30日に固定版の svlang `6c25f24` で再現しました。12月23日には v0.9.0（266a4ed）、v0.10.5、当時の `main` の 89678ea でも確認しています。

### 実務での避け方

`a |-> b ##1 c` は、`a |-> b` と `a |=> c` の2つの assert に分けてください。どちらも最後のサンプルで判定が決まるので、フォークでも正しく報告します。

## 調べる書き方

1つの回路に4組の波形を置き、同じ書き方の assert と cover をそれぞれに付けます。cover は、前提が成立したうえで検査が通ったことを確かめます。正常版ではすべての assert が成り立ち、不具合版では波形を1ビットずつ変えて、2つ以上を違反にします。

| 種類 | 書き方の数 | 例 | 独自版 |
|---|---:|---|---|
| 含意と遅延 | 17 | `a \|-> b`、`a \|-> ##2 b`、`a ##1 b \|=> c` | 対応 |
| 固定回数の繰り返し | 5 | `a[*2] \|-> b`、`a \|=> b[*2]` | 対応 |
| 前の値との比較 | 7 | `$past`、`$stable`、`$changed`、`$rose`、`$fell` | 対応 |
| 長さが変わる系列 | 7 | `##[1:2]`、`##[1:$]`、`[*1:2]`、`first_match`、`[->1]` | 対応 |
| 系列の組み合わせ | 4 | `and`、`or`、`intersect`、`throughout` | 対応 |
| 性質の組み合わせ | 9 | `not`、`implies`、`iff`、`if`–`else`、`nexttime`、`until` | 対応 |

それぞれを `disable iff (!rst_n)` の有無で分けるので、98組、196回路になります。深さは7です。両方式とも全196回路で判定と証拠を照合します。独自版で新たに判定する20通りが80件を占めます。

## 期待値と波形の決め方

期待値は [property_model.py](../property_model.py) で計算します。IEEE 1800 の16章の規則に沿って、サンプルごとに始まる検査を1つずつ追い、違反または成立が確定したサンプルを記録します。検証器の出力は使いません。[単体試験](../test_properties.py)では手計算の値と照合します。

波形は [property_waves.json](../property_waves.json) に保存しています。`|->` と `|=>` の取り違え、遅延や回数の1つのずれ、`disable iff` の無視など、ありそうな読み違いを1つずつ評価器に入れ、どれも結果が変わる波形を選びました。意味が同じで見分けられない組は、単体試験に列挙しています。

再生では、シミュレータが報告した違反の時刻と回数を、すべて期待値と比べます。

## フォークのずれの扱い

フォークには「最後まで待って判定する」という規則で計算した期待値を使います。規格どおりの期待値と異なる回路は196のうち42です。`summary.json` の `late_fork_results` にこの42を記録します。最初の違反と到達を、assert と cover ごとに比べた内訳は次のとおりです。

| ずれ | assert の違反 | cover の到達 |
|---|---:|---:|
| 遅れて報告する | 43 | 50 |
| 深さに収まらず報告しない | 27 | 3 |
| `disable iff` で消える（不具合） | 7 | 3 |

フォークの svlang を不具合の直った版に上げると、この試験は失敗します。遅れて報告する設計が残る場合は、[property_model.py](../property_model.py) の `late_outcomes` で、`disable iff` を調べる範囲を結果が確定するサンプルまでに縮めてください。遅れもなくなる場合は、[run.py](../run.py) の `view` から特別扱いを外してください。

### 見落としを分割して再検査する

```bash
python3 disable_check.py --properties runs/properties-01 --out runs/split-01
python3 disable_check.py --properties runs/properties-01 --audit runs/split-01
```

[追加検査](../disable_check.py)は元の392実行を再検査してから、見落としのある7種類の式を判定時点が固定の式に分け、フォークで実行します。4組の入力波形、リセット列、`disable iff` を維持します。2行目の再検査には元の保存先と分割後の保存先、Python が必要です。

例えば `first_match(a ##[1:2] b) |-> c` は、早い方の `a ##1 b |-> c` と遅い方の `a ##1 !b ##1 b |-> c` に分けます。途中で `!b` を要求するため、先に一致したときに2回目の検査は始まりません。ラベルごとに各 assert の最初の違反、または各 cover の最初の到達を採ります。[単体試験](../test_disable_check.py)では式が必要とする最大長まで、途中で終わる場合も含めて入力とリセットの2値の全組み合わせで照合します。

`runs/split-01/report.json` の `differences` は、元のずれ133件をラベル別に記録します。報告の遅れ、深さの不足、確定後のリセットによる見落としを区別し、検査の開始、確定時点、予定の終了時点、フォークが報告した時点の有無と値を示します。`parts` の30実行で見落とされた違反7件と到達3件をすべて検出し、VCD 128件を検算しました。元の報告は保持し、有界検査の連携用データでは、ずれた判定を引き続き `unknown` にします。

12月30日に [svlang 6c25f24](https://github.com/mayurkubavat/svlang/commit/6c25f244abad07c8b39b214c51b49d47beedcb2d) を使用するフォークのローカルビルドでも同じ件数を再現しました。回避策の適用範囲はこの7種類です。上流の修正を取り込むときは固定版の期待値に合わせて分類と試験を見直します。

## 既存の試験では見つからない不具合

2026年12月23日、固定版の独自版のコピーに次の不具合を1つずつ入れました。既存の試験は、独自版で判定できる542条件と階層ラベルです。

| 入れた不具合 | 既存の試験 | この試験群 |
|---|---|---|
| `\|->` を `\|=>` として扱う | 見逃す | 検出 |
| 2以上の `##N` を1つ短くする | 見逃す | 検出 |
| `[*N]` を1回少なくする | 見逃す | 検出 |
| 系列の先頭の条件だけを見る | 見逃す | 検出 |
| `disable iff` を無視する | 見逃す | 検出 |
| `disable iff` を最初のサンプルだけで調べる | 見逃す | 検出 |
| `disable iff` を最後のサンプルだけで調べる | 見逃す | 検出 |
| cover の `disable iff` だけを無視する | 見逃す | 検出 |
| フォークと同じく、最後まで待って判定する | 見逃す | 検出 |
| `$stable` と `$changed` を取り違える | 見逃す | 検出 |
| `$rose` と `$fell` が前の値を見ない | 見逃す | 検出 |
| `$past` が今の値を返す | 検出 | 検出 |

## 確認した範囲

[2026年12月30日の Linux CI](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/52661721217) で、独自版 `ea9a90e` を使い、有界判定392件、証拠2,152件、再生196組を確認しました。フォークの既知のずれを含む42回路では、元の報告と分割後の検査を別に扱います。[旧版の記録](history.ja.md)も参照してください。

`disable iff` の条件は、クロックの間に1回だけ変わるものとします。最初のサンプルより前を読む `$past` や `$rose`、`assume` に書いた系列、複数のクロック、`strong`、局所変数は調べていません。フォークは `a |-> b |=> c` のような含意の入れ子を判定できず、終了値3で終わります。
