# 検証結果と再現手順

[English](results.md) · [README](../README.ja.md) · [資料案内](README.ja.md) · [入門実習](getting-started.ja.md) · [関連リポジトリ](related-repositories.ja.md) · [用語集](glossary.ja.md) · [FAQ](faq.ja.md) · [共通仕様 0.2](spec.ja.md)

**2026年12月30日**　[Linux CI](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/52661721217) と macOS arm64 で、[固定版](../versions.json) の13試験群で有界検査1,572件、証拠7,045件、反例の再生715組を確認しました。[フォークの更新](#12月30日新版フォークの階層ラベル)で、階層ラベルも両 CLI の判定を集計しています。

[過去の検証記録と旧版の再検査](history.ja.md)には、初期の42実行と大規模検査をまとめました。全深さ・状態機械・IC3 の測定は12月16日の記録で、当時の独自版は [f65afec](https://github.com/kurochan001/kirimasim-formal-native/commit/f65afec49817a448f8f26a2288328f5b5fc9e199) です。

| 知りたいこと | 記録 | 何を1件と数えるか |
|---|---|---|
| 変更後に通常回帰が通ったか | [通常の回帰](#通常の回帰) | 有界検査、未対応入力の拒否、シェルの調査を別々に数える |
| 深さを変えると判定がどう変わるか | [全深さ](#すべての深さで照合した結果) | 条件・深さ・検証器の組 |
| 異なる故障をいくつ調べたか | [状態遷移表](#状態遷移表を使った生成試験) | 遷移表と変更位置の組。正常版や検証器の違いは含めない |
| 各状態に到達できるか | [IC3](#ic3-の証明書とトレース) | 遷移表と目標状態の組 |

## 通常の回帰

| 日付 | 記録 | 単体試験 | 有界検査 | 拒否試験 | 証拠 | 再生 |
|---|---|---:|---:|---:|---:|---:|
| 12月13日 | [初期の42実行](validation.ja.md) | 9 | 42 | 0 | 26 | 6組 |
| 12月15日 | [53b1876 の CI](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/49419457007) | 30 | 120 | 0 | 164 | 36組 |
| 12月16日 | [0e9f78f の CI](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/49773650383) | 112 | 782 | 100 | 3,363 | 332組 |
| 12月23日 | [21831dc の CI](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/51206816583) | 115 | 894 | 0 | 3,664 | 374組 |
| 12月23日 | [a07b4cb の CI](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/51237981419) | 153 | 1,462 | 120 | 6,487 | 658組 |
| 12月30日 | [macOS arm64](results-2026-12-30.json) | 156 | 1,560 | 22 | 7,013 | 707組 |
| 12月30日 | [6167455 の CI](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/52629131046) | 166 | 1,560 | 22 | 7,013 | 707組 |
| 12月30日 | [ce7083f の CI](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/52638697462) | 178 | 1,560 | 22 | 7,013 | 707組 |
| 12月30日 | [7c8abd9 の CI](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/52651800322) | 181 | 1,560 | 22 | 7,013 | 707組 |
| 12月30日 | [macOS arm64、両 CLI の階層判定](results-hierarchy-both-2026-12-30.json) | 187 | 1,572 | 22 | 7,045 | 715組 |
| 12月30日 | [b440d75 の CI](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/52661721217) | 187 | 1,572 | 22 | 7,045 | 715組 |

旧版のシェル調査、[時間予算](budget.ja.md)876件、[generate の検査](running.ja.md#generate-の条件を検査する)2件、式の分割30件、検証計画の3項目は表の対象外です。

12月30日にフォークを更新した前後の内訳です。`FAILED` は意図した違反の検出です。

| フォーク | BOUNDED_SAFE | COVERED | FAILED | INCONCLUSIVE | INCONSISTENT |
|---|---:|---:|---:|---:|---:|
| `97fcdeb` | 505 | 6 | 681 | 338 | 30 |
| `38d1670` | 507 | 6 | 687 | 342 | 30 |

<details>
<summary>現行の固定版での試験群別の判定と再生数</summary>

| 試験群 | 有界検査 | BOUNDED_SAFE | COVERED | FAILED | INCONCLUSIVE | INCONSISTENT | 証拠 | 再生（組） |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [extended](regression.ja.md) | 120 | 36 | 6 | 36 | 34 | 8 | 164 | 36 |
| [fifo](fifo.ja.md) | 176 | 12 | 0 | 78 | 86 | 0 | 752 | 78 |
| [bus](bus.ja.md) | 168 | 24 | 0 | 72 | 72 | 0 | 1,272 | 72 |
| [burst](burst.ja.md) | 70 | 10 | 0 | 28 | 32 | 0 | 362 | 34 |
| [reset](reset.ja.md) | 40 | 8 | 0 | 28 | 4 | 0 | 232 | 40 |
| [bounds](bounds.ja.md) | 12 | 2 | 0 | 2 | 8 | 0 | 12 | 2 |
| [prefix](prefix.ja.md) | 48 | 4 | 0 | 8 | 14 | 22 | 132 | 12 |
| [vectors-both](vectors.ja.md) | 200 | 70 | 0 | 66 | 64 | 0 | 538 | 68 |
| [operators](operators.ja.md) | 274 | 137 | 0 | 137 | 0 | 0 | 1,197 | 137 |
| [properties](properties.ja.md) | 392 | 194 | 0 | 196 | 2 | 0 | 2,152 | 196 |
| [machines](machines.ja.md) | 48 | 6 | 0 | 24 | 18 | 0 | 168 | 24 |
| [hierarchy-both](hierarchy.ja.md) | 24 | 4 | 0 | 12 | 8 | 0 | 64 | 16 |
| **計** | **1,572** | **507** | **6** | **687** | **342** | **30** | **7,045** | **715** |

`operators` の拒否22件は有界判定に含めません。

</details>

### 12月30日　新版フォークの階層ラベル

フォーク `38d1670`、svlang `6c25f24`、独自版 `ea9a90e`、kirimasim 0.7.5 が現在の固定版です。macOS arm64 では同じリビジョンの svlang をローカルソースからビルドしました。`./check.sh --all` の集計は、更新前に `--hierarchy-both` で保存した[比較実行の JSON](results-hierarchy-both-2026-12-30.json)と一致しました。JUnit のある10試験群と階層ラベルの保存結果、時間予算、式の分割、検証計画の3項目も確認しました。

[階層ラベルの試験](hierarchy.ja.md)で、以前はシェル調査として別集計にした12件に共通形式の判定が加わりました。増加分は証拠32件と再生8組です。ほかの12試験群の件数と [assert の書き方](properties.ja.md)に関する既知の差は変わりません。

[generate の最小例 #8](https://github.com/kurochan001/kirimasim-formal/issues/8) も別途、深さ4で実行しました。旧版 `97fcdeb` は終了値3でした。`38d1670` は `cp_one`、`counts[2].cp`、`counts[3].cp` をすべてサンプル0で `COVERED` と報告しました。各 VCD で `rst_n=1`、カウンタの値が順に1、2、3であることを確認しました。

[条件式に `inside` がある例 #10](https://github.com/kurochan001/kirimasim-formal/issues/10)を深さ5で実行すると、旧版は誤って `BOUNDED_SAFE` を返しました。現行の CLI は終了値2で拒否し、判定を出しません。明示比較に変えるとサンプル1で違反が出ます。[再発防止試験 #2](https://github.com/kurochan001/kirimasim-formal-tests/issues/2) は元の入力と対照例の両方を検査します。

### 12月30日　独自版の対応範囲

[Ubuntu 24.04 の CI（94406ee）](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/52627431972) は macOS と同じ件数でした。[6167455 の CI](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/52629131046) では単体試験166件、通常の13試験群、JUnit がある10試験群の再検査に加え、[検証計画](formal-plan.ja.md)の2項目と guard の証拠の再検査も通りました。検証計画は有界検査の集計に含めていません。

macOS arm64 の [実行記録](results-2026-12-30.json)（`94406ee`）で単体試験156件と全13試験群が通り、JUnit のある10試験群の保存結果も再検査しました。フォークは手元のビルド済み実行ファイル、独自版は `ea9a90e` からの新規ビルド、kirimasim は 0.7.5 の配布版です。12月23日と同じ RTL で、独自版の拒否試験98件を有界検査に切り替えました。

| 試験群 | 有界検査 | 独自版の拒否 | 証拠 | 再生（組） |
|---|---:|---:|---:|---:|
| 演算子 | 274 | 22 | 1,197 | 137 |
| assert の書き方 | 392 | 0 | 2,152 | 196 |
| その他の有界検査 | 894 | 0 | 3,664 | 374 |
| **計** | **1,560** | **22** | **7,013** | **707** |

上流シェルの階層調査12件と時間予算876件（オプションの拒否25件を含む）は別集計です。フォークの既知のずれは42回路のままです。12月23日の保存結果は `python3 audit_results.py operators DIR --native-2d85e59` で再検査できます。assert の場合は `operators` を `properties` に変えます。

0.7.4 と 0.7.5 の両方で初期42件、再生6組、階層調査12件が通りました。0.7.5 から診断の階層名にラベルが加わります。ログ冒頭の版で形式を選び、RTL の行、インスタンスの全階層、ラベル、時刻を照合します。

#### 独立検査と検証計画

[ce7083f の Linux CI](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/52638697462) でも同じ13試験群、10試験群の再検査、式の分割30件、検証計画の3項目と両証明実験の再検査が通りました。ローカルで別途出力した assert と cover の記録3,136件では、フォークのずれ133件がすべて `unknown` となり、対応する独自版の結果には各々検算済みの証拠が付きました。

12月30日に macOS arm64 で `ce7083f` の単体試験178件と[検証計画](formal-plan.ja.md)の3項目、19ルールが通りました。新しい不変条件の検査は13回路36条件です。15条件で52件の assert を独立に検算しました。残りの21条件では `count_both` の2件を含め、反例を22組再生しました。証明した52件は、それぞれ到達可能な状態と合法入力の組で、後続の出力を誤った値に置き換えると違反することも確認しました。

追加のローカル検査では、保存された問い合わせ99件すべてに Yices 2.7.0 が `unsat` を返しました。不変条件を初期状態が満たすか15件、遷移で保たれるか15件、違反を排除するか52件、合法な経路が続くか15件と、guard の帰納法の経路継続2件です。基底と帰納段階の探索はこの99件に含みません。両実験には重複があるため、有界検査とは別集計です。

[式の分割](properties.ja.md#見落としを分割して再検査する)では `disable iff` により見落とした違反7件と到達3件を検出しました。両方の再検査で保存結果のコピーに加えた改変10件をすべて検出しました。不変条件の検査では設計、不変条件、対象ラベル、遷移の問い合わせ、初期状態、再生波形、連携用の報告を変更しました。分割の検査では分割後の RTL、波形、見落としの件数を変更しました。

12月30日に macOS arm64 で `6167455` の単体試験166件と[検証計画](formal-plan.ja.md)の2項目、9ルールが通りました。初期42実行から得たプロパティの記録は210件で、未決着38件を含みます。7件のルールが合格し、残り203件は観測記録です。ほかの2ルールは guard の証明と反例再生を判定します。IRQ の必要深さを3から4に上げた負例では、深さ3の両方式の結果が拒否されました。guard の再検査では、RTL、帰納段階の判定、違反サンプル、再生時の診断、経路継続のファイル、連携用の報告を1つずつ改変した6件をすべて検出しました。

同じ guard で上流シェルの K＝2 の証明書と IC3 の不変条件も[外部検査](induction.ja.md)しました。それぞれ前提への到達例と違反トレースも通りました。これらは検証計画と対象が重なるため、上表の件数に加えていません。

### 12月16日　固定版の10試験群

[GitHub Actions の実行記録（0e9f78f、Ubuntu 24.04）](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/49773650383)で単体試験112件が合格し、10試験群の件数が macOS arm64 での結果と一致しました。通常の両 CLI に渡す試験と、上流シェルを直接調べる試験は分けています。

| 検査 | 期待と一致した件数 | 証拠 | 不具合版と正常版の再生 |
|---|---:|---:|---:|
| 両方式の有界検査。多ビットはフォークだけを含む | 782 | 3,363 | 332組 |
| 独自版が多ビットを明示的に拒否 | 100 | 0 | 0組 |
| 上流シェルの階層ラベル | 12 | 32 | 8組 |

上表の有界検査には、[状態機械](machines.ja.md)の先頭8表・48実行を含みます。[階層ラベル](hierarchy.ja.md)の行では両 CLI の未対応も確認しています。[帰納法と IC3 の外部検査](induction.ja.md)は任意実行です。

### 12月23日　独自版の多ビットと階層

[独自版の固定版](../versions.json)を f65afec から [2d85e59](https://github.com/kurochan001/kirimasim-formal-native/commit/2d85e596ca637f499e7e535cded0478d2c674e9c) に上げました。ほかの固定版は同じです。[GitHub Actions の実行記録（21831dc、Ubuntu 24.04）](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/51206816583)で単体試験115件と10試験群が合格し、JUnit を出す8試験群は保存結果の再検査も通りました。通常の回帰では拒否試験をやめ、[多ビット](vectors.ja.md)と[階層ラベル](hierarchy.ja.md)でも独自版の判定を要求します。

| 検査 | 期待と一致した件数 | 証拠 | 不具合版と正常版の再生 |
|---|---:|---:|---:|
| 両方式の有界検査。階層ラベルは独自版だけを含む | 894 | 3,664 | 374組 |
| 上流シェルの階層ラベル | 12 | 32 | 8組 |

有界検査が112件増えた内訳は、独自版の多ビット100件と階層ラベル12件です。

試験群ごとの内訳は[次の節の表](#12月23日時間予算式assert-の書き方)と同じです。`operators` と `properties` の行だけは、このあとに加えました。

### 12月23日　時間予算、式、assert の書き方

[時間予算](budget.ja.md)、[式](operators.ja.md)、[assert の書き方](properties.ja.md)の3試験群を加えました。固定版は変えていません。[GitHub Actions の実行記録（a07b4cb、Ubuntu 24.04）](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/51237981419)で単体試験153件と13試験群が合格し、JUnit を出す10試験群は保存結果の再検査も通りました。

| 検査 | 期待と一致した件数 | 証拠 | 不具合版と正常版の再生 |
|---|---:|---:|---:|
| 両方式の有界検査。階層ラベルは独自版だけを含む | 1,462 | 6,487 | 658組 |
| 独自版が未対応の式と assert を拒否 | 120 | 0 | 0組 |
| 独自版の時間予算（0.3案） | 876 | 1,741 | 3組 |
| 上流シェルの階層ラベル | 12 | 32 | 8組 |

有界検査が568件増えた内訳は、式256件と assert の書き方312件です。固定版のフォークでも、違反や到達が[遅れるか消える](properties.ja.md#フォークが見落とす違反)回路は、予測した42と一致しました。

[![12試験群の有界検査1,462件を判定別に積み上げた横棒グラフ。BOUNDED_SAFE 456、COVERED 6、FAILED 632、INCONCLUSIVE 338、INCONSISTENT 30。](diagrams/suite-verdicts.ja.svg)](diagrams/suite-verdicts.ja.svg)

| 試験群 | 有界検査 | BOUNDED_SAFE | COVERED | FAILED | INCONCLUSIVE | INCONSISTENT | 証拠 | 再生（組） |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [extended](regression.ja.md) | 120 | 36 | 6 | 36 | 34 | 8 | 164 | 36 |
| [fifo](fifo.ja.md) | 176 | 12 | 0 | 78 | 86 | 0 | 752 | 78 |
| [bus](bus.ja.md) | 168 | 24 | 0 | 72 | 72 | 0 | 1,272 | 72 |
| [burst](burst.ja.md) | 70 | 10 | 0 | 28 | 32 | 0 | 362 | 34 |
| [reset](reset.ja.md) | 40 | 8 | 0 | 28 | 4 | 0 | 232 | 40 |
| [bounds](bounds.ja.md) | 12 | 2 | 0 | 2 | 8 | 0 | 12 | 2 |
| [prefix](prefix.ja.md) | 48 | 4 | 0 | 8 | 14 | 22 | 132 | 12 |
| [vectors-both](vectors.ja.md) | 200 | 70 | 0 | 66 | 64 | 0 | 538 | 68 |
| [operators](operators.ja.md) | 256 | 128 | 0 | 128 | 0 | 0 | 1,119 | 128 |
| [properties](properties.ja.md) | 312 | 154 | 0 | 156 | 2 | 0 | 1,704 | 156 |
| [machines](machines.ja.md) | 48 | 6 | 0 | 24 | 18 | 0 | 168 | 24 |
| [hierarchy](hierarchy.ja.md) | 12 | 2 | 0 | 6 | 4 | 0 | 32 | 8 |
| **計** | **1,462** | **456** | **6** | **632** | **338** | **30** | **6,487** | **658** |

どの行も期待値と一致した件数です。`FAILED` は意図した不具合の検出、`INCONCLUSIVE` は深さ不足や過剰な仮定で cover に届かない条件を表します。`hierarchy` は独自版の12件だけを数え、上流シェルの調査は含めていません。 `properties` の `INCONCLUSIVE` 2件は、フォークが[既知の不具合](properties.ja.md#フォークのずれの扱い)で到達を見落とす回路です。

### 別の版での照合

macOS arm64 で、[フォーク 8cc1215](https://github.com/kurochan001/kirimasim-formal/commit/8cc12152f4d1ff3f4ee51ffefc796ae7693ada7e)、[独自版 ccab7a2](https://github.com/kurochan001/kirimasim-formal-native/commit/ccab7a2e9ebba880eaf019edd54daff927a8ccb6)、[kirimasim 0.6.2 dd31846](https://github.com/kurochan001/kirimasim/commit/dd31846ae5478205726ec67747fafb3d396b7a4b) を組み合わせました。シミュレータにはこの版が指定する slang `6a300f1` を使いました。

[0e9f78f の試験](https://github.com/kurochan001/kirimasim-formal-tests/commit/0e9f78fd7e605500d0d66429df20e11124817755)で、10試験群の合否と件数は固定版と一致しました。個別の8試験群は保存した RTL、証拠と再生結果も再検査しました。別途、帰納法と IC3 の例でそれぞれ証明1件とトレース2件を外部検査しました。この照合では CI の固定版を変更していません。

12月23日には macOS arm64 で、独自版 [fdd9e17](https://github.com/kurochan001/kirimasim-formal-native/commit/fdd9e17) と [kirimasim 0.7.1 053feada](https://github.com/kurochan001/kirimasim/commit/053feadaa250) を使って10試験群を実行しました。有界検査894件と各試験群の件数は、固定版の CI と一致しました。独自版の `main` にある [2c1c9da](https://github.com/kurochan001/kirimasim-formal-native/commit/2c1c9da) のソースは fdd9e17 と同じです。フォークは固定版と同じソースかを確認していない手元のビルドなので、参考の記録として扱います。

## すべての深さで照合した結果

macOS arm64 上で12月16日時点の固定版の両検証器とシミュレータを使い、深さ2〜256を各条件で1つずつ指定しました。80条件 × 255通り × 2方式の **40,800件で期待値との不一致は0件** でした。深さ256の結果を浅い検査に流用していません。保存後に全件を [audit_results.py](../audit_results.py) で再検査しました。

| 試験群 | 条件 | 有界検査 | 拒否試験 | 証拠 | 再生 |
|---|---:|---:|---:|---:|---:|
| [拡張回帰](regression.ja.md) | 15 | 7,650 | 0 | 13,216 | 3,550組 |
| [FIFO データ](fifo.ja.md) | 11 | 5,610 | 0 | 30,880 | 3,536組 |
| [バス](bus.ja.md) | 14 | 7,140 | 0 | 65,776 | 5,032組 |
| [読み出しバースト](burst.ja.md) | 7 | 3,570 | 0 | 27,362 | 3,034組 |
| [初期値とリセット](reset.ja.md) | 5 | 2,550 | 0 | 15,794 | 3,052組 |
| [深さの上限](bounds.ja.md) | 2 | 1,020 | 0 | 12 | 2組 |
| [途中の仮定矛盾](prefix.ja.md) | 6 | 3,060 | 0 | 9,670 | 1,016組 |
| [多ビット](vectors.ja.md) | 20 | 5,100 | 5,100 | 19,519 | 3,284組 |
| **計** | **80** | **35,700** | **5,100** | **182,229** | **22,506組** |

有界検査35,700件の内訳は BOUNDED_SAFE 7,621件、FAILED 20,227件、INCONCLUSIVE 4,804件、INCONSISTENT 2,540件、COVERED 508件です。FAILED は意図した違反を検出した結果です。同じ実行で複数のプロパティが破れる場合や、後で仮定が矛盾する前の違反も再生するため、再生組数は FAILED 件数を上回ります。

[別の版での照合](#別の版での照合)と同じ組み合わせでも、上の40,800件をすべて実行して保存後に再検査しました。8試験群すべてで、各プロパティの最初の観測時点を含む `summary.json` の内容と `junit.xml` のバイト列が固定版と一致しました。反例の入力列には複数の解があり得るため、それぞれの波形が回路とプロパティを満たすことを個別に調べています。比較に使ったソースと実行ファイルは[集計](depths-2026-12-16.json)の `comparison` に記録しました。

### 再現する

**12月16日の再現用です。** 現行の固定版では下のループの `vectors` を `vectors-both` に変更してください。[実行ファイルの環境変数](../README.ja.md#ビルド済みの検証器を使う)を設定してから実行します。長時間かかり、各深さの RTL、証拠、再生波形を保存します。初めて試す場合は `./check.sh --all` で通常の範囲を確認できます。

```bash
set -eu
root="runs/depths-$(date -u +%Y%m%dT%H%M%SZ)-$$"
for suite in extended fifo bus burst reset bounds prefix vectors; do
  python3 run.py "--$suite" --depths 2..256 \
    --informal "$INFORMAL" --native "$NATIVE" --sim "$KIRIMASIM" --out "$root/$suite"
  python3 audit_results.py "$suite" "$root/$suite" --depths 2..256
done
```

[機械可読の集計](depths-2026-12-16.json)に試験群ごとのソースリビジョン、実行ファイルのハッシュ、件数、判定の内訳を記録しました。`summary_sha256` は各 `summary.json` を読み、Python の `json.dumps(data, sort_keys=True, separators=(',', ':')).encode()` でキー順と空白をそろえてから計算した SHA-256 です。`junit_sha256` はファイルそのものから計算しています。新しい環境での検査は、波形やバイナリのハッシュが過去と異なっていても、個々の意味と期待値を照合します。

独自版の拒否試験には有界の判定がないので、この測定から多ビットで両検証器が一致したとは結論できません。`vectors-both` の深さ2〜256の測定はまだ実行していません。通常の回帰で確認しているのは深さ2〜6です。

## 状態遷移表を使った生成試験

[4状態の遷移表](machines.ja.md)を使い、深さ6で正常版と1ビットだけを変更した版を比較しました。次の2通りの実測は、どちらも固定版で期待値との不一致が0件でした。成功した表は検査時に波形を確認し、後から範囲、判定と時点を再検査できる記録を残しています。

| 検証器に渡した範囲 | 有界検査 | 証拠 | 再生 |
|---|---:|---:|---:|
| 全65,536表、各1か所 | 393,216 | 1,421,346 | 157,674組 |
| [先頭4,096表、各16か所](machines.ja.md#先頭4096表の実測) | 208,896 | 829,350 | 157,932組 |

表と変更位置の組は各試験で65,536通りです。重複した4,096通りの記録はすべて一致しました。重複を除いた126,976通りのうち、101,941通りで違反を検出しました。全1,048,576通りについては[参照計算](machines.ja.md#16か所すべてを調べた参照計算)を行いました。

**各表で1か所を変更した試験のうち、27,423表では到達する状態も最初の到達時点も同じなのに、状態遷移の誤りを検出できました。** [表78dcの例](machines.ja.md#到達時点が一致しても遷移が誤っている例)では、正常版と変更版がサンプル4で違う状態になります。

## IC3 の証明書とトレース

- [全65,536表の4状態](ic3.ja.md#全65536表の結果)について、到達可能210,688件と到達不能51,456件を確認し、保存後にすべての証拠を外部検査器で再検査しました。各表で1ビットを変更した版の到達集合も、変更後の表に対応する IC3 の結果と一致しました。
- [FIFO とバスの前提](vacuity.ja.md)を調べたところ、通常構成では48件の assert のうち47件で前提が成立しました。常時リセットを仮定すると前提が成立するのは5件でした。

いずれも上流シェルを使った個別の実験です。外部検査器はビットレベルのモデルを検査します。RTL からそのモデルへの変換は独立に証明していません。

[状態機械の集計](machines-2026-12-16.json)に、有界検査と IC3 それぞれのソースリビジョン、実行ファイルのハッシュ、範囲と件数を記録しました。`results_jsonl_sha256` は分割ごとの記録ファイルそのものの SHA-256 です。IC3 の記録は各 ZIP のハッシュを含みます。ZIP 内の時刻やパスは環境ごとに異なるため、再実行時は個々の証拠と判定を照合します。
