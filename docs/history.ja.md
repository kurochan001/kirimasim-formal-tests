# 過去の検証記録と旧版の再検査

[English](history.md) · [現在の README](../README.ja.md) · [実行ガイド](running.ja.md) · [検証結果と再現手順](results.ja.md)

README に載せていた大規模検査と旧版向けの手順をここにまとめました。当時のビルドと測定範囲を確認するための記録です。現在の通常回帰と回路や故障箇所が重なるため、件数は合算できません。

## 通常回帰の変遷

| 2026年 | 当時の検査範囲 | 記録 |
|---|---|---|
| 12月13日 | IRQ と1段バッファの7条件を3つの深さ、2方式で検査。42実行、証拠26件、再生6組 | [初期検証](validation.ja.md) · [基準値](baseline.json) |
| 12月15日 | レジスタと立ち上がり検出器を加え、15条件を4つの深さで検査。120実行 | [拡張回帰](regression.ja.md) |
| 12月16日 | 10試験群。有界検査782件、多ビット入力の拒否100件 | [当時の固定版](results.ja.md#12月16日固定版の10試験群) |
| 12月23日 | 独自版の多ビットと階層ラベルを判定対象に追加。その後、時間予算・演算子・assert を加えた13試験群で有界検査1,462件、拒否120件 | [試験群ごとの判定と図](results.ja.md#12月23日時間予算式assert-の書き方) |

初期42実行は現在も拡張回帰に含まれます。12月30日に独自版を `ea9a90e` に更新し、拒否を期待していた98件が有界検査に変わりました。[版ごとの推移](results.ja.md#通常の回帰)で比較できます。

12月23日は独自版 [2d85e59](https://github.com/kurochan001/kirimasim-formal-native/commit/2d85e596ca637f499e7e535cded0478d2c674e9c) で[多ビットの200件](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/51206816583)が通りました。macOS arm64 では同じ版と [b84a941](https://github.com/kurochan001/kirimasim-formal-native/commit/b84a941) の両方で、演算子296件、assert の書き方392件、時間予算876件が当時の期待値と一致しました。演算子と assert の件数には当時の拒否試験を含みます。

## 12月16日の大規模検査

| 当時の測定 | 対象と結果 |
|---|---|
| [全深さ](results.ja.md#すべての深さで照合した結果) | 80条件 × 深さ2〜256 × 2方式。固定版と比較用の版で各40,800実行。各回の内訳は有界検査35,700件、独自版の多ビット拒否5,100件 |
| [状態機械](results.ja.md#状態遷移表を使った生成試験) | 全65,536表で各1か所を反転して393,216実行。先頭4,096表の各16か所を反転して208,896実行 |
| [IC3 の証明と到達例](results.ja.md#ic3-の証明書とトレース) | 65,536表 × 4状態についてトレース210,688件と不変条件51,456件を外部で再検査 |

[全深さの集計](depths-2026-12-16.json)と[状態機械の集計](machines-2026-12-16.json)に各版、範囲、実行ファイルのハッシュを記録しています。IC3 は上流シェルを使った独立の実験です。

## フォーク更新前の階層ラベル

[12月30日の旧版 CI](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/52651800322) はフォーク `97fcdeb` と svlang `266a4ed` を使用しました。有界検査1,560件、証拠7,013件、再生707組のほかに、上流シェルの階層調査12件を別に確認しました。旧版の CLI は子回路のラベルを終了値3で拒否します。当時の記録は `--both` を付けずに再検査します。

```bash
python3 hierarchy.py --audit runs/dec30-old/hierarchy
```

`runs/dec30-old` を元の保存先に置き換えます。旧版の実行ファイルで13試験群を再現する場合は、`regression.py` に `--hierarchy-shell` を渡してください。現在の [`--all`](running.ja.md) は `hierarchy-both` に両 CLI の判定を保存します。

## 旧版の保存結果を読む

保存時の試験名と深さを指定します。以下の `runs/dec16` と `runs/dec23` は手元の保存先に置き換えてください。

```bash
# 多ビット対応前の独自版で保存した通常深さの記録
python3 audit_results.py vectors runs/dec16/vectors

# 独自版 2d85e59 の演算子・assert の記録
python3 audit_results.py operators runs/dec23/operators --native-2d85e59
python3 audit_results.py properties runs/dec23/properties --native-2d85e59
```

- 旧版の `--vectors` で保存した結果は、試験名 `vectors` で拒否理由、終了値2、判定ファイルがないことを検査します。現在は [`--vectors-both`](vectors.ja.md) で両方式の判定と証拠を検査します。
- 旧版の全深さの記録には `--depths 2..256` も指定します。[当時の再現手順](results.ja.md#再現する)では `vectors` を使いました。
- kirimasim 0.7.5 以降では同時アサーションの診断にラベルが加わります。再検査ではログの版情報を使うため、元の `sim.log` を残します。
