# ウィンドウ・音声出力のペーシングと遅延

測定日: 2026-12-13、21:11 JST開始（reportのUTC時刻12:11:46）。対象タスク #1933、子タスク #2033 / #2034。Linux x86_64、FORTH/Sigma 0.15.2、private Xvfb、オリジナルデモ60フレームを音声あり/`--mute`で各3回実行した。

この基準版は約17.7 fpsで、実時間速度に達しない。`HOST-PACE`によるsleepやPCMへの書込み待ちは発生しておらず、コア実行が主な負荷だった。音声ありではSigmaエンジンの空バッファepisodeが毎回59回記録された。これは物理デバイスのunderrun回数や、聴感で判定した音切れ回数を測ったものではない。

## 公開APIで観測できるもの

この環境のSigmaの`docs/WORD_REFERENCE.md`、`src/core/words_pcm.zig`、`src/core/sound_stream.zig`、`src/host_audio.zig`を照合した。

| API | 観測値と意味 | 分からないこと |
| --- | --- | --- |
| `PCM-WRITE ( addr frames pcm -- written ior )` | nonblockingで入力枠へコピーした完了frame数。満杯なら0。元のCLIもこのAPIを使用 | deviceが再生し終えたframe数ではない |
| `PCM-WAIT ( frames ms pcm -- flag ior )` | 指定した入力空き枠まで待つ。falseはtimeout | DAC出力までの遅延ではない |
| `PCM-QUEUED ( pcm -- frames ior )` | engineで未消費の入力frame数。保持中のresampling frameも含む | OS/物理deviceのqueue位置や、耳に届く再生位置ではない |
| `PCM-UNDERRUNS ( pcm -- u ior )` | 最初の入力後に入力が空になるepisodeの飽和u32 counter。初期無音や意図的drain終端は除く | 無音sample総数や物理deviceのunderrunではない |
| `SND-DEVICE ( -- flag )` | Sigmaのhostが出力deviceを開けたと報告するflag | 選択されたPulseAudio/ALSA/pipeの種別、物理出力や聴感の成否は示さない |

PCM handleが開いたこととhost deviceの報告は別に記録した。Sigmaはdeviceを開けない場合にも時間に沿ってengineを動かせるため、handle成功だけから音が聞こえるとは判断しない。今回は音声ありの全3回で`SND-DEVICE=-1`だった。バックエンド別のOS queue、物理deviceのxrun、録音・聴感、end-to-end latencyは未測定。

## ツールと再現方法

[tools/playback_probe.py](../../tools/playback_probe.py)は任意の計測ツールで、通常の`make test`へXvfbの依存を加えない。

```sh
python3 tools/playback_probe.py --frames 60 --runs 3 --output build/playback-current
```

`xvfb-run -a`がprivate displayを作り、同じSigmaプロセス内で表示・入力・PCMを使う本来のCLI経路を動かす。音声ありと`--mute`を各3回実行した後、それぞれ計測を挿入しないcontrolを1回実行する。短い環境確認には`--frames 2 --runs 1`を使える。

計測時点で`emu/pce/*.fs`と`tools/demo.py`を出力先の`source/`へコピーし、元ファイルを変更せずに固定する。別ファイル`probe.fs`だけに測定を挿入する。挿入位置は各markerが1個であることを確認し、不一致なら停止する。測定終了時にも固定コピーのSHA-256が変わっていないことを確認する。

今回の性能改善前スナップショットは先に`build/playback-baseline/source`へ固定し、次で計測した。

```sh
python3 tools/playback_probe.py --source build/playback-baseline/source \
  --frames 60 --runs 3 --output build/playback-baseline/results
```

結果は`build/playback-baseline/results/report.json`、各runのstdout/stderrは`audio-1.log`等へ保存した。`build/`はGit対象外なので、新しいcheckoutでこの固定コピーが自動的に存在するわけではない。元のGit HEADは`c4433017351d153190bb8677f378f1912cd957c1`で、測定時にはVDC status修正が作業ツリーに加わっていた。純粋な同コミットの性能値とは扱わず、JSONの全ソースハッシュを識別子とする。

- SigmaバイナリSHA-256: `7c60d811d1fb7eb5de04801ec93ebe2c81f2eb3b4f7f07d66eb97b43a75c59ad`
- ROM SHA-256: `519b3f30c13ec23acc30a263e6170fdb936116fb0d64e22b4587e1d873bb1bbe`
- `system.fs` SHA-256: `9c8bb188efb891b9071bdfb59b77c243add47ce5c02937ceac51581759bffeb9`
- `cpu.fs` SHA-256: `3245b7d0e6b983744a2d615ebb447f6d9b8e04f79dfa3592d280b1112c5485bc`
- `video.fs` SHA-256: `e619e84c64cac377fec44d6fd2c268e277cd5b89c1c1932600bff73e849d8b01`

JSONはこのほか残りのソース、生成器、計測版スクリプトのSHA-256、Sigmaのbanner、platform、CPU数、測定前後のload average、private display、各runの全frame記録を含む。

## 測定の挿入範囲

- `RUN-FRAME`、`SEND-SOUND`、`HOST-DRAW`、`HOST-PACE`の各呼出しを`UTIME`で囲み、累積時間を記録する。
- `HOST-PCM-WRITE`/`HOST-PCM-WAIT`は実APIを呼ぶwrapperへ接続し、引数・戻り値・元の`THROW`処理を維持する。書込みframe数、0書込み、部分書込み、wait、timeout、iorを記録する。
- `HOST-PACE`の本来のdeadline差を読む位置に観測を追加し、正/負/0、sleep要求msを記録する。元の`MS`や遅延時の分岐は維持し、rateやframe skipを変更しない。
- frameの最後と`HOST-CLOSE`直前で`PCM-QUEUED`/`PCM-UNDERRUNS`を照会する。frame中は配列へ保存し、stdoutへの一括出力はセッション終了後とする。

core/draw/send/paceは互いに分けた時間だが、PCM APIのwrite/wait時間はsendの内数であり二重加算しない。loop wall timeは`HOST-OPEN`後から最後のframe記録までで、Sigma起動・ROMロード・音声openは除く。process wall timeにはそれらとcleanupを含む。

計測のタイマー、API照会、配列保存による負荷はある。controlは音声あり3.541秒、mute3.424秒（process全体）、計測版の中央値はそれぞれ3.583秒、3.395秒だった。単一controlと実行間の揺らぎがあるため、正確な計測overheadをこの差から差し引かない。`tools/benchmark.py`の描画・音声を省略する純コア切り分けとも条件が異なる。

## 基準結果

各セルは3回の中央値。時間の最小単位は`UTIME`のmicrosecondだが、その桁数の精度を保証するものではない。

| 指標 | 音声あり | `--mute` |
| --- | ---: | ---: |
| 60frame loop wall time | 3.3911秒 | 3.3866秒 |
| 実行速度 | 17.69 fps | 17.72 fps |
| frame時間中央値 | 56.10 ms | 56.10 ms |
| frame時間95 percentile | 57.80 ms | 57.77 ms |
| 最終deadlineからの遅延 | 2392.0 ms | 2387.5 ms |
| core累積 | 3375.595 ms | 3371.142 ms |
| HOST-DRAW累積 | 15.072 ms | 15.200 ms |
| SEND-SOUND累積 | 0.258 ms | 0.015 ms |
| HOST-PACE累積 | 0.038 ms | 0.044 ms |

全runで21,457,806 master clocks（約0.999094秒相当）と47,956 stereo sample framesを生成し、frame数と生成量は一致した。音声の有無でコアの演算内容や時間基準は変えていない。

- 音声あり全3回: write 60回、47,956frames全数受理、0書込み/部分書込み/iorはすべて0。write API累積の中央値は0.183 ms。
- PCM-WAITは全runで0回。バッファが満杯で送出が止まる状況ではなかった。
- 音声ありのframe末queue観測は799〜800frames、最後は799frames。これは送出直後の点観測で、frame間にqueueが空にならないことを意味しない。
- engine underrun counterは音声あり全3回で59 episode。muteではPCM handleを開かないため同counterは未測定であり、report中の0は音切れなしという判定ではない。
- HOST-PACEは全6runで負のdeadline差が60回、正/0は0回、sleep要求は0 ms。遅延をsleepで作っている状況ではない。
- 全6runでAPI照会エラー0、frame数60、計測後のデータスタック深さ0。音声/無音のcontrolも正常終了。

この条件では通常デモのコア実行がloop wall timeの約99.5%を占める。音声を無効にしても約17.7 fpsのままであり、PCMの空き待ちや表示転送より先にコア側を改善する根拠となる。約1秒分の音声を約3.4秒かけて生成しているため、8192frameの入力容量を大きくするだけで継続的な生成不足を解決することはできない。改善後は同じROM・ソース識別・計測条件で再測定し、engine episodeの減少と実時間速度を確認する。

## 改善後の600frame継続測定

2026-12-13 21:34 JST開始。タスク #1941 として、統合した性能改善後の固定コピー `build/perf-after/source` を測定した。基準版と同じLinux / Sigmaバイナリ / ROM / private Xvfb / 計測ツールを使い、CPUを使う他の性能測定を重ねず、音声あり3回、control1回、mute3回、control1回を順番に実行した。

```sh
python3 tools/playback_probe.py --source build/perf-after/source \
  --frames 600 --runs 3 --output build/playback-after-long
python3 tools/playback_probe.py --source build/perf-after/source \
  --frames 60 --runs 3 --output build/playback-after-short
```

600frameの測定終了後、21:38 JSTから60frameも同じ固定コピーで直列に測定した。結果は各出力先の `report.json` とrun別ログにある。両測定の全ソースSHA-256は一致し、元の `build/perf-after/report.json` に記録されたエミュレーターのソースSHA-256とも一致した。SigmaバイナリとROMのSHA-256は上記の基準測定と同じ。

今回の主要なソース識別子:

- `system.fs`: `8dd3fd57ce89c91612edd1d7c5db9277c6f4957d963056b1eb86b93d20fb9be0`
- `video.fs`: `6d74b460843878e17cf0d12420443da9d26700d7a1383cd2749fc9c0589e1a52`
- `psg.fs`: `57a3e713973afa63a54fb9013bcc1ebac56fcd9ac6ae9124c976c0ae5a53582c`
- `vram.fs`: `040d7a5b8cce1ea59adac04182ff53d1df06d259c5d02bd9b9f32f7c032fb2d3`
- `play.fs`: `d4f91fc6642080c435d2a14d89726567157e84e8f50b08251ac8967211c0b8b4`

性能改善に加え、基準採取時から音声cleanupの修正も入っている。基準も今回も複数変更を含む作業ツリーの固定コピーであり、単一コミットや単一最適化だけの効果とは扱わない。

### 長時間実行の結果

各セルは3回の中央値。fpsはwindowありの計測loopであり、描画を省略したコア単体のbenchmarkとは条件が異なる。

| 指標 | 音声あり | `--mute` |
| --- | ---: | ---: |
| 600frame loop wall time | 31.137932秒 | 31.224217秒 |
| 実行速度 | 19.269 fps | 19.216 fps |
| frame時間中央値 | 51.596 ms | 51.724 ms |
| frame時間95 percentile | 53.787 ms | 53.412 ms |
| 最終deadlineからの遅延 | 21146.996 ms | 21233.282 ms |
| core累積 | 31000.986 ms | 31090.823 ms |
| HOST-DRAW累積 | 130.948 ms | 130.537 ms |
| SEND-SOUND累積 | 2.420 ms | 0.164 ms |
| HOST-PACE累積 | 0.405 ms | 0.449 ms |

全6runで214,578,006 master clocks（9.990934881秒相当）と479,564 stereo sample framesを生成し、600frameまで正常終了した。約9.991秒分の生成に約31.1秒かかるため、実時間速度には達していない。coreはloop wall timeの約99.6%を占め、muteでも速度はほぼ同じだった。

- 音声あり全3回: write600回、479,564framesすべて受理。0書込み・部分書込み・write ior・PCM-WAIT・API照会エラーはすべて0。write API累積時間の中央値は1.629 ms。
- 音声あり全3回でengine underrunは599 episodes。基準の60frame / 59 episodesから、空バッファの継続的な発生は改善していない。異なる総frame数のcounterをそのまま増悪の比率に使わない。
- frame末のqueue観測は0〜800frames、最後は799frames。run 1 / 2 / 3で0を観測した点はそれぞれ3 / 6 / 5回あり、途中には548 / 615 / 643framesの観測もあった。consumerは非同期であり、送出直後の点観測だけからframe間の空バッファを数えない。
- 音声あり全3回でPCM handleを観測し、`SND-DEVICE=-1`。muteのPCM関連0は未測定を表す。
- 全6runでdeadline差は600回すべて負、正/0はなく、sleep要求は0 ms。frame数・sample数・stack深さ0も一致した。

非計測controlのprocess wall timeは音声31.529秒、mute30.795秒。計測版のprocess wall中央値は音声31.313秒、mute31.234秒だった。controlは各1回で実行間の揺らぎを含むため、差を計測overheadとして補正しない。長時間測定のload average（1 / 5 / 15分）は開始時0.657 / 0.484 / 0.303、終了時1.067 / 0.871 / 0.518だった。

### 同じ60frame条件での基準比較

600frameと基準60frameでは実行時間とframe分布が異なるため、比較用の60frameを別に測った。次の中央値は同じROM・frame数・Sigmaバイナリ・window/PCM計測経路によるもの。ただし測定時刻とhost負荷は同一ではなく、before/afterを交互には測っていない。

| 指標 | 基準60frame 音声 | 改善後60frame 音声 | 基準60frame mute | 改善後60frame mute |
| --- | ---: | ---: | ---: | ---: |
| loop wall time | 3.391123秒 | 3.113854秒 | 3.386553秒 | 3.114494秒 |
| fps | 17.693 | 19.269 | 17.717 | 19.265 |
| frame時間95 percentile | 57.798 ms | 54.324 ms | 57.770 ms | 52.713 ms |
| 最終deadlineからの遅延 | 2392.029 ms | 2114.759 ms | 2387.459 ms | 2115.400 ms |

同じ60frame条件ではfpsが音声約8.9%、mute約8.7%向上し、loop wall timeはそれぞれ約8.2%、約8.0%短縮した。改善後の60frameと600frameは約19.2fpsで近く、600frameまで延ばしても実時間速度の不足が解消する結果にはならなかった。

改善後60frameも全6runで21,457,806 master clocksと47,956 stereo sample framesを生成し、基準60frameと生成量が一致した。音声ありは全3回で59 engine episodes、write60回、全frames受理、PCM-WAIT / iorは0。全runでsleep要求0、stack深さ0、各controlも正常終了した。

この再測定もSigma engineのqueueとempty episodeを観測したもので、物理deviceのxrun、聴感、録音による音切れやend-to-end latencyは未測定。長時間の正常終了とPCM API成功を、実時間音声再生や物理出力の合格へ読み替えない。
