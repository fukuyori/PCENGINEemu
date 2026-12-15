# PCENGINEemu

[FORTH/Sigma](https://github.com/fukuyori/ForthSigma)で書いた、標準PC-ENGINE / HuCard向けエミュレーターの初期実装です。CPU、メモリ、映像、音声、入力をForthで処理します。Pythonはテストと自作デモROMの生成にだけ使います。

現在は自作ROMの描画・スクロール・スプライト・入力・音声が動作します。一部の提供ソフトは固定条件で起動・比較済みですが、ゲーム全体の互換性は認定していません。Apple M5では代表3ROMが実時間で動き、音声も途切れずに供給できます（[性能と音声](#性能と音声)）。Linux x86_64の手元環境では実時間に届きません。

## 起動

FORTH/Sigma **0.15.2 フル版**で、Linux x86_64とmacOS（Apple M5）で動作確認しています。Windowsは未確認です。検証に使ったcode・Sigma・ROMのhashは[検証対象](docs/CANDIDATE.md)に固定しています。Sigma自体への改造や追加のネイティブモジュールは不要です。すべてのコマンドはリポジトリのルートから実行します。

```sh
# Python 3で、オリジナルの8 KiB HuCardデモを生成
python3 tools/demo.py

# ウィンドウと音声を使って起動
sigma emu/pce/play.fs build/demo.pce

# 手元の通常HuCardを読み込む
sigma emu/pce/play.fs game.pce

# ZIPのまま読み込む（中の.pceが1つだけの場合）
sigma emu/pce/play.fs game.zip
```

デモでは背景がスクロールし、左右キーで四角いスプライトが動きます。Iボタンを押している間は音を消します。市販ROMやBIOSは同梱していません。

| キー | 操作 |
| --- | --- |
| 矢印 | 方向 |
| X / Z | I / II |
| Tab / Enter | SELECT / RUN |
| Esc / ウィンドウを閉じる | 終了 |

ゲームパッドも使えます（Sigmaのゲームパッド機能。Windows・macOS・Linuxの動的版はSDL 3.2以上が必要）。接続したパッドはすべて1Pとして扱います。

| ゲームパッド（標準配置） | 操作 |
| --- | --- |
| 十字キー / 左スティック | 方向 |
| 右のボタン（Xbox配置のB、Nintendo配置のA） | I |
| 下のボタン（Xbox配置のA、Nintendo配置のB） | II |
| Back・View・− / Start・Menu・＋ | SELECT / RUN |

標準配置として認識されないパッドは、ボタン0/1/8/9をI/II/SELECT/RUN、ハット0と軸0/1を方向に使います。この場合、ボタンの物理位置はパッドによって異なります（例: 汎用USBパッドでは左のボタンがI）。割り当ての変更機能はありません。

音声デバイスを開けない場合はメッセージを出して無音で続行します。`--mute`でも音声出力を止められます。WAV記録はその場合も利用できます。

```sh
# ディスプレイと音声デバイスを使わず、60フレーム実行
sigma emu/pce/play.fs --headless --frames 60 \
  --ppm build/screen.ppm --wav build/sound.wav build/demo.pce

sigma emu/pce/play.fs --help
```

ラスタIRQで画面を分割する、期待画像を検証済みの自作ROMも利用できます。

```sh
python3 tools/raster_demo.py
sigma emu/pce/play.fs build/raster.pce
```

スプライトのサイズ・反転・パレットを確認するデモも生成できます。上から高さ16・32・64、左から反転なし・左右・上下・両方の順です。

```sh
make sprites-demo
sigma emu/pce/play.fs build/sprites-16.pce
sigma emu/pce/play.fs build/sprites-32.pce
```

音源の確認用ROMは次のコマンドで生成できます。波形6音の和音、タイマーIRQによるDDA、2系統のノイズ、LFOによるビブラートをそれぞれ再生します。

```sh
make audio-demo
sigma emu/pce/play.fs build/audio-wave.pce
sigma emu/pce/play.fs build/audio-dda.pce
sigma emu/pce/play.fs build/audio-noise.pce
sigma emu/pce/play.fs build/audio-lfo.pce
```

`--frames N`は実行フレーム数、`--scale N`はウィンドウ倍率（1〜6、既定値2）です。ヘッドレス時はフレーム数省略で60フレーム、通常起動は終了操作まで実行します。PPMは最後の画面、WAVは実行中の48 kHz・16 bit・ステレオPCMです。

## 実装範囲

- HuC6280の234命令と予約NOP、BCD、Tフラグ、MPR、5種のブロック転送。
- ROM読込と8 KiB RAM、MPRの8 KiBバンクマッピング。ROM容量は8 KiB〜1 MiBの2の累乗、および384 / 768 KiB。512バイトのコピー用ヘッダに対応。
- 高速・低速CPUクロック、タイマー、IRQマスク・ACK、VDCイベント発生時の許可・ACKまでのIRQ保持。CSH/CSLの最終サイクル、映像アクセスの固定1サイクルとCPU VRAM要求の追加待ちを反映。
- VDCのレジスタ、64 KiB VRAM、読出しバッファ、自動加算、VRAM/SATB DMA。実装領域外への書込みを無視し、VWRの低位ラッチとMARRの読出し時の加算条件を再現。DVSSR上位書込みでSATBを予約し、DMA完了状態は対応するDCR許可時だけラッチ。
- 背景タイル、BXR/BYRの水平捕捉、縦スクロールカウンタ、ラスタIRQ、走査線内の時刻に応じたパレット変更、スプライトのサイズ・反転・優先順位、衝突・ライン制限。32画素幅の片側だけが上限内に残る場合にも対応。
- 特殊MWRモードの背景CG0/CG1とスプライトSP0/1・SP2/3の面選択。
- 標準2ボタンパッド1台のSEL/CLR読み出し。
- PSGの6波形チャンネル、共通の波形読書き位置、再生中の波形更新、独立したDDAラッチ、消音中も進む18bitノイズ、LFOの3段階・リセット・第2チャンネルの発音。音源をマスタークロックの6分周で進め、48 kHzへサンプリング。

CPUの最終状態・命令サイクルは外部テスト627,508ケースで照合済みです。これはCPU単体の結果であり、ゲーム互換性やバスの全アクセス順序を保証するものではありません。

終了までの残作業と依存関係は[ROADMAP](docs/ROADMAP.md)にまとめています。

ソフトごとの実行条件と確認範囲は[HuCard互換性表](docs/COMPATIBILITY.md)、映像タイミングの採用範囲は[採用判断](docs/investigations/timing-decision.md)を参照してください。

## 現在の制限

- 周辺機器は通常は命令境界、ブロック転送は固定費17サイクルと各バイト6サイクル（映像I/Oでは追加待ちあり）の単位で進めます。転送中のIRQは転送終了後に受け付けます。バスの1アクセスごとの正確な実行時刻は未再現です。
- VRAMの未実装領域（ワードアドレス`$8000〜$FFFF`）の読出しは、暫定的に直前のVRAM読出し値を保持します。実機のオープンバス・データ化けは未検証です。
- VRAM DMAは読出し・書込みを各2dot、SATB DMAは1wordを4dotで進める参照モデルです。SATBを優先し、最後のwordで完了通知します。通常表示開始時の未完VRAM DMAは取消し、次VBlankへ自動持越ししません。表示中に新規発行したDMAはVBlankを待ちます。HSYNC先頭8dotの停止も反映します。BURSTと表示許可はラッチします。CPU要求キュー・BSY・ポート別待ち・背景CPUスロットに対応します。スプライト専用フェッチ占有、初期遅延や実機での厳密なバス位相は未対応/未検証です。
- 特殊MWRモードは画素の面選択に対応します。背景VM=11/CM=1は色bit 2/3を保持する参照モデルです。VM別の背景CPUスロットをモデル化します。VM/SM/SCREENはVBlank、CMは次行へ反映します。スプライトのフェッチ時間不足、MWR・スクロールラッチの実機での厳密な境界、全映像タイミングへの対応は継続中です。VCE bit7の白黒表示はPC RGB向け整数変換モデルで、画面途中の切替えに対応します。PC-ENGINE本体との比較は実施しません。
- PSGは整数クロックのデジタルモデルを48 kHzで点サンプリングします。アンチエイリアス、実機アナログ回路、HuC6280/HuC6280AのDCバイアスやクリック音の違いは未再現です。DDAとノイズ/LFOを同時に設定する特殊な組合せも実機未検証です。
- 実時間で動くのはApple M5での確認です。Linux x86_64（手元環境）ではheadlessでも実時間比0.3〜0.85程度です。M5でもAfter Burner IIは0.82で、音が割れます。
- CD-ROM²、SuperGrafx、特殊HuCardマッパー、バッテリ保存、ステート保存、マルチタップ、ボタン割り当ての変更、暗号化/ビット反転ROMには未対応です。ZIPは、中の`.pce`（大文字小文字を区別しない）がちょうど1つのものだけ読み込めます。ZIP64・分割・暗号化・stored/deflated以外の圧縮には対応しません。

## 性能と音声

判定はApple M5（macOS、Sigma 0.15.2）で行います（[実時間判定](docs/investigations/realtime-gate-m5.md)）。

- 実時間: 代表3ROM（自作demo・six-waves・freem pong）のcore比と定常frame比がいずれも1.0以上。ウィンドウ・音声込みのloopも約60 fps。最初の約10 frameは遅くなります。
- そのほかのROMのcore速度（M5）: stun_pong 2.35、alice 2.00、KEX 1.93、ninjabutai 1.66、jurl 1.43、Reflectron・Nantettatte 1.38、bgs・timefend 1.23、Tales 1.22、fumobinning 1.03、After Burner II 0.82。
- 音声: 起動60 frameを除いた定常区間でunderrun 0、queueが1 frame分を下回らない、音声と時計のずれ±100 ms以内、PCM APIエラー0を合格とします（`tools/audio_gate.py`、[基準と結果](docs/investigations/audio-criteria.md)）。six-waves 10分、DDA・noise・LFO各200秒、demo・stun_pong・KEXで合格。起動直後の音切れも対策済みです。
- 聴感はPC上で確認しただけで、PC-ENGINE本体との比較はしていません。KEXで「音が時々止まる」と感じた件は、計測上の途切れはなく、曲の休符か音源再現の差かは未確定です。

## テストと構成

```sh
make vram-demo    # fast/slow CPUのVRAM要求・BSY・追加待ち
make dma-window-demo # 表示中のDMA開始待ちとVBlank転送
make satb-demo    # SATB逐次転送の完了と全256ワードを検証
make dma-timing-demo # DMA進行中/完了/ACKとCPU読戻しを検証
make dma-demo     # DMA完了フラグとACKを検証する自作ROM
make modes-demo   # 背景・スプライトの特殊MWR面選択4種
make scroll-demo  # 遅延BXR/BYR書込みの自作ROM2種
make benchmark    # コア実行時間の切り分け（build/benchmark.json）
make test         # Forth・音源参照モデル・音声出力・ROM統合テスト（ネットワーク不要）
make public-test  # 明示的に外部CPUベクトルをダウンロードし、全件照合
python3 tests/host-input.py # 任意: Xvfb上のキー入力・終了・再起動
python3 tests/audio-errors.py # 任意: 実PCM API異常と後始末
python3 tools/playback_probe.py # 任意: 固定ソースで出力遅延を測定
python3 tools/audio_gate.py build/... # probe結果から連続音声の合否を判定
python3 tools/realtime_gate.py # 実時間判定（M5の手順はdocs/investigations/realtime-gate-m5.md）
```

ホームブリューのfreem pongで上下入力と600フレームの継続動作を確認しました。2人分の独立入力とRUNによるpauseは未確認です。このPongは効果音処理が空（`RTS`のみ）のため無音で、エミュレーターの不具合ではありません。[選定・ビルド](docs/investigations/homebrew.md)と[検証記録](docs/investigations/homebrew-validation.md)を参照してください。

外部ベクトルの取得先、除外条件、結果は[検証記録](docs/VALIDATION.md)に記載しています。

用意されたChris Covell氏のCPU_Test ROMでは、RAM/ROMの2〜8サイクル・Xページを操作して16画面を保存できます。測定値は診断用であり、実機との完全一致を判定するテストではありません。

```sh
python3 tests/compat.py roms/CPU_Test/CPU_Test_10.pce
# 画像と境界位置の集計: build/cpu-test-*.ppm / build/compat-report.json
```

PSGは1クロックずつ進む別実装の参照モデルと、音量・左右バランスの全組合せなど計12,746ステレオサンプルフレームをバイト単位で照合しています。バッファ満杯時には出力側へ渡し、送出が進んでいる間は累計待ち回数で誤ってタイムアウトしないようにしています。デジタルデータの検証と聴感の確認は別に扱います。

`roms/`はローカル検証用としてGit管理から除外しています。ROMデータの取得・配布は行いません。

| ファイル | 役割 |
| --- | --- |
| `emu/pce/pce.fs` | ライブラリ入口。`PCE`語彙にロード |
| `emu/pce/bus.fs` | HuCard読込・メモリバス |
| `emu/pce/cpu.fs` / `opcodes.fs` | HuC6280 CPUと命令ディスパッチ |
| `emu/pce/video.fs` | VDC/VCEと走査線描画 |
| `emu/pce/psg.fs` | PSGとPCM生成 |
| `emu/pce/system.fs` | クロック・タイマー・IRQ・パッド |
| `emu/pce/play.fs` | CLI・ウィンドウ・キー・音声・画像/WAV出力 |
| `tools/opcodes.py` | 命令ディスパッチの生成元 |
| `tools/demo.py` / `raster_demo.py` / `sprite_demo.py` / `audio_demo.py` | オリジナルの描画・音源検証ROMを組み立てるツール |

```forth
INCLUDE emu/pce/pce.fs
ALSO PCE
S" build/demo.pce" LOAD-ROM RESET
RUN-FRAME
0 PCM-SIZE !       \ 次のフレームの前にPCMを消費または破棄
```

`MACHINE-STEP`で1命令または割込みを実行し、`BUTTONS`のbit 0〜7でI・II・SELECT・RUN・上・右・下・左の押下を指定できます。`FRAME-RGB`は1画素4バイトのRGB、ストライドは`MAX-W * 4`。`PCM-DATA`はステレオ16 bit little endian、`PCM-SIZE`はバイト数です。`RESET`は読み込んだROMを維持して本体を初期化します。ライブラリで大きな時間をまとめて進める場合は`PCM-FULL`にPCM消費用のwordを設定できます。未設定、またはコールバックがバッファを空けなかった場合は`-4706`で停止します。通常のCLIはWAV/デバイス送出へ接続済みです。同じプロセスで`PCE-PLAY`を再実行できます。終了に失敗してリソースが残っている場合は`-4707`で新規実行を拒否します。PCM終了エラー時は`AUDIO-HANDLE`を保持し、`HOST-CLOSE`で再試行できます。

計画は[docs/PLAN.md](docs/PLAN.md)、タスクはtque **#1867「PC Engine」配下 #1881〜#1894**で管理しています。

MIT License。参照資料は[docs/SOURCES.md](docs/SOURCES.md)を参照してください。

CPUからのVRAM読書きは要求として予約され、周辺クロックと利用可能な枠で完了します。直接`VDC!`を使うライブラリ側で完了が必要な場合は`CPU-WAIT-ALL`で待てます。追加待ちは`CPU-WAIT-TICKS`へマスタークロック単位で記録し、`CYCLES`へCPUサイクルとして丸めて加算しません。

H/V設定を行・フレーム境界で一括捕捉する任意モデルは、ライブラリで最初の実行前に `1 HV-ENABLED !` として選択できます。既定はOFFで、RESETでも選択を保持します。これは限定参照モデルです。[検証結果と対応範囲](docs/investigations/hv-capture.md)を参照してください。

実機のアナログ音源・混在モードとメーカー資料の照合範囲は[PSG精度調査](docs/investigations/psg-accuracy.md)に記録しています。既存PCM参照一致は、実機録音との一致を示すものではありません。

BRA selfの限定加速を既定AUTOへ採用しました。通常CPU/I/O・公開STEPは旧経路を保ち、event手前だけ合成します。[比較条件と結果](docs/investigations/bra-acceleration.md)を参照してください。

VDC pollも一時的なSAT/CPU書込み待ちを旧命令で進めるAUTO経路を採用し、ゼロ背景・黒い非表示行の書込みを削減しました。PSG減衰index cacheは効果を確認できず既定OFFです。[個別測定と採否](docs/investigations/forth-optimization.md)を参照してください。RAMフラグを読む待ちループ（LDA/CMP＋分岐、カウンタ付きを含む）もまとめて進めます（`wait.fs`のSPIN、spin on/offで全frame一致を確認）。
