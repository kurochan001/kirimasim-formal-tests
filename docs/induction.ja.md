# 到達できない状態からの帰納段階の失敗を区別する

[English](induction.md) · [README](../README.ja.md) · [資料案内](README.ja.md) · [入門実習](getting-started.ja.md) · [用語集](glossary.ja.md) · [FAQ](faq.ja.md)

[guard.sv](../rtl/guard.sv) は2ビットの小さな状態機械です。問う性質は、初回の同期リセットを経た後に状態 `11` に入らないことです。リセット直前のサンプル0では状態を制限しません。

## 1段と2段で何が変わるか

状態は `hi, lo` の順です。`rst_n=0` ならどの状態からも `00` に戻ります。リセット解除時の遷移は次のとおりです。

| 現在 | 正常版 sel＝0 | 正常版 sel＝1 | 不具合版 sel＝0 | 不具合版 sel＝1 |
|---|---|---|---|---|
| 00 | 00 | 01 | 00 | 01 |
| 01 | 00 | 01 | 00 | **11** |
| 10 | 11 | 11 | 11 | 11 |
| 11 | 11 | 11 | 11 | 11 |

[![正常版で到達できるのは00と01だけ。1段の失敗は到達不能な10から11への遷移で起きる。不具合版は00、01、11と進み、サンプル3で違反する。](diagrams/induction-states.ja.svg)](diagrams/induction-states.ja.svg)

1. **基底**　初回リセット後のサンプル1は `00` です。サンプル2は `00` か `01` で、どちらも性質を満たします。
2. **1段の帰納検査**　性質を満たす任意の状態から始めると、正常版でも `10 → 11` で失敗します。`10` はリセット後に到達できないため、この経路を実反例には数えません。
3. **2段の帰納検査**　性質を満たす連続した2状態から、次に `11` に入る経路を調べます。先行状態から `10` に入る遷移がないため、正常版に該当する経路はありません。別の確認方法として、正常版で上位ビットが0のまま保たれることも全遷移で確かめます。
4. **実反例**　不具合版はリセット後に `sel=1` を2回与えると `00 → 01 → 11` と進みます。最初の違反はサンプル3です。両 CLI と上流シェルから得た各反例を再生し、不具合版だけが35 nsで違反することを確認します。

[induction.py](../induction.py) はこの表から基底、帰納段階、到達集合を個別に計算し、[ビットごとの参照モデル](../oracle.py) と全状態・全入力で照合します。レポートの `graph` は状態を0〜3の整数で記録します。

## 再現手順

[通常の3本](../README.ja.md#ビルド済みの検証器を使う) を設定します。以下では兄弟ディレクトリに [固定版](../versions.json) のフォークと [kirimasim-unr のビルド手順](https://github.com/kurochan001/kirimasim-unr/blob/e371ef27611cb7da0e1b5b29e99c6d020c7ecc3f/tools/build-proof-tools.sh) があるものとします。初回のビルドには Git、make、C と C++23 のコンパイラ、ネットワークが必要です。既に検査器をビルドした場合は `PROOF_TOOLS` をその場所に設定し、ビルドの行を省きます。

```bash
export PROOF_TOOLS="$PWD/../proof-tools"
bash ../kirimasim-unr/tools/build-proof-tools.sh "$PROOF_TOOLS"
export CERT_CHECK="$PWD/../kirimasim-formal/scripts/certificate_check.py"
python3 induction.py --out runs/induction-01
python3 induction.py --engine informal-ic3 --out runs/ic3-01
```

ローカルでの実行前と CI のビルド前に、[固定版の検査スクリプト](https://github.com/kurochan001/kirimasim-formal/blob/38d1670b5aa557b4c9f68290efcdef2e4614a5ba/scripts/certificate_check.py) の SHA-256 を照合します。追加ツールのソースと実行ファイルはこのリポジトリに含めません。

12月30日にフォーク `38d1670` のスクリプトを使い、macOS arm64 で両コマンドを確認しました。各実行で有界判定4件、反例の再生3組、証明書1件とトレース2件の外部検査が通りました。外部検査器を使う実験は手元で実行します。

| 今回確認した版とライセンス | 担当 |
|---|---|
| [Certifaiger 10.4.1、b540f0c、MIT](https://github.com/Froleyks/certifaiger/blob/b540f0c595f07fc4e66c2f7e12de9ad97ce56888/LICENSE) | 証明書が満たすべき条件を生成 |
| [AIGER 039ec1a、使用部分は MIT 形式](https://github.com/arminbiere/aiger/blob/039ec1a2cc37d3093ac35c4b6df65336b346f409/LICENSE) | `aigsplit` と `aigtocnf` で条件を分離・変換し、`aigsim` で反例と前提の到達を確認。ライセンスの例外に当たる `bliftoaig` は不使用 |
| [Kissat 4.0.4、8af8e56、MIT 形式](https://github.com/arminbiere/kissat/blob/8af8e56f174b778aef3aa45af9f739b2a5f492c2/LICENSE) | 各条件への反例が存在しないことを検査 |

## 独自版の k 帰納法と比べる

[guard 専用のランナー](formal-plan.ja.md)は、下表の6結果を照合し、正常版の不変条件を独立に検査して、初期状態からの反例1件を再生します。証明の対象はレビュー済みの RTL だけです。

[固定版](../versions.json)の独自版には、k 帰納法を調べる試験機能 `--k-induct` があります。上流シェルや外部検査器を使わずに、同じ回路で段数の違いを確かめられます。

```bash
"$NATIVE" --k-induct ap_safe guard 2 rtl/guard.sv runs/native-k2
python3 -m json.tool runs/native-k2/k-induction.json
```

| 段数 K | 正常版 | 不具合版（`ESCAPE`） |
|---:|---|---|
| 1 | `STEP_SAT`、終了値4。`10 → 11` で失敗 | `STEP_SAT`、終了値4 |
| 2 | `ALL_UNSAT`、終了値0 | `STEP_SAT`、終了値4 |
| 3 | `ALL_UNSAT`、終了値0 | `BASE_FAILED`、終了値1。サンプル3の実反例 |

基底で調べるのはサンプル1から K 回の観測です。不具合版の違反はサンプル3なので、K＝2 ではまだ実反例になりません。独自版の[試験](https://github.com/kurochan001/kirimasim-formal-native/blob/2d85e596ca637f499e7e535cded0478d2c674e9c/tests/k_induction.py)は、[induction.py](../induction.py) から求めた期待値とこの6通りを照合しています。この機能は証明書を出力しないので、下の「採用する証拠」には数えません。

## 採用する証拠と保証範囲

出力先の `report.json` は実験用の `kirimasim-formal-tests/induction/1` です。回路別の `bounded` に両 CLI の結果、`shell_result` に上流シェルの結果、`checked_evidence` に外部検査済みの証拠種別を記録します。プログラム、設計、Tcl、モデル、証拠、検査結果のハッシュと、入手できた検査器のソースリビジョンを保持します。

- 正常版は `control/cert/` の証明書と、アサーションの前提が成立することを示すトレースの両方を要求します。既定の `informal-kind` では k＝2 の帰納法の証明書、`informal-ic3` では不変条件の証明書を検査します。IC3 には帰納法の段数を付けません。前提確認の `unsafe` は前提に到達したという意味です。
- 不具合版は `escape/cert/` の違反トレースを検査します。各ディレクトリの `checked.json` で、全件が期待したモデル・証拠種別で `valid` になったことも照合します。未検査、時間切れ、証拠の不足は失敗です。
- 外部検査の対象は上流が出したビットレベルのモデルです。RTL からそのモデルへの変換は引き続き信頼します。両 CLI の結果は深さ6の BOUNDED_SAFE または FAILED です。[0.3 案](spec-0.3.ja.md) の PROVEN を共通判定に追加していません。

2026年12月16日に macOS arm64 で固定版を使い、どちらのコマンドも有界検査4件、再生3組、外部検査3件が一致しました。両コマンドが実行する有界検査4件は同じです。正常版の帰納法の証明書に不具合版のビットレベルモデルを組み合わせた負例では、遷移条件への反例が見つかり検査スクリプトは終了値1で拒否しました。
