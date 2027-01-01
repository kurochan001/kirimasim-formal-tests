# よくある質問（FAQ）

[English](faq.md) · [README](../README.ja.md) · [資料案内](README.ja.md) · [入門実習](getting-started.ja.md) · [用語集](glossary.ja.md) · [関連リポジトリ](related-repositories.ja.md) · [実測と再現手順](results.ja.md)

ツールを使う前に、[オープンソースツールと認められた用途](OPEN_SOURCE_TOOLS.ja.md)で、期待値の根拠にできる範囲や利用条件を確認してください。

[実行準備](#実行準備) ・ [判定の読み方](#判定の読み方) ・ [反例と再生](#反例と再生) ・ [検証範囲と証明](#検証範囲と証明) ・ [保存した結果](#保存した結果)

## 実行準備

### このリポジトリだけで何ができますか？

Bash と Python 3.12 以上があれば、単体試験と参照モデルによる期待値の計算ができます。リポジトリのルートで実行してください。

```bash
./check.sh --self-test
python3 run.py --extended --depths 3..4 --plan
```

`--plan` は検証器を起動しません。実測する場合は[3本の実行ファイルを設定](../README.ja.md#ビルド済みの検証器を使う)します。教材やシリーズの全リポジトリを取得する必要はありません。

### なぜ実行ファイルが見つからないのですか？

`INFORMAL` はフォークの追加 CLI `kirimasim-formal` を指します。同じディレクトリに上流シェル `informal` も置きます。`NATIVE` は独自版、`KIRIMASIM` は再生に使うシミュレータです。設定後のパスを Bash で確認できます。

```bash
for exe in "$INFORMAL" "$(dirname "$INFORMAL")/informal" "$NATIVE" "$KIRIMASIM"; do
  if test -x "$exe"; then printf 'OK  %s\n' "$exe"; else printf 'NG  %s\n' "$exe"; fi
done
```

ローカル実行では [versions.json](../versions.json) の版への自動切り替えは行いません。`./check.sh --all` には4値再生が必須です。各ツールの役割は[関係図](related-repositories.ja.md)を参照してください。

### 固定版と最新版のどちらを使えばよいですか？

| 目的 | 使う版 |
|---|---|
| 資料や CI の件数と比べる | [versions.json](../versions.json) の固定版 |
| 検証器の新しい機能を試す | 各リポジトリの `main`。[固定版との差](related-repositories.ja.md#固定版と最新版の差)を先に確認する |
| 固定版を上げる | 新しい版で通常回帰の全試験群と CI を通し、`versions.json` と[実測記録](results.ja.md)を更新する |

### 出力先が既にあると言われます。どうすればよいですか？

記録の混在を防ぐため、既存の出力先は再利用できません。`./check.sh --all` のように出力先を省くと、`runs/` に新しいディレクトリを作ります。`run.py` を直接使う場合は、次のように毎回新しいパスを指定します。

```bash
out="runs/edges-$(date -u +%Y%m%dT%H%M%SZ)-$$"
python3 run.py --extended --depths 3..4 \
  --informal "$INFORMAL" --native "$NATIVE" --sim "$KIRIMASIM" --out "$out"
python3 audit_results.py extended "$out" --depths 3..4
```

この例は拡張回帰15条件 × 深さ2通り × 2方式の60実行です。固定版では証拠96件、再生20組を確認できます。`--depths` の範囲は両端を含みます。

## 判定の読み方

### FAILED でも回帰が合格するのはなぜですか？

検証器の `FAILED` は「違反を見つけた」、回帰の `passed: true` は「期待した結果と証拠を確認した」という意味です。例えば `edge_repeat` はパルスが長くなる不具合を意図的に入れています。

| 深さ | 期待する判定 | 観測したこと | 回帰の合格条件 |
|---:|---|---|---|
| 3 | `BOUNDED_SAFE` | サンプル2まで違反なし。両 cover に到達 | 判定と到達例が一致 |
| 4 | `FAILED` | サンプル3で `ap_quiet` に違反 | 正しいラベル・時点・反例を確認し、再生時は不具合版だけが違反 |

[サンプルごとの波形と RTL](regression.ja.md#1-なぜ深さ4で初めてバグが見えるのか)で、深さを1つ増やす効果を確認できます。12月30日の[固定版の集計](results.ja.md#通常の回帰)では、有界検査1,572件のうち687件が `FAILED` で、すべて期待どおりの検出でした。

### INCONCLUSIVE と INCONSISTENT はどう違いますか？

| 判定 | 意味 | 例 | 次に調べること |
|---|---|---|---|
| `INCONCLUSIVE` | 合法な入力列はあるが、判定に必要な証拠がそろわない | `irq_masked` は同時要求を禁止し、必須の `cp_both` に到達できない | 未達の cover、深さ、仮定の強さ |
| `INCONSISTENT` | 要求した深さまで仮定を満たせる入力列がない | `irq_conflict` は初回のリセットとその解除を同時に要求する | 矛盾する仮定と、最初に不可能になるサンプル |

[判定が決まる順序の図](glossary.ja.md#判定と合否)で、ほかの判定との関係も確認できます。

### 終了値2は仮定の矛盾ですか？

終了値だけでは判別できません。両 CLI の出力先とログを確認します。

| 観測したこと | 調べる場所 |
|---|---|
| `report.json` に `INCONSISTENT` | 仮定の組み合わせと最初に不可能になるサンプル。独自版では `first_illegal` |
| 独自版が多ビットポートを名指しで拒否し、判定ファイルがない | 独自版のビルド。[多ビット対応](vectors.ja.md)前の版なので、[固定版](../versions.json)をビルドし直す |
| 入力不備、実行ファイルの指定ミス、出力先の重複 | ランナーの標準エラーや方式別のログ。期待した拒否として数えない |

### 仮定が矛盾したのに、なぜ反例が残るのですか？

[`prefix_stop3`](prefix.ja.md) ではサンプル2の違反が確定してから、サンプル3で仮定を満たせなくなります。深さ4の全体判定は `INCONSISTENT` でも、サンプル2までの入力は合法です。この反例も再生します。

### 時間切れになった結果は使えますか？

見つけた反例と到達例は使えます。`FAILED` は、ほかの項目が時間切れでも反例が残っていれば有効です。未決着の項目は `INCONCLUSIVE` で、独自版に `--details` を付けると、`checked_samples` に調べ終えたサンプル数、`reason` に止まった理由が残ります。[時間予算の試験](budget.ja.md)に、わざと時間切れにした例と図があります。

### フォークの BOUNDED_SAFE は、そのまま信用できますか？

途中で結果が決まる系列では、違反を見落とす場合があります。`a |-> b ##1 c` のような assert は、`a |-> b` と `a |=> c` に分けてください。[対象の7形式と再検査](properties.ja.md#見落としを分割して再検査する)に確認方法があります。

`generate` の条件に `N inside {2, 3}` を使うと、固定版 `38d1670` の CLI は入力を終了値2で拒否します。旧版には分岐を見落として安全と誤判定する不具合がありました。[明示比較の対照例](running.ja.md#generate-の条件を検査する)では、サンプル1の違反を検出できます。

## 反例と再生

### 2つの検証器が返した入力列が違ってもよいですか？

はい。同じ最初の違反時点に到達する方法は複数あり得ます。各入力列について、仮定、すべての状態遷移、対象ラベル、最初の観測時点を検算します。正常版と不具合版を比較する再生では、同じ反例の入力列を両方に与えます。

### 反例や診断はどこにありますか？

`./check.sh --all runs/ci-local` の実行後に `runs/ci-local/extended/edge_repeat-d4/` を開くと、次の順で確認できます。

| 相対パス | 見るところ |
|---|---|
| `design.sv` | 両方式に渡した設計と不具合の切り替え |
| `native/report.json` | `ap_quiet` の `sample` が3で、`trace` にサンプル0〜3があるか |
| `informal/report.json` | 同じラベルの `vcd` が参照する `work/*.vcd` |
| `native/mutant/sim.log`、`native/control/sim.log` | 35 ns（35,000 ps）の違反が不具合版にだけあるか |
| 各再生先の `trace.vcd` | 両版に同じ入力が入り、期待した状態をたどったか |

複数の assert が破れる場合は `native/ap_count/mutant/` のようにラベルごとに分かれます。`report.json` の生成前に失敗したら `native.log` または `informal.log` を見ます。

### 再生数がゼロ、または FAILED の件数より多いのはなぜですか？

個別試験で `KIRIMASIM` を省略すると再生を行いません。反例がなく、cover の到達例だけの場合も再生数はゼロです。逆に1実行で複数の assert が破れると、ラベルごとに再生します。[読み出し要求を失う例](burst.ja.md)では `ap_count` と `ap_enqueue` の両方が破れます。

## 検証範囲と証明

### 両方式とも多ビットに対応していますか？

はい。[試験した packed の多ビット](vectors.ja.md)に対応しています。`./check.sh --vectors-both` は両方式に有界判定と証拠を要求し、通常の回帰でも実行します。以前からある `--vectors` は独自版の拒否を期待するので、[versions.json](../versions.json) に記録した独自版では失敗します。拒否試験の合格を多ビットの検査として数えることはありません。

### 全 cover に到達すれば、回路は正しいと言えますか？

到達例だけではすべての遷移の正しさを確認できません。[表 78dc の例](machines.ja.md#到達時点が一致しても遷移が誤っている例)では、最初の到達時点がすべて同じでも遷移が誤っています。また [1段 FIFO](vacuity.ja.md) は全 cover に到達しても、2件目を移動する assert の前提が成立しません。

### 深さ256で反例がなければ非有界の証明ですか？

深さ256で観測したのはサンプル0〜255です。その先の安全性には別の根拠が必要です。[帰納法](induction.ja.md)や [IC3](ic3.ja.md) の実験では上流シェルが生成したビットレベルの証拠を外部検査器で確認します。RTL からの変換は信頼する範囲に残り、共通 CLI の判定は有界のままです。

### なぜ IC3 の深さと VCD の長さが違うのですか？

まず、深さの報告が最終サンプル番号か、波形のサンプル数かを区別します。さらに、IC3 のビットレベルのトレースと RTL 表示用の波形が別の合法経路をたどる場合があります。[表番号1の例](ic3.ja.md#2種類のトレースの長さ)では、前者が再リセットを挟みます。通常の BMC では最初の観測時点の一致を引き続き求めます。

## 保存した結果

### どの監査コマンドを使えばよいですか？

| 記録の種類 | コマンド例 | 照合する範囲 |
|---|---|---|
| 通常の個別試験 | `python3 audit_results.py extended runs/ci-local/extended` | 集計、JUnit、設計、証拠、反例の両版の再生記録 |
| 個別試験の集計だけ | 上のコマンドに `--summary-only` を追加 | 集計と JUnit。波形は読み込まない |
| 生成試験の先頭8表 | `python3 audit_sweep.py --stop 8 runs/ci-local/machines` | 範囲、件数、ビルドの一致、判定と観測時点。成功時の波形は実行時に検算済み |
| 階層ラベル | `python3 hierarchy.py --both --audit runs/ci-local/hierarchy-both` | 両 CLI の判定、インスタンス名、シェルの台帳、証拠、再生。[旧版](history.ja.md)はモードが異なる |
| generate の検査 | `python3 generate_check.py --audit runs/generate-01` | 拒否診断、対照例の判定と波形。[通常回帰とは別に保存](running.ja.md#generate-の条件を検査する) |
| 時間予算 | `python3 budget.py --audit runs/ci-local/budget` | 完了理由、証拠、再生波形 |
| IC3 の先頭8表 | `python3 audit_proofs.py --stop 8 runs/ic3` | [保存したアーカイブ](ic3.ja.md)と検査結果。`--recheck` で外部検査器も再実行 |

個別試験で `--depths` を変更したら、監査にも同じ範囲を渡します。生成試験の `--stop` は上限を含みません。`--all-flips` を使った記録には、監査側にも同じオプションを付けます。 [旧版の記録に必要なオプション](history.ja.md#旧版の保存結果を読む)も参照してください。

### 実測件数を合算してよいですか？

初期の42件は拡張回帰に含まれます。通常の回帰と全深さ検査には同じ条件があり、2種類の生成試験にも同じ変更位置が含まれます。[実測結果](results.ja.md)では、検証器を起動した件数と重複を除いた故障の数を分けています。
