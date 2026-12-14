# 既存scalar経路を保つ二つのframe loop

2026-12-14、基準 `a8e9cac5ab43d698ea8957fde798d3edce5ab8d9`。本書は二つの実行経路の設計と、末尾に示す標準AUTO採用時の検証記録。前の[イベント集約試作](event-batching.md)は15scenarioで同値だったが、通常demoが約1.4%遅くなり採用を保留した。six-wavesの約23.6%の速度向上を残しつつ、scalarの命令末尾・ADVANCE-CPU・I/Oへ追加した判定を外す構成を検討する。

## 分離する経路

新engineを `emu/pce/frame.fs` に分離し、SYSTEMの既存DEVICE-TICK、MACHINE-STEP-BODY、ADVANCE-CPU、MACHINE-IO、SYNC-CPU、VIDEO-WAIT、public MACHINE-STEPの実行経路にはbatch用判定を加えない。

| 経路 | scalar選択中 | 新engine選択中 |
| --- | --- | --- |
| 命令と末尾 | 旧MACHINE-STEP-BODYを直接反復 | 別BATCH-MACHINE-STEP-BODY、末尾だけ別word |
| peripheral進行 | 旧DEVICE-TICK | event未到達のtailだけpending、必要時に旧DEVICE |
| I/O | 旧IO@ / IO! binding | 一時wrapperがprior flush後に旧handlerを呼ぶ |
| block転送 | 旧BLOCK-TICK / ADVANCE-CPU | 一時wrapperがprior flush後に旧ADVANCE-CPUを呼ぶ |
| public STEP / zero tick | 旧定義そのまま | 外部callbackに渡す前にpendingを空にし旧定義を使う |

RUN-FRAMEの入口だけで選択する。旧frame bodyとCATCHをSCALAR-RUN-FRAMEとして保持し、SYSTEMのDEFER RUN-FRAMEは単独ロード時にはそこへbindする。新moduleはdispatcherへbindする。追加dispatchはframeごとに1回で、再定義warningを抑制する必要もない。

共通peripheral bodyをcompile-time macroにする場合、旧DEVICEのruntime tokenを増やさない。MASTER加算を除いたbodyを旧DEVICEと新flush helperへ展開し、実装源を1箇所にする。旧CPU stepを共通template化する場合もruntime helper呼出しを増やさない。新旧stepのtail以外の差分と、scalar側のcompiled instruction列を検証対象にする。

## mode APIと分類

`FRAME-ENGINE` は0=AUTO（既定）、1=scalar強制、2=batch候補強制。2でもhook適格性、期限、I/O capは守り、未知のbindingを強制上書きしない。これは再現・診断用のForth APIで、CLIの選択肢追加を前提にしない。

AUTOはtop-level RUN-FRAMEの最初の成功2回を旧scalarで実行する。次の1回だけ新engineをprobeとして使い、I/O64回で残frameをscalarへhandoffする。probeが低I/Oかつ集約可能な区間を持てば以後batch候補、そうでなければ以後scalarを選ぶ。six-wavesの初期設定だけで永久scalarと判定しないため、設定直後ではなくwarmup後にprobeする。

warmup=2とcap=64は性能方針であり、hardware仕様でも、すべてのROMの初期化終了を保証する値でもない。遅い初期化をscalarと誤分類する場合は最適化の利益を逃すが、モデルの正しさは変えない。継続する再probeは初版に含めず、RESETで分類を初期化する。

RESETは旧SCALAR-RESETの処理後に分類・counterを初期化し、FRAME-ENGINE指定は保持する。cold DEFER経由で接続し、旧CPU / peripheral hotpathへ判定を加えない。新ROM読込み後のRESETでsessionを更新し、旧session中のpause contextを再開しない。LOAD-ROM単独で運用する場合はFRAME-ENGINE-RESETを明示呼出しする。古いRESETのxtを直接持つ利用者向けにも同wordと、MASTER / FRAME#の後退検出を用意する。後退検出による分類の取り直しはモデルのtickを発生させない。

選択の証拠としてFRAME-BATCH-ENTRIES、FRAME-PROBE-ENTRIES、FRAME-SCALAR-ENTRIESを入口でだけ記録する。FRAME-LAST-ENGINEは1=scalar、2=batch、3=probe。early THROWでもbatch進入counterは正になる。nested scalarはtop-level counterへ加算しない。新moduleの管理VARIABLEはFRAME- prefixとし、hardware snapshotから除外する。

## pendingの安全条件

前試作の期限と順序を維持する。次sample、timer decrement、lineの厳密な手前で、CPU VRAM要求なし、SATB / VRAM DMA非実行、scroll両latch済みの場合だけ集約する。MASTERはtailごとに即加算し、pending flushでは再加算しない。全zero tick、期限一致／越え、I/O同期、block進行はscalar。

eventを跨ぐcurrentとprior pendingを合算しない。先にpriorだけcanonical状態へ戻し、currentは旧DEVICEのMASTER→timer→audio→video順で実行する。PCM callbackが見るLINE / VRAMは前の呼出し終了時点でなければならない。

旧MACHINE-IO内部のSYNC / VIDEO-WAITとCPU VRAM追加waitは変更不要。一時wrapperが入口でpriorをflushするため、それ以後はpending=0で旧handlerを使える。VRR highのようにwait後に新要求を作るaccessがあるので、wrapper出口では新engineの期限cacheを無効にする。BLOCK wrapperも同様にpriorだけ先flushし、byteごとの旧進行を保つ。

## hook所有権とPCM callback

初版の新engineは入口でIO@ / IO!が旧MACHINE-IO、BLOCK-TICKが旧ADVANCE-CPUであることを確認する。異なる場合はbindせずscalarを使う。PCM-FULLは任意sinkを許容し、saved targetへ渡すwrapperを新engine中だけbindする。

contextにはsaved target4個、wrapper4個、pending、limit、frame target、session、abort、I/O countを保存する。activeなbatch contextはtop-levelの1個だけとし、nested RUN-FRAMEは旧scalarへ送る。

通常cleanupの各hookは「現在targetが自分のwrapperならsavedへ戻す」。異なるtargetをcallbackがbindした場合は、その変更を残す。単に入口の4targetを最後に全書戻しする実装は禁止する。

PCM wrapperはcallback前にpending=0を確認し、outer contextをpauseする。owned hookだけsavedへ戻し、退避後の実target4個を記録してからsaved sinkを呼ぶ。これによりcallback内のDEFER@ identity、public STEP / DEVICE、nested scalarからの観測は旧実行と同じになる。

callbackから戻った時、sessionが同じでerrorがなく、4targetが退避直後の値のままならwrapperを再bindできる。1つでも変更があれば新targetを保持し、残frameをscalarへ渡す。error時もowned hookだけをcleanupし、変更されたbindingは上書きしない。

```text
pause_for_pcm():
    assert pending == 0
    pause outer context
    for each hook:
        if current == our_wrapper: bind saved
    remember all four current targets
    call saved_pcm under CATCH
    if success and same_session and targets_unchanged:
        reinstall wrappers; unpause
    else:
        preserve current targets; abort batch continuation
    rethrow original callback error
```

callbackがhookを書換えた後にpublic STEPやnested RUNを呼んでも、その新targetが使われる。currentの旧handler呼出し自体は既に選ばれたtargetで最後まで進み、次のaccessから新bindを反映する。全4hookを書換えてTHROWした場合も変更を残す。

## 再入・handoff・例外

public MACHINE-STEPは旧定義を使う。新engineから外部callbackを呼ぶ時点ではpendingがなく、owned wrappersも退避済みなので、旧定義へ新しいbranchを足す必要がない。nested RUN-FRAMEもpause中に旧scalarへ送る。nested呼出しはouterの分類・contextを再初期化しない。

frame targetは入口で1回だけ保存する。I/O capやhook変更で途中handoffしたとき、旧RUN-FRAME-BODYを新しく呼び直してはいけない。line eventやnested frameでFRAME#が既に進んだ場合、さらに1frame実行する恐れがある。保存targetまで旧MACHINE-STEP-BODYを反復するremainderを使い、既にtarget以上なら即終了する。

旧frame loopのtargetはdata stack上にも残るため、新loop / remainderでも同じ形を保つ。localへ隠すとcallbackのDEPTHなどが変わる。wrapperとCATCH helperも余分な引数をcallbackへ残さない。

THROW時はCPU-ACTIVEを0にし、prior pendingを0へ移してからflush、owned hookだけcleanupする。CPU / callbackのprimary errorをcleanup errorより優先する。current scalar進行の部分状態を巻き戻さず、flush済みticksを再実行しない。pause深さ、session、modeをCATCH後に整え、次のpublic呼出しへcontextを漏らさない。

## 独立比較と採用条件

既存の15scenarioをAUTO / 強制batchでscalarと比較する。mode強制値だけでなく進入counterも確認し、early THROWとwarmup後のAUTO選択を実際にexerciseする。モデルの全register・memory・pixel・PCMとcallback時のMASTER / LINE / CYCLES / CPU-ACTIVEを比較する。manager counter、context pointer、実xt番号は除外し、hook identityは期待targetとの一致boolで比較する。

追加条件は4hookそれぞれのrebind、4個同時変更、変更後THROW、callback内public STEP／nested RUNの前後、callback内DEFER@4個、pause後のtarget変更保持。I/O cap直前／一致、handoff時のline到達、nested frameでtarget超過、RESET / session変更も試す。custom IO / BLOCKのforce2でもscalarを維持し、公開zero tickのscroll / DMA副作用も保持する。

scalar選択時は旧MACHINE-STEP-BODY / ADVANCE / I/Oのcompiled列にbatch用call・branchがないことを確認する。profileのcount減少だけで採用しない。通常buildのbefore / afterを直列・交互に測り、60frameと600frameのwarmup / probe費用込み、分類後のsteady区間、forced scalarを分けて記録する。

通常demoに再現する退行が残れば採用を保留する。quietなsix-wavesの利益と、初期設定を誤分類しないことを確認する。3回の値と中央値、source / Sigma / ROM hash、CPU・master・sample状態を残す。この設計は約60fps達成を保証せず、今回の段階では重測定を行わない。

## 初版試作の検証

同日10:29 JSTに初版を固定した。新frame module、共通peripheral body、SYSTEMのcompile-time共有化とcold RUN-FRAME / RESET接続、pce.fsへのincludeを実装した段階の識別子:

- `frame.fs`: `03dd69dba9009e7b87e8851620a93acc93d155c8b2412cb400ac66dd0f27b72a`
- `system.fs`: `8b0d1daeb0879aa43b5bb6106a276a8bd1c259e5f736cf25ab9b966dd3dc15d7`
- `peripheral-body.fs`: `9b9139e80ad297f7148d26491ed7d1f57ab11f97562dbd0b10f0f041259a39f7`
- `pce.fs`: `9f8547ee46c6a982a6727ddd28de78dbbf72a55dd789ab31377562fc9b4c4765`

Forthの短回帰971,683 checksが成功。追加sanityではcallback内4hook identityとDEPTH=1、frame末のpending=0、force2の新engine進入を確認した。AUTOで5回RUNした場合、通常demoはscalar4 / probe1 / 最終scalar、six-wavesはscalar2 / 新engine3（うちprobe1）/ 最終batchになった。

独立比較はAUTO / 強制batch×16caseの32比較、114snapshot、93scalarと全配列が一致した。4hook identity / 再bind保持、public STEP、nested frame、VRR postwait queue、zero tickを含む。block中PCM THROWでもcallback時のMASTER=456 / LINE=638 / CYCLES=152 / CPU-ACTIVE=-1 / SP=252 / PC=57351とerror -4781が一致し、early THROW4条件で新engine進入counterが正だった。結果は `build/event-dual-equivalence/report.json`。

ここまでの結果はモデルの同値性確認であり、通常経路への採用判断や速度向上の証明ではない。性能の最終比較は別途、固定sourceで行う。

## 標準AUTOへの採用確認

旧a8e9cac固定版とのAUTO/強制BATCH各18scenario、計36比較・118snapshot・93scalar fieldsと全mutable device memory、callback観測が一致。4hook再bind後THROWも追加し、元の例外と新bindを保持した。追加38assertionsはwarmup/probe/IO過多handoffの同target、モード指定、foreign hook保持とRESET後の分類初期化を検証する。

`tools/compare_core.py --baseline build/dual-before/source --frames 60 --runs 3`では同じROMを前後交互（順序をrunごとに反転）に実行。profileは無効、window・物理音声・file出力を含まない。通常demoの中央値は3.001030→2.999311秒で、差は今回の実行間の揺らぎ内。six-wavesは1.894734→1.554540秒、約31.7→38.6fps（速度約21.9%向上）。全12runのCPU/master/cycles/sample/stack状態が一致。前回試作の通常demoの明確な退行を解消したためAUTOを標準へ採用する。生値・ROM/Sigma/計測器/coreのhashは[測定JSON](dual-frame-loop-results.json)。

最終`make test`でForth971721 checks、host audio868、PCM14793framesと巨大tick3条件、上記34比較、全自作ROM・96render cases・94integration checksが成功。提供CPU_Testは全670frames/16ページを再取得し、保存済みscalar結果の全image hash/診断値と一致。これは実機タイミング合格ではない。実X入力39、音声API異常88、再起動と7WAV出力の追加検証も成功した。

`tools/benchmark.py`の8診断条件とprofile生成は各4frame/1回で確認し、warmup後のprobe/newengineと共有bodyのno-audio置換も実行した。短縮実行は上記性能値へ混ぜない。CPU命令そのものは変更しておらず、外部627508ケースは以前の記録を参照する。

制限: AUTOの最初の2回はscalarでwarmupし、3回目にprobeする。長い初期化や途中の負荷変化に対し、常に最速の選択になる保証はない。約60fpsは未達。frame.fsの内部manager状態をcustom OPSから直接参照する等の拡張は、この同値性確認の対象外で、必要ならFRAME-ENGINE=1を指定する。

### 600frameの長時間比較

同じ計測器でAUTO各600frameを前後交互3回ずつ実行。通常demoは29.931675→30.300134秒、約20.05→19.80fps。中央値は時間約1.23%増だが、旧版29.839〜30.648秒、新版29.900〜30.661秒で範囲が重なり、3回だけから小さな差を断定しない。60frame結果と併せ、明確な通常経路の退行は確認できなかった。six-wavesは19.113718→15.611905秒、約31.39→38.43fps（速度約22.4%向上）。全12runでCPU/master/cycles/sample/stackが一致。

[長時間の全生値](dual-frame-loop-long-results.json)を保存。600frameは214578006 master、479564 stereo sample frames。window・実音声の測定ではなく、実時間速度の達成や物理deviceの音切れ改善を証明する値ではない。

### 強制scalar対照

同じcold入口をFRAME-ENGINE=1で実行した60frame各3回の対照は、通常demo2.995793→2.994755秒、six-waves1.894181→1.901495秒。双方のrun範囲が重なる。frame入口以外の旧hotpathへ判定を追加しない構成と整合するが、微小な差が存在しない証明ではない。[全生値](dual-frame-loop-scalar-results.json)を保存し、AUTOの速度向上だけを根拠にscalar側の費用を隠さない。

最終確認ではcallback中RESETを追加し、AUTO/強制BATCH各18caseの36比較、118snapshotが固定旧版と一致した。RESETは新hookを保持して旧targetまでscalarへhandoffし、初期化後の機械状態も一致。最終make testもこの36比較を含めて成功した。
