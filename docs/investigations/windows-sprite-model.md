# Windowsでの既存スプライト取得モデルの隔離評価

> 2026-12-17再測定完了: 他タスク並行の申告前の速度値は履歴として保持する。現在の採否は#2909配下の直列再測定による[新しい速度値と負荷レビュー](windows-speed-remeasurement.md)を根拠にする。画像・state・PCM・profile演算数の確認と、速度の採否を区別する。

2026-12-17、ロク。tque #2895配下 #2896〜#2899。利用者が「既存のスプライト取得モデルも隔離評価する」を選択したため着手した。既定OFFのST0と既存optional ST1を比較し、取得モデルの差と速度の差を分ける。新しい取得モデルやIRQを実装する作業ではない。

対象はWindows/Ryzen 7 7700、After Burner II、押下なし、指定Sigma 0.15.2。source/ROM/binaryは [基準manifest](../task-optimization-baseline.json) と同じ。主目標は実時間比1.0以上、最低速度比1.10以上。ただしCPU待ち等で仕事量が変わるモデル比較を、同値な計算の高速化と呼ばない。既定設定・本体は変更しない。

## #2896 適用条件と比較の限界

08:44 JST開始、終了予定09:00 JST。サブ担当は読取りだけを行い、tque/Git更新や測定はメインだけが行った。

- ST-BEGINは有効化済み、bank0/1、ST/SF非稼働、適切なframe/line、窓適格、SAT/VRAM DMA非稼働を要求する。
- 窓はB=H−16dが非負、F=H+W×dが1365未満、幅512以下かつWIDTH/HV-HDOTS一致、表示区間が同frame内という限定モデル。R10/R11のマスク対象がともにゼロの設定も拒否する。
- 開始後も水平設定、分周、サイズ、表示許可、SM、VSTART、CCONTROL下位bit、revisionの一致とDMA非稼働を要求する。途中変更・取消し・未完成等は従来描画へfallbackする。
- fallbackしても、実行済みのread、open-bus更新、CPU待ち、最後の所有dotは巻き戻らない。ST0と同値に戻ることを保証しない。
- 完全取得部分のみ描画し、取得不足の新IRQやodd blank破損は再現しない。評価枠overflowとは区別する。palette/monoは既存の最終合成に反映する。
- ST1は実取得やfallbackの有無によらずFRAME batch/BRA/POLL/SPINの加速を拒否し、scalar経路を使う。速度差をVRAM取得回数の削減だけに帰属させない。

根拠は `sprite-timed.fs`、`frame.fs`、`wait.fs` と [既存採用範囲](sprite-fetch-decision.md)、[統合検証](sprite-integration.md)、[不足時の判断](sprite-shortfall.md)。これらは限定参照モデルの仕様であり、実機一致の保証ではない。

## #2897 Windowsでの状態・画像・PCM観測

08:44 JST開始、終了予定09:10 JST。最初に既存 `tests/sprite-integration.py` のenabled-cpu-bsyとpublic-step-zeroを指定Sigmaで実行し、各FRAME1/AUTO/FRAME2の状態・callback・PCM一致を確認した。同じSTモデル内の実行エンジン間比較であり、ST0/ST1の同値試験ではない。

次に `tools/sprite_model_probe.py` で固定sourceをbuildへコピーし、read/開始/取消し/cache使用等の計数だけを追加した。4 frameの実行確認後、ST0/ST1をそれぞれ240 frame実行。全frameのscalar、全PCM、最終device配列と6時点（1/60/120/121/180/240 frame）の画像を保存した。計数・ファイル出力を含むため、この実行時間は速度比較には使わない。

| 観測項目（240 frame終了時） | ST0 | ST1 |
| --- | ---: | ---: |
| VRAM read総数 | 19,565,585 | 5,730,740 |
| 描画行数 | 53,796 | 53,796 |
| cache描画行数 | 0 | 53,090 |
| cacheから描いた16画素部分数 | 0 | 234,715 |
| 取得開始試行 / 受理 | 0 / 0 | 53,797 / 53,536 |
| 窓不適格での開始拒否 / DMAによる開始拒否 | 0 / 0 | 261 / 0 |
| 稼働中取消し | 0 | 13 |
| CPU待ち（master clocks） | 1,853,031 | 2,051,592 |
| CPU CYCLES | 28,114,182 | 28,047,995 |
| master clocks | 86,195,613 | 86,195,613 |
| frame末VRAM-OPEN | 0 | 0 |
| SPIN一括実行回数 | 18,622 | 0 |

ST1は約98.7%の行でcacheを使い、実際に取得モデルへ進入した。単にST1を指定しただけの比較ではない。残る706行は従来描画へのfallback。稼働中取消し13件の原因を個別分類したログではなく、開始拒否の分類と混同しない。

保存した6時点の可視画像は同じサイズ・hashで一致した。全240 frameの画像一致を示すものではない。全PCMは両方770,560 bytesだが、最初の差はbyte316,505。RAM・COLOR-EVENTS・NTIMERの最終配列にも差がある。CPU待ち/CYCLESはframe26から、timerはframe99から、SP/IRQ-MASK等はframe100で差を観測した。画像が一致したことだけでCPU・音声・ゲーム動作を同値と判断しない。

frame240のCPU待ち増加198,561 master clocksとCYCLES減少66,187の関係は3倍で、最終master値は同じだった。これは観測した時間配分の違いであり、ST1の実機精度を証明するものではない。frame末のVSTATUS/VIRQとVRAM-OPENに差はなかったが、走査線内の全時刻で一致したという意味ではない。

結果は [状態・画像・PCM観測JSON](../measurements/windows-sprite-model-observation.json)、[既存2 fixtureの結果](../measurements/windows-sprite-model-fixture.json)。raw state/PCM/画像・ROMは `build/windows-st-model-observation/` 内に置き、Gitにはhashと数値の記録だけを追加した。

## #2898 通常速度比較の条件

計数を加えない通常coreを使い、RESET後のST-ENABLEDだけを0/1で指定する。各モデル内でCPU/master/sample終端の決定性を確認し、モデル間の差をエラーとして消さない。warmup120後120 frameをST0→ST1、ST1→ST0、ST0→ST1の3組で測る。実時間比は実際のmaster差から求める。

速度測定は観測用instrumentationを含まない別工程で完了した。既存の固定source/binary/ROMを維持し、以下の数値とモデル差を合わせて判断する。

| モデル | 測定120 frameの秒（3回） | 中央値秒 | 実時間比中央値 |
| --- | --- | ---: | ---: |
| ST0 | 3.511751 / 3.490848 / 3.499266 | 3.499266 | 0.573210 |
| ST1 | 13.925159 / 14.034052 / 13.986591 | 13.986591 | 0.143410 |

ST0/ST1の観測速度比は約0.2502で、ST1は約4倍の時間を要した。1.10倍以上・実時間比1.0以上の両条件を満たさず、実時間到達を目的とする採用は見送る。read削減をそのまま高速化と扱わない。モデル間のCYCLES/CPU待ち/PCM差は上記のとおり残る。

各モデル内の3 runはCPU/master/sample終端が決定的で、通常run全6件の終端が同じモデルの計数付き観測の終端とも一致した。観測コードを外してもCPUの最終時間配分が変わらないことを確認した。rawと集約は [通常速度JSON](../measurements/windows-sprite-model-timing.json)、固定source/driverと各runログは `build/windows-st-model-timing/` に保存した。

再現コマンド（出力先は新規ディレクトリを指定）:

```powershell
python3 tests/sprite-integration.py --sigma 'D:\home\source\zig\forthz\zig-out\bin\sigma.exe' --source build/task-optimization/windows-afterburner-baseline/source --case enabled-cpu-bsy --case public-step-zero --output build/windows-st-model-fixture
python3 tools/sprite_model_probe.py --sigma 'D:\home\source\zig\forthz\zig-out\bin\sigma.exe' --source build/task-optimization/windows-afterburner-baseline/source --output build/windows-st-model-observation --frames 240
python3 tools/task_core_probe.py --sigma 'D:\home\source\zig\forthz\zig-out\bin\sigma.exe' --rom 'roms/After Burner II (Japan) (En).zip' --output build/windows-st-model-timing/run-1-st0 --warmup 120 --frames 120 --runs 1 --variants full --sprite-mode 0
```

速度比較は最後のコマンドのmodeと出力先を切り替えて上記順序で反復する。ST1の画素・PCM・CPU待ちの差を記録済みであり、速度だけで既定ONにしない。

## #2908 ST1のprofile診断（速度値と別の記録）

Sigmaの `--profile` をST1で使い、warmup120とさらに1 frameを進めたprocessの差分を取得した。同じST1の非profile実行とのCPU/master/sample/stack終端は一致し、全差分は非負。frame121のSELF差分合計は92,033,212演算だった。ST0で取得済みの21,296,746演算と同じ区間だが、通常inlineを止める診断値であり、時間割合や採用速度比に変換しない。

| 語 | calls/frame | SELF演算 |
| --- | ---: | ---: |
| ST-STABLE? | 132,049 | 15,845,880 |
| ST-S | 1,455,181 | 11,641,448 |
| DOT-DIVISOR | 536,331 | 6,435,972 |
| HV-HSTART | 257,562 | 6,181,488 |
| REG@ | 795,341 | 3,976,705 |
| ST-NEXT-BOUNDARY | 43,306 | 2,764,152 |

既存ST1では取得条件確認と時刻管理の演算が多いことを確認した。待ち加速の無効化と合わせて今後の設計材料になるが、新しい最適化の効果を示した記録ではない。[profile JSON](../measurements/windows-sprite-model-profile.json)を参照。速度採否は利用者申告を受けて別途再測定する。
