# Forth高速化3候補の採用契約（#2281）

2026-12-14。#2279の一時SAT/CPU queue拒否と[#2280の定常測定](steady-components.md)から次の3候補を選ぶ。いずれも新しい設定は初期0、RESETで設定を保持する。通常CPU/公開STEPへ無条件の探索を追加しない。全state・画素・PCM・callback・例外の独立比較と3ROMの通常build測定に成功してから既定採用を判定する。

| task | 任意設定 | 契約 |
| --- | --- | --- |
| #2292 | POLL-RETRY | pollのcode/mapping/hook/sessionと動的なstatus/IRQ/queue/DMAの条件を分離。静的に適格なら入口を保持し、一時busy中は1命令ずつ旧経路で実行する。quietなLDA先頭でのみ既存horizon内の反復を合成。ACK/IRQ、AND/BEQ prefix、初期状態、同target handoff、RESET/THROW、foreign hook失格を保持。POLL-ENGINE自体も既定OFFのまま |
| #2293 | VIDEO-ERASE | 全VRAM readと順序、sprite評価・collision/overflow、palette/mono/event処理を維持。DRAW-BGの既に消去済み領域でpacked row=0の場合に限りpixel書込みを省く。eventなし表示無効行のpacked RGBが厳密0ならWIDTH×4をERASEする。非zero色は旧経路。WIDTH端と行外sentinelを保護 |
| #2294 | PSG-GAIN-CACHE | public GAINは保持。SAMPLEのPCM-FULL処理後、発音chごとに左右の実balance levelとALをkeyとして減衰indexだけcache。BALANCE-LEVELのraw更新は実levelkeyへ反映、ATTENUATIONはhit時もlookupしてraw更新を反映。符号floor/mix順/val0短絡とwave/noise/LFO時計を維持 |

poll入口は1回のRUN-FRAME内の同じloop baseだけを対象とする。code/raw ROM/MPR/OPS/TIMES/hookを毎回検証し、成立しなくなれば元のframe targetまでscalarへ移る。VSTATUSを読んで適格性を判断せず、非破壊の内部値だけを用いる。動的条件が成立しない間にVDC status読出しが必要なら元の命令自身がACKを行う。

各候補の試作→個別回帰を先に行い、#2295で結合・既定OFF全回帰、#2283で独立同値、#2284で採否と実時間比を判定する。採用不適格なら既定OFFのまま理由を記録し、性能gate #2194を完了扱いにしない。frame skip、音声/描画除外、RNG副作用の省略で実時間達成とはしない。

## #2292 poll試作

`POLL-STATIC?`と非破壊の`POLL-QUIET?`を分離した。POLL-RETRY=1では静的条件が成立するsessionへ入り、quietでない間は元の1命令を実行する。元の厳しい`POLL-GUARD?`も保持し、POLL-RETRY=0は従来の入口条件を使う。

`tests/wait-loops.py --baseline build/hv-decision-source --poll-engine force --poll-retry --require-poll-acceleration --require-acceleration --output build/poll-retry-full`で166条件（AUTO/BATCH）成功。全モデルsnapshot・callback・全送出PCMが固定した変更前scalarと一致。新しいSAT/CPU write pending条件はAUTOでbusy後のpoll bulk実進入を要求し、BATCHでは入口禁止を確認する。既存のACK・prefix・IRQ・hook/raw code/mapping/OPS/TIMES変更・RESET・nested/publicSTEP・PCM例外も維持。`sigma tests/poll-guard.fs`572確認成功。採否と通常ROM性能は#2284で判断し、POLL/POLL-RETRYの既定OFFを維持する。

## #2293 zero/black試作

VIDEO-ERASE初期0で、DRAW-BGの取得済みpacked値が0なら既存の行clearを利用し、表示無効・eventなし・RGB0の行だけnative ERASEする。新しいVRAM readやcache状態は追加しない。`tests/render.py --baseline build/hv-decision-source --video-erase --output build/video-erase-golden`の96条件・1,879,648 golden bytesと、`tests/video-erase.py --baseline build/hv-decision-source`の240条件・4,500,000 bytesが一致した。後者は黒/非zero backdrop・zero/mixed背景・sprite許可・mono・timed event・12幅・行外sentinelと全VRAM read列を比較し、zero tile枝2044回・black row枝24回の実進入を確認した。VIDEO-ERASEはRESETで保持し診断counterだけclearする。240条件の比較をmake testへ追加。通常ROMの効果と既定採用は#2284で判断する。

## #2294 gain試作

PSG-GAIN-CACHE初期0で、SAMPLEのPCM-FULL処理後にmaster左右levelを取得する。chごとのmaster+channel実level和とALをkeyに左右の減衰indexをcacheする。和が同じなら元GAINの式でも同じindexになるため、個別levelの組合せが変わっても安全に再利用できる。ATTENUATIONはcache hit時も直接参照し、public GAINは変更しない。RESETはAL keyを無効化し設定を保持する。

`--gain-cache`で既存audio10条件12,746 stereo frames、audio-tick2,047 framesと巨大tick3条件、audio-levels13条件26,944 frames、psg-mixed21条件の独立参照比較が成功した。専用`tests/psg-gain-cache.py --baseline build/hv-decision-source`は204framesについて、raw PSG!/BALANCE!、BALANCE-LEVEL/ATTENUATIONの直接書換え、primed cache後のPCM callback変更・RESET・THROWを変更前とPython期待PCMの両方に照合した。cache hit/miss実進入も要求する。同専用試験をmake testへ追加。性能と採否は#2284へ残す。

## #2295/#2283 結合回帰

7f1a54aのcoreで全make testが成功し、3設定の初期値0を維持した。主試験2,436,750、host868、wait guard123、poll guard572、render fast15,403、統合106件などが成功。H/V549確認・36ROM、video erase240条件、gain cache204framesも含む。

同じcoreで `tests/wait-loops.py --baseline build/hv-decision-source --poll-engine force --poll-retry --video-erase --gain-cache --require-poll-acceleration --require-acceleration --output build/optimization-wait-all` が166条件成功。別の `tests/event-batching.py --baseline build/hv-decision-source --prototype-optimizations --output build/optimization-events` も36条件成功。変更前の固定scalarと全モデルsnapshot・callback・全送出PCMが一致し、ON時の実bulkを要求した。派生cacheや診断counterはemulated stateと区別する。これらは速度測定や物理音声の合格ではない。

## #2296 通常buildの個別測定と採用

通常Sigma、full headless coreで10frame warmup後の60frameを各3回、before/afterの順を交互に計測した。重い回帰試験との同時実行はしていない。`tools/compare_core.py`は新しい3設定をbefore/after別に指定でき、warmup、実進入counter、測定区間のmaster差と実時間比も記録する。counterはwarmup込みであり、区間だけの回数とはしない。

| 候補 | demo fps（before→after） | six-waves fps | Pong fps |
| --- | ---: | ---: | ---: |
| 全3候補ON対旧core | 19.328→21.029 | 59.133→58.401 | 25.620→26.374 |
| pollだけON対同一core/OFF | 19.058→21.183 | 58.602→58.544 | 25.788→25.815 |
| videoだけON対同一core/OFF | 19.194→19.282 | 58.303→58.209 | 25.805→26.639 |
| gainだけON対同一core/OFF | 19.234→19.198 | 59.021→58.847 | 25.676→25.887 |
| 採用poll+video対旧core | 19.410→21.112 | 59.057→58.548 | 25.705→26.009 |

全比較でCPU/master/sample/stack終端が一致した。demoのpollにはwarmup込み69 frame入口、62,553 bulks、573,537反復の実進入があり、#2279で検出した一時busyから通常ROMでも復帰した。video単独ではPongの3回の時間範囲がbefore2.317〜2.343秒、after2.237〜2.274秒と分離した。sixは色付きbackdropでblack erase枝に入らず、改善の対象ではなかった。

pollのdemo改善とvideoのPong改善を採用し、POLL-ENGINE=0（AUTO）、POLL-RETRY=1、VIDEO-ERASE=1を既定とする。PSG-GAIN-CACHEは各ROMの時間範囲が重なり改善を確認できないため0を維持。sixの採用組合せもbefore1.005〜1.026秒、after1.010〜1.039秒で重なり、約0.9%の中央値差を確実な退行/改善と断定しない。この小差を隠して全ROM高速化とは表現しない。全3ROMの実時間達成には不足する。

5比較のraw値・source/Sigma/ROM/tool SHA・終端・counterは `build/optimization-{combined,poll-only,video-only,gain-only,selected}-performance.json`。単独比較は同じ固定 `build/optimization-performance-source` を双方へ指定し、1候補だけONにした。旧core対照は `build/hv-decision-source`、新coreの実装は7f1a54aと同じで設定だけをdriverから指定した。最終採用値の長時間core/window/audioは#2297で再判定する。

既定値切替え後も全make test成功。`build/optimization-adopted-source` を固定し、CPU_Test全16画像が変更前HV0と一致、Pongのcold2×RESET2・各600frame/11地点が全列で一致した。Pongは変更前の正式stock試験の全captureとも一致することを確認した。最終報告は `build/optimization-adopted-cpu/compat-report.json` と `build/optimization-adopted-pong/report.json`。PSGキャッシュは試作として残すが、既定OFFを維持する。
