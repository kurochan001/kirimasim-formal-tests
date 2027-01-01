# 資料案内

[English](README.md) · [README](../README.ja.md) · [入門実習](getting-started.ja.md)

[オープンソースツールと認められた用途](OPEN_SOURCE_TOOLS.ja.md)

初めての方は [割り込み回路の実習](getting-started.ja.md) から始めてください。紙の上で3行の表を埋め、Python で予想を確かめます。次に [立ち上がり検出器の波形](regression.ja.md) を読み、観測を1回増やすと見える不具合を調べます。

## やりたいことから探す

| 目的 | 読む資料 |
|---|---|
| 通常回帰の試験群を選び、保存した証拠を検算する | [実行ガイド](running.ja.md) ・ [再検査コマンド](running.ja.md#保存した結果を再検査する) |
| 帰納法と kirimasim-regress 連携を試す | [証明の独立検査と検証計画](formal-plan.ja.md) |
| 検査の用語や結果を調べる | [用語集](glossary.ja.md) ・ [FAQ](faq.ja.md) |
| ツールをそろえて実測する | [関連リポジトリと入出力](related-repositories.ja.md) ・ [実行手順](../README.ja.md#ビルド済みの検証器を使う) |
| 固定版の集計と階層ラベルの判定を調べる | [検証結果と再現手順](results.ja.md) ・ [階層ラベルの両 CLI 検査](hierarchy.ja.md#両方の-cli-で判定する) |
| generate の分岐の見落としを再検査する | [拒否と対照例の検査](running.ja.md#generate-の条件を検査する) |
| 旧版の結果や大規模検査を調べる | [過去の検証記録と旧版の再検査](history.ja.md) ・ [初期の記録](validation.ja.md) |
| 検証器の出力を実装する | [共通仕様 0.2](spec.ja.md) ・ [次の仕様 0.3 案](spec-0.3.ja.md) |
| 試験を追加する | [開発引き継ぎ](../HANDOFF.ja.md) ・ [2026年12月14日の調査ノート](notes/claude-code-handoff-2026-12-14.ja.md) |

## 回路と検査の例

| テーマ | 確かめること |
|---|---|
| [拡張回帰](regression.ja.md) | 割り込み、バッファ、レジスタ、立ち上がり検出器での反例の読み方 |
| [FIFO](fifo.ja.md) ・ [バス](bus.ja.md) ・ [バースト読み出し](burst.ja.md) | データ順序、独立した受付、応答のタイミング |
| [リセット](reset.ja.md) ・ [深さの上限](bounds.ja.md) ・ [仮定の矛盾](prefix.ja.md) | 観測の始点と終点、途中まで合法な反例 |
| [多ビット](vectors.ja.md) ・ [状態機械](machines.ja.md) ・ [階層ラベル](hierarchy.ja.md) | 信号幅、遷移、同名プロパティの区別 |
| [演算子](operators.ja.md) | 式の値を決める幅と符号の規則 |
| [assert の書き方](properties.ja.md) | 違反が確定する時点と、フォークが見落とす条件 |
| [時間予算](budget.ja.md) | 時間切れになった検査で信用できる範囲 |
| [帰納法](induction.ja.md) ・ [IC3](ic3.ja.md) ・ [前提の到達性](vacuity.ja.md) | 有界検査の先にある証明と、その前提を調べる任意の実験 |

## 図から探す

各資料の図を選ぶと、SVG を単独で開けます。

| 図で分かること | 資料 |
|---|---|
| [割り込みと消去が重なる3サンプル](getting-started.ja.md#1-まず手で追う) | 入門実習 |
| [全体判定と終了値が決まる順序](glossary.ja.md#判定と合否) | 用語集 |
| [深さを1つ増やすと見える違反](regression.ja.md#1-なぜ深さ4で初めてバグが見えるのか) | 拡張回帰 |
| [深さ254、255、256の観測範囲](bounds.ja.md#期待値を求める) | 深さの上限 |
| [仮定が矛盾するまでの合法な区間](prefix.ja.md#深さ4での結果) | 仮定の矛盾 |
| [同じ初期値から比べるリセット漏れ](reset.ja.md#初期状態と観測時点) | リセット |
| [満杯で同時に読み書きする2つの FIFO](fifo.ja.md#受付と保持の規則) | FIFO |
| [書き込みと同じエッジの読み出し](bus.ja.md#反例を読む) | バス |
| [1ビート目と重なって消える要求](burst.ja.md#反例の境界) | バースト読み出し |
| [符号、添字、部分更新、桁上がりの誤り](vectors.ja.md#符号範囲部分更新幅の境界) | 多ビット |
| [隣の値の符号で変わるシフトの結果](operators.ja.md#隣の値の符号で結果が変わる) | 演算子 |
| [確定した違反が遅い判定で消える例](properties.ja.md#フォークが見落とす違反) | assert の書き方 |
| [旧版の CLI が同名ラベルを拒否した経路](hierarchy.ja.md#過去の結果) | 階層ラベル |
| [到達時点が同じでも誤っている遷移](machines.ja.md#到達時点が一致しても遷移が誤っている例) | 状態機械 |
| [時間切れの後に残る証拠と未確認の範囲](budget.ja.md#答えは分かるのに探索が終わらない回路) | 時間予算 |
| [到達不能な状態からの失敗と実反例](induction.ja.md#1段と2段で何が変わるか) | 帰納法 |
| [証明の証拠と信頼する範囲](ic3.ja.md#有界検査との関係) | IC3 |
| [前提が成立しない1段 FIFO](vacuity.ja.md#2026年12月16日の結果) | 前提の到達性 |
| [期待値、反例、再生波形を照合する流れ](../README.ja.md#検証の流れ) | README |
| [関連リポジトリと入出力](related-repositories.ja.md) | 関連リポジトリ |
