# 定常CPU・PSG・描画costの再分離（#2280）

2026-12-14。固定coreで10frame warmup後の60frameを各3回測った。通常Sigmaのheadless coreはdemo19.29fps、six-waves58.49fps、freemPong25.25fps。全ROMの実時間到達という結果ではない。rootのwindow/audio測定とは別のCPU専有枠で実施した。

## 固定条件と再現

- sourceは指示された `build/poll-performance-source/emu/pce` をcopyし、全FSのbytesが `623924eebf7ac24c8419a360cb9d3244df3a93c6` と一致することをassertした。元snapshotや共有coreは変更していない。
- runtimeは **POLL1（OFF）/FRAME0/WAIT0/RENDER1/ST0**。POLL0は採用状態ではない。source既定値に任せずdriverで明示する。
- Sigmaは通常build `/home/fuk/bin/sigma` 0.15.2、SHA-256 `7c60d811d1fb7eb5de04801ec93ebe2c81f2eb3b4f7f07d66eb97b43a75c59ad`。
- ROMは既存3件。demo SHA `519b3f30c13ec23acc30a263e6170fdb936116fb0d64e22b4587e1d873bb1bbe`、six-waves SHA `5061c028c5dcd9a1637cbfb08594f2edbe668eb26e4bdaf12f3bbc317915f17c`、freemPong SHA `ee6d33951770a79eb042e7039e11cadf1bff5c0f1a2b58403a466baea65b89d3`。
- 全core/tool/Sigma/ROMのSHA、生値、終端stateは `build/steady-components/report.json`。生成driver、stdout、profile stderrも同じ出力先に保存した。

```sh
python3 tools/steady_components.py
```

既存 `tools/benchmark.py` のsource除外生成を再利用する。描画除外はRENDER-LINE呼出しを省き、音声除外はperipheralのAUDIO-TICKを省く。各variantは**そのvariantのまま10frame warmup**してから測る。時間はMEASURE内UTIMEで、process起動・FS定義・ROM load・warmupは除外。window、host PCM、画像/ファイル出力は測定区間にない。`--timing-only` / `--profile-only` で分離実行できる。

## 通常buildの時間対照

単位は60frameあたり秒、中央値。括弧はfullのfps。

| ROM | full | no-audio | no-render | cpu-devices |
| --- | ---: | ---: | ---: | ---: |
| demo | 3.110831（19.287） | 2.643868 | 2.419071 | 1.989076 |
| six-waves | 1.025790（58.492） | 0.411858 | 0.893433 | 0.274137 |
| freemPong | 2.376014（25.252） | 2.128753 | 1.688212 | 1.415636 |

| ROM / variant | 3回の生値（秒） |
| --- | --- |
| demo full | 3.108988 / 3.110831 / 3.111478 |
| demo no-audio | 2.643868 / 2.688984 / 2.623686 |
| demo no-render | 2.431872 / 2.419071 / 2.413797 |
| demo cpu-devices | 2.012256 / 1.989076 / 1.985892 |
| six full | 1.025790 / 1.050117 / 1.025436 |
| six no-audio | 0.412514 / 0.411858 / 0.410877 |
| six no-render | 0.891055 / 0.893433 / 0.911598 |
| six cpu-devices | 0.276000 / 0.274137 / 0.272108 |
| Pong full | 2.370963 / 2.384375 / 2.376014 |
| Pong no-audio | 2.116745 / 2.128753 / 2.138979 |
| Pong no-render | 1.686875 / 1.762658 / 1.688212 |
| Pong cpu-devices | 1.412813 / 1.416927 / 1.415636 |

全variantの終端FRAME/MASTER/CYCLES/PC/A/X/Y/SP/Pは各fullと一致し、同variantの3回は決定的、stack0。audioを残すdemo/sixはwarmup込み55,949 sample frames、Pong56,162。audio除外は0。sample数を0へした対照を音切れなしの実行とは呼ばない。

full−no-audioの差はdemo0.467s、six0.614s、Pong0.247s。full−no-renderは0.692s、0.132s、0.688s。これらは除外対照の差であり、排他的な関数時間でも加算可能な内訳でもない。audio除外はsample期限・集約密度も変え、render除外は画像とcollision/overflow評価を省く。CPU終端一致は今回の対照条件を支えるが、除外実装を製品として採用できるという意味ではない。

Pongはaudio/renderを両方省いた対照でも1.416s/60frameで、画像合成・gainだけを速めれば十分という状況ではない。sixはfullの60frameが約1.026sで、少量のhost演算削減が実時間境界に影響し得る。実際の採用には通常buildの前後測定が必要。

## 別profileによる定常1frameのcall/Op密度

`--profile` は通常短語inlineを止める。通常時間の内訳として読まない。別processでwarmup10frameのみとwarmup10+1frameを計数し、語ごとのcalls/SELF/TOTALを引いた。差分は全て非負。11frame側のmodel終端は非profileの同条件controlと一致した。

これは第11frameの診断であり、AUTOの64frame再probe等を含む60frame平均の計数ではない。SELFは語自身のVM Op数、TOTALは呼出先を含み、時間ではない。

| 語のcalls / 1frame | demo | six-waves | Pong |
| --- | ---: | ---: | ---: |
| CPU step body | 29,801（scalar） | 2,468（scalar） | 31,009（BATCH） |
| DEVICE-TICK | 49,675 | 3,452 | 3,983 |
| AUDIO-TICK | 49,675 | 3,452 | 4,992 |
| FETCH | 69,536 | 4,936 | 59,060 |
| BUS@ | 79,467 | 4,936 | 70,895 |
| GAIN | 1,600 | 9,294 | 0 |
| PSG@ | 19,412 | 49,276 | 13,694 |
| RENDER-LINE | 240 | 240 | 240 |

BATCHではlogical MASTERの進行とperipheral flushが分かれるため、DEVICEとAUDIOの回数が一致しないこと自体は不具合ではない。

主なSELFはdemoでDRAW-BG1,463,520、RENDER-LINE1,421,584、DEVICE1,353,697、AUDIO1,289,207、step body1,281,443。sixではRENDER-LINE509,040、GAIN478,641、WAIT-ROM-BYTE407,454、CH-ADDR394,208。PongではRENDER-LINE1,476,007、DRAW-BG1,392,164、BATCH-step1,333,387、BUS@1,063,392、STEP961,248、IRQ-VECTOR774,919だった。

## 次の改善対象

1. **demoのpoll入口と動的待ちを分離する。** root#2279の独立診断では、frame入口のSAT/CPU write pendingによりPOLL-GUARDが拒否される一方、238命令でSAT終了、239命令でwriteが消化され、poll baseと他guardが適格になる。今回demoの約29,800 step/49,700 device call密度も、この経路を調べる動機になる。sourceを維持できるstatic条件と一時的なbusy条件を分け、busy中だけ旧命令で進める案を優先する。イベント・ACK・IRQ・callback・同target・初期prefix・RESET/THROWの既存契約を保持し、通常scalar経路へ無条件guardを増やさない。実装/採否は本計測では行っていない。
2. **黒のblank行をnative ERASEで埋める小候補。** sixのDRAW-BGはSELF2,880と軽いが、表示無効行でもRENDER-LINEが各pixelへL!してSELF509,040を使う。packed colorが厳密0の時だけ `rendered, WIDTH×4` のERASEへ置換するなら、新cache状態なしで同じbyte列を作れる。非zero色・mono・timed palette/event枝・行幅/端点は旧経路へ戻して回帰する。per-pixel新判定を入れず、blank行内の判定に限定する。六音のno-render差0.132sは削減量の確定値ではなく上限の目安。
3. **PSG左右gainのkeyed cache。** sixのGAIN9,294callとPSG@49,276callが候補の根拠。live BALANCE、channel R5、R4&31をSAMPLEのPCM-FULL処理後に比較し、変わった時だけ左右gainを計算する案。PSG-WRITEだけのinvalidateでは公開PSG!/BALANCE!のraw変更を見落とすため不可。public GAINの意味、各channelのclock/noise/LFO進行、val0短絡、符号floor後のmix、callback・RESET後の新値を保持する。[audio-levels](audio-levels.md)・既存audio/audio-tick・混在/遷移oracleの全byte一致が必要。PongはGAIN0なので、この案をPongの速度対策とはしない。
4. **Pongの一般CPU経路は別に改善する。** RNG待ちはseed書込みを持つためskipしない。IRQ-VECTORは31,009call/SELF774,919あり、例えばIRQ sourceが両方0の早期returnを既存関数内で検討できる。ただしFI=1が多いdemo/sixで逆効果になり得るので、IRQ mask・優先順位・立上がり・FI変更と全3ROM通常時間を比較する。FETCH統合は[以前の不採用判断](fetch-performance.md)があり、profileに名前が多いだけで同案を再採用しない。

優先はdemoの動的poll入口、その後sixの小さいblank-row対策とgain cache。Pongについて副作用待ちを消す・音声/描画を省く方法を最終成果とはしない。Sigma nativeは[隔離試験](sigma-native-trial.md)で対象区間の実進入0であり、この測定結果をnative有効化で解決したとは表現しない。

旧 [performance-baseline.md](performance-baseline.md) はd82d330のcold component/full-steadyで、今回とはsourceとwarmup条件が異なる。旧fpsから今回への差を一つの変更の効果へ帰属させない。今回も採用前後の専用性能試験やwindow/audioの実時間比判定の代わりにはしない。
