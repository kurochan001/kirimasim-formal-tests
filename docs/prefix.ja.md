# 途中で仮定が矛盾したときの反例

[English](prefix.md) · [README](../README.ja.md) · [資料案内](README.ja.md) · [入門実習](getting-started.ja.md) · [用語集](glossary.ja.md) · [FAQ](faq.ja.md)

[共通仕様 0.2](spec.ja.md) では、要求した深さまで合法な入力列がなければ全体を `INCONSISTENT` とします。矛盾より前の違反や cover 到達は有効です。

```bash
python3 run.py --prefix --plan
./check.sh --prefix runs/prefix-01
```

[prefix.sv](../rtl/prefix.sv) は初回にリセットし、以後はリセット解除中の入力 `d` を次のサンプルで `q` に出します。不具合版は `d` を反転して書き込みます。最初に書き込めるのはサンプル1、最初の `ap_data` 違反はサンプル2です。

別のレジスタ3本が、リセット中も含めて最初の3エッジを数えます。`as_limit` で特定のレジスタが1になるのを禁止し、以後の観測を不可能にします。検証器は RTL を展開し、[参照モデル](../oracle.py) はサンプル番号から制約を計算します。

## 深さ4での結果

[![6条件をサンプル0から3まで並べた図。prefix_bug と prefix_stop3 はサンプル2で違反する。stop1、stop2、stop3、clean3 はそれぞれ1、2、3、3で合法な入力がなくなる。](diagrams/prefix-cases.ja.svg)](diagrams/prefix-cases.ja.svg)

| 条件 | 初めて不可能なサンプル | 判定 | `ap_data` | 到達した cover のサンプル |
|---|---:|---|---|---|
| `prefix_ok` | なし | BOUNDED_SAFE | BOUNDED_SAFE | 0、1、2、3 |
| `prefix_bug` | なし | FAILED | FAILED（2） | 0、1、2、3 |
| `prefix_stop1` | 1 | INCONSISTENT | INCONCLUSIVE | 0 |
| `prefix_stop2` | 2 | INCONSISTENT | INCONCLUSIVE | 0、1 |
| `prefix_stop3` | 3 | INCONSISTENT | FAILED（2） | 0、1、2 |
| `prefix_clean3` | 3 | INCONSISTENT | INCONCLUSIVE | 0、1、2 |

- `prefix_stop2` はサンプル1まで合法です。書き込みは開始できますが、その次のサンプルは観測できないので違反は確定しません。
- `prefix_stop3` は深さ3で FAILED、深さ4で INCONSISTENT になります。どちらの深さでもサンプル2までの反例は同じ条件で成立します。各方式が選んだ反例を個別に検算し、不具合版のみ25 nsで違反することを確かめます。再生は反例の末尾で終え、仮定は正常版にも残します。
- `prefix_clean3` は同じ仮定でデータ反転のない場合です。合法な区間で反例が見つからなくても、深さ4を完了した安全判定を認めません。

独自版の `first_illegal` は上表の最初に不可能なサンプルです。フォークの `assumption_depth_raw` はこの例の `stop1`、`stop2`、`stop3` で順に0、1、2です。初期回帰の `irq_conflict` はサンプル0から不可能ですが、同じく0を返します。この欄だけからサンプル0の実現可能性を決められません。

固定版で6条件 × 深さ2・3・4・5 × 2方式の全48実行が一致し、証拠132件を照合しました。再生した12組のうち4組は全体が INCONSISTENT で、`prefix_stop3` の深さ4・5を両方式で調べたものです。
