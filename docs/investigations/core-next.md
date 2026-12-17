# 命令実行・周辺クロックの残存負荷と次の改善案

> 現在の扱い: 本書は初期候補の選定履歴。FETCH局所統合は後に不採用、PSGゼロ寄与短絡は現行実装に含まれる。周辺集約も後続の別frame engineへ進んでいる。「次の改善案」を現在の未着手候補として再登録せず、[既存候補と採否の一覧](emulator-optimization-inventory.md)を参照する。

2026-12-13。統合改善後の `build/perf-after/report.json` と生profile、現在の `cpu.fs` / `bus.fs` / `system.fs` / `psg.fs` を照合した調査。今回は実装や追加の性能測定を行っていない。各ファイルのSHA-256は同reportの固定ソースと一致した。既存の改善と基準は[コア性能](core-performance.md)、window / PCM経路は[再生計測](playback-timing.md)を参照。

通常デモの600frame再生は約19.27fpsで、約9.99秒分の生成に31.14秒かかる。約60fpsへは速度約3.1倍、同じ仕事のwall time約68%削減が必要になる。以下の小改善だけでこの差を解消できる根拠はない。

## 根拠と解釈

profileは各5frameで、初期化を含む演算数。Sigmaのprofileはinlineを無効にするため、呼出し数やSELF演算数を通常buildの実時間割合へ変換しない。TOTALには子の演算が重複するので合算しない。生データは `build/perf-after/report-demo-profile.txt` と `report-six-waves-profile.txt`、build成果物はGit対象外。

| word | demo calls | six-waves calls | demo SELF演算数 | six-waves SELF演算数 |
| --- | ---: | ---: | ---: | ---: |
| MACHINE-STEP-BODY | 141,623 | 149,065 | 6,089,784 | 6,409,790 |
| STEP | 141,623 | 149,065 | 4,390,313 | 4,621,015 |
| FETCH | 330,433 | 298,365 | 3,634,763 | 3,282,015 |
| BUS@ | 381,368 | 298,367 | 5,579,235 | 4,475,505 |
| BANK | 385,232 | 298,606 | 3,081,856 | 2,388,848 |
| IRQ-VECTOR | 141,623 | 149,065 | 991,361 | 1,043,455 |
| DEVICE-TICK | 250,434 | 149,344 | 6,824,253 | 4,097,473 |
| AUDIO-TICK | 250,434 | 149,344 | 6,495,974 | 3,972,084 |
| SCROLL-THROUGH | 251,744 | 150,654 | 2,589,269 | 1,585,831 |
| GAIN | 47,952 | 47,952 | 2,469,528 | 2,469,528 |

全体はdemo 102,964,765、six-waves 61,436,579演算。FETCHは命令当たり約2.33 / 2.00回、DEVICE-TICKは約1.77 / 1.00回。demoではI/O同期が多く、`SYNC-CPU` 101,967回、`MACHINE-IO@` 47,095回、`MACHINE-IO!` 3,923回だった。six-wavesのSYNCは279回であり、入力ROMによって負荷の構成は変わる。

両ROMのSAMPLEは3,996回。GAINは1sampleにつき6ch×左右の12回が実行される。demoはch0を設定し、他の5chは無効のままだが、そのゼロ寄与にもGAINの計算が走る。GAINのSELFは全体の約2.4% / 4.0%の演算数であり、それをすべて除去できるという意味ではない。

60frameコア単体のdemoはfull 3.050731秒、no-audio 2.468671秒、no-render 2.295340秒、cpu-devices 1.802719秒。描画と音声を省いた診断条件でも約33.28fpsで、CPU・bus・周辺進行にも残る負荷がある。ただし描画の省略はcollision / overflowイベントも変える。差は加算できず、通常実行の速度上限を証明する値でもない。

## 候補A: FETCHのmapped memory経路を小さくする

次のCPU側実験として採用する候補。ROM / RAM / open-bus配列から読む経路では、現在のMPRとREAD-BANKSをその都度使い、FETCH内部でPC読取り・アドレス変換・読出し・16bitのPC更新をまとめる。I/Oを示すbankは従来のBUS@へ渡す。命令cacheや永続page pointer cacheは今回の候補に含めない。

狙いは全命令とoperandの読出しに重なる小さな処理の削減。既存BANK / BUS@が通常buildでinlineされる可能性があり、profileのcall削減だけでは採用しない。通常buildの実測で改善がなければ変更を残さない。

保持すべき挙動:

- logical addressの16bit mask、8KiB page選択、offset、PC wrapを現在と同じにする。FETCH16の2byteは各々のMPRで読むため、page境界や`$FFFF`越えを一括host word読出しへ置き換えない。
- TAMによる次fetchからの切替え、TMAのlatch、ROM鏡像、384 / 768KiBの特殊配置、RAMの自己書換え、未割当領域の255を保つ。
- 現在のテストはMPRを直接`C!`でも更新する。MPR更新をTAMだけで捕捉するcacheはこれを壊す。LOAD-ROM / MAP-CART / BUS-RESETによるmapping更新も即座に反映する。
- I/O上の実行アドレスはIO@の同期、読出し副作用、例外、PC更新の順序を従来経路で保つ。ROM用fastpathをI/Oにも適用しない。
- opcode dispatch、CYCLES、TRANSFER flag、命令境界のIRQ samplingを変更しない。

必要な回帰は、既存CPU / bus / cartridge試験に加え、各MPR境界でのopcodeとoperand fetch、`$FFFF` wrap、RAM自己書換え、TAM直後の現在page切替え、直接MPR書換え、I/O fetchの呼出し順・THROW。提供CPU_Testは既存と同じ入力列・終了状態・画像を比較し、ホームブリューは同じ入力scenarioを使う。通常buildで固定ROM / 固定source / 同一Sigmaのbefore/after各3回を直列測定し、CPU終了状態、master clocks、sample数、画面・PCMの一致を確認する。

## 候補B: ゼロの音声寄与に限り左右GAINを省く

次の周辺側の小実験として採用する候補。SAMPLEで得たCHANNEL-SAMPLEが厳密に0の場合だけ、そのchの左右GAINと乗除算・加算を省く。0と判定されなかった値は既存の計算順序のまま扱う。永続gain cacheは導入しない。

ch無効時だけでなく、波形 / DDAが中心値16のときも寄与は0。GAINはregister参照と算術のみであり、0の寄与計算を省くこと自体はwave / noiseの時刻を進めたり状態を変更したりしない。demoの無効5chが有力な対象だが、6chすべて動くROMで同じ短縮を見込まない。

保持するのはPSG-SYNC、wave / noise / LFOの進行、48kHz sample deadline、両側のS16飽和とbyte出力、SAMPLE-COUNT、PCM-FULLの呼出しと例外。sampleそのものやPSGの時間進行を省略してはいけない。永続cacheならBALANCEやPSG!の直接更新も含めた失効管理が必要になるため、より小さいゼロ寄与分岐を先に試す。

必要な回帰は既存のper-clock音声参照とのPCM比較、fragmented AUDIO-TICKと大tick、全ch無効、全ch中心値、ゼロと正負の混在、左右pan / mute / volume、DDA / noise / LFO、飽和、PCM容量境界とsink例外。全内部PSG状態とPCM bytesが一致する旧SAMPLEとの直接比較を追加する。demo / six-wavesの通常buildで個別に測り、片方の改善を全ROMへ一般化しない。

## 今は省かない進行とIRQ判定

DEVICE-TICKは単なるclock加算ではない。timer / audioを進め、line境界で分割し、CPU VRAM要求とDMAを仲裁し、VIDEO-LINE、scroll latchを処理する。I/O前後のSYNC-CPU / VIDEO-WAIT、block転送のbyte間進行、VRAM consumer waitによる3master進行を保つ必要がある。

特に`DEVICE-TICK 0`を一律にreturnする変更は採用しない。elapsedが0でも、直前のregister書込みでscroll thresholdが変わった場合のlatchや、dot divisor変更で既存DMA clockが新periodに達した場合の処理があり得る。まず0tick頻度と状態別の安全条件を観測し、現在の動作との比較を作る必要がある。profileのDEVICE-TICK回数だけから0tick回数は分からない。

IRQ-VECTORは毎命令呼ばれるが、FI時の早期returnをすでに持つ。TIMER / VDCのmask・優先度、CLI / PLP / RTIの次の命令境界、転送中に立ったIRQを転送終了後に扱う順序を保つ。IRQ確認を1frameごとに減らす案は採用しない。SELFはdemo全体の約1%の演算数であり、まずFETCHや周辺の反復処理を調べる。

さらに大きな改善として、観測可能な次のeventまで周辺tickを蓄積する設計は考えられる。ただし次のsample、timer、line / scroll、DMA完了、CPU VRAM要求、I/O同期の最小期限を扱う必要がある。命令を無条件にまとめるとIRQやwrite-before-latchを変える。これは上記の小実験と分け、仕様整理・期限計算・scalar対照・ROM回帰の子作業を持つ設計課題とする。

## 次の実施順

FETCHのmapped経路と音声ゼロ寄与短絡は別ファイルで独立に試せる。互いの変更が入る前のsourceを固定し、回帰と単体実測を済ませた後、統合状態を同じ条件で再測定する。CPUを使う性能測定は直列にし、profileではなく通常buildのwall timeを採否に使う。どちらも意味を保持した小改善であり、約60fpsの達成を今回の調査成果としては主張しない。
