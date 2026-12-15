# AUTO分類の周期的な再判定

2026-12-14、基準 `2bc67117527ea24d70227d678489c86eb29db6a4`。[二つのframe loop](dual-frame-loop.md)のAUTOがscalar判定後にもquietな区間へ戻れるよう、frame入口だけで再probeを選ぶ。旧scalarの命令末尾、DEVICE、ADVANCE、I/Oと、batch engineの期限・hook所有権・同じframe targetへのhandoffは変更しない。

初版では2回のscalar warmup後のprobeでscalarになると、そのsession中は分類が固定された。今回の変更は、2frameを超える初期化や、batch→I/O-heavyへの移行後に、再び集約可能になった区間を見つけるための性能方針である。

## APIと待機の数え方

| 名前 | 意味 |
| --- | --- |
| FRAME-REPROBE-PERIOD | 待機する成功AUTO scalar呼出し数。定数64 |
| FRAME-REPROBE-LEFT | 残り待機数。0なら次の適格入口で再probe |
| FRAME-REPROBE-ENTRIES | 初回を除く再probeの進入数 |
| FRAME-PROBE-ENTRIES | 従来どおり初回と再probeの合計 |

64はhardware定数ではない。probeを実行する呼出し自体は待機64回に含めない。対象はwarmup終了後の成功したtop-level AUTO scalar RUN-FRAMEで、nested呼出しや実時間は数えない。通常の1frameずつの実行では、最初のprobeがframe3、失敗後の64回がframe4〜67、次のprobeがframe68となる。

scalarへの分類、batchからのabort / handoff、AUTOの例外終了では待機数を64へ設定する。quietなprobeが成功してbatch分類へ戻れば待機数は0にする。待機中のscalar実行はそのまま旧loopを使い、再判定はcold入口の選択と終了処理だけで行う。

| 条件 | 動作 |
| --- | --- |
| 待機残が正、AUTO scalarが成功 | 残数を1減らす |
| 残数0、default IO / BLOCK | 次の呼出しをprobeへ |
| 残数0、foreign IO / BLOCK | scalarを維持、残数0で保留。hookをbindし直さない |
| probeでもheavy / eligibilityなし | scalar、待機64を再設定 |
| probeがquietで適格 | batchへ復帰、待機0 |
| FORCE1 / FORCE2 | 自動再probe・待機消費・AUTO分類更新なし |
| nested RUN-FRAME | outer待機・分類を更新しない |
| AUTOのTHROW | 失敗callを待機として消費せず、待機64を再設定 |
| RESET / session更新 | 分類・待機・counterを初期化、FRAME-ENGINE指定は保持 |

warmup中の例外では従来のwarmup残も保持するため、その残りを優先して完了してから64回を待つ。callbackがFRAME-ENGINEを変更したcallも自動分類の対象にしない。入口と出口の両方がAUTOで、sessionが変わっていない場合だけ終了処理を適用する。

## 安全条件

再probeは既存のprobe入口を使う。default hook確認、I/O64回でのscalar handoff、pendingの先flush、任意PCM callbackでのpause、変更されたbindingを上書きしない復元、public STEP / nested frame / zero tick / THROWの扱いは引き継ぐ。期限までの待機が終わっても、foreign hookを上書きしてprobeを実行しない。

MODE1 / 2で実行した期間はAUTOの待機時計を進めない。AUTOへ戻すと以前の待機位置から再開する。物理frame数と一致することを要求するhardware動作ではなく、最適化の選択だけを変えるためである。

実装は `frame.fs` のみ。FRAME-CLASSIFYが分類と待機設定をまとめ、FRAME-AUTO-COMPLETEが成功・例外・warmup・待機消費を処理する。FRAME-CHOOSEは待機0のscalar分類をprobeへ選び直す。すべての新VARIABLEは既存同様FRAME- prefixの管理値で、hardware状態の比較対象には含めない。

## 固定sourceと検証

11:17 JSTに固定した `frame.fs` のSHA-256は `857e6435040cc1bb1c2a2f9fd953c8b6b80cf778b51da9087d369a0369103f06`。

初回の短いForth回帰は971,721 checks / 0 failures。別の短sanityで、待機2→1→0→次probe、FORCE1 / 2での残数保持、foreign hookで期限到達後の保留とdefault復帰、例外時の再arm64、RESETを実RUNで確認した。追加の独立frame-engine単体は91 checks / 0 failuresで、near-end境界、foreign、forced、nested、THROW、RESETを検証した。batch復帰後にheavyな処理へ切り替える試験でも、元のframe targetを維持してscalarへhandoffし、待機64が再設定された。

固定旧版とのAUTO / BATCHの18case、36比較、118snapshotが一致した。新しい144frameの自作ROMでも、全frameの93scalarとRAM / MPR / VRAM / SATB / palette / pixels / PSG / PCM等の全配列が一致した。ROM SHA-256は `c45dc814a58818f67dccd4cb13d3fbfe02923e212d111b69a1df8b5a631644b1`。

| 自作ROMのframe | 観測 |
| --- | --- |
| 3 | heavyな初回probe、scalar分類 |
| 68 | 再probe、まだheavyでscalarを維持 |
| 70 | ROMがquietな処理へ移行 |
| 133 | 再probeがquietを確認し、batch分類 |
| 134 | batch engineで継続 |

結果は `build/auto-reprobe/report.json`。比較用source・入力・全frame traceも同出力先に保存した。build成果物はGit対象外。再現は次の任意テストを使う。

```sh
python3 tests/auto-reprobe.py --baseline /path/to/2bc6711-checkout
python3 tests/event-batching.py --baseline /path/to/2bc6711-checkout --mode all
```

2026-12-15（#2189）: 1874131でPOLLを既定ONにして以降、IO-heavy区間はPOLLがAUTOより先にframeを処理するため、AUTOの分類経路を通らず、`tests/auto-reprobe.py`の観測条件だけが失敗していた（状態はscalar固定版と一致）。テストをPOLL ON/OFFの2 runに分け、両方の全frame状態一致と、POLL OFFでの分類・再probe（frame3 heavy→batch復帰）を確認する形にした。

これは現在のデジタルモデルを保持した分類変更の検証であり、実機の正しさや速度向上を証明するものではない。この担当では重い性能測定を実行していない。長時間の通常ROMで再probeの費用を含めた性能比較は別途確認する。

## 通常buildの600frame測定

両変更を含む候補と固定2bc6711の強制scalarを、通常build・600frame・各3回、順序を交互にして比較した。起動/出力を除くcore時間の中央値は次のとおり。旧AUTOと新AUTOの差だけを測った結果ではなく、従来のbatch高速化を含む比較である。再判定単独の高速化とは主張しない。

| ROM | 固定旧scalar | 新AUTO | 新AUTOの全生値（秒） |
| --- | --- | --- | --- |
| 通常demo | 30.447032秒 / 19.71fps | 30.408809秒 / 19.73fps | 30.654972, 30.313500, 30.408809 |
| six-waves | 19.122802秒 / 31.38fps | 15.665873秒 / 38.30fps | 15.550957, 15.882794, 15.665873 |

通常demoの差は測定範囲が重なる小差。旧scalar全生値は通常30.200705, 30.915134, 30.447032秒、six-waves19.122802, 19.349086, 19.114968秒。全12実行の終了CPU/master/sample/frame状態が一致しstackは0。結果とsource/Sigma hashは `build/reprobe-core-comparison.json`。再現コマンド:

```sh
python3 tools/compare_core.py --baseline /path/to/2bc6711-checkout --frames 600 --runs 3
```

全make testはForth973634 checks、host音声868 checks、PCM14793frames、全自作ROMと94integrationで失敗ゼロ。実時間速度は引き続き未達で、最終性能gateは未完了のまま残す。
