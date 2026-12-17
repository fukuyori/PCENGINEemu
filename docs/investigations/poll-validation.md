# VDC status poll合成の独立比較（#2166）

> 現在の扱い: 本文の既定OFF・初回不採用は当時の記録。後に一時busy後のretry方式と位置判定整理が採用され、現行はPOLL-ENGINE=0/POLL-RETRY=1である。[retryの採用](forth-optimization.md)、[位置判定整理](steady-71c73d6.md)、[現行候補一覧](emulator-optimization-inventory.md)を参照。

2026-12-14。#2165の固定実装と旧scalarを比較し、165比較・773snapshotで一致した。比較対象は106個のscalar、ハーネスが保存するRAM/テストROM/VRAM/SATB/描画・キャッシュ等の全配列、callback状態、出力PCM全6,519,928 bytesである。性能や聴感の評価ではない。

## 固定した対象と再現

- 旧scalar：`081f4ae5eab91c4723f08cba858d837acb776099`。各caseでFRAME-ENGINE=1、WAIT/POLLが存在する場合はOFF。
- 候補：`build/poll-implementation/emu/pce`へコピーした#2165。`wait.fs` SHA-256は `4eed00479b4411d1a547e3a435dd1c039fcb722e4d2f89fd93190641cc7866e8`。
- Sigma：`/home/fuk/bin/sigma` 0.15.2。sourceごとのSHA、ROM SHA、比較scalar/配列の名前とサイズ、PCM SHAは各report.jsonに記録。
- #2129 sprite除外guardとその後の描画既定値変更より前の固定copyを使用。以後のworkspace変更をこの165比較へ含めない。

```sh
python3 tests/wait-loops.py --candidate build/poll-implementation \
  --poll-engine auto --require-poll-acceleration --require-acceleration \
  --output build/poll-equivalence
python3 tests/wait-loops.py --candidate build/poll-implementation \
  --poll-engine force --wait-engine force --mode scalar \
  --case poll-quiet-fast --case poll-prefix-and --case poll-pcm-throw \
  --output build/poll-scalar-priority
python3 tests/wait-loops.py --candidate build/poll-implementation \
  --poll-engine auto --require-poll-acceleration \
  --case poll-vblank-unmasked --case poll-sample-boundary-5 \
  --case poll-sample-boundary-6 --case poll-sample-boundary-8 \
  --case poll-sample-boundary-12 --output build/poll-boundary-equivalence
```

第一実行は既存BRA回帰を含む76case×AUTO/BATCHの152比較、第二はFRAME1優先3比較、第三は追加端点5case×2modeの10比較である。後で追加した端点caseも含めて第一コマンドを再実行すると比較数は増える。各reportのsource指紋が実際の測定対象であり、現在HEADを過去の固定対象と同一視しない。

## 対象と実進入

SR ACK、latched status、busy要求、VBlankおよびtimerのmasked/unmasked IRQ、FAST/slow、prefix0/3/5、ページ境界・16bit PC wrapを比較した。RAMや不適格read pointer、status側mapping、変更したOPS/TIMES、foreign IO/BLOCK、FT/TRANSFER初期状態、BNE除外、RAM副作用loop、public STEP/zero tickも含む。

callbackではstatus/コード/別loop PC/MPR/OPS/TIMES/read pointer/FT/hook変更、RESET、nested RUN-FRAME、public STEP、PCM THROWと再bind後THROWを比較した。hook identity、例外コード、callbackのPC/A/P/TRANSFER/OPCODE/FAST/STEP_START/CLOCKEDとMASTER/LINE/CPU_ACTIVEも保存する。

| AUTOのfixture | POLL bulk回数 | 合成周回数 |
| --- | ---: | ---: |
| quiet fast | 3,823 | 35,408 |
| quiet slow | 2,562 | 5,361 |
| prefix ANDから継続 | 3,822 | 35,408 |
| prefix BEQから継続 | 3,823 | 35,412 |
| PCM THROW | 1 | 12 |
| hook再bind後THROW | 1 | 12 |

PCM例外caseも実際のpoll加速へ入ってから境界を通っている。FRAME1/2では、比較した全reportでPOLL entryが0。FRAME1とWAIT2/POLL2の組合せでも、BRA/POLL entryがともに0だった。

prefix ANDでA=255ならAND #$20は非zeroとなりloopから退出する。このcaseは非加速fallthroughとして分離し、A=0の継続caseだけに実bulkを要求した。fixtureの誤った加速要求を修正したもので、coreの状態不一致は発生していない。

## 単命令の観測端点

sample callbackが各端点に到達するようPCMを事前に満たした。事前の65,536 bytesはハーネスが与えたゼロであり、全てをエミュレーター生成PCMとは呼ばない。

| 最初のcallback位置 | MASTER | CYCLES | CPU_ACTIVE | OPCODE | CLOCKED |
| --- | ---: | ---: | ---: | --- | ---: |
| LDA同期5d | 15 | 5 | -1 | AD | 5 |
| 固定wait後6d | 18 | 6 | -1 | AD | 6 |
| AND末8d | 24 | 8 | 0 | 29 | 0 |
| BEQ末12d | 36 | 12 | 0 | F0 | 0 |

これらのcallback状態、hook identityとその後の状態/PCMは旧scalarと一致した。bulkは厳密に次期限の手前だけを進め、期限一致の命令を旧経路へ返す契約を確認した。

## 結果の範囲

結果は自作fixtureのデジタル状態同値性であり、速度採用は#2167で別判定する。テストROMはハーネスで生成し、第三者ROMを必要としない。追加のCLIはテスト用の `--poll-engine`、`--require-poll-acceleration` と `--mode scalar` であり、エミュレーター製品CLIへ設定を足したものではない。POLLは本検証時点で既定OFFを維持している。

## 通常ROMの性能と採否（#2167）

固定した同一source（623924eのcore）のPOLLのみOFF/ONを比較した。RENDER-FAST1、BRA AUTO、ST0は共通。通常Sigma、600 frames×交互3run、core内UTIMEで起動/出力を除いた。全runでCPU/master/sample/stack終状態が一致。測定中は他の重いCPU作業を止めた。

| ROM | OFF fps | ON fps | OFF秒の範囲 | ON秒の範囲 |
| --- | ---: | ---: | ---: | ---: |
| demo | 19.134 | 19.079 | 31.195–31.451 | 31.146–31.748 |
| six-waves | 57.704 | 58.339 | 10.260–10.574 | 10.274–10.421 |
| freem-pong | 24.454 | 24.652 | 24.138–24.553 | 24.291–24.470 |
| CPU_Test_10 | 23.391 | 23.506 | 25.487–25.743 | 25.505–25.586 |

結果は`build/poll-performance.json`。追加ROMは`extra-0`として記録し、元file名とSHA-256も保存している。CPU_Testは互換性の対照であり、ROM自身の全診断が合格したという意味ではない。

全ROMで測定範囲が重なり、通常実行を速めたという根拠を得られなかった。機能fixtureで実加速と同値性は確認できたが、これだけを採用効果とは扱わず、既定POLL-ENGINE1（OFF）を維持する。BRA AUTOの採用は維持する。nativeや一般CPU高速化、最終の実時間性能の判定は別の登録済みtaskで行う。

同じ固定sourceで各ROMを60 frames走らせた追加診断では、POLLのentries/bulks/iterationsはすべて0だった（`build/poll-coverage/report.json`）。この範囲では加速本体に入っておらず、上の小さな速度差をpollの効果とは呼ばない。認識はRUN-FRAME入口の限定pattern/guardだけであり、通常STEPへの常時探索は追加していない。600frame測定全体のcounterを採取した結果ではないため、60frameの診断範囲と区別する。
