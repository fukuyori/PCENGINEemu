# Windows通常Forth処理の残負荷と改善候補

> 現在の採否は[既存候補一覧](emulator-optimization-inventory.md)を参照。本文末尾の取得モデル評価は後に実施済みで、ST1は[Windows直列再測定](windows-speed-remeasurement.md)でも不採用。本文の「次の判断事項」を未着手の評価指示として読まない。

> 後続#2914: [通常処理の削減余地の再調査](windows-core-cost-screening.md)で、frame121〜240全体のprofileと背景/sprite/合成の除外診断を追加した。今回の範囲では大幅改善の根拠を得られず、Forth本体実装には進まない。

> 2026-12-17再測定完了: 他タスク並行の申告前の速度値は履歴として保持する。現在の採否は#2909配下の直列再測定による[新しい速度値と負荷レビュー](windows-speed-remeasurement.md)を根拠にする。画像・state・PCM・profile演算数の確認と、速度の採否を区別する。

2026-12-17、ロク。tque #2890配下 #2891〜#2893。主対象はWindows/Ryzen 7 7700、After Burner II、押下なし。Sigma 0.15.2、ROMとcoreのhashは [基準manifest](../task-optimization-baseline.json) と同じ。実時間比1.0以上という目標を維持する。通常coreの既存測定は約0.57で、必要速度比は約1.75。

PSG・映像のタスク化は [前回の判断](task-optimization.md) で見送り済み。今回は通常Forth処理の反復削減を調査し、効果なし・判断不能なら本体へ実装しない。Sigma本体や取得モデルを変更する前提で着手した調査ではない。

## #2891 Sigmaのprofileによる診断

08:34 JST開始、終了予定08:55 JST。`--profile`を使い、warmup120 frameだけを実行したprocessと、さらに1 frameを進めたprocessの語別calls/SELF/TOTALを差し引いた。別processの非profile実行で同じ121 frameのCPU/master/sample/stack終端と一致することを確認した。profile実行と非profile実行の速度は比較しない。

初回の集計は生成driver名が違う同じ語を別項目にしたため、負の差分を検出して停止した。生ログでファイル名の違いを特定し、生成driverのパスだけを正規化して再集計した。ソース位置を保持し、別ファイルの同名語を混ぜない。元の失敗report・実行tool・全driver・stdout/stderrはbuild内に保持。CPU実行を繰り返さず、保存済みdriverと固定source/ROM/binaryを照合したログを使った。

対象はframe121のみ。差分SELF合計は21,296,746 VM演算。通常inlineを無効にするprofileの演算密度であり、通常実行の時間割合ではない。TOTALは子語を含むため合算しない。

| 語 | calls/frame | SELF演算 | TOTAL演算 |
| --- | ---: | ---: | ---: |
| RENDER-LINE | 224 | 1,829,195 | 8,653,284 |
| VR@ | 108,616 | 1,629,240 | 1,629,240 |
| DRAW-BG | 224 | 1,407,540 | 2,322,132 |
| SPRITE-PIXEL | 21,882 | 1,006,572 | 2,975,952 |
| DRAW-SPRITE | 957 | 955,801 | 3,983,313 |
| DEVICE-TICK | 29,810 | 847,783 | 15,562,062 |
| AUDIO-TICK | 29,810 | 791,086 | 1,322,419 |
| MACHINE-STEP-BODY | 18,335 | 788,405 | 20,677,448 |
| CPU-VRAM-BUS-TICK | 30,008 | 575,460 | 3,636,552 |
| BLOCK-MOVE | 62 | 152,044 | 4,714,900 |

全差分は [測定JSON](../measurements/windows-afterburner-profile.json)。CPU/clock/sampleの終端一致は確認済みだが、画素と全PCMの一致試験ではない。1 frameの観測を全場面の負荷として一般化しない。`--trace`やステップ実行は使っていない。動作差が発生した場合に最初の差を特定する用途とし、速度の採否は通常実行で行う。

再現:

```powershell
python3 tools/task_profile_probe.py --sigma 'D:\home\source\zig\forthz\zig-out\bin\sigma.exe' --source build/task-optimization/windows-afterburner-baseline/source --output build/task-optimization/windows-afterburner-profile --warmup 120 --frames 1
```

出力先は未使用ディレクトリとする。`--source`は先の通常core測定で保存したsourceと `build/input.pce` を含む固定copy。ROMはGitに含めない。新規checkoutでは先の `task_core_probe.py` の手順から準備する。

## #2892 現行ソースと過去の不採用案

08:34 JST開始、終了予定08:50 JST。サブ担当は読取り調査だけを行い、変更・測定・tque/Git操作は行っていない。FETCH局所統合、NZ/IRQ小変更、背景2画素展開表は既存の不採用理由を確認し、そのまま再試作する候補から外した。

| 候補 | 過去案との差 | 維持する動作・既存fixture | 現時点の判断 |
| --- | --- | --- | --- |
| VRAM仲裁を次のservice候補edgeまで進める | 既存の初期delay/HSYNC prefixの後を対象にする | read優先、DMA最終edge、SF/ST所有、scroll、待ち時間。vram-bulkの1master参照、vram-access、sprite-bus/chunks | CPU-VRAM-BUS-TICK全体は多いが、実際の1master DELAYS/SLOTは3,200回。busyなしの即時return等をまとめて削れるとはしない。大きな通常時間削減の根拠は未取得 |
| spriteの16画素片ごとにアドレス計算を外へ出す | 背景展開表やSCによる取得回数削減ではなく、同じVR@列のままループ不変計算を移動する | crop外readを増やさず、wide片側残存、flip/pair、collision/overflow。renderのexact read列、sprites/sprite-decode、render-fast/overlay | 呼出し密度21,882回で候補になる。ただしVR@とdecodeは残るためSPRITE-PIXELのTOTALを全削減量とみなさない。全体1.10倍以上の根拠は未取得 |
| BLOCK-MOVEの種別判定をbyte loop外へ出す | FETCH/NZ/IRQとは異なる、5転送種別のloop分離 | 17cycles、各byteのBUS順と6cycles、wrap/overlap、stack、転送後IRQ。timingのtransfer/lifecycle、vram-access | SELF152,044演算に対しTOTALの大半はbus/周辺処理。TOTALを種別判定の削減量として扱わない。最初の実装対象には選ばない |

## #2893 候補の選定と合格ライン

読出し回数・順序を保つ上記3案について、現時点で全体速度比1.10以上を裏付ける通常測定はない。大きなTOTALや演算数だけを理由に本体へ適用しない。実時間到達には約1.75倍が必要であり、小差を積み上げれば届くと推定しない。

spriteは1画素ごとに同じplaneを読み直すため、16画素片の面wordを取得してから展開する案は、上記アドレス計算移動より広い変更になる。既に `sprite-cache.fs` の明示的な静的snapshotと `sprite-timed.fs` の任意取得モデルがある。これらは未実装機能として再提案しない。

現在の既定はST0で、通常rendererの読出し回数・順序を [render.py](../../tests/render.py) のexact traceが検証している。静的cacheは読出し回数とVRAM-OPENの履歴を変え、timed取得はCPU待ちや途中writeの扱いも変える。[既存cache設計](sprite-fetch-cache.md) と [統合判断](sprite-integration.md) にもその違いが明記されている。単なる処理の書換えとして既定ONにしない。

既存の取得モデルとread traceを維持する候補として、spriteの行base計算の移動を#2894へ切り出して隔離比較した。通常coreの速度比1.10以上、before/afterの時間範囲分離、他の代表ROMの時間中央値増加2%以内・明確な退行なし、画素・状態・exact read列一致を採用条件として測定前に固定した。実時間到達の約1.75倍という全体目標は変更していない。

## #2894 sprite行base計算の隔離比較

08:39 JST開始、終了予定08:55 JST。本体の `emu/pce` は変更せず、`tools/sprite_row_candidate.py` で固定coreからbuild配下へコピーした。DRAW-SPRITEで縦flipとサイズによるpattern調整後にrow baseを計算し、各画素はcol由来の部分offsetだけを加える。VR@の2回/4回の読出し順、crop、横flip、wide片側残存、pair、collision/overflowと、公開SPRITE-PIXEL/TWOは維持した。

先に `tests/render.py` を同じSigmaで実行し、96ケースの1,879,648 golden bytes（画素、状態、exact VRAM read列）が一致、stack 0を確認した。読取りレビューでも到達範囲のアドレス式と制御が同値であることを照合した。全画素crop外のspriteでも新base算術が一度行われる点は性能測定で扱った。

次に通常Sigma、AUTO/AUTO、warmup120後120 frame、3回ずつ順序交互で比較した。profileは付けていない。

| ROM | before中央値秒 | after中央値秒 | 速度比 |
| --- | ---: | ---: | ---: |
| demo | 1.907305 | 1.914900 | 0.9960 |
| six-waves | 0.727571 | 0.722773 | 1.0066 |
| After Burner II | 3.487706 | 3.479259 | 1.0024 |

全18実行のROM別CPU/master/sample/stack終端と最適化counterが一致した。After Burner IIの時間範囲はbefore3.474901〜3.568684秒、after3.460507〜3.524436秒で重なり、約0.24%の中央値差は確実な改善としない。速度比1.10にも届かないため **不採用** とした。既定core・取得モデル・設定は変更していない。全make回帰や長時間音声試験は、採用しない候補について追加実行していない。

生値とhashは [性能JSON](../measurements/windows-sprite-row-performance.json)、[描画一致JSON](../measurements/windows-sprite-row-render.json)。固定candidateは `build/windows-sprite-row-candidate/`、描画試験は `build/windows-sprite-row-render/`。測定終了後にも本体coreとSigmaのhashが固定値のまま一致することを確認した。

再現:

```powershell
python3 tools/sprite_row_candidate.py --source build/task-optimization/windows-afterburner-baseline/source --output build/windows-sprite-row-candidate
python3 tests/render.py --sigma 'D:\home\source\zig\forthz\zig-out\bin\sigma.exe' --baseline build/task-optimization/windows-afterburner-baseline/source --candidate build/windows-sprite-row-candidate --output build/windows-sprite-row-render
python3 tools/compare_core.py --sigma 'D:\home\source\zig\forthz\zig-out\bin\sigma.exe' --baseline build/task-optimization/windows-afterburner-baseline/source --candidate build/windows-sprite-row-candidate --baseline-mode auto --mode auto --warmup 120 --frames 120 --runs 3 --rom build/task-optimization/windows-afterburner-baseline/source/build/input.pce --output build/windows-sprite-row-performance.json
```

出力先は既存の測定を上書きしない新規ディレクトリ・ファイルを指定する。build内ROMはGitへ追加しない。

## 次の判断事項

read traceを保つこの候補には有効な改善が見られなかった。別案として、既存のsprite cache/timed取得モデルを性能も含め評価することは考えられる。ただし取得回数・時刻、VRAM-OPEN、途中write、CPU待ちの扱いが変わるため、従来のread trace一致を採用条件にした局所最適化とは分ける。

推奨案は、取得モデル変更を含む評価へ対象を広げるかを利用者に確認すること。その場合も既定ONや本体変更から始めず、既存実装の隔離評価、画像・IRQ・CPU待ち・open-busの差と適用条件を先に整理する。速度改善は未確認であり、評価対象を広げることを採用決定と同一視しない。
