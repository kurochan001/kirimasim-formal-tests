# 検証結果と再現手順

2026年12月16日の記録です。[初期の42実行](validation.ja.md)は保存し、その後に増やした検査をここに記録します。通常の CI と全深さの検査には重複があるため、合算していません。

## 通常の回帰

[GitHub Actions の実行記録（70789bf、Ubuntu 24.04）](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/49749409707)で単体試験107件が合格し、10試験群の件数が macOS arm64 での結果と一致しました。通常の両 CLI に渡す試験と、上流シェルを直接調べる試験は分けています。

| 検査 | 期待と一致した件数 | 証拠 | 不具合版と正常版の再生 |
|---|---:|---:|---:|
| 両方式の有界検査。多ビットはフォークだけを含む | 782 | 3,363 | 332組 |
| 独自版が多ビットを明示的に拒否 | 100 | 0 | 0組 |
| 上流シェルの階層ラベル | 12 | 32 | 8組 |

上表の有界検査には、[状態機械](machines.ja.md)の先頭8表・48実行を含みます。[階層ラベル](hierarchy.ja.md)の行では両 CLI の未対応も確認しています。[帰納法と IC3 の外部検査](induction.ja.md)は任意実行です。

### 別の版での照合

macOS arm64 で、[フォーク 8cc1215](https://github.com/kurochan001/kirimasim-formal/commit/8cc12152f4d1ff3f4ee51ffefc796ae7693ada7e)、[独自版 ccab7a2](https://github.com/kurochan001/kirimasim-formal-native/commit/ccab7a2e9ebba880eaf019edd54daff927a8ccb6)、[kirimasim 0.6.2 dd31846](https://github.com/kurochan001/kirimasim/commit/dd31846ae5478205726ec67747fafb3d396b7a4b) を組み合わせました。シミュレータにはこの版が指定する slang `6a300f1` を使いました。

[395cb0e の試験](https://github.com/kurochan001/kirimasim-formal-tests/commit/395cb0ec1a3bd920a79ddf5fb20287efb9732017)で、10試験群の合否と件数は固定版と一致しました。個別の8試験群は保存した RTL、証拠と再生結果も再検査しました。別途、帰納法と IC3 の例でそれぞれ証明1件とトレース2件を外部検査しました。CI の [固定版](../versions.json)は変更していません。

## すべての深さで照合した結果

macOS arm64 上で [固定版](../versions.json) の両検証器とシミュレータを使い、深さ2〜256を各条件で1つずつ指定しました。80条件 × 255通り × 2方式の **40,800件で期待値との不一致は0件** でした。深さ256の結果を浅い検査に流用していません。保存後に全件を [audit_results.py](../audit_results.py) で再検査しました。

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

[実行ファイルの環境変数](../README.md#ビルド済みの検証器を使う)を設定してから実行します。長時間かかり、各深さの RTL、証拠、再生波形を保存します。初めて試す場合は `./check.sh --all` で通常の範囲を確認できます。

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

独自版の拒否試験には有界の判定がありません。多ビットで両検証器が一致したと結論するには、対応した独自版を使い `--vectors-both` で実際の証拠を確認する必要があります。
