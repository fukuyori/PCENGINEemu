# 代表3ROMの実時間判定

> 2026-12-15以降の判定はApple M5で行う（[realtime-gate-m5.md](realtime-gate-m5.md)）。以下はLinux機での記録。

2026-12-14、#2178/#2179。3本すべて未達であり、必須gate #2194は未完了を維持する。frame skipや音声prerollで達成扱いにしない。

## 条件

coreは`build/poll-performance.json`のbefore（AUTO、BRA AUTO、POLL OFF、ST OFF、描画短縮ON）、600 frames×3runを使う。現在の全core SHAと一致することを`build/realtime-gate/core-source-match.json`へ保存し、測定を無用に繰り返さなかった。git上のcoreは623924eと同じで、後続commitの変更はtools/tests/docsである。

通常経路は`tools/playback_probe.py`をprivate Xvfbで使用。ROMごとに600 frames×3 instrumented runsと、計測を入れない原本`play.fs`の600 frames×3 controlsを実行した。元のHOST-PACE/PCM API/描画/入力処理は保ち、端点と所要時間の観測を加えた。ROM/source/Sigma/tool hash、CPU/master/sample/stack、frame単位のqueue/pacing/処理時間を保存する。全3runの状態はcore測定と完全一致し、原本controlも全frame/sample数が一致した。

本番CPU測定中は他agentの重い試験を止めた。steady loopはprobeによる少量の観測overheadを含む。原本controlのprocess wallはSigma起動・source読込み・window/PCM初期化・終了処理を含むが、Xvfb自体の起動時間は含まない。両者を引き算して純粋な起動時間とする評価はしない。

音声handleとhost deviceは全runで観測された。これはAPI/device利用の結果で、物理画面、聴感、実機録音の一致試験ではない。

## 結果

実時間比は`master / 21477270 / wall_seconds`。wallは3run中央値、各条件の比がすべて1以上であることを要求する。

| ROM | core秒 / 比 | window+audio loop秒 / 比 | 原本process秒 / 比 |
| --- | ---: | ---: | ---: |
| demo | 31.357 / 0.3186 | 31.892 / 0.3133 | 32.061 / 0.3116 |
| six-waves | 10.398 / 0.9609 | 10.607 / 0.9419 | 10.732 / 0.9310 |
| freem-pong | 24.536 / 0.4087 | 25.184 / 0.3982 | 25.281 / 0.3967 |

emulated時間はdemo/six-wavesが9.990935秒、Pongが10.029068秒。host loopのPCM empty episode観測はdemo/Pongが各599、six-wavesが119/153/209だった。PCM write/wait/query errorは0だが、供給が実時間に届いているという結果ではない。empty episodeを物理出力のclick数へ換算しない。

600frame合計のprobe区分中央値はcoreが31.744/10.466/25.034秒、host drawが0.141/0.132/0.140秒。host送信/paceは各数ms以下であり、今回の主要な遅れはエミュレーター処理側にある。host描画だけを省略して最終合格にする根拠にはならない。

`build/realtime-gate/{demo,six-waves,freem-pong}/report.json`に元測定、`build/realtime-gate/report.json`に集約を保存した。

```sh
python3 tools/realtime_gate.py
# 合格を要求する場合は、今回は意図どおりexit 1となる
python3 tools/realtime_gate.py --require-pass
# 2026-12-15以降の既定はprocess比を合否から外し、定常区間比を必須とする。旧基準:
python3 tools/realtime_gate.py --include-process
```

集約toolはsource/ROM hash、600frames×3run、全model state、実audio device、API error、原本frame/sample数を照合する。比だけを違うROMやsourceから混ぜて合格にしない。

## 次の登録工程

CLIで追加group #2278を登録した。#2279で通常ROMが待機engineへ入らない理由、#2280でCPU/PSG/描画の定常costを並行調査し、#2281で採用契約を決める。#2282実装→#2283独立state/PCM/画素/例外照合→#2284の3ROM再測定へ進む。#2194へ#2284の必須依存を追加した。

RNGなどのCPU副作用、IRQ/IO/PCM callbackの端点を省略せずにForth側を改善する。既存nativeは適用根拠がなく非採用、今回の限定pollも通常ROMで効果を示さず既定OFFを維持する。再測定でも未達なら、具体的な次工程を登録して継続する。

## 1874131採用後の再判定（#2297/#2298）

pollの一時busyからの復帰とzero/black書込み削減を採用し、gain cacheはOFFとした。同じ固定coreで旧HV0 AUTOと各600frame×3回の交互比較、その後private Xvfbで各ROMの音声付きprobe3回・元play.fs control3回を直列実行した。重い試験との同時実行はしていない。全3ROMでbefore/after coreのCPU/master/sample/stack終端と、probeの全終端が一致し、原本controlのframe/sample数も一致した。source/ROM SHAの照合も成功した。

| ROM | core秒 / 実時間比 | window+audio loop秒 / 比 | 原本process秒 / 比 |
| --- | ---: | ---: | ---: |
| demo | 28.587 / 0.3495 | 29.249 / 0.3416 | 29.567 / 0.3379 |
| six-waves | 10.251 / 0.9746 | 10.569 / 0.9453 | 10.835 / 0.9221 |
| freem-pong | 23.076 / 0.4346 | 23.800 / 0.4214 | 24.213 / 0.4142 |

全て3run中央値。core fpsは20.988/58.531/26.001。以前の計測と混ぜず、今回同時に採った旧core対照は19.206/58.950/25.210fpsだった。小差をsixの改善とはしない。音声API write/wait/query errorは全件0、host handle/deviceを観測したが、empty episodesはdemo/Pongが各599、sixが155/137/132で、連続供給の合格ではない。

全3ROM未達のため **速度達成gate #2194は未完了**とする。再判定作業#2284と測定#2297の実作業は完了した。21:24のtque監査で、判定完了と速度達成を混同した#2284の状態訂正が必要と確認したが、CLIの重複IDエラーによりtqueへの訂正は未反映。詳細は[監査記録](tque-audit-2026-12-14.md)。rawは `build/optimization-adopted-600-core.json`、`build/optimization-adopted-gate/{demo,six-waves,freem-pong}/report.json`、集約は同gateのreport.json。主要結果と全core/Sigma/tool SHAは[保存した集約JSON](realtime-gate-1874131.json)へ記録した。

21:45 JST追記: ユーザーによるCLI復旧後、#2284の完了訂正をCLIで反映した。#2194は未達のまま維持する。管理ファイルへの直接アクセスは行っていない。

次の具体的工程として#2299配下へ#2300契約、#2301 NZ/IRQ演算削減、#2302色付きblank copy、#2303背景2画素展開、#2304左右gain共有、#2305独立照合・採否を先行登録した。#2280の固定profileと今回の適用範囲から選んだもので、新しい採用後profileを測ったとは主張しない。[副作用保持契約](forth-optimization-next.md)に従い、CPU専有測定後に試験を開始する。

## 71c73d6のsolid fill採用後（#2324）

同じ3ROMで600frame×3の旧採用版1874131との交互core比較、各probe3回・原本control3回を直列実行した。全source/ROM/CPU/master/sample/stackが一致し、音声API write/wait/query errorは全て0。

| ROM | core秒 / 比 | window+audio loop秒 / 比 | 原本process秒 / 比 | frame11〜600の比中央値 |
| --- | ---: | ---: | ---: | ---: |
| demo | 28.458 / 0.3511 | 29.289 / 0.3411 | 29.544 / 0.3382 | 0.3412 |
| six-waves | 9.365 / 1.0669 | 9.991 / 1.000014 | 10.175 / 0.9819 | 1.0012 |
| freem-pong | 23.049 / 0.4351 | 23.706 / 0.4231 | 24.041 / 0.4172 | 0.4230 |

core fpsは21.084/64.071/26.031。sixは生成能力と通常paced loopで実時間に到達した。原本processにはSigma起動/source読込み/ROM load/window・PCM初期化/終了が含まれ、現行の「全3区分の比>=1」の総合gateではsixもFAILとなる。現行基準は変更していない。初期10frameと11〜600frameを別集計する機能を集約toolへ追加し、旧測定でも従来のFAIL判定が維持されることを確認した。

PCM empty episodesはdemo/Pongが各599、sixが1/5/6。API成功やこのcounterだけで定常供給・聴感を合格にしない。probeと原本controlを引き算して純起動時間とは呼ばない。source/Sigma/tool SHA・全3回の生値・初期/定常区間は[集約JSON](realtime-gate-71c73d6.json)へ保存。rawは `build/solid-adopted-600-core.json` と `build/solid-adopted-gate/`。

CPU処理能力が引き続き不足するdemo/Pongは追加改善が必要。速度判定に起動/終了込みのprocess比も必須とするかは[基準の確認案](realtime-criteria-proposal.md)を用意し、ユーザー判断前に合格条件を緩めない。

## 判定基準の変更（2026-12-15）

ユーザー承認により[確認案](realtime-criteria-proposal.md)を適用した。合否はcore・window+audio loop・frame11〜600定常区間の比（各3run中央値）がすべて1.0以上。起動/終了込み原本process比は記録のみ。71c73d6のrawを再集約するとsix-waves PASS（1.0669/1.000014/1.0012、process 0.9819は記録）、demo FAIL、Pong FAILで、総合gate #2194は未完了のまま。
