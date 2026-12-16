# 4状態の到達可能性と IC3 の証明書

[生成試験](machines.ja.md)の各表について、リセット後に4状態のどこへ到達できるかを調べます。対象は1ビットのレジスタ2本で表した正常版 `split_fsm` です。初回に同期リセットを仮定し、以後は再リセットを許します。検査対象は4つの cover です。2つの assert はこの実験では実行せず、通常の生成試験で扱います。

## 有界検査との関係

深さ6の BMC で cover に未達でも、その先を含めて到達不能という判定にはしません。[proof_sweep.py](../proof_sweep.py) は別途、上流シェルで `informal-ic3` を実行します。状態ごとに[幅優先探索](../sweep.py)の到達集合と照合し、結果に応じて証拠を検査します。

| グラフ上の状態 | 必要な結果 | 検査する証拠 |
|---|---|---|
| 到達可能 | `covered` | `aigsim` によるビットレベルのトレースと、参照モデルによる RTL 波形の検算 |
| 到達不能 | `unreachable` | Certifaiger と Kissat などによる不変条件の検査 |

cover の成立を調べるため、対象の状態に到達すると破れる性質を使います。証明書の `unsafe` はその状態への到達を表します。`unreachable` は不変条件を外部検査できた場合に限って採用します。上流が行う RTL からビットレベルへの変換は信頼する範囲に残ります。

## 実行と再検査

[証明検査器の準備](induction.ja.md#再現手順)に従って `INFORMAL`、`PROOF_TOOLS` と `CERT_CHECK` を設定します。`INFORMAL` と同じ場所に上流の `informal` が必要です。独自版とシミュレータはこの試験では使いません。

```bash
python3 proof_sweep.py --out runs/ic3
python3 audit_proofs.py --stop 8 runs/ic3
python3 audit_proofs.py --stop 8 --recheck runs/ic3
```

生成側の既定は先頭8表、集計側の既定は全65,536表です。両方とも `--start` 以上 `--stop` 未満の番号を指定できます。長い検査では出力先を分けて実行し、集計時に一緒に指定します。

```bash
python3 proof_sweep.py --stop 4 --out runs/ic3-a
python3 proof_sweep.py --start 4 --stop 8 --out runs/ic3-b
python3 audit_proofs.py --stop 8 --recheck runs/ic3-a runs/ic3-b
```

- `--seconds` を使うと、制限時間を過ぎた時点の表までを完了して `partial` で終了します。次は `summary.json` の `next_index` から新しい出力先で開始します。失敗時は圧縮前の該当ディレクトリを残します。
- `certificates/NNNNN.zip` に入力 RTL、Tcl、シェルの台帳、モデル、証明書または到達トレース、VCD、外部の検査結果を保存します。`results.jsonl` には表番号、個々の到達時点と ZIP の SHA-256 を保存します。出力は Git 管理外です。
- [audit_proofs.py](../audit_proofs.py) は信頼できるローカルの記録を読み、範囲、実行ファイルとソースの組み合わせ、ZIP のハッシュ、回路、証拠の対応、VCD の全サンプル、集計を検査します。通常は外部検査の保存結果を照合し、`--recheck` があるときだけ外部検査器も再実行します。時間切れや証拠の不足は合格にしません。

## 2種類のトレースの長さ

2026年12月16日の固定版で、表番号1（`9e37`）の `cp_q3` に対し、IC3 の `raw.json` は深さ3、ビットレベルのトレースは4サンプルでした。再リセットを挟む経路です。一方、対応する `work/split_fsm.cp_q3.vcd` は最短の3サンプルで状態3に到達しました。

`depths` はビットレベルのトレースの最終サンプル、`rtl_samples` は VCD の最終サンプルです。前者は報告された深さと一致し、後者はグラフの最短距離以上、前者以下であることを確認します。通常の有界試験では両検証器に最短の違反・到達時点を引き続き要求します。

先頭256表を試したところ、到達812件と到達不能212件がすべて確認できました。14件でビットレベルのトレースが最短より長く、表示用の VCD と長さが異なりました。保存後に全256個の ZIP を読み直し、外部検査器で1,024件を再検査しました。
