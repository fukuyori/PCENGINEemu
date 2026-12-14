# CPU・I/O・描画・PSGの残負荷

2026-12-14、固定基準 `d82d3305e5a5a9c56e02b812a0691588a678213c`。通常buildのheadless coreを3ROMで測定した。fullの60frame中央値はdemo **19.93fps**、six-waves **38.05fps**、freemPong **25.66fps**。描画と音声を省いた診断でも32.55 / 60.18 / 44.22fpsであり、通常の映像・音声付き実時間速度へ到達した結果ではない。

## 固定条件と対象

[tools/performance_baseline.py](../../tools/performance_baseline.py)が指定revisionのcoreと既存benchmark / ROM生成器を `build/performance-baseline/source` に固定した。計測中の別作業による本体変更は含まない。実行は直列、normal Sigmaで`--profile`を付けない時間測定と、別の短いprofile / loop観測に分けた。

- Linux x86_64、Sigma 0.15.2。binary SHA-256: `7c60d811d1fb7eb5de04801ec93ebe2c81f2eb3b4f7f07d66eb97b43a75c59ad`。
- 計測器SHA-256: `1c1630e38444d5ec616fb44b890c31ccfa161221f9dc31a4bf474b74cd4f745b`。
- 各条件60frame×3回。steadyは先に10frameを実行してから次の60frame×3回を計測。
- FRAME-ENGINEは既定AUTO。warmup / probe / 再probe等の選択費用も対象区間に入れば含む。force scalarの意味oracleとは分ける。
- ウィンドウ、host PCM、OS音声、入力操作、WAV / PPM保存は使わない。core内のPSGと描画はfullで有効。
- ROMロード、RESET、Forth compile、Sigma起動時間はUTIME区間外。coldの60frameには**エミュレートされたROM初期化**を含む。OSプロセスのstartup時間は測っていない。
- steadyの終端frame / sampleカウンターはwarmup10frameも含む。表のwall timeだけが後半60frameの時間であり、終端カウンターをその60frameの生成差分と読み替えない。
- freemPongはcontroller入力なし。操作後のゲームplay scenarioの性能とは区別する。

結果JSON、全runの生成driver・stdout・stderr・成功exit、profile、生のPC / opcode観測は `build/performance-baseline/` に保存した。全sourceとROMのSHAはJSONにも記録する。build成果物はGit対象外。

| ROM | bytes | SHA-256 |
| --- | ---: | --- |
| demo | 8192 | `519b3f30c13ec23acc30a263e6170fdb936116fb0d64e22b4587e1d873bb1bbe` |
| six-waves | 8192 | `5061c028c5dcd9a1637cbfb08594f2edbe668eb26e4bdaf12f3bbc317915f17c` |
| freemPong | 32768 | `ee6d33951770a79eb042e7039e11cadf1bff5c0f1a2b58403a466baea65b89d3` |

## 通常buildの時間

単位は秒、各3回の生値と中央値。UTIMEの桁数が測定精度を保証するわけではない。

| ROM / 条件 | run 1 / 2 / 3 | 中央値 | fps |
| --- | --- | ---: | ---: |
| demo full | 3.009308 / 3.023140 / 3.010229 | 3.010229 | 19.932 |
| demo no-audio | 2.546472 / 2.545959 / 2.548528 | 2.546472 | 23.562 |
| demo no-render | 2.251519 / 2.279562 / 2.268215 | 2.268215 | 26.453 |
| demo cpu-devices | 1.843253 / 1.881037 / 1.838101 | 1.843253 | 32.551 |
| demo steady full | 3.182834 / 3.022248 / 3.000662 | 3.022248 | 19.853 |
| six-waves full | 1.576820 / 1.601152 / 1.575766 | 1.576820 | 38.051 |
| six-waves no-audio | 1.100203 / 1.103786 / 1.104132 | 1.103786 | 54.358 |
| six-waves no-render | 1.413744 / 1.471782 / 1.428128 | 1.428128 | 42.013 |
| six-waves cpu-devices | 0.997043 / 1.008118 / 0.981374 | 0.997043 | 60.178 |
| six-waves steady full | 1.601504 / 1.597079 / 1.562004 | 1.597079 | 37.569 |
| freemPong full | 2.333768 / 2.381942 / 2.338148 | 2.338148 | 25.661 |
| freemPong no-audio | 2.096880 / 2.096029 / 2.091853 | 2.096029 | 28.626 |
| freemPong no-render | 1.600490 / 1.583548 / 1.601428 | 1.600490 | 37.489 |
| freemPong cpu-devices | 1.361395 / 1.340936 / 1.356982 | 1.356982 | 44.216 |
| freemPong steady full | 2.327552 / 2.337947 / 2.328478 | 2.328478 | 25.768 |

no-audioはAUDIO-TICKを診断用copyから省く条件で、CLIの`--mute`とは違う。no-renderはRENDER-LINEを省き、cpu-devicesはその両方を省く。timer / DMA / VRAM / line進行は残る。描画を省くとcollision / overflowも省かれるため、各差を独立費用として加算しない。

全条件でframe / MASTER / CYCLES / PC / A / X / Y / SP / Pの終端9値はfullと一致し、各3回の状態も決定的、stackは0だった。音声を残すcold fullはdemo / six-wavesで47,956、Pongで48,139 stereo sample frames。no-audioのsample数0は音声処理を省いた結果であり、音切れなしの意味ではない。

window / host audioの最新速度、queue、underrun、pacingは本計測の対象外。[再生測定](playback-timing.md)の以前の値と、このrevisionのcore値を混同しない。[oracle条件](performance-oracle.md)で通常経路の後続比較を別に定義している。

## 5frame profileの呼出し密度

RESET起点の5frameで、ROM初期化とAUTO warmupを含む。profileはinlineを無効にするため、以下は演算数・呼出し数の観測で、通常buildのwall time割合ではない。SELFはword自身、TOTALは子を含むのでTOTALを合計しない。

| word | demo calls | six-waves calls | Pong calls |
| --- | ---: | ---: | ---: |
| STEP | 141623 | 149065 | 134782 |
| MACHINE-STEP-BODY | 141432 | 59658 | 41739 |
| BATCH-MACHINE-STEP-BODY | 191 | 89407 | 93048 |
| FETCH | 330433 | 298365 | 258410 |
| BUS@ | 381368 | 298367 | 320477 |
| BANK | 385232 | 298606 | 370537 |
| IRQ-VECTOR | 141623 | 149065 | 134787 |
| MACHINE-IO@ | 47095 | 0 | 55 |
| MACHINE-IO! | 3923 | 257 | 5874 |
| SYNC-CPU | 101967 | 279 | 11710 |
| DEVICE-TICK | 250434 | 67306 | 82720 |
| AUDIO-TICK | 250434 | 70312 | 85752 |
| RENDER-LINE | 1200 | 1200 | 1214 |
| DRAW-SPRITE | 73856 | 0 | 63360 |

全体演算数はdemo 99,751,114、six-waves 53,618,612、Pong 78,616,907。demoのSELF上位はRENDER-LINE 10,536,788、DRAW-BG 7,026,198、DEVICE-TICK 6,824,253、AUDIO-TICK 6,495,974。six-wavesはSTEP 4,621,015、BUS@ 4,475,505、新step 3,844,501、FETCH 3,282,015。PongはRENDER-LINE 9,465,115、DRAW-BG 5,744,952、BUS@ 4,806,990、STEP 4,178,242。

5frame中の最初の2frameはscalar warmupである。six-wavesのprofileに旧stepも残ることを、steadyで旧loopが続く証拠にしない。PongではIRQ5回があるため、step-body合計とSTEPの差5も正常である。

## 待機loopの定義と観測率

別driverが命令前後を観測する。code bytesはMPR / READ-BANKSからROM・RAM・open busを直接読み、IO@を追加呼出ししない。認識するのは `BRA -2` のself loopと、VDC statusへmappedされた`LDA abs / AND #mask / BEQまたはBNE -7`の3命令列だけ。後者は列の最終fall-throughも所属命令へ含め、実際に戻ったbranch数は別に記録する。

率の分母はSTEPで実行した命令数、またはその前後のCYCLES差の合計。IRQ entryは含まず、fixed video penaltyは含み、master単位の追加VRAM waitはCPU cyclesに加算されない。**認識率はwall time比でも、安全に省略できる比率でもない。** 一般のbackward branchは仕事をするloopも含み、selfでPCが等しいbranchは別集計である。

| ROM / 区間 | 命令数 | BRA self命令率 | 認識VDC poll命令率 | 両signatureのCPU cycle率 |
| --- | ---: | ---: | ---: | ---: |
| demo cold 5 | 141623 | 0% | 99.730% | 95.275% |
| demo warmup10後5 | 149007 | 0% | 99.906% | 99.900% |
| six-waves cold 5 | 149065 | 99.661% | 0% | 99.699% |
| six-waves warmup10後5 | 149012 | 100% | 0% | 100% |
| Pong cold 5 | 134782 | 0% | 0% | 0% |
| Pong warmup10後5 | 155077 | 0% | 0% | 0% |

demoのsteady上位PCは`$E0CF/$E0D2/$E0D4`で各約49,622回、VDC pollの戻りbranch49,617回。six-wavesは`$E4DD`のBRA selfが149,012回だった。いずれもIRQやperipheral eventを消してよいという根拠にはならない。特にVDC status読出しにはACK副作用がある。

Pongの0%は待機がないという意味ではない。上位`$E0CB/$E0CE/$E0D0`はRAMのVBlank flagを待つ列で、`$E269/$E26B/$E274/$E276`はrandNumの処理だった。固定ROM bytesとローカルsourceのwaitVBlank / randNumを照合し、seedをRAM `$2041`へ書くことを確認した。単純な副作用なし待機としてこの列をskipすると乱数状態が変わる。待機名だけで一括加速を適用しない。

観測版とcontrolのCPU終端・MASTER・sample数・stackがcold / steadyの両方で一致した。trace追加によるwall timeは性能値に使っていない。

## 再現と記録上の注意

```sh
python3 tools/performance_baseline.py --revision d82d330 \
  --pong build/homebrew-research/freem_pong/bin/freempong.pce \
  --output build/performance-baseline-new
```

Pongの権利・入手は[homebrew調査](homebrew.md)を参照し、ROMをGitへ追加しない。通常測定・steadyを3ROMで先に完了してからprofile / 観測を行う。診断は各driver30秒上限。計測全体は13:53頃〜14:00:44 JST、他の重いCPU試験と枠を分けた。

最初の観測generatorでzero warmupにDOを使い診断がwrap実行したため、自分の該当PIDだけ停止し、その観測結果を破棄した。全可変warmupを?DOへ修正後、固定source・生成driver・成功exitが一致する正常runだけ13件を保持して再開した。最終JSONは修正後の計測器hash、各driver hash、再利用flagを記録し、完了時に固定source不変を確認した。診断driverの実行時間やハング中の時間は通常速度へ混ぜていない。

JSONのload average開始0.559 / 0.771 / 0.530と終了1.104 / 0.896 / 0.593は再開時と終了時の1 / 5 / 15分値。保持した再開前runのload開始値は記録していない。生値を残し、時間差の小さい値を確実な改善と扱わない。

## 後続の採用基準への引継ぎ

- BRA selfはsix-wavesのsteady全命令を占め、最初の限定的な待機加速を評価できる入力になる。CPU命令を減らしてもPSG / line / IRQ等の進行は残す。
- VDC pollはdemoの主要入力になるが、status ACKとCPU最終状態を保持するguard設計が先になる。命令率99.9%をそのまま速度向上率へ変換しない。
- Pongは副作用を持つ待機のfallbackを確認する入力として残す。今回の2signatureに該当しないことを「待機なし」や「加速対象」に読み替えない。
- 各案はこの固定基準との全状態oracleを先に通し、通常buildのfull / steadyと通常window / audioを別々に判定する。診断条件だけの60fpsをP14の実時間達成として数えない。

## 全source SHA-256

| 固定file | SHA-256 |
| --- | --- |
| bus.fs | `cc75d9075aa3dd850e31de82fb87eded91212bb5bf00ce03b32689892c6d09bb` |
| cpu.fs | `3245b7d0e6b983744a2d615ebb447f6d9b8e04f79dfa3592d280b1112c5485bc` |
| frame.fs | `857e6435040cc1bb1c2a2f9fd953c8b6b80cf778b51da9087d369a0369103f06` |
| opcodes.fs | `018d337166d36a6eb0770081d41fb4bcc9c6f8e7bbe8f40ff4be121354600731` |
| pce.fs | `9c7495d4360e8dceff685ec0ddc52c856c2e7780f683a4193f76ea6c3ffa59f8` |
| peripheral-body.fs | `9b9139e80ad297f7148d26491ed7d1f57ab11f97562dbd0b10f0f041259a39f7` |
| play.fs | `d4f91fc6642080c435d2a14d89726567157e84e8f50b08251ac8967211c0b8b4` |
| psg.fs | `b32e5cc4a1c848842f013304265488b1ba44bdb609cb69327c5628dceeeb871f` |
| sprite-descriptor.fs | `cfe2522ada4ff3590c794aefd10dd2f84f062a1d45961f8b25879033608f487f` |
| system.fs | `8b0d1daeb0879aa43b5bb6106a276a8bd1c259e5f736cf25ab9b966dd3dc15d7` |
| video.fs | `e038c9df41b0f3ce2ec74ef226a4867098885bd2e99e66fca3201c9b3bef70f7` |
| vram.fs | `511df6a48004a7e070b8676663709bb11531ff6fb1dd00cf8be17cdaf2cafdc0` |
| tools/audio_demo.py | `73cc212683efac52e94cad3a47c17cbe6e9e2bbeeb300cce4bdc69503f6beba4` |
| tools/benchmark.py | `ba0695a2cb1de5559f64193ad4da797e9b335fb36691c029e0bb1e911b05bcb9` |
| tools/demo.py | `f3a93bb22eb151b002b95cc68a950ba46cae45abc3aaaa24d9479273240f1863` |
