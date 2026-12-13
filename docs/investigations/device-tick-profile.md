# DEVICE-TICKの呼出し分布とzero tickの観測

調査日: 2026-12-13。タスク [P] #2076（親 #2068）。開始22:02 JST、終了予定22:20 JST。対象は固定commit `78596fd`のソース。今回の成果は呼出し・状態の観測であり、通常実行の速度向上や待機集約の正しさを示す性能測定ではない。

**通常ROMの観測ではzero tick前後の変化は検出されなかったが、公開の`DEVICE-TICK`からzeroを無条件に除くことは同値でない。** libraryでタイミング値を変更した後のscroll捕捉と、分周変更後のDMA残時間処理で副作用を再現した。通常CPU I/O経路で同じ条件が到達するかは別問題として扱う。

## 再現方法と観測による影響の検査

```sh
python3 tools/device_probe.py --revision 78596fd --frames 5 --include-dda
# 計数、状態、原本source hash、Sigma binary hash、全artifact hash:
# build/device-probe/report.json
```

`tools/device_probe.py`はgitから固定版を読み、`build/device-probe/control/`と`probe/`へコピーする。本体の作業ツリーは変更しない。ROMも同じ固定版の`tools/demo.py` / `audio_demo.py`から生成する。既定は10フレーム、今回の観測は各5フレーム。`--include-dda`はtimer有効時の補助観測を追加する。

計測copyだけで`DEVICE-TICK`を元関数とwrapperへ分け、他のcallerがwrapperを参照する位置へ挿入した。tick値・CPU active・zero時の状態を記録する。通常経路のzeroでは53個のscalarを前後で比較し、変化があれば先頭4件まで記録する。観測対象には次が含まれる。

- master/CPU cycles、CPU active、PC/A/X/Y/SP/P、frame/scanline/LINE-CLOCK。
- scroll mask、X/Y、BYR pending、表示許可、HSR、dot分周、有効MWR。
- CPU VRAM read/write pending・初期遅延、read buffer、アドレス、VRAM open bus、追加wait累計。
- VRAM/SATB DMAのrunning・蓄積clock・進行位置、転送先/source/LENR、status/IRQ。
- timer on/clock/value/IRQ、次の分周期限、audio sample clock/count、PSG pending/remainder、PCM量。

観測自身がレジスタ読出しACKや`VR@`等の副作用を起こさないよう、scalarと配列を直接読む。PCMは内部バッファを明示的に消費して全量保存する。同じROMを非計測controlでも実行し、最終scalar状態と、**全PCM、最終PPM、全RAM、VRAM、SATB**のSHA-256が一致することをツールが確認する。全3 ROM・構成例4件で一致した。

これにより計測copyでの観測結果がcontrolと食い違わないことを確認したが、53個のscalar以外も含む全到達状態の形式的な同値証明ではない。wrapperの負荷を含むwall timeは比較・報告しない。

## 5フレームの呼出し数

| ROM | 総call | zero call | zero率 | zeroでCPU-active | zeroでCPU-inactive | zero前後のscalar変化 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 通常demo | 250,434 | 51,023 | 20.3738% | 3,776 | 47,247 | 0 |
| six-waves | 149,344 | 257 | 0.1721% | 0 | 257 | 0 |
| timer-dda（補助） | 150,078 | 1,192 | 0.7943% | 0 | 1,192 | 0 |

同じzero割合を全ソフトへ当てはめない。通常demoは映像I/Oと転送を含み、six-wavesは発音設定後のループが中心、timer-ddaはtimer IRQでDAC値を更新する。inactiveだけから呼出しの全由来を断定せず、CPU steppingのprivate tailを扱う設計とは別に確認する。

| 入力master ticks | 通常demo calls | six-waves calls | timer-dda calls |
| --- | ---: | ---: | ---: |
| 0 | 51,023 | 257 | 1,192 |
| 3 | 54,012 | 22 | 22 |
| 6 | 47,196 | 243 | 2,342 |
| 9 | 0 | 0 | 581 |
| 12 | 47,219 | 148,578 | 143,019 |
| 15 | 47,195 | 241 | 1,757 |
| 18 | 3,781 | 0 | 0 |
| 21 | 0 | 0 | 581 |
| 24 | 2 | 2 | 583 |
| 27 | 1 | 1 | 1 |
| 51 | 5 | 0 | 0 |

通常demoのtick合計は1,788,153、他2 ROMは1,788,150で、それぞれ最終master値と一致する。呼出し数はCPU命令数やwall timeそのものではない。

## zero時の状態と次期限

- 通常demoのscroll maskは0が2,101回、Yのみ捕捉済みの1が326回、両捕捉済みの3が48,596回。maskが3でないだけで副作用があったわけではなく、観測時は現在の閾値へまだ達していない。新しいHSR等を書いた後にもこの条件が維持されるとは一般化しない。
- 通常demoのzeroではCPU write pendingが1,851回、SATB runningが534回あった。read pendingとVRAM DMA runningは0。これらのフラグだけを「zeroは常に仕事をする/しない」の判定には使わない。
- zero時の通常demoのLINE-CLOCKは0〜1,362、six-wavesは12〜1,356。audioの次sampleまでの整数期限は通常demoとtimer-ddaで1〜448 master clocks、six-wavesで1〜447。期限ちょうどやその直前を一律の大きいchunkへ丸める根拠にはならない。
- 通常demo/six-wavesではzero時のtimerはすべてOFFで、分周残量の見掛けは3,072。OFFのtimerを有効な割込み期限として数えない。
- timer-ddaではzero時にtimer ONが1,163回、OFFが29回。ON/OFFを合わせた残量は2,961〜3,072で、未処理の期限到達状態はなかった。これも他ROMの任意のtimer位相を覆う試験ではない。
- 3 ROMともzero入口でscroll捕捉時刻・timer分周・audio sampleの期限到達を検出しなかった。PSG pendingは0〜447だった。詳細なphase別頻度と期限分布はJSONに保存する。

最終control/probeの主要状態は次の通りで、CPU/周辺の順序が計測で変わっていないことを確認した。

| ROM | CPU cycles | master clocks | samples | line phase | CPU wait ticks |
| --- | ---: | ---: | ---: | ---: | ---: |
| 通常demo | 592,970 | 1,788,153 | 3,996 | 3 | 9,189 |
| six-waves | 596,032 | 1,788,150 | 3,996 | 0 | 0 |
| timer-dda | 596,032 | 1,788,150 | 3,996 | 0 | 0 |

## zeroでも処理が起きる構成例

通常ROMとは別の固定copyで、明示したlibrary操作を実行した。各例もcontrol/probeの最終状態・出力が一致し、観測が処理を作り出していないことを確認した。通常のCPU I/O callerでこの状態へ到達したとする結果ではない。

### HSR変更後のscroll捕捉

```forth
10 0 VDC! 2 2 VDC! 8 3 VDC!  \ HSR=$0802、捕捉位置は248/256
100 DEVICE-TICK
2 3 VDC!                     \ HSR=$0202、同じphase100で新位置は56/64
0 DEVICE-TICK
```

`SCROLL-LATCHED`が0→3、`BG-Y`が0→1となった。master、LINE-CLOCK、sample countを増やさなくても`SCROLL-THROUGH`が新しい閾値で捕捉する。`REG!`を直接変えた例だけでなく、CPU時間を自動で加算しないlibraryのVDCポート呼出しで再現した。通常CPUの`MACHINE-IO!`では書込後の固定映像waitが先に進むため、同じ副作用がその後のzeroまで残ることは未確認。

### 分周変更後のVRAM/SATB残時間

BURSTを明示し、VRAM DMAに7 clocks、またはSATBに15 clocksを貯め、VCEを/4から/2へ直接変更して`0 DEVICE-TICK`を呼んだ。

| 例 | zero直前 | zero直後 | その他の観測 |
| --- | --- | --- | --- |
| VRAM DMA | clock=7、read前 | clock=3、write待ち | source `$1234`をbufferへ読込み、open busも更新 |
| SATB DMA | clock=15、offset=0 | clock=7、offset=1 | source `$BEEF`をSATBへ転送し、open busも更新 |

時間を新たに足さなくても、残clockが新しい短い周期以上なのでworkerが進む。これらは[メーカー資料の分周変更注意](video-accuracy.md)に当たる操作であり、正規の実機仕様として推奨・保証する例ではない。しかし、現在のモデルが定義する動作を維持する場合、グローバルなzero早期returnはこの観測と同値にならない。通常CPUのVCE書込後の固定waitが先に処理する場合と区別する。

比較用の変更なし例`100 DEVICE-TICK 0 DEVICE-TICK`では前後のscalar変化はなかった。変わる/変わらない双方を観測し、zero値だけで一律に結論を出していない。

## 待機集約の設計へ渡す条件

[待機集約の設計](event-batching.md)の担当へ、通常呼出し分布と上記の構成例を共有した。初版では全zeroをscalarの既存経路へ残し、適切に条件を限定したprivate frame tailの正のtickだけをまとめる判断と整合する。

今後の同値性検証では、通常ROMのpixel/PCMだけでなく、CPU I/O同期直前のpending、PCM送出callbackから見えるvideo状態、timer/sample/line/scrollの境界、CPU要求/DMAの所有権と同じedgeの二重使用も確認する。本観測のzero変化0を理由に、それらの境界試験や例外時の後始末を省略しない。

今回変更した追跡ファイルは`tools/device_probe.py`と本書だけ。本体実装の高速化やタスクの手動進捗設定は行っていない。
