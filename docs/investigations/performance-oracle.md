# 高速化の固定oracleと代表ROM

2026-12-14、#2151。基準は **`d82d3305e5a5a9c56e02b812a0691588a678213c`**。本書のAPI・fixture・生成条件はこのcommitの`git show`で照合した。並行編集中の本体へ読み替えていない。新たな重い測定は行わず、固定生成器によるROM bytes/hashの再生成だけを実施した。性能値の新規採取は#2150、採否は#2152、実時間終了判定は#2178/#2179/#2194へ渡す。

基準にはAUTOとBATCHが既に存在する。**意味保存oracleは同commitの`FRAME-ENGINE=1`による旧scalar、通常性能の対照は同commitの既定AUTO**とする。旧scalarだけを性能対照にして、既存AUTOより遅い候補を高速化と呼ばない。強制BATCH=2も検証するが、通常の採否はAUTO=0で判定する。

## sourceと実行条件の固定

#2150の凍結先は`build/performance-baseline/source`、reportは`build/performance-baseline/report.json`。core・`benchmark.py`・`demo.py`・`audio_demo.py`を上記commitから抽出する。候補側も実行前に独立copyを作り、前後すべての`emu/pce/*.fs`、計測器、ROM、Sigma実行ファイルのSHA-256とplatformを保存する。copyの前後でhashが変わったrunは採用しない。`build/`はGit対象外であり、別checkoutに自動で付属する成果物ではない。

再構築の例（共有checkoutのHEADは変更しない）:

```sh
mkdir -p build/oracle-d82
git archive d82d3305e5a5a9c56e02b812a0691588a678213c emu tools tests docs Makefile | tar -x -C build/oracle-d82
```

以下のコマンドは再現手順であり、本書作成時に測定を実行した記録ではない。`sigma`の同名別binaryへの置換を避け、実際の絶対path/hash/bannerをreportへ残す。通常のcompiler/native設定を使い、`--profile`の演算数をwall timeの改善率へ置換しない。性能測定は他のCPU重測定と重ねない。

## 代表ROMを同じbytesにする

| ROM | 固定生成条件・サイズ | SHA-256 |
| --- | --- | --- |
| demo | 固定`tools/demo.py`の`make_demo()`、8,192 bytes。通常BG・sprite・palette・IRQ・入力・発音を含む | `519b3f30c13ec23acc30a263e6170fdb936116fb0d64e22b4587e1d873bb1bbe` |
| six-waves | 固定`tools/audio_demo.py`の`make_audio_demo('wave')`、8,192 bytes。DDA/noise/LFO版へ差し替えない | `5061c028c5dcd9a1637cbfb08594f2edbe668eb26e4bdaf12f3bbc317915f17c` |
| freem pong | 作者source `e7236e05d304cafe5ac7341bbc05607e5c3172c4`の通常`make pce`、headerなし32,768 bytes | `ee6d33951770a79eb042e7039e11cadf1bff5c0f1a2b58403a466baea65b89d3` |

生成器source hashはdemo `f3a93bb22eb151b002b95cc68a950ba46cae45abc3aaaa24d9479273240f1863`、audio_demo `73cc212683efac52e94cad3a47c17cbe6e9e2bbeeb300cce4bdc69503f6beba4`。両自作ROMの上記hashは固定sourceからこの調査で再生成して確認した。Pong hashは固定`tests/homebrew.py`と[ビルド記録](homebrew.md)の値を照合した。Pongの今回の現物再hash・測定は#2150のreportへ記録する。

Pong取得・ビルド条件は前掲文書を使い、local ROMを改変・再同梱しない。標準1padのみを対象とし、音源未実装のPongを連続発音の合格根拠にしない。入力なし性能runは`BUTTONS=0`、互換性runは後述の固定入力列とする。この2条件の画面やRNG進行を混ぜない。

```sh
python3 build/oracle-d82/tools/demo.py build/oracle-d82/build/demo.pce
python3 build/oracle-d82/tools/audio_demo.py --mode wave build/oracle-d82/build/six-waves.pce
sha256sum build/oracle-d82/build/demo.pce build/oracle-d82/build/six-waves.pce
```

## 何を同じと判定するか

最終PCや画像1枚の一致だけでは意味保存としない。共通の命令/event境界とframe終端で次を比較する。

| 対象 | 比較内容と既存fixture |
| --- | --- |
| CPU全状態 | A/X/Y/SP/PC/P、CYCLES/FAST/OPCODE/TRANSFER/MPR-LATCH、MPRとRAM。割込み入口・block byte中・初回とsteady待機反復・速度切替を含む。機械側STEP-START/STEP-DIVISOR/CLOCKED-CYCLES/CPU-ACTIVE、MASTER/LINE clock、frame/scanline、IRQ/timerも省略しない |
| callback・例外 | callback時MASTER/LINE/CYCLES/CPU-ACTIVE/SP/PC、呼出し回数/IO観測、元THROW値、callback内と復帰後のIO@/IO!/BLOCK-TICK/PCM-FULL。xtはprocessごとに異なるため期待xtとの一致boolで比較。callback再bind・再bind後THROW・nested RUN-FRAME・public STEP・RESETを維持 |
| bus・device | CPU read/write pendingと残時間/data/追加wait、VDC/SAT DMA進行・latched status/IRQ、VRAM-OPEN、全VRAM/SATB、paletteとevent順。画素だけで読出し省略を正当化しない。`tests/render.py`はVRAM readの全address列と回数/順序まで比較する |
| 映像 | 全indexed PIXELS、FRAME-RGB、BG/SP行、palette/cache/行初期色・白黒mode・履歴を比較。最終PPMだけで途中行や不可視領域のstateを代用しない |
| PSG/PCM | 全PSG registers/WAVES/WINDEX/WTIMER/NTIMER/LFSR/NOUT、pending/remainder/sample clock、sample数、順序を含む全生成stereo PCM bytes。drainで捨てる前に比較し、終端bufferやsample数だけを全PCM一致と呼ばない |

固定`tests/event-batching.py`は`play.fs`以外の共通model VARIABLEを抽出し、明示memory配列とcallback EXTRAを保存する。`FRAME-`/`BATCH-`等のengine管理用stateと生pointer/xtは比較から除外し、engine進入counterは別diagnosticにする。`FRAME#`はmodel stateとして残す。public zero-tickの副作用も維持する。

このfixtureの配列は明示リストであり、将来増えた配列を自動包含しない。基準で新設済みのSD-HEADER/SD-ENTRIESもevent-batchingの配列リストには含まれない。descriptorは独立`tests/sprite-descriptor.fs`で幾何・捕捉・無効化を検証している。descriptor/cacheや新model stateを変更する候補では、当該変更の独立fixtureと比較項目へ明示的に加える。私有prefixを付けただけでエミュレート状態を比較対象から隠さない。これは登録済み各実装工程の状態比較条件であり、新たな検証対象を追加するものではない。

## 既存fixtureと再現コマンド

以下は固定oracleとcandidateを同じハーネスで比較する例。実行するtest/tools自体もhashで固定する。`CANDIDATE_ROOT`は凍結候補の実在pathに置き換える。

```sh
python3 build/oracle-d82/tests/event-batching.py --baseline build/oracle-d82 --candidate CANDIDATE_ROOT --mode all --output build/oracle-events
python3 CANDIDATE_ROOT/tests/render.py --baseline build/oracle-d82 --output build/oracle-render
python3 CANDIDATE_ROOT/tests/homebrew.py build/homebrew-research/freem_pong/bin/freempong.pce --emu-root build/oracle-d82 --compare-root CANDIDATE_ROOT --repeat 2 --output build/oracle-pong
```

- event比較は18scenario×AUTO/BATCH、118snapshotsが既存の比較規模。quiet/heavy/custom IO・block、PCM/CPU例外、4hook再bind、nested/publicSTEP、RESET、VRR postwait queue、zero-tickを含む。強制BATCHのearly-throwは実進入counterもassertする。基準の追加MONO/SD等で共通scalar数は変わるため、昔の「93」の数だけを固定合格条件にしない。
- renderは96fixture/1,879,648 bytes。12幅、BG/SP、timed/no-event、3分周、scroll/mode/invalid VRAMと全VRAM read列。固定golden SHA-256は`d9b866fc2012c66cc0e9d02bad20d7587662b79e72ee2ac84a2a313f00646b0d`。これは共通moduleを揃えた描画比較であり、機械全体の旧版比較の代わりではない。
- `homebrew.py`はframe120/135/138/153/156/158/161/166/168/171/600の11地点。入力列・RAMゲーム値・SAT先頭12word・全画面RGB hash・frame/master/cycles/samples/PCを記録する。`--compare-root`の一致はreportの`matches_first_run`を確認する（比較不一致を常に例外にする実装ではない）。CPU全register/bus trace/全PCMのfixtureではない。
- CPU_Testは既存`tests/compat.py LOCAL_ROM`で同ROM/hash・16ページ・670framesの診断を比較する。提供画像を実機ground truthへ昇格させない。CPU参照ベクトルと既存除外条件は`tests/public.py`/VALIDATIONの既存記録に従う。
- 最終candidateの`make test`、PSG独立参照、fragment/巨大tick、DMA/CPU queue/ラッチ/白黒の独立期待値、host入力・音声異常cleanupも当該変更の回帰に含む。既存の過去成功と、これから測るcandidateの成功を区別する。

## 性能の同一条件と計測器の境界

#2150は固定sourceの通常build、headless full/no-audio/no-render/cpu-devices各60frames×3。fullだけ別に10frame warmup後60frames×3を採取する。profileはRESET起点5frames、呼出し・待機loop観測は別の計測copyで行う。ここは予定条件の定義であり、結果・全hash・生値は#2150のreportが確定値となる。待機命令の出現率を、安全に加速できる率へ読み替えない。

`tools/benchmark.py`/`compare_core.py`のin-loop UTIMEはROM load/RESET・Sigma起動・window/物理PCM・ファイル保存を含まない。診断no-renderはcollision/overflowも省くため、通常の同値性oracleに使わず、時間差を加算しない。両ツールのCPU終端列はframe/master/cycles/PC/A/X/Y/SP/P/samples/stackであり、前節の「CPU全状態・全PCM」の証拠ではない。

通常AUTO同士と強制scalar対照を分ける再現例:

```sh
python3 build/oracle-d82/tools/compare_core.py --baseline build/oracle-d82 --candidate CANDIDATE_ROOT --baseline-mode auto --mode auto --frames 600 --runs 3 --output build/oracle-auto-performance.json
python3 build/oracle-d82/tools/compare_core.py --baseline build/oracle-d82 --candidate CANDIDATE_ROOT --baseline-mode scalar --mode scalar --frames 60 --runs 3 --output build/oracle-scalar-performance.json
```

固定版`compare_core.py`のworkloadはdemoとsix-wavesの2本だけ。Pongの3本目測定と10frame warmupは#2150の測定driverに記録する。存在しないCLI引数や、同ツールだけで3本/steady測定済みという説明を加えない。normal window/audioもこのcore benchmarkとは別条件である。

## 採用と初期版終了の判定

| 判定 | 条件・既登録工程 |
| --- | --- |
| 最適化の意味保存 | 旧scalarと上記状態・callback・bus・画素・PCMが一致。対象境界で意味差があればその候補を保留し、#2152/各採否工程で理由を残して次候補へ進む |
| 通常経路の採否 | 3代表ROMの通常AUTOを旧AUTOと同設定で比較し、実行順を交互にする。各3回の生値・中央値・範囲を残す。明確な通常ROM退行がある案は保留。重なる小差を改善/退行と断定せず、採否理由を#2152へ残す。microやquiet ROMだけの比率で通常経路を採用しない |
| 起動込みと定常 | #2178は3ROMを各3回・600frame、coreと通常window/音声経路で測る。process起動/ロード/RESET/OPEN/CLOSE込みwallとloop wallを分ける。frame別記録から初期10framesと11..600を分け、双方のmaster差/wall差を示す。#2150の10+60の区間と混ぜない。10frame除外は計測上の区間であり、Pongのゲーム初期化完了を意味しない（固定ゲーム観測のbootは120） |
| 実時間速度 | #2179/#2194の`emulated master差 / 21477270 / wall秒 >= 1.0`をROM別・区間別に判定する。fpsは補助値。frame skip、生成PCMの削減、機械clockの変更で達成扱いにしない。全3ROM未達なら#2194を未完了のままprofile/改善へ戻す |
| 音声・pacing | #2181でstartup/drainを分けたsteady queue/empty episode/deadline drift/API閾値を確定し、#2183/#2184の既登録連続再生で判定。閾値未確定の現在に本書で数値を捏造しない。API成功・frame末queue正値・mute時counter0だけでは供給成功にしない。#2186は全3ROM実時間比と定常供給/API異常なしを照合する |

通常window/audioの既存計測器は`tools/playback_probe.py --source ... --frames 600 --runs 3 --output ...`。private Xvfb・実PCM API・元の非計測controlを使い、各frameのmaster/sample/wall/core/draw/send/pace、PCM queue/empty episode/WRITE/WAIT/ior、slackを保存する。ただし固定版は**demoだけを生成**する。3代表ROMへの適用は登録済み#2178の測定に含め、今回実施済みとはしない。hostなしcoreの改善と実時間供給の改善を別々に報告する。

過去の[600frame playback記録](playback-timing.md)は固定旧sourceで約19.3fps、音声empty599episodesだった。これは今回d82d330の最新値ではない。queue/emptyはSigma engineの観測であり、物理deviceのxrunや聴感の代わりにしない。PC上の聴感は#2185に従う。PC-ENGINE本体との比較はユーザー決定により検証対象外であり、終了待ち項目へ戻さない。

本書の完了はoracle・代表bytes・比較範囲・再現条件・採用条件の固定である。#2150の新測定結果、#2152の採否、#2178以後の実時間/供給成功を完了扱いにしない。
