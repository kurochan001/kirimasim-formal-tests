# 資料案内

[English](README.md) · [README](../README.ja.md) · [入門実習](getting-started.ja.md)

初めての方は [割り込み回路の実習](getting-started.ja.md) から始めてください。紙の上で3行の表を埋め、Python で予想を確かめます。次に [立ち上がり検出器の波形](regression.ja.md) を読み、観測を1回増やすと見える不具合を調べます。

## やりたいことから探す

| 目的 | 読む資料 |
|---|---|
| 検査の用語や結果を調べる | [用語集](glossary.ja.md) ・ [FAQ](faq.ja.md) |
| ツールをそろえて実測する | [関連リポジトリと入出力](related-repositories.ja.md) ・ [実行手順](../README.ja.md#ビルド済みの検証器を使う) |
| 測定した版と件数を確認する | [検証結果と再現手順](results.ja.md) ・ [初期の記録](validation.ja.md) |
| 検証器の出力を実装する | [共通仕様 0.2](spec.ja.md) ・ [次の仕様 0.3 案](spec-0.3.ja.md) |
| 試験を追加する | [開発引き継ぎ](../HANDOFF.ja.md) ・ [2026年12月14日の調査ノート](notes/claude-code-handoff-2026-12-14.ja.md) |

## 回路と検査の例

| テーマ | 確かめること |
|---|---|
| [拡張回帰](regression.ja.md) | 割り込み、バッファ、レジスタ、立ち上がり検出器での反例の読み方 |
| [FIFO](fifo.ja.md) ・ [バス](bus.ja.md) ・ [バースト読み出し](burst.ja.md) | データ順序、独立した受付、応答のタイミング |
| [リセット](reset.ja.md) ・ [深さの上限](bounds.ja.md) ・ [仮定の矛盾](prefix.ja.md) | 観測の始点と終点、途中まで合法な反例 |
| [多ビット](vectors.ja.md) ・ [状態機械](machines.ja.md) ・ [階層ラベル](hierarchy.ja.md) | 信号幅、遷移、同名プロパティの区別 |
| [帰納法](induction.ja.md) ・ [IC3](ic3.ja.md) ・ [前提の到達性](vacuity.ja.md) | 有界検査の先にある証明と、その前提を調べる任意の実験 |
