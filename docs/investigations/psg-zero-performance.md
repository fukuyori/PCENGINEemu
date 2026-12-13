# PSGのゼロ寄与チャンネルの音量計算を省く

2026-12-13。SAMPLEが得たCHANNEL-SAMPLEの値が厳密に0の場合、左右GAINとその乗算・除算・加算を省く。非0値の計算順序は維持し、両側のPCM出力とSAMPLE-COUNTは毎sample実行する。変更は `emu/pce/psg.fs` のSAMPLE内だけ。[残存負荷の調査](core-next.md)で選定した小改善である。

無効chや波形 / DDAの中心値16は、音声寄与が0になる。GAINはregisterとtableを読む算術処理で副作用を持たず、寄与0の計算を省いてもPSGの進行状態は変わらない。PSG-SYNC、wave / noise / LFO進行、48kHz deadline、S16飽和、PCM容量判定、PCM-FULLの呼出しと例外処理はそのまま保持した。

## 正しさの確認

```sh
python3 tests/audio.py
python3 tests/audio-tick.py
sigma tests/run.fs
```

- per-clockの独立参照に対して12,746 stereo frames / 10ケースのPCM bytesが一致。
- fragmented AUDIO-TICKの2,047 stereo framesと各PSG内部状態、巨大tickの3条件が一致。
- 既存Forth回帰は971,683 checks / 0 failures。現在の作業ツリーにある他の既存回帰も含む数である。

今回の分岐は既存ケースで意味を検証できるため、同じ計算を複製したテストは追加していない。`audio-tick.py` はregister設定前の全ch無効状態でもsampleを生成する。`audio.py` のDDAは中心値16を含み、six-wavesはゼロと正負の混在を含む。balance-sweepは全volumeと左右balanceを通る8,202framesで、ゼロに丸められる低音量や負値の除算も検証する。noise / LFO、buffer境界、sink例外の既存回帰も通過した。

## 通常buildでの単独測定

21:47:28 JST開始。Linux x86_64 / Sigma 0.15.2。同時にCPUを使う測定を走らせず、normal Sigmaのinline有効状態、`--profile`なしで実行した。起動後のコア60frameをUTIMEで囲む。window / host PCM / ファイル出力は計測区間に含めず、通常の描画とPSG sample生成は含める。

beforeは `767d5d1b27fb1be3696831df506f8abf7fc234f0` のcoreとROM生成器・benchmarkを `build/psg-zero/before/source` に固定した。afterはその全ファイルを複製し、PSGファイルだけを上記SAMPLE変更へ置換した。固定コピー間のSHA-256差分はPSGだけだった。FETCHなど後続の改善は含まない。

- before PSG SHA-256: `57a3e713973afa63a54fb9013bcc1ebac56fcd9ac6ae9124c976c0ae5a53582c`
- after PSG SHA-256: `b32e5cc4a1c848842f013304265488b1ba44bdb609cb69327c5628dceeeb871f`
- Sigma binary SHA-256: `7c60d811d1fb7eb5de04801ec93ebe2c81f2eb3b4f7f07d66eb97b43a75c59ad`
- demo ROM SHA-256: `519b3f30c13ec23acc30a263e6170fdb936116fb0d64e22b4587e1d873bb1bbe`
- six-waves ROM SHA-256: `5061c028c5dcd9a1637cbfb08594f2edbe668eb26e4bdaf12f3bbc317915f17c`

`tools/benchmark.py` のfull条件と同じdriver生成を使い、各ROMでbefore / afterを3回ずつ交互に実行した。順序はbefore→after、after→before、before→after。各実行ログ、固定コピー、source hashes、CPU状態、測定用driverと `measure.py`、結果JSONは `build/psg-zero/` に保存している。build成果物はGit対象外で、新しいcheckoutに自動では存在しない。

| ROM | before秒（3回） | after秒（3回） | before中央値 | after中央値 | wall time短縮 |
| --- | --- | --- | ---: | ---: | ---: |
| demo | 3.025049 / 3.020809 / 3.033377 | 2.934589 / 2.939372 / 2.930931 | 3.025049秒 | 2.934589秒 | 2.99% |
| six-waves | 1.849589 / 1.858078 / 1.869212 | 1.870061 / 1.853629 / 1.856744 | 1.858078秒 | 1.856744秒 | 0.07% |

demoのfpsは19.834→20.446（約3.08%向上）。全6ch有効のsix-wavesは32.291→32.315fpsで、差は実行間の揺らぎ内と扱う。demoの無効5chではGAINを大きく省ける一方、全chが動く条件で同じ効果は出ていない。six-wavesは波形中に中心値16を通るため、常に6chすべて非0という最悪分岐条件の証明ではない。

全12実行で、ROMごとにframe、master clocks、CYCLES、PC / A / X / Y / SP / P、sample数、stack深さがbefore / afterで一致した。両ROMの生成量は60frame、21,457,806 master clocks、47,956 stereo sample frames。測定開始 / 終了時のload average（1 / 5 / 15分）は0.110 / 0.317 / 0.390と0.415 / 0.374 / 0.407。

## 採用範囲と限界

音声参照と状態回帰を保持し、通常デモで約3%短縮、six-wavesで明確な持続的悪化を観測しなかったため、この小変更を採用候補として残す。3回の実行から全ROMでの改善や分岐overheadが0であることは保証しない。

この測定は単独変更のコア条件であり、windowありの約19.2fpsの再生測定と直接足し合わせない。約60fpsにはまだ達しない。物理deviceのxrun、聴感、end-to-end音声遅延は測っておらず、PCM bytesとデジタルモデルを保持した性能改善として扱う。
