# Windows通常処理の削減余地の再調査

2026-12-17、ロク、tque #2914。10:20 JST開始、終了予定10:45 JST。

今回の範囲では、意味を保ったままWindows/After Burner IIを実時間へ到達させる新候補は見つからなかった。本体・既定設定・Sigmaは変更しない。これはForthでの改善が不可能という証明ではなく、下記の候補を実装へ進める根拠が不足するという判断である。

直前の[直列再測定](windows-speed-remeasurement.md)では通常実時間比0.572、必要速度比1.749。最低速度比1.10に加え、主対象の最終実時間比1.0以上を要求する条件を維持する。既存の行base候補、ST1、PSG/映像タスク化の不採用理由を取り消したり、同じ試作を繰り返したりしない。

## 確認方法

固定core・ROM・Sigmaは[基準manifest](../task-optimization-baseline.json)と同じ。Sigma実行ファイルは表示0.15.2、SHA-256 `02685b3ad028dbab0751a9eee9d3d7f24ca58df56c9b46aba4f109414fe1aec7`。Windows/Ryzen 7 7700、入力なし、既定AUTO/ST0、warmup120後120 frameとした。

1. 現行CPU・bus・video・system・vram・frame・waitと既存の不採用記録を照合した。
2. 本体を書き換えず、build配下の診断driverで背景描画・sprite描画・画素合成を個別に省き、通常VMで各3回、順序交互に測った。
3. 速度測定終了後、Sigmaの `--profile` を別実行した。warmup120と240 frame終了時の累積値の差から、frame121〜240のcalls/SELF/TOTALを取得した。同じ240 frameの非profile実行とのCPU/master/sample/stack終端一致を確認した。

速度測定・profile・テストは直列に実行した。profileは通常inlineを止めるため、演算数を通常実行の時間割合へ換算しない。TOTALは子語を含み、合算しない。

## 描画処理を省く診断

`tools/core_cost_probe.py`を追加した。画素合成を省く診断でも背景/sprite評価と読出しは実行し、palette/control eventは最終画素相当のphaseまで反映する。背景を省く診断はBG-LINEを消去し、spriteを省く診断はSP-LINEとcountを初期化する。

これらは未完成の診断であり、採用可能な高速化ではない。画素・VRAM read列/open-bus・collision/overflow等を変え得る。省いた処理に加えて後続処理量も変わるため、差を独立した費用や厳密な速度上限とは扱わない。

| 条件 | 秒の中央値 | 秒の範囲 | 実時間比中央値 |
| --- | ---: | --- | ---: |
| 通常 | 3.481859 | 3.471000〜3.545701 | 0.576075 |
| 最後の画素合成・index/RGB出力を省く | 3.196603 | 3.172333〜3.197856 | 0.627483 |
| 背景描画を省く | 3.132899 | 3.129597〜3.137935 | 0.640242 |
| sprite描画を省く | 2.735061 | 2.732229〜2.737799 | 0.733371 |

全12 runでCPU/master終端とsample数192,640、stack 0が一致した。診断ごとの終端は3回とも決定的だった。ただし、これは全時刻の状態・画像・PCM一致ではない。音声デバイス・window・出力ファイル処理は速度区間に含めていない。

spriteが比較的大きい候補として残ったが、丸ごと省いた診断でも実時間には届かなかった。背景や合成についても同様であり、単独の局所書換えを実装へ進める根拠は得られなかった。個別の差を足して、複数変更で目標に届くと推定しない。

測定中の全体CPUは平均9.60%、最大17.52%。記録した個別外部processは最大1.25%で、半logical core相当3.125%超は観測しなかった。外部process合計最大6.63%、未帰属最大9.28%でreview flagは立っており、消していない。短命・照会不能process、周波数変動、I/O競合の不存在は保証できない。負荷ゼロやCPU専有の測定と表現しない。

[診断の生値・固定hash](../measurements/windows-core-cost-diagnostic.json)、[匿名化した負荷記録](../measurements/windows-core-cost-load.json)。process名/PID、driver、stdout/stderr、ROMは `build/windows-core-cost-20261217/core-cost/` に保持し、Gitへ追加しない。

## 120フレーム全体のprofile

SELF合計2,487,964,971 VM演算。下表は合計値であり、秒や時間割合ではない。

| 語 | calls/120 frame | SELF演算 |
| --- | ---: | ---: |
| RENDER-LINE | 26,880 | 216,924,322 |
| VR@ | 12,517,314 | 187,759,710 |
| DRAW-BG | 26,880 | 168,279,150 |
| SPRITE-PIXEL | 2,492,166 | 114,639,636 |
| DRAW-SPRITE | 123,329 | 111,952,962 |
| DEVICE-TICK | 3,501,487 | 99,630,671 |
| AUDIO-TICK | 3,501,570 | 92,961,780 |
| MACHINE-STEP-BODY | 2,154,032 | 92,623,376 |
| ST-BUS-TICK | 3,923,191 | 90,233,393 |
| BUS@ | 5,705,182 | 85,563,462 |
| CPU-VRAM-BUS-TICK | 3,525,997 | 68,092,343 |
| STEP | 2,154,341 | 66,784,571 |
| BLOCK-MOVE | 7,608 | 18,251,664 |

従来のframe121だけの観測と同じく、描画・CPU・メモリ・同期に演算が分散している。BLOCK-MOVEのTOTALは575,043,212だが、バスI/Oと周辺進行、そこからの描画も含む。転送種別の判定をloop外へ移すだけでTOTALが消えるとは考えない。

[全差分と非profile対照の終端](../measurements/windows-core-cost-profile.json)。rawは `build/windows-core-profile-120frames-20261217/`。profileでは速度を判定しない。trace/stepは今回は使用していない。動作差の発生を調べる試作には進んでいないためである。

## ソースを照合した候補と見送り理由

| 候補 | 確認した制約と今回の判断 |
| --- | --- |
| spriteのplaneを片単位で読み、decodeをまとめる | 通常rendererは画素ごとにVR@を呼ぶ。取得回数削減は既存exact read契約を変える。既存cache/ST1の評価は済んでおり、新機能として作り直さない。sprite丸ごと除外の診断だけでも主目標に届く根拠はない |
| 背景・合成の統合、index/RGB出力削減 | PIXELS/FRAME-RGB、palette event/mono、優先順位を維持する必要がある。背景は既にtile単位展開、合成にはsprite無し行の経路がある。各除外診断から、さらに大きな統合書換えへ進める根拠は得られなかった |
| FETCH/BUSのpageや命令列をcacheする | BUS@はlive MPRとREAD-BANKSを参照する。CPU単独構成、公開配列変更、IO hookが見るPCとTHROW順序を維持する条件が必要。既存FETCH局所化は全体寄与が小さく不採用済み。新しいcacheの失効・guard費用込みの大幅改善は未検証で、追加実装しない |
| CPU命令や転送をまとめる | STEPはOPS EXECUTE、転送は各byteのBUSアクセスと6cycleのBLOCK-TICKを持つ。BRA/POLL/SPINやframe集約は既存機構である。汎用命令列の合成にはI/O・IRQ・callback・例外時点を保つ別設計が必要で、その効果の根拠は得られていない |
| 周辺のzero tick、時刻・仲裁検査を広く省く | zeroでもscroll/DMAが動く反例が既存記録にある。初期delay・HSYNCの一括進行、audioの短tick経路は既に実装済み。単純な検査削除として扱わない |

参照: [FETCH不採用](fetch-performance.md)、[合成の既存短絡](render-fastpath.md)、[zero tickの反例](device-tick-profile.md)、[待機集約の意味保存と性能](event-batching.md)、[ST1評価](windows-sprite-model.md)。旧Linux速度値は今回のWindowsの効果予測へ流用しない。

## 採否と次の利用者判断

今回確認した範囲では、必要な大幅改善を裏付ける新候補がないため、Forth本体の書換えへ進まない。意味保存試作の採用候補がないので、全回帰や長時間音声試験を追加実行したとはしない。実時間到達という目標も達成扱いにしない。

次の選択肢は、Sigma本体側で通常VM実行の実CPU時間を調べる計画へ対象を広げるか、この調査を終了するかである。推奨は前者の**読取り・計測調査まで**。複数経路に共通するVM処理を調べる価値はあるが、VMが主ボトルネックであることや、1.75倍の改善可能性はまだ確認していない。

追記: レモンが前者を選択し、#2915で[Windows Sigma VMの実行位置](windows-sigma-vm-sampling.md)を調査した。既知ビルドの詳細サンプリングに続き、利用者の現行exe/ソース同一・フルサイズ構成の確認を反映した。生成元情報待ちは解除し、既存cacheの関数情報を使って固定exeそのものを直接観測した。具体的な改修へ進める効果根拠はまだ得られていない。

前者を選ぶ場合も最初にするのは同じPCE workloadの実行時サンプリングと、VM dispatch・語呼出し・locals・メモリアクセス等の時間の所在の確認である。Sigmaソースの修正・既定binary置換・native backend再開はこの判断に含めず、効果見込みを示してから別途決める。既存nativeをONにするだけの案は[過去の進入0の記録](sigma-native-trial.md)と区別し、再び有効策として扱わない。

現在参照しているSigmaソースHEAD `1ebef4af1f6ae4713af9ce15a7d7a2860543969a` の通常inlineは `src/core/inline_calls.zig` の最大4 Op・locals無し・直線的短語に限定されることを読取りで確認した。これを広げるだけで速くなるとは判断していない。当初は表示0.15.2の固定実行ファイルとソースの対応を未確定としたが、後続#2919で利用者の同一ソース・フルサイズ構成という確認を反映し、固定実行ファイルそのものの観測まで進めた。

## 再現

出力先は新しい名前を指定する。固定sourceとbuild内ROMを持たない環境では、先に[基準測定](task-optimization.md)の準備を行う。

```powershell
python3 tools/windows_speed_remeasure.py --stage core-cost --sigma 'D:\home\source\zig\forthz\zig-out\bin\sigma.exe' --output build/windows-core-cost-NEW
python3 tools/task_profile_probe.py --sigma 'D:\home\source\zig\forthz\zig-out\bin\sigma.exe' --source build/task-optimization/windows-afterburner-baseline/source --output build/windows-core-profile-NEW --warmup 120 --frames 120
```

2コマンドを同時実行しない。診断ツールの構文検査・実際の `--help`、warmup1+1 frameの全4条件の実行確認後、上記の通常測定を実施した。測定後もcore・Sigma・ROMのhash一致を確認した。
