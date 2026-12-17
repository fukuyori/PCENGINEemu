# 残る通常Forth演算の削減契約（#2300）

> 現在の扱い: 本文は1874131基準の初回比較とsolid採用までの履歴。その後a4d376aでregister行処理等と組み合わせたPSG共有計算が採用されたため、「cacheなしgain共有は本体未反映」という初回結論だけで現行コードを判断しない。[後続の採用記録](steady-71c73d6.md)と[現行候補一覧](emulator-optimization-inventory.md)を参照。

2026-12-14。基準は1874131。追加候補は#2299配下へ実装前に登録した。#2297のCPU専有計測中は設計・試験準備だけを行い、CPUを使う試験・microbenchmarkは同時実行しない。元coreを変更せず、隔離copyへ1候補ずつ適用して比較する。対象は通常Sigma/Forthであり、外部Sigma本体や既定binaryを変更しない。

根拠は#2280の固定source profileと#2296の適用範囲である。PongはNZ10,426/FLAG!23,817/IRQ-VECTOR31,009 calls、DRAW-BG約139万SELF/1frame、sixはGAIN9,294 callsだった。profileはinlineを止めたVM演算数で、今回の採用後coreのwall時間内訳とは呼ばない。PongのCPU命令列は既存の終端・全capture一致を維持しており、命令の省略・乱数待ちskipを新候補へ混ぜない。

## #2301 CPU

NZは入力を255でmaskした返値と、PのN/Z以外の全bitを保持する。2回のFLAG!によるPのread/modify/writeを、同じN/Z値を合成した1回のP更新へまとめる。CPU-only構成も同じ純CPU語だけで動くことを要求し、READ-BANKS等の機械固有依存を加えない。

IRQの空判定は既存のFI判定の**後**に置く。FI=1のROMへ新しいdevice読出しを足さない。TIMER-IRQとVIRQが両方厳密0なら元のIRQ-VECTORも0になるため早期returnできる。非zeroの場合の優先順位、IRQ-MASK、FI変更とraw IRQ値は旧式へ戻し、ACKや時間進行を加えない。2案は単独でも測る。

独立oracleはNZの全256byte×全256P、16bit外/負入力とPの上位bit保持、IRQのFI/両source/mask/同時発生/優先順位の組合せとする。変更前coreとの全state/callback/PCM比較とCPU-onlyの外部627,508 vectorsを最終採用前に実行する。FETCHは[過去の不採用](fetch-performance.md)を維持し、本候補と混ぜない。

## #2302 色付き非表示行

#2293の黒ERASEはsix-wavesの色付きbackdropに適用されなかった。eventなし・表示無効行に限り、計算済みpacked色を先頭へL!し、完成済みprefixを非重複MOVEで倍増copyする。幅1〜512、最後の端数、mono変換、indexed clear、行外sentinelを維持する。palette event、表示有効行、対象外幅は旧経路。VRAM読出し・sprite評価・IRQは変更しない。

前回の96条件goldenに加え、専用zero/blank fixtureで非zero色・mono・12幅の全byteとexact VRAM read列を比較する。microの比率だけで採用せず、six以外の通常ROMも測る。

## #2303 背景展開

full8pixelかつcol0の通常palette（0〜240、16刻み）だけを、16palette×256packedbyte×2cellの64KiB固定表で2画素ずつ展開する。nibble0は常に透明index0を保持する。部分tile、行端、範囲外raw paletteは旧loopを使う。

VR@によるBAT/plane取得は同じ順序・同じ回数で実行し、取得済みpacked値のhostメモリ展開だけを置換する。表は定数変換でありVRAM内容cacheではない。DRAW-BGが行頭でclearする範囲、BXR/scroll、VM/CM、HV timed cropとRAW WIDTHを維持する。golden/exact read列に加え、全palette×packedbyteの独立展開値、partial widthとraw範囲外fallbackを検証する。表生成の起動costもcold計測へ含める。

## #2304 cacheなしgain共有

効果を示せなかったPSG index cacheを既定採用せず、元の2回のGAINで重複するmaster/channel balanceとALの取得・計算を左右で共有する。PCM-FULLと容量再確認の後にlive master levelを取得し、各chのvalが非zeroの場合だけlive AL/CBとATTENUATIONを読む。表の直接変更、callbackによるregs/table/RESET/THROWを反映する。public GAINは維持し、符号floor、left/right mix順、val0短絡、全wave/noise/LFO時計を変えない。

独立audio/audio-tick/levels/mixedとraw-table/callback fixtureを再利用する。新しいcache key・失効状態を作らず、通常3ROMで効果と退行を測る。

## #2305 採否

固定した1候補ずつの通常buildを、同じ3ROM・warmup10+60frames・交互3回で比較する。無効設定のsafe fallbackと、採用前scalar/画素/全PCM/例外の独立試験を要求する。CPU変更は外部全vectorも対象。明確な退行や意味差のある候補は採用しない。採用を結合した後は全make、CPU_Test/Pong再現性、600frame core/window音声のgateを更新する。全ROM実時間未達は専用gate #2194を未完了に保ち、測定・再判定作業の完了と分離する。

## 隔離比較結果（#2301〜#2304）

4分類・5単独候補と全結合を隔離copyで実装した。`tools/forth_candidates.py --source build/optimization-adopted-source`で再生成でき、元のemu/pceは変更しない。全source/generator SHAは各candidate.jsonへ保存する。

CPUは2候補とも独立NZ65,586条件・IRQ1,152条件で成功。NZ変更のCPU-only外部627,508 vectorsも失敗0。描画2候補は各96条件・1,879,648 golden bytesと、各336条件の全画素/状態/行外sentinel/exact VRAM read列が一致した。背景の変換表4,096 entriesはPython期待値にも一致し、範囲外raw paletteのfallbackを含む。PSGは独立audio12,746/tick2,047/levels26,944 frames、mixed21条件、raw/callback204framesが成功。結合coreも変更前scalarに対するwait166条件・event36条件で全state/画素/全PCM/callback/例外が一致した。

同じ1874131基準で通常buildの10+60frame・交互3回を比較した。

| 候補 | demo fps（before→after） | six-waves fps | Pong fps |
| --- | ---: | ---: | ---: |
| NZ一括更新 | 21.116→20.852 | 57.890→59.087 | 26.634→27.166 |
| IRQ空判定 | 21.116→21.092 | 58.935→58.777 | 26.541→26.835 |
| 色付きsolid fill | 21.049→20.956 | 58.532→64.430 | 26.448→26.583 |
| 背景2画素展開 | 21.139→20.222 | 59.193→59.467 | 26.685→26.625 |
| cacheなしgain共有 | 20.952→20.905 | 58.711→59.903 | 26.137→26.112 |
| 全結合 | 20.866→20.602 | 59.047→66.268 | 26.738→27.445 |

全てCPU/master/sample/stack終端は一致。背景tableはdemoの3回がbefore2.824〜2.870秒、after2.952〜3.057秒と明確に遅いため不採用とする。solid fillはsixでbefore1.020〜1.025秒、after0.922〜0.954秒と分離して改善した。その他の小差は測定範囲が重なるため、この3回だけで改善と断定しない。隔離比較自体は完了し、最終採否・採用後回帰・長時間gateは#2305で扱う。

rawは `build/next-{cpu-nz,cpu-irq,solid,bg-pair,gain-pair,all}-performance.json` と各専用試験report。主要性能値・source/ROM/Sigma/tool SHAは[比較JSON](forth-candidates-results.json)へ保存した。外部vectorはMITの固定revision `4ce378e04e243437e6f74dfe76c3cb7c70e45bf1`、opcode当たり2,500件で、以前と同じ長大block-transfer除外条件を適用した。素材をGitへ追加しない。

## #2322/#2323 採用と全回帰

色付きsolid fillだけを採用した。CPU NZ/IRQとcacheなしgain共有は小差・範囲重なりのため見送り、背景tableは明確な退行で不採用。これらの候補は隔離生成器と比較結果だけを残し、CPU/PSG本体へ適用していない。

採用版でも全make test成功。独立NZ65,586/IRQ1,152確認をmake testへ追加した。`build/solid-adopted-source` の固定coreでCPU_Test670frameの全16画像と、Pong cold2×RESET2・各600frame/11地点の全captureが1874131の採用前結果と一致した。報告は `build/solid-adopted-cpu/compat-report.json` と `build/solid-adopted-pong/report.json`。正常幅だけをSOLID-RGBへ送り、event枝・表示有効行・無効幅は旧経路、VRAM read/評価と全emulated stateを維持する。#2324で同じcoreの600frame core/window音声を再判定する。
