# 連続音声の合格基準と測定範囲（#2181）

2026-12-15。判定機はApple M5（[realtime-gate-m5.md](realtime-gate-m5.md)）。測定は`tools/playback_probe.py --native-display --mode audio`、判定は`tools/audio_gate.py`（ROMを実行せず、probeのreport.jsonだけを読む）。

## 測定範囲

- 起動区間: 最初の60 frame（約1秒）。underrun episodeは記録するが合否に含めない。
- 定常区間: 61 frame目から最後まで。合否はここで判定する。
- 終了処理（drain・close）はprobeの測定外。
- 長さ: #2183・#2184では1本10分（36000 frame）。probeの上限は40000 frameへ広げた。

## 合格条件（定常区間、全runで満たす）

| 項目 | 条件 | 理由 |
| --- | --- | --- |
| underrun episode | 増加0 | 供給が途切れていない |
| queue量 | 最小でも800 sample frame（1 video frame分）以上 | 途切れの直前まで減っていない |
| 遅れのずれ | 開始時との差が±100 ms以内 | 音声と壁時計が同期し続けている。device queue（8192 frame、約170 ms）より小さく取る |
| PCM API | write/wait/queryエラー0、wait timeout 0 | |
| 音声device | 開けて実際に書き込んでいる | 無音化して合格にしない |

## 判定に含めないもの（記録のみ）

- 起動区間のunderrun。#2182で減らすが、合否には使わない。
- 物理device側のxrun。APIからは見えない。
- 聴感。ユーザーの確認結果は#2185で別に記録する。PC-ENGINE本体との比較は行わない（ユーザー決定）。
- 実時間比。#2194（core・定常frame）で判定済み。

## 既存データへの適用

M5の既存測定（10〜30秒）は全run PASS。起動区間のunderrunは各run 1〜3回（stun_pongは13回）。

| ROM | 定常秒 | 起動episode | 定常episode | 最小queue | ずれ |
| --- | ---: | ---: | ---: | ---: | ---: |
| demo ×3 | 9.0 | 2/2/3 | 0 | 6478〜7262 | 0.4〜4.2 ms |
| six-waves ×3 | 9.0 | 2/3/1 | 0 | 5188〜5774 | −0.6〜2.1 ms |
| freem-pong ×3 | 9.0 | 2/3/3 | 0 | 5384〜5707 | −37.3〜−19.8 ms |
| KEX | 29.1 | 2 | 0 | 7235 | 3.9 ms |
| stun_pong | 29.1 | 13 | 0 | 7236 | −4.5 ms |

freem-pongのずれは9秒で約−20〜−37 msあり、10分で一方向に増え続けるかを#2183・#2184で確認する。

## 起動時の音切れ対策（#2182）

M5で起動直後に1〜13回のunderrunがあった。原因は2つ。

- ウィンドウの最初の表示が113〜125 msかかる。
- 最初の約14 frameは1 frame 20〜40 msかかる。

対策と結果（M5、各ROM 600 frame×3、`--startup-frames 1`でも判定）:

| commit | 内容 | 起動時underrun |
| --- | --- | --- |
| cc906a1 | PCM-OPEN直後に7168 frameの無音 | 減らず（初回表示中に消費） |
| dd65885 | 無音を最初の音声書込み直前へ移す | stun 9〜11、KEX 2〜3 |
| 2e8265c | 音声を開く前にウィンドウを1回表示 | demo・stun_pong・KEX全9 run 0 |

2e8265cでは起動区間を含めても全run PASS（最小queue 3835 frame以上、ずれ±23 ms以内）。定常の遅延は変わらない（final lag 16〜44 ms）。

## 10分連続再生（#2183、波形ROM）

M5、HEAD e98499e、`build/audio-wave.pce`（six-waves）、36000 frame×1。599.5秒、60.05 fps、underrun 0、wait 52834回、final lag 45.1 ms。既定判定（定常598.5秒）PASS：最小queue 7233、ずれ6.3 ms。起動区間を含めてもPASS（ずれ25.6 ms）。APIエラー・timeoutなし。

## DDA・noise・LFOの連続再生（#2184）

M5、HEAD 9c13f6c、`make audio-demo`で生成した各ROMを12000 frame（約200秒）×1。合計約10分。

| ROM | 秒 | fps | underrun | 最小queue | ずれ（既定 / 起動含む） | final lag |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| audio-dda | 199.9 | 60.04 | 0 | 7233 | 3.9 / 34.8 ms | 44.7 ms |
| audio-noise | 199.8 | 60.05 | 0 | 7233 | 5.0 / 17.4 ms | 22.6 ms |
| audio-lfo | 199.8 | 60.05 | 0 | 7233 | 13.0 / 20.6 ms | 28.9 ms |

全run PASS、APIエラー・timeoutなし。混在modeの長時間計測は行っていない（KEX・stun_pongは30秒・10秒でPASS）。物理出力の途切れは観測対象外。

## PC上の聴感確認（#2185）

2026-12-15、ユーザーがM5（macOS、内蔵出力）で確認。PC-ENGINE本体との比較は行わない（ユーザー決定）。

| ROM | 結果 | 扱い |
| --- | --- | --- |
| demo・six-waves | 問題なし | |
| fumobinning | 動き・音とも問題なし | |
| After Burner II（En） | 約49秒プレイで停止なし。音が少し割れる | M5でも実時間比0.82のため供給不足。性能課題として残す |
| freem pong | 無音 | 原本の効果音処理が`RTS`のみ（[homebrew.md](homebrew.md)）。不具合ではない |
| KEX | 動きは良いが音が時々止まる | 同条件のM5計測（30秒・10秒×3）で起動後のunderrun 0。生成PCMに曲の休符と見られる無音区間が多い。休符か音源再現の差かは未確定 |

聴感確認はcc906a1より前（起動時の音切れ対策前）に行った。
