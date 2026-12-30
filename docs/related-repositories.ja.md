# 関連リポジトリとデータの受け渡し

[English](related-repositories.md) · [README](../README.ja.md) · [資料案内](README.ja.md) · [入門実習](getting-started.ja.md) · [検証結果](results.ja.md) · [用語集](glossary.ja.md) · [FAQ](faq.ja.md)

このリポジトリは **検証器をテストする側** です。小さな SystemVerilog 回路、回路の仕様から求めた期待値、出力と波形を検査する Python コードを管理します。実行する検証器とシミュレータは別々のリポジトリで開発しています。

[![関連リポジトリの関係図。教材と UNR の手順を参考にし、通常の回帰では2つの検証器と kirimasim を呼び出す。](diagrams/related-repositories.ja.svg)](diagrams/related-repositories.ja.svg)

実線は通常の `./check.sh --all` に含まれる呼び出し、破線は教材の参照と外部検査器の準備を示します。図を選ぶと SVG を単独で開けます。

## 手元に何を用意するか

| 目的 | 必要なもの | 入口 |
|---|---|---|
| 期待値を見る・単体試験を実行する | このリポジトリ、Python 3.10 以上、Bash | `python3 run.py --extended --plan`、`./check.sh --self-test` |
| 回路を2方式で検査する | 上記と両検証器。フォークの CLI と同じ場所に上流の `informal` も置く | `./check.sh --extended` |
| 反例を再生し、通常の13試験群を調べる | 上記と [kirimasim](https://github.com/kurochan001/kirimasim) | `./check.sh --all` |
| CI の追加の検証計画を実行する | 上記と [kirimasim-regress](https://github.com/kurochan001/kirimasim-regress/tree/33024fa04ebf0701766971a996782804075c6a15) `33024fa`、Python 3.11 以上 | [検証計画の実行手順](formal-plan.ja.md) |
| 保存済みの有界検査を再確認する | このリポジトリ、Python、検査時の出力一式 | [保存結果の再検査](../README.ja.md#保存した結果を再検査する) |
| IC3 で到達性・前提を検査する | フォークと上流シェル、証明検査スクリプト、外部検査器 | [状態機械](ic3.ja.md)、[前提の到達性](vacuity.ja.md) |
| 帰納法の証明と実反例の再生を比べる | 通常回帰の実行ファイルと証明の検査環境 | [帰納法の手順](induction.ja.md#再現手順) |

## 通常回帰で呼び出す3本

[実行ファイルの設定](../README.ja.md#ビルド済みの検証器を使う)はローカルのパスです。[versions.json](../versions.json) は検証済みの組み合わせを記録しています。[CI](../.github/workflows/regression.yml) はこの版を取得し、ローカルでは指定された実行ファイルをそのまま使います。

| リポジトリ | 入力と役割 | このリポジトリで検査する出力 |
|---|---|---|
| [kirimasim-formal](https://github.com/kurochan001/kirimasim-formal) · `INFORMAL` | Rust 製の追加 CLI が上流の `informal` を呼び、svlang と CaDiCaL で有界検査 | `report.json` が参照する `work/*.vcd`。信号の幅、値、時刻を読み取る |
| [kirimasim-formal-native](https://github.com/kurochan001/kirimasim-formal-native) · `NATIVE` | C++ の独自版が slang で回路を展開し、Z3 で有界検査 | `report.json` 内の `trace`。各サンプルの入力と状態を読み取る |
| [kirimasim](https://github.com/kurochan001/kirimasim) · `KIRIMASIM` | 検算済みの反例から作ったテストベンチと RTL で4値シミュレーション | 不具合版と正常版の `sim.log`、`trace.vcd`。違反ラベル、時刻、信号値を照合する |

両検証器には同じ `design.sv` と深さを渡します。[oracle.py](../oracle.py) は回路の仕様から入力と状態を列挙し、最初に違反や到達を観測できる時点を求めます。[run.py](../run.py) と [evidence.py](../evidence.py) は各検証器の出力を別々に検算します。[slang](https://github.com/kurochan001/slang) は独自版で `1340a98`、シミュレータで `03ba717` を使います。別々にビルドし、両方のコミットを [versions.json](../versions.json) と照合します。フォーク側の [svlang](https://github.com/mayurkubavat/svlang) とは別のフロントエンドです。

### 固定版と最新版の差

CI が合格の根拠にするのは固定版だけです。次の表は2026年12月30日に確認した各 `main` との差です。

| リポジトリ | 固定版 | 確認した `main` | 主な差 |
|---|---|---|---|
| kirimasim-formal | [97fcdeb](https://github.com/kurochan001/kirimasim-formal/commit/97fcdeb53dc7933edd69deaecd348a6d5db38ddb) | [38d1670](https://github.com/kurochan001/kirimasim-formal/commit/38d1670b5aa557b4c9f68290efcdef2e4614a5ba) | 階層名と添字を保持。未対応の generate 条件を終了値2で拒否。svlang は `6c25f24` |
| kirimasim-formal-native | [ea9a90e](https://github.com/kurochan001/kirimasim-formal-native/commit/ea9a90ea11b7446ada427099ba522d399289fb69) | [c78342e](https://github.com/kurochan001/kirimasim-formal-native/commit/c78342eb58f26f069082fed8aded9207793f8925) | 検査対象の選択、仮定の assert 化、探索ごとのソルバー計測を追加 |
| kirimasim | [632a8c0](https://github.com/kurochan001/kirimasim/commit/632a8c0b9fe960bc36048a108d19cf69697161c0) (0.7.5) | [b6266ce](https://github.com/kurochan001/kirimasim/commit/b6266ce0efeab76d9b72bb57dc85636b1f67a782) | 両方とも同時アサーションの診断にラベルを含む |

[新版フォークでの実測](results.ja.md#12月30日新版フォークの階層ラベル)では、フォークだけを `38d1670` に変更し、独自版とシミュレータには固定版を使いました。[更新計画 #2](https://github.com/kurochan001/kirimasim-formal-tests/issues/2) で通常回帰への反映を追跡しています。

### 同じフォークにある2つの入口

| 実行ファイル | 呼び出す箇所 | 扱う結果 |
|---|---|---|
| `kirimasim-formal` | [共通ランナー](../run.py) | [共通仕様 0.2](spec.ja.md) の有界判定。独自版と比較する |
| `informal` | [階層ラベル](hierarchy.ja.md)、[帰納法](induction.ja.md)、[IC3](ic3.ja.md) など | [上流 InFormal](https://github.com/mayurkubavat/informal/tree/8517a5b2880bf1d5f7178f718ac1c09f40b1144a) のシェルを直接実行。台帳、`raw.json`、必要に応じて証明書を個別に検査する |

固定版では、子インスタンスの同名ラベルを独自版の CLI とフォークの上流シェルで区別します。新版フォークでは [`hierarchy.py --both`](hierarchy.ja.md) で両 CLI の判定を検査できます。上流シェルの非有界証明は有界判定と別に集計します。

## 教材、証明の検査、シリーズ内での連携

| リポジトリ | 役割 | このリポジトリとの関係 |
|---|---|---|
| [kirimasim-tests](https://github.com/kurochan001/kirimasim-tests) | シミュレータが SystemVerilog の仕様どおりに動くかを検査する | こちらの `kirimasim-formal-tests` は検証器の判定と反例を検査し、シミュレータを反例の再生に使う |
| [lsi-verification-handbook](https://github.com/kurochan001/lsi-verification-handbook/tree/7293e382044ef74973b57f02519b1575e7a05e9e) | 検証教材 | [FIFO](fifo.ja.md)、[独立した読み書き](bus.ja.md)、[バースト](burst.ja.md) の仕様を参考に、両検証器で扱える小規模な回路を作成。教材の全課題の合格は意味しない |
| [kirimasim-unr](https://github.com/kurochan001/kirimasim-unr) | シミュレーションで未到達の項目を、到達できるもの、到達できないもの、未決に分ける。両検証器を利用する別のツール | UNR の[例題 L2](https://github.com/kurochan001/kirimasim-unr/blob/eed9ec6d401610b2d61d50d147a3148f930729ad/tests/README.md#例題-l2)は、このリポジトリの RTL と参照モデルを期待値に使う。こちらは任意の証明検査で [ビルド手順](https://github.com/kurochan001/kirimasim-unr/blob/e371ef27611cb7da0e1b5b29e99c6d020c7ecc3f/tools/build-proof-tools.sh) を利用。`CERT_CHECK` はフォーク側の [検査スクリプト](https://github.com/kurochan001/kirimasim-formal/blob/97fcdeb53dc7933edd69deaecd348a6d5db38ddb/scripts/certificate_check.py) を指す |
| [kirimasim-regress](https://github.com/kurochan001/kirimasim-regress) | 検証計画に従って試験を実行し、結果を集約する | ランナーが記録したフォーマル検査を判定する機能があり、UNR は回帰向けの `formal.json` を出力する。このリポジトリの[検証計画](formal-plan.ja.md)で有界検査と独立に検算した証明を集計する |
| [kirima-meta](https://github.com/kurochan001/kirima-meta/blob/main/manifest.toml) | シリーズのリポジトリと版を管理する | フォーク・独自版・この共通試験の3つを、[2026年12月24日](https://github.com/kurochan001/kirima-meta/pull/9)から管理表に収録。共通試験は、両検証器と kirimasim に依存するリポジトリとして登録されている。CI が使う版は引き続き [versions.json](../versions.json) で決める |

## 問題を追うときの入口

| 観測したこと | 最初に確認する場所 |
|---|---|
| 期待していた違反時点と `--plan` が異なる | このリポジトリの [RTL](../rtl)、[参照モデル](../oracle.py)、[深さの定義](spec.ja.md#2-初期版の契約) |
| 一方だけ判定や証拠が異なる | 同じ `design.sv` に対する両方式のログと `report.json`。入力列が異なっても両方が合法な場合がある |
| 判定は合うが再生が失敗する | 生成した `tb.sv` と両版の波形。リセット、クロック、初期値、診断ラベルを確認する |
| IC3 の結果を確認できない | シェルの台帳、モデル番号、証明書、外部検査器の `checked.json`。[証明の検査環境](induction.ja.md#再現手順)も確認する |

[FAQ の切り分け手順](faq.ja.md)では、実際のディレクトリ名とコマンドを使って結果を追えます。
