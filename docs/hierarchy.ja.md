# 同じラベルを持つ子回路の検査

[English](hierarchy.md) · [README](../README.ja.md) · [資料案内](README.ja.md) · [入門実習](getting-started.ja.md) · [用語集](glossary.ja.md) · [FAQ](faq.ja.md)

[branches.sv](../rtl/branches.sv) では同じモジュールを left と right の2か所に置き、同じ行の `ap_sample` と `cp_high` がそれぞれ2つの検査になります。インスタンスごとにパラメーター BAD を切り替えると、片方だけ、または両方のデータが反転します。

## 固定版の境界

| 経路 | 確認した動作 |
|---|---|
| kirimasim-formal | 上流の処理後、`branches.left.ap_sample` が単純な識別子ではないため追加 CLI は終了値3。共通形式の report.json は出ません。 |
| kirimasim-formal-native | インスタンス left が未対応のため終了値2。共通形式の report.json は出ません。 |
| フォーク内の上流シェル | 詳細なプロパティ名が Tcl の台帳、raw.json、VCD に残ります。各々を独立に検算します。 |
| kirimasim | 同じ行番号の違反でも診断の `tb.dut.left` と `tb.dut.right` で区別できます。 |

両 CLI の階層対応は未完了です。[調査用スクリプト](../hierarchy.py) は上記の制約を診断まで確認し、別に上流のシェルの証拠を検算します。終了値3や2を有界検査の合格に読み替えたり、共通形式の report.json を合成したりしません。CLI の挙動が変わった場合は調査が失敗します。階層 ID の契約と共通試験への移行を見直してください。

## 手順

[実行ファイルの設定](../README.ja.md#ビルド済みの検証器を使う) に従い、INFORMAL、NATIVE、KIRIMASIM を設定します。

```bash
python3 hierarchy.py --out runs/hierarchy-01
```

初回のリセット後、サンプル1で入力を取り込み、2で最初の結果を観測します。深さ2では変更版の違反はまだ見えず、3つの cover にも届きません。深さ3と5では全 cover に到達し、次の違反が見えます。

| 条件 | サンプル2の違反 |
|---|---|
| ok | なし |
| left | left.ap_sample |
| right | right.ap_sample |
| both | left.ap_sample と right.ap_sample |

`both-d3/left.ap_sample/mutant/sim.log` には2件の違反が同じ 25 ns に出ます。反例ごとに期待したインスタンス、ラベル、時刻の全組を照合します。正常版では両方が違反しません。検査後は `summary.json` の scope、cli_exit_codes、shell_hits を確認できます。

2026年12月16日、macOS arm64 で [固定版](../versions.json) のソースからビルドした実行ファイルを使い、4条件×3深さの12件で上記を確認しました。上流の到達例24件と反例8件を検算し、反例を不具合版と正常版で計16回再生しました。
