# 同じラベルを持つ子回路の検査

[English](hierarchy.md) · [README](../README.ja.md) · [資料案内](README.ja.md) · [入門実習](getting-started.ja.md) · [用語集](glossary.ja.md) · [FAQ](faq.ja.md)

[branches.sv](../rtl/branches.sv) では同じモジュールを left と right の2か所に置き、同じ行の `ap_sample` と `cp_high` がそれぞれ2つの検査になります。インスタンスごとにパラメーター BAD を切り替えると、片方だけ、または両方のデータが反転します。

## 固定版の境界

| 経路 | 確認した動作 |
|---|---|
| kirimasim-formal | 上流の処理後、`branches.left.ap_sample` が単純な識別子ではないため追加 CLI は終了値3。共通形式の report.json は出ません。 |
| kirimasim-formal-native | 共通形式の report.json を出します。ID は `left.ap_sample` のようにトップからの相対名です。 |
| フォーク内の上流シェル | 詳細なプロパティ名が Tcl の台帳、raw.json、VCD に残ります。各々を独立に検算します。 |
| kirimasim | 同じ行番号の違反でも診断の `tb.dut.left` と `tb.dut.right` で区別できます。 |

[![left と right が同じラベルを持つ。独自版は left.ap_sample、上流シェルは branches.left.ap_sample、kirimasim は tb.dut.left で区別し、フォークの CLI は終了値3で拒否する。](diagrams/hierarchy-labels.ja.svg)](diagrams/hierarchy-labels.ja.svg)

[調査用スクリプト](../hierarchy.py) は、独自版の判定、証拠、再生をほかの有界検査と同じ方法で調べます。フォークは CLI の診断まで確認し、別に上流のシェルの証拠を検算します。終了値3を有界検査の合格に読み替えたり、共通形式の report.json を合成したりしません。どちらかの挙動が変わった場合は調査が失敗します。

## 手順

[実行ファイルの設定](../README.ja.md#ビルド済みの検証器を使う) に従い、INFORMAL、NATIVE、KIRIMASIM を設定します。

```bash
python3 hierarchy.py --out runs/hierarchy-01
python3 hierarchy.py --audit runs/hierarchy-01
```

初回のリセット後、サンプル1で入力を取り込み、2で最初の結果を観測します。深さ2では変更版の違反はまだ見えず、3つの cover にも届きません。深さ3と5では全 cover に到達し、次の違反が見えます。

| 条件 | サンプル2の違反 |
|---|---|
| ok | なし |
| left | left.ap_sample |
| right | right.ap_sample |
| both | left.ap_sample と right.ap_sample |

`both-d3/left.ap_sample/mutant/sim.log` には2件の違反が同じ 25 ns に出ます。反例ごとに期待したインスタンス、ラベル、時刻の全組を照合します。正常版では両方が違反しません。独自版の再生は `both-d3/native/` にあります。`summary.json` の各結果には `native` と `shell` があり、それぞれの終了値、到達時点、証拠、再生の件数を確認できます。

## 両方の CLI で判定する

フォーク [38d1670](https://github.com/kurochan001/kirimasim-formal/commit/38d1670b5aa557b4c9f68290efcdef2e4614a5ba) は、左右のラベルを区別して共通形式で報告します。このビルドに `INFORMAL` を向け、同じディレクトリに対応する `informal` を置きます。固定版は引き続き [versions.json](../versions.json) で指定しています。

```bash
python3 hierarchy.py --both --out runs/hierarchy-both-01
python3 hierarchy.py --both --audit runs/hierarchy-both-01
```

2026年12月30日に macOS arm64 で独自版 `ea9a90e` と kirimasim 0.7.5 を使い、4条件×3深さ×2方式の判定24件、証拠64件、反例の再生16組を確認しました。各行は `informal` と `native` の両方に終了値と判定を持ちます。フォークの台帳、`raw.json` と VCD も照合し、同じ証拠は一度だけ数えます。両方が違反したときの再生記録は、例えば `both-d3/informal/left.ap_sample/mutant/sim.log` にあります。

`--audit` は実行ファイルなしで、元の設計とフォークが保存した RTL、ラベル一覧、判定、証拠、不具合版と正常版の再生記録を再検査します。記録したときと同じモードを指定してください。モードが違うと検査は失敗します。集計に記録された終了値は期待値と照合します。再検査の際に元のプロセスは起動しません。

13試験群をまとめて実行する場合は `python3 regression.py --hierarchy-both --informal "$INFORMAL" --native "$NATIVE" --sim "$KIRIMASIM" --out runs/all-both-01` とします。階層の保存先は `hierarchy-both` です。既定の `./check.sh --all` は固定版の契約を検査します。

## 過去の結果

2026年12月23日、[Linux CI](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/51206816583) で独自版 [2d85e59](https://github.com/kurochan001/kirimasim-formal-native/commit/2d85e596ca637f499e7e535cded0478d2c674e9c) を使い、独自版の判定12件とシェルの調査12件が期待に一致しました。どちらも証拠32件、再生8組です。

2026年12月16日の時点では、当時の固定版の独自版は子回路を拒否していました。macOS arm64 で固定版のソースからビルドした実行ファイルを使い、4条件×3深さの12件で上記を確認しました。上流の到達例24件と反例8件を検算し、反例を不具合版と正常版で計16回再生しました。
