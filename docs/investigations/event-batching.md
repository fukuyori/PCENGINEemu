# 周辺イベント集約の期限と観測境界

> 現在の扱い: 本文の共通scalarへ判定を加えた試作は退行により不採用。その後、scalarとBATCHを分ける[別frame engine](dual-frame-loop.md)が採用され、再probeも追加済み。同じ初期試作を新案として繰り返さず、[現行候補一覧](emulator-optimization-inventory.md)と区別して読む。

2026-12-13、基準 `78596fdadd987a754a8a0b27bafac20de81b5426`。**通常経路への採用は保留。標準SYSTEMは基準のscalar実装を維持する。** 以下は[保存した試作patch](../experiments/event-batching.patch)の設計であり、標準実装への導入済み機能を説明するものではない。

試作は現在の命令境界モデルを保持するための設計で、実機精度を追加しない。[残存負荷](core-next.md)から、RUN-FRAME内部の安全な命令末尾だけを集約した。公開DEVICE-TICK / MACHINE-STEP、zero tick、I/O、block転送はscalarを維持する。

## 現在の順序と観測者

DEVICE-TICKは全ticksをMASTER-CLOCKへ加算し、timer、audio、videoの順で進める。videoは1365masterのline境界で分割し、CPU VRAM / DMA仲裁、VIDEO-LINE、末尾のSCROLL-THROUGHを実行する。AUDIO-TICKからPCM-FULLへ到達した時点では、その呼出しのvideo進行はまだ実行されていない。

MACHINE-IOはSYNC-CPUで命令内の未反映cyclesを進める。video読出しは固定1CPU cycle待ちを先に、書込みは後に処理する。VRAM consumerの追加待ちは3masterごとのDEVICE-TICKであり、固定penaltyと分ける。BLOCK-TICKは転送開始17cycles、各byte後6cyclesを進め、IRQは従来どおり次の命令境界で確認する。

custom IO@ / IO!はMACHINE-IOを呼ぶ前にMASTERやLINE-CLOCKを読める。default handlerの先頭だけでflushしても、その外側の観測には間に合わない。初版はIO@ / IO!がdefaultでなければ集約を無効にする。BLOCK-TICKもdefault ADVANCE-CPU以外なら無効にする。

PCM-FULLは任意callbackを許容する。pending中はsampleを生成せず、callbackを生じ得るcurrent進行の前にprior pendingをcanonical stateへ反映する。これによりbenchmarkのDRAINやplayの送出callbackも利用できる。

## 次の期限

各期限はcanonical stateからのmaster数。集約できるのは期限の**厳密な手前**であり、一致するcurrent呼出しはscalarで処理する。

| 対象 | 次期限・条件 | 初版での扱い |
| --- | --- | --- |
| audio sample | ceil((21,477,270 − SAMPLE-CLOCK) / 48,000)。通常447 / 448master周期 | 期限までの残量をcache |
| timer decrement | ONなら3072 − TIMER-CLOCK、OFFなら無限 | IRQ発生だけでなく各decrementを期限にする |
| line | 1365 − LINE-CLOCK | line到達currentは既存VIDEO-LINEを含むscalar |
| Y scroll latch | 未捕捉ならmax(0,HSTART − 34×divisor) − phase | 両latch済み以外は集約しない |
| X scroll latch | 未捕捉ならmax(0,HSTART − 32×divisor) − phase | 同上。通過済みなら0tickでも要処理 |
| CPU VRAM要求 | initial delay、次dot edge、BG slot、read優先、DMA所有edgeによる | read / write pendingがあれば集約しない |
| VRAM DMA | 許可master換算の次half-stepまで2×divisor − VRAM-CLOCK | runningなら集約しない |
| SATB DMA | 次wordまで4×divisor − SAT-CLOCK。VRAM DMAより優先 | runningなら集約しない |

DMAの期限をwall phaseへ戻すにはHSYNC除外、blank / BURST、SATB優先、表示開始時の取消を扱う必要がある。初版はこの計算を追加しない。SAT-PENDINGだけなら次line eventで開始されるため、line期限の手前に限る集約と両立する。

## 最小安全実装

状態名の案はDEVICE-PENDING、BATCH-LIMIT、FRAME-BATCH、BATCH-ENABLED。BATCH-LIMITはcanonical stateから最も近いsample / timer / lineまでの距離。eligibleなstrict進行の後にcacheし、各命令ではpendingとcurrentの小さな比較だけにする。

eligible条件はframe内部、default IO@ / IO! / BLOCK-TICK、CPU read/write要求なし、VRAM / SATB DMA非実行、scroll両latch済み、各clockの通常範囲。I/Oの実読書きはstrict進行より後にqueueを作る場合があるため、MACHINE-IOの最後でcacheを無効化する。PCM callbackがhookを変え得るのでstrict進行後に適格性を再確認する。

CPU-ACTIVE中のI/O / block進行ではcacheを0のままにする。最終tailでCPU-ACTIVEが0になってから再評価すれば、その途中のregister更新やbyte転送前に期限を繰り返し計算する必要がない。

I/O密度による性能退行を避ける追加方針として、frameごとのBATCH-IO-COUNTがBATCH-IO-LIMIT（初期64回）へ達した場合、入口のpending flush後にそのframeの集約を止める。次frameでcountを0へ戻して再判定する。64は性能方針の閾値であり、hardware仕様や正しさの期限ではない。安全区間を狭めるだけで、scalarへ戻る際にも時刻を捨てない。FRAME-BATCHがfalseの公開scalar進行では期限の再計算を呼ばない。

共通のtimer / audio / video本体は `emu/pce/peripheral-body.fs` に1箇所だけ置き、immediateのPERIPHERAL-CODEがPERIPHERAL-TICK、DEVICE-TICK、内部SCALAR-DEVICE-TICKのコンパイル中に展開する。通常scalarのDEVICEから別のPERIPHERAL wordを呼ぶ追加callを避け、実装源の重複も避ける。このbodyはlocalのticksを持つ定義中だけ読み込むため、独立moduleとしてloadしない。固定sourceの作成時にはbodyファイルとその参照先も一緒に固定する。

FRAME-BATCHがfalseになる前にはpendingをdrain済みとし、内部CPU tail / ADVANCE-CPUだけSCALAR-DEVICE-TICKへ直接渡せる。この経路はMASTER加算と共通bodyだけを実行する。公開DEVICE-TICKのpending fenceは省かず、CPU-VRAM-IDLEも公開経路を維持する。

MASTER-CLOCKはpending追加時にも即時更新する。pendingは周辺状態だけの未反映量であり、flushはMASTERを再加算しない。snapshot / callbackのcanonical stateが必要な境界ではpendingを空にする。

```text
private frame_tail(ticks):
    if eligible cached limit and ticks > 0 and ticks < limit - pending:
        MASTER += ticks
        pending += ticks
        return
    flush_prior_pending()
    original_DEVICE_TICK(ticks)
    refresh_limit()

flush_prior_pending():
    amount = pending
    pending = 0                  # THROW後やcallback再入で二重実行しない
    if amount != 0:
        timer_audio_video_without_MASTER_add(amount)

public DEVICE_TICK(ticks):
    flush_prior_pending()
    MASTER += ticks
    timer_audio_video_without_MASTER_add(ticks)
    refresh_limit()
```

**pending + eventを跨ぐcurrentを一括実行しない。** 例えばsample callbackが発生するcurrentで、合算したaudioをvideoより先に処理すると、callbackが見るLINE-CLOCK / VRAMは前命令終了時より古くなる。priorだけを先flushし、currentを元の順で実行すればMASTER / TIMER / LINE / VRAM / CPU-ACTIVEの観測時点を保てる。

pending中はsample / timer decrement / line / scroll / DMA / CPU VRAM serviceのどれも発生しない。この区間に限ればtimer clock、sample clockとPSG-PENDING、line clockの加算は合成可能で、CPUからのdefault I/Oは同期してから観測する。PENDINGの上限は次sample未満なので、大tickをまとめて乗算する新しいoverflow経路も作らない。異常範囲、負tick、大tickは既存scalarへ渡す。

## 同期と例外

- 公開MACHINE-STEPは集約を一時停止し、入口でpendingをflush、元の1命令と周辺進行を実行、return / THROW後にmodeを復元する。公開DEVICE-TICKは常に同期する。
- SYNC-CPU / VIDEO-WAIT / default BLOCK-TICK / CPU VRAM追加waitは公開DEVICE-TICKへ接続したままにする。CLOCKED-CYCLESにprior pending分を再加算しない。
- MACHINE-IO入口にもflushを置き、CPU-ACTIVEが0の公開直接呼出しでも先行pendingを反映してから読書きする。
- RUN-FRAME入口と正常returnでpendingを空にする。FRAME#を変えるline到達はscalarなので終了条件を遅らせない。IRQ-VECTORは毎命令のまま。
- CPU / I/O / audio / renderのTHROWでもCPU-ACTIVEを0にし、prior pendingをflushする。元のエラーをcleanupエラーより優先する。pendingは呼出し前に0へ移してあり、途中失敗した進行を再試行で二重実行しない。
- current scalar進行中にTHROWしたら、その部分状態を巻き戻さず、現在の基準と同じにする。public / frame entryのmode保存復元は入れ子でも行う。RESETはpending / mode / limitを初期化する。

## zero tickを残す理由

DEVICE-TICK 0にもSCROLL-THROUGHがある。HSRなどを変更して新thresholdが現在phase以下になれば、elapsed 0でも未捕捉のscrollを捕捉する。またdivisor変更でSAT / VRAM clockが新period以上なら、0tickのDMA workerでも転送し得る。公開libraryで作れる状態と通常CPU経路で実際に生じた状態を分けて記録する。

実際のzero頻度や通常経路での無作用という観測だけから、全0tickをreturnしてよいとは結論しない。初版はprior flush後に元のDEVICE-TICK 0を実行する。

[DEVICE-TICK観測](device-tick-profile.md)では、公開library操作による反例を再現した。100tick後にHSRを`$0802`から`$0202`へ下げると、0tickでSCROLL-LATCHEDが0→3、BG-Yが0→1。VRAM DMA clock7をdivisor4→2に変更すると0tickでclock3 / read→writeへ、SAT clock15ではclock7 / offset0→1へ進む。後2例はメーカーの分周変更注意範囲で、通常CPU書込みのpostwait後にも同じ状態へ到達するかは未確認。

同じ固定基準の5frame観測ではdemoの250,434呼出し中51,023（20.37%）、six-wavesの149,344中257（0.17%）がzeroだった。通常観測したzeroの前後53fieldsに変化はなかったが、未観測状態も含む一般証明とはしない。根拠JSONは `build/device-probe/report.json`。

## 独立scalar比較と回帰

基準sourceを固定し、同じROM・入力・呼出し列を旧scalarと新実装に与える。batch無効時も対照とし、比較時点はpublic return、I/O入口と出口、BLOCK-TICK境界、PCM callback、各frame末、THROW直後。内部pendingはflush後0、MASTERは二重計上なしを確認する。

比較対象はCPU全register / MPR / RAM / CYCLES / FAST / TRANSFER、MASTER / LINE / timer / IRQ / STEP関係、VRAM / VREG / SATB / open bus / VREAD / CPU queueとwait統計、scroll / MWR / CM latch / palette event / pixels / frame RGB、PSG register / wave / phase / noise / LFO / sample clock / sample数 / PCM bytes。PCM-FULL traceはcallback時のCPU-ACTIVE / MASTER / TIMER / LINE / VRAMも含める。

境界試験は期限−1 / 一致 / ＋1、447 / 448の有理sample期限、timer decrementとIRQ、262 / 263line、CSH / CSLの最終cycle、I/O read-before-wait / write-after-wait、VRR / VWR pending、DMA最終edgeとSAT優先、scroll書込み前後、BLOCK転送byte間、公開0tick副作用。custom IO / BLOCKではscalar fallback、任意PCM callbackでは観測・再入・hook差替え・THROWを検証する。既存のCPU / I/O / 最終device例外に加え、prior pendingを残したCPU THROWを試す。

正しさを先に確認し、その後で通常buildの固定sourceによるbefore / afterを直列測定する。安全条件の追加で対象が狭くなることは許容するが、profileのcall削減を実時間改善とは扱わない。

## 最終比較と採用保留の判断

最終試作は、frame内I/O64回でそのframeの集約を止める方針、compile-timeの共通body展開、pending=0を保証できる内部scalar経路の直接呼出しを含む。固定した最終sourceの識別子:

- `system.fs`: `e9a9d5db99d8c69a11be4d9dbf109df0a728714945a3db886ca836779b51745c`
- `peripheral-body.fs`: `256e59640b1711706ae7102b7c29e6f32d70414e25e500b1356b7fb8b3208bc7`
- 基準SYSTEM: `8dd3fd57ce89c91612edd1d7c5db9277c6f4957d963056b1eb86b93d20fb9be0`

通常build / inline有効で60frameを交互に3回ずつ比較した。source・生測定値・終了状態は `build/event-benchmark-final/report.json` に保存した。

| ROM | scalar中央値 | 最終試作中央値 | wall time変化 | fps変化 |
| --- | ---: | ---: | ---: | ---: |
| 通常demo | 2.923560秒 | 2.964230秒 | 約1.39%増加 | 約1.37%低下 |
| six-waves | 1.866488秒 | 1.509611秒 | 約19.12%短縮 | 約23.64%向上 |

独立比較の全15scenarioでモデル状態とcallback時のsnapshotが一致し、Forthの短回帰も971,721 checks / 0 failuresだった。正しさの回帰を通過した一方、通常demoのbefore / after測定範囲は重ならず、約1.4%の退行が残った。I/Oの少ないsix-wavesの改善だけを根拠に標準へ採用しない。

共通scalarに追加される分岐・fence・呼出しのcostを抑えても、この最終試作では通常経路の退行を解消できなかった。したがって標準SYSTEMへは取り込まず、core / helper / unit / run.fsの差分を `docs/experiments/event-batching.patch` として保存し、独立Python比較・観測ツール・研究記録を残す。上記の同値性は試したscenarioと現在のデジタルモデルの範囲であり、全callbackや実機互換性の証明ではない。

再検証は隔離したcheckoutへpatchを適用し、scalar基準の別checkoutを指定して行う。比較の例は次のとおり。build内の固定コピーやreportは新checkoutには自動では存在しない。

```sh
python3 tests/event-batching.py --baseline /path/to/scalar-checkout \
  --candidate /path/to/patched-checkout --output build/event-equivalence
```

今後は共通scalarの追加costをさらに下げる設計、または通常経路へcostを加えない隔離方法を先に検討する。約60fpsを達成した結果ではなく、通常ROMとI/Oの少ないROMで利益が分かれた試作として扱う。
