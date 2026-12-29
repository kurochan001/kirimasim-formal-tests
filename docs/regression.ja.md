# 拡張回帰の期待値と反例の読み方

[English](regression.md) · [README](../README.ja.md) · [資料案内](README.ja.md) · [入門実習](getting-started.ja.md) · [用語集](glossary.ja.md) · [FAQ](faq.ja.md) · [現在の検証結果](results.ja.md) · [参照モデル](../oracle.py)

## 拡張回帰の範囲

拡張回帰は現在の通常回帰に含まれる1試験群です。15条件を深さ2・3・4・5で両方式に渡します。[2026年12月23日の CI](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/51237981419) では120実行、証拠164件、再生36組で、件数は12月15日の記録と同じです。単体試験153件と13試験群全体の内訳は[検証結果](results.ja.md)にあります。

### 2026年12月15日の比較記録

GitHub Actions の Ubuntu 24.04 で [versions.json](https://github.com/kurochan001/kirimasim-formal-tests/blob/43058a893e97ad23bddac986e47a3037a64a9bc1/versions.json) の版を使いました。先に従来の42実行を再現し、次に追加試験と4値再生を含む回帰を実行しました。

| 実行した版 | 単体試験 | 両方式で期待値と一致 | 検算した証拠 | 4値再生 |
|---|---:|---:|---:|---:|
| [初期条件の再確認 · 2a40b40](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/49418391145) | 9件 | 42 / 42 | 26件 | 省略 |
| [拡張回帰 · 53b1876](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/49419457007) | 30件 | 120 / 120 | 164件 | 36組・72回 |

[拡張回帰の実行手順](../.github/workflows/regression.yml)では、フォークを単体 CaDiCaL とビルドし、独自版には Z3 を使い、独自版と kirimasim でそれぞれ指定した版の slang をビルドします。kirimasim の DPI と Z3 は無効です。判定は下表の全条件で一致しました。単一クロックの小規模な同期制御回路での結果です。

## 1. なぜ深さ4で初めてバグが見えるのか

[立ち上がり検出器](../rtl/rise_detector.sv)は、入力 `level` が 0 から 1 に変わると、次のサンプルで `pulse` を1サイクルだけ立てます。レジスタ `prev` は前回取り込んだ入力を保持します。`edge_repeat` は、入力が High の間はずっとパルスを出す不具合を入れた条件です。

```systemverilog
ap_quiet: assert property (@(posedge clk) rst_n && (!level || prev) |=> !pulse);
```

`|=>` は前件が成立した**次のサンプル**で後件を調べます。下図は初回のリセット後に High を2回与える一例です。各列はクロックの立ち上がりで観測した値を示します。サンプル間の変化時刻を表す実測波形ではありません。

[![深さ3ではサンプル2で前件が成立したところまで観測する。深さ4では35 nsに正常版の pulse が0、不具合版の pulse が1になる。](diagrams/edge-repeat.ja.svg)](diagrams/edge-repeat.ja.svg)

| サンプル | 再生時刻 | rst_n | level | prev | 正常版 pulse | 不具合版 pulse | 観測点 |
|---:|---:|---:|---:|---:|---:|---:|---|
| 0 | 5 ns | 0 | 0 | 任意 | 任意 | 任意 | 同期リセットを入力します。効果は次に観測します。 |
| 1 | 15 ns | 1 | 1 | 0 | 0 | 0 | 立ち上がりです。次にパルスが必要です。 |
| 2 | 25 ns | 1 | 1 | 1 | 1 | 1 | 入力は High のままです。`ap_quiet` の前件が成立します。 |
| 3 | 35 ns | 1 | 0 | 1 | 0 | **1** | 不具合版で `ap_quiet` に違反します。 |

深さ3で観測できるのはサンプル0〜2です。最後のサンプルで始まった検査の後件はまだ評価できません。深さ4でサンプル3を含めると、違反を検出できます。サンプル3の `level` が 1 でもこの違反は成立します。フォーマル検証器の反例の入力列は一意とは限りません。

`edge_repeat` の深さ3で必須の `cp_high` と `cp_flush` がどちらも成立するのは、別々の入力列を探索するためです。表のサンプル2で `rst_n=0` に変えれば、パルスが残った状態に再びリセットを入力する `cp_flush` の到達例になります。

## 2. 全15条件の判定表

次の表は回路の仕様から求めた**期待値**です。両方式で同じ全体判定を要求します。`python3 run.py --extended --plan` でプロパティごとの最初のサンプルも表示できます。

| 条件 | 深さ2 | 深さ3 | 深さ4 | 深さ5 | 検査の狙い・初回の違反 |
|---|---|---|---|---|---|
| `irq_ok` | 安全 | 安全 | 安全 | 安全 | イベントと W1C（1を書いてクリア）の同時入力でセットを優先 |
| `irq_bug` | 安全 | 違反 | 違反 | 違反 | クリアを優先してしまい、2で `ap_set` に違反 |
| `irq_masked` | 保留 | 保留 | 保留 | 保留 | 同時要求を禁止するとバグの発生条件も隠れる |
| `irq_locked` | 保留 | 保留 | 保留 | 保留 | 常時リセットのため通常動作に入れない |
| `irq_conflict` | 矛盾 | 矛盾 | 矛盾 | 矛盾 | 初回にリセットと解除を同時に要求 |
| `buffer_ok` | 保留 | 安全 | 安全 | 安全 | 格納後に push も pop もしない状態を2で観測 |
| `buffer_drop` | 保留 | 安全 | 違反 | 違反 | 保持中に valid を落とし、3で `ap_stall` に違反 |
| `reg_ok` | 保留 | 安全 | 安全 | 安全 | 書き込みとリセットが重なると後のリセット代入が勝つ |
| `reg_priority` | 違反 | 違反 | 違反 | 違反 | 書き込みを優先してしまい、1で `ap_reset` に違反 |
| `reg_hold` | 保留 | 安全 | 違反 | 違反 | 書き込み禁止時に値を消し、3で `ap_hold` に違反 |
| `reg_cover` | 保留 | 到達 | 到達 | 到達 | cover だけの設計で2件の到達を要求 |
| `edge_ok` | 保留 | 安全 | 安全 | 安全 | 連続 High とパルス中の再リセットをそれぞれ観測 |
| `edge_repeat` | 保留 | 安全 | 違反 | 違反 | 連続 High でパルスが続き、3で `ap_quiet` に違反 |
| `edge_miss` | 保留 | 違反 | 違反 | 違反 | パルスを出さず、2で `ap_rise` に違反。`cp_flush` も未達 |
| `edge_reset` | 保留 | 安全 | 違反 | 違反 | 再リセット時にパルスを残し、3で `ap_reset` に違反 |

| 表記 | 検証器の全体判定 | 終了値 | 120実行での期待件数 |
|---|---|---:|---:|
| 安全 | `BOUNDED_SAFE` | 0 | 36 |
| 到達 | `COVERED` | 0 | 6 |
| 違反 | `FAILED` | 1 | 36 |
| 矛盾 | `INCONSISTENT` | 2 | 8 |
| 保留 | `INCONCLUSIVE` | 4 | 34 |

安全は指定した深さに限ります。反例36件と cover 到達例128件、計164件の証拠を見込みます。反例の4値再生を指定した場合は不具合版と正常版の合計72回です。初期の42実行は上表の先頭7条件から深さ4を除いた部分です。

### 判定を読み違えやすい3つの例

- **過剰な仮定**　[IRQ](../rtl/irq.sv) の `irq_masked` は、バグを含む `irq_bug` に同時発生禁止の仮定だけを加えます。反例は出なくなりますが、必須の `cp_both` も未達になるため保留です。`irq_conflict` では合法な初期入力自体がありません。
- **cover のみ**　[書き込みレジスタ](../rtl/write_reg.sv) の `reg_cover` はリセット中に 1 を書こうとする `cp_collision` にサンプル0で到達できます。一度 1 を格納した後にリセットする `cp_rereset` は最短でもサンプル2です。両方そろって初めて `COVERED` になります。assert はこの条件に含めていません。
- **違反と未達が混在**　`edge_miss` ではパルスが一度も出ないので、パルス中の再リセットに到達できません。深さ3からは `ap_rise` の反例があるため、全体判定は `FAILED` です。未達の cover は個別結果に残ります。

独自版の `NOT_REACHED` は指定範囲を探索した上での未達です。フォークで元の判定が `undetermined` の場合は `INCONCLUSIVE` と報告されます。時間切れなどで探索が終わらなかった可能性もあるので、未達を無限時間の到達不能と解釈しません。ランナー自体が検証器の実行を45秒で打ち切った場合は、試験の失敗として記録します。

## 3. 失敗を切り分ける

`./check.sh --extended runs/extended-01` の実行後、期待値と異なるものだけを抽出する例です。

```bash
python3 - <<'PY'
import json
from pathlib import Path

root = Path("runs/extended-01")
summary = json.loads((root / "summary.json").read_text())
for row in summary["results"]:
    if not row["passed"]:
        case = root / f"{row['case']}-d{row['depth']}" / row["backend"]
        print(case, row["expected"], row.get("exit_code"), row["error"])
PY
```

1. 条件ディレクトリの `design.sv` で有効なマクロを調べ、`informal.log` または `native.log` で終了値の原因を確認します。終了値2のときは `report.json` の有無と仮定の整合性を確認します。
2. `report.json` の `top`、`depth`、`assumptions`、`properties` を照合します。初回の仮定矛盾は独自版の `first_illegal=0` で確認します。フォークの `assumption_depth_raw=0` 単独からは、サンプル0だけが合法な場合と区別できません。
3. `edge_repeat-d4` なら、フォークの `informal/work/rise_detector.ap_quiet.vcd` または独自版の `native/report.json` の `ap_quiet` の `trace` を確認します。固定版の VCD のサンプルは時刻 0、10、20、30 です。末尾の 40 は波形の終端です。
4. 再生した場合は各方式の `mutant/sim.log` と `control/sim.log` を見ます。再生用テストベンチの最初の立ち上がりは 5 ns です。VCD のサンプル3は再生時の 35 ns に対応します。ランナーは不具合版の診断にある `dut.sv` の行番号からラベルを読み、反例の各遷移で期待したラベルと時刻の組を全件照合します。正常版では終了値0と違反がないことを確認します。複数の assert に反例があるときは、各方式の下にラベル別のディレクトリを作り、それぞれに `mutant/` と `control/` を残します。

### 再生波形の照合

両方の `trace.vcd` から `tb.dut` 直下の信号を読みます。テストベンチが入力を変えるのは 0、10、20 ns …、レジスタが更新されるのは 5、15、25 ns … です。各立ち上がりの前に入力と不具合版の状態を反例に照らし、立ち上がり後のレジスタをそれぞれの参照モデルで確認します。初回だけ未初期化のレジスタは X です。同期リセット後は値が確定していることを要求します。最後の立ち下がりは同じ時刻の `$finish` で DUT に伝わらない場合があります。

フォークの VCD は 1 ns 単位で先頭ゼロを含む固定幅、kirimasim の VCD は 1 ps 単位で先頭ゼロを省略できます。二つの形式を区別し、幅違い、入力の欠落、未知値、クロック外の状態変化、途中で切れた波形を不合格にします。

## 4. 試験を追加するとき

1. [rtl](../rtl) に正常動作と1か所の不具合を切り替えられる回路を用意し、検証したい入力や状態に明示的な cover を付けます。既存例では最初のクロックだけリセットを要求し、後の再リセットを許しています。
2. [oracle.py](../oracle.py) にポート、プロパティ、仮定、状態遷移、違反条件と到達条件を記述します。回路に入れた不具合は遷移に反映し、違反条件には正常仕様を使います。
3. [test_regression.py](../test_regression.py) に、手計算した最短の違反サンプルとその直前の境界を追加します。期待値は検証器の出力に合わせて書き換えません。
4. `./check.sh --self-test`、`python3 run.py --extended --plan`、両方式と再生を使う拡張回帰の順に確認します。初期版の [baseline.json](baseline.json) は当時の実測記録として保持します。
