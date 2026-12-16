# 深さ256で初めて見える違反

[共通仕様 0.2](spec.ja.md) の深さは2〜256です。最初の観測をサンプル0とするので、深さ256での最後の観測はサンプル255です。指定を1つ取り違えると、最後の違反を見逃したり、範囲外の結果を採用したりします。

```bash
python3 run.py --bounds --plan
./check.sh --bounds runs/bounds-01
```

## 期待値を求める

[timer.sv](../rtl/timer.sv) は1ビットのレジスタ8本で、下位ビットがすべて1のときに各ビットを反転します。初回はリセットを仮定するので、サンプル1の値は0です。以後リセットしなければサンプル N の値は N−1 です。途中のリセットは到達を早めません。[参照モデル](../oracle.py) は整数の加算で計算し、再リセットを含めて状態を列挙します。

不具合版では値253から254へ進むはずのエッジで下位ビットにもう一度代入し、値255に飛ばします。`ap_last` はリセット解除中に値253を観測した**次のサンプル**が254かを調べます。`cp_before` は253、`cp_last` は254への到達を調べます。

| 深さ | 最後のサンプル | 正常版 | 不具合版 |
|---:|---:|---|---|
| 254 | 253 | 両 cover 未達 | 同左 |
| 255 | 254 | `cp_before` に到達 | 同左。次のサンプルは観測範囲外 |
| 256 | 255 | `cp_last` にも到達。BOUNDED_SAFE | `ap_last` 違反。FAILED |

深さ254・255の全体はどちらも INCONCLUSIVE です。深さ256で不具合版の `cp_last` は未達です。仮定の下で可能な最大長の証拠を両方式から読み、全256サンプルの入力と遷移を検算します。4値再生では不具合版だけが2,555 nsで違反します。固定版で12実行、証拠12件、再生2組が期待と一致しました。

## 別の深さで調べる

`run.py` の `--depths` は任意の試験群の深さを変更します。整数1個または両端を含む区間を指定します。試験群を省略すると初期の7条件です。CI は各試験群の既定の深さだけを実行します。

```bash
python3 run.py --extended --depths 3 --plan
python3 run.py --reset --depths 2..4 --plan
# README の環境変数3つを設定してから実行。全深さでは2条件 × 255通り × 2方式
python3 run.py --bounds --depths 2..256 --informal "$INFORMAL" --native "$NATIVE" \
  --sim "$KIRIMASIM" --out runs/bounds-full
```

件数と出力先の容量は条件数と深さの数に比例して増えます。長い検査では区間を分割し、それぞれ新しい出力先を使えます。共通仕様の深さ上限を超える性質や、カウンターの一周後に関する保証は含みません。

## 複数の深さで期待値を共有する

検証器には各深さで別々の検査を依頼します。参照モデルは条件ごとに最も長い深さまで1回だけ探索します。求めたい深さに到達するたびに、その時点までの判定と最初の観測点を保存します。例えば深さ255では、サンプル254が引き金になった `ap_last` の結果をまだ集計しません。深さ256で違反が確定しても、深さ255の判定は変わりません。[後で仮定が矛盾する場合](prefix.ja.md)も、それ以前の結果を保ちます。

再生を含む実行の集計と JUnit は、実行ファイルを使わずに再照合できます。試験群、出力先、深さは検査時に指定したものを使います。波形の検算や再生そのものは検査時に行います。

```bash
python3 - bounds runs/bounds-full 2..256 <<'PY'
import json, sys
from pathlib import Path
import regression, run

name, directory, interval = sys.argv[1:]
path = Path(directory)
data = json.loads((path / "summary.json").read_text(), object_pairs_hook=run.unique_keys)
print(regression.verify_matrix(name, path, data, run.depth_range(interval)))
PY
```
