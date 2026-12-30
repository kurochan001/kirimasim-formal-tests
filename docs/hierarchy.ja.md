# 同じラベルを持つ子回路の検査

[English](hierarchy.md) · [README](../README.ja.md) · [資料案内](README.ja.md) · [入門実習](getting-started.ja.md) · [用語集](glossary.ja.md) · [FAQ](faq.ja.md)

[branches.sv](../rtl/branches.sv) では同じモジュールを left と right の2か所に置き、同じ行の `ap_sample` と `cp_high` がそれぞれ2つの検査になります。インスタンスごとにパラメーター BAD を切り替えると、片方だけ、または両方のデータが反転します。

## 固定版の境界

| 経路 | 確認した動作 |
|---|---|
| kirimasim-formal `38d1670` と kirimasim-formal-native `ea9a90e` | 両方の `report.json` にトップからの相対名 `left.ap_sample` と `right.ap_sample` が入ります。 |
| フォーク内の上流シェル | Tcl の台帳、`raw.json` と VCD に `branches.left.ap_sample` などの完全な名前が残ります。 |
| kirimasim | 同じ行で起きた違反も診断の `tb.dut.left` と `tb.dut.right` で区別できます。 |

## 両方の CLI で判定する

[固定版の実行ファイル](../README.ja.md#ビルド済みの検証器を使う)を設定します。`./check.sh --all runs/ci-local` はこの試験を `hierarchy-both` に保存します。階層ラベルだけを試すときは次のように `--both` を指定します。

```bash
python3 hierarchy.py --both --out runs/hierarchy-01
python3 hierarchy.py --both --audit runs/hierarchy-01
```

[検査スクリプト](../hierarchy.py) は両 CLI の終了値、判定、証拠、再生を `informal` と `native` に分けて記録します。シェルの台帳と報告も照合し、同じ証拠を重複して数えません。4条件 × 3深さ × 2方式で[判定24件、証拠64件、反例の再生16組](results-hierarchy-both-2026-12-30.json)です。

## 手順

初回のリセット後、サンプル1で入力を取り込み、2で最初の結果を観測します。深さ2では変更版の違反はまだ見えず、3つの cover にも届きません。深さ3と5では全 cover に到達し、次の違反が見えます。

| 条件 | サンプル2の違反 |
|---|---|
| ok | なし |
| left | left.ap_sample |
| right | right.ap_sample |
| both | left.ap_sample と right.ap_sample |

`both-d3/informal/left.ap_sample/mutant/sim.log` には2件の違反が同じ 25 ns に出ます。独自版の記録は `both-d3/native/` にあります。各反例のインスタンス、ラベル、時刻を照合し、正常版では違反が消えることを確認します。

`--audit` は実行ファイルを使わず、元の設計とフォークが保存した RTL、ラベル一覧、判定、証拠、再生記録を再検査します。通常回帰の保存先には `python3 hierarchy.py --both --audit runs/ci-local/hierarchy-both` を使います。記録時と異なるモードは失敗します。

## 過去の結果

旧版 `97fcdeb` の CLI は子回路のラベルを終了値3で拒否しました。次の図は旧版で独自版の判定と上流シェルの証拠を別々に検査したときの記録です。[旧版での実行・再検査](history.ja.md#フォーク更新前の階層ラベル)は `--both` を付けずに行います。

[![left と right が同じラベルを持つ。独自版は left.ap_sample、上流シェルは branches.left.ap_sample、kirimasim は tb.dut.left で区別し、フォークの CLI は終了値3で拒否する。](diagrams/hierarchy-labels.ja.svg)](diagrams/hierarchy-labels.ja.svg)

2026年12月23日、[Linux CI](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/51206816583) で独自版 [2d85e59](https://github.com/kurochan001/kirimasim-formal-native/commit/2d85e596ca637f499e7e535cded0478d2c674e9c) を使い、独自版の判定12件とシェルの調査12件が期待に一致しました。どちらも証拠32件、再生8組です。

2026年12月16日の時点では、当時の固定版の独自版は子回路を拒否していました。macOS arm64 で固定版のソースからビルドした実行ファイルを使い、4条件×3深さの12件で上記を確認しました。上流の到達例24件と反例8件を検算し、反例を不具合版と正常版で計16回再生しました。
