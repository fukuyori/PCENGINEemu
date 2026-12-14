# 代表3ROMの実時間判定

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
```

集約toolはsource/ROM hash、600frames×3run、全model state、実audio device、API error、原本frame/sample数を照合する。比だけを違うROMやsourceから混ぜて合格にしない。

## 次の登録工程

CLIで追加group #2278を登録した。#2279で通常ROMが待機engineへ入らない理由、#2280でCPU/PSG/描画の定常costを並行調査し、#2281で採用契約を決める。#2282実装→#2283独立state/PCM/画素/例外照合→#2284の3ROM再測定へ進む。#2194へ#2284の必須依存を追加した。

RNGなどのCPU副作用、IRQ/IO/PCM callbackの端点を省略せずにForth側を改善する。既存nativeは適用根拠がなく非採用、今回の限定pollも通常ROMで効果を示さず既定OFFを維持する。再測定でも未達なら、具体的な次工程を登録して継続する。
