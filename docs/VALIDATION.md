# 検証記録

実施日: 2026-12-13。Linux x86_64、FORTH/Sigma 0.15.2フル版。

2026-12-14追記: H/V任意モデルを追加したsourceで全`make test`成功。主試験は2,436,750 checks、host audio 868、wait guard 123、poll guard 572、render fast 15,403、統合106件で失敗0。別実行の`tests/video-geometry.py`も549単体確認・36 ROM条件が成功し、同試験をmake testへ追加した。H/Vは既定OFFを維持。CPU_TestのOFF/ON比較と採否は[H/V捕捉モデル](investigations/hv-capture.md)を参照。外部CPU全件試験は今回再実行していない。

同日、同じ固定coreのHV0でCPU_Test全16ページ（670frame）とfreem Pongのcold2×RESET2（各600frame）が成功。Pongの各11地点の記録は4列で完全一致した。原本のRUN相殺と、診断stubによるpause/解除成功は区別する。HV1のPongは既存座標数条件で失敗したため合格に含めない。詳細は[Pong最終検証](investigations/homebrew-final.md)。

同日の7f1a54aではpoll再試行・zero/black書込み削減・PSG index cacheを任意追加し、既定OFFの全make test成功。3候補同時ONも変更前scalarに対する待機166条件・event36条件で全state/画素/PCM/callback/例外が一致した。専用video240条件とgain204framesは独立期待値・実進入を確認。[高速化契約と結果](investigations/forth-optimization.md)を参照。通常性能の採否は別工程で判定する。

採用判断後はPOLL AUTO/RETRY ON・VIDEO ERASE ON・PSG CACHE OFFで全make testを再実行し成功した。固定した採用coreでもCPU_Test670frame/16画像の変更前一致と、Pong cold2×RESET2の再現性を確認。性能の個別比較と範囲は同じ[採用記録](investigations/forth-optimization.md)へ記載した。全3ROMの実時間性能gateは維持する。

続く隔離比較では色付き非表示行のcopy fillだけを採用した。採用後も全make、CPU_Test全16画像、Pong cold2×RESET2/既存全capture一致が成功。CPU NZ/IRQ・背景展開table・cacheなしgainの他候補は本体へ適用していない。[比較と採用後回帰](investigations/forth-optimization-next.md)を参照。

2026-12-15、最終回帰（#2189、[検証対象](CANDIDATE.md)のcode a863c19／tests f0883d0）: 全`make test`成功（主試験2,436,769 checks、host audio 956、wait guard 123、poll guard 15,484、spin loop 1,203、render 15,403、overlay 296,589、統合106件などで失敗0）。任意試験も成功：音声エラー88、入力・close 39、PSG遷移9、sprite fetch ROM 7観測、待機ループ166比較、CPU_Test（compat）、freem Pong cold2×RESET2（各600frame、再現一致）、外部CPU 627,508 cases失敗0（2500件/opcode上限、12,492件のブロック転送除外は従来どおり）、AUTO再probe（POLL ON/OFFとも固定scalarと全frame一致）。AUTO再probeテストは1874131以降、観測条件だけが失敗していたためf0883d0で修正した（[auto-reprobe.md](investigations/auto-reprobe.md)）。

## 自前のテスト

`make test`:

- `sigma tests/run.fs`: **958,822 checks, 0 failures**。
- `sigma tests/host-audio.fs`: **868 host audio checks, 0 failures**。
- `python3 tests/audio.py`: **10 cases / 12,746 stereo frames、PCMバイト列が参照モデルと一致**。
- `python3 tests/scroll.py`: **2 ROM / 全4,096画素・遅延書込みの時刻が一致**。
- `python3 tests/modes.py`: **4 ROM / 全8,192画素が期待画像と一致**。
- `python3 tests/dma.py`: **CPUの完了状態・転送値・全2,048画素が一致**。
- `python3 tests/dma-timing.py`: **転送中/完了/ACK・CPU読戻し128バイト・全2,048画素が一致**。
- `python3 tests/satb.py`: **CPUのDS時刻・SATB全256ワード・全2,048画素が一致**。
- `python3 tests/dma-windows.py`: **表示中停止・VBlank再開・128バイト読戻し・全2,048画素が一致**。
- `python3 tests/vram-access.py`: **fast/slowのBSY・追加待ち・CPU読戻し・全4,096画素が一致**。
- `python3 tests/smoke.py`: **94 integration checks, 0 failures**。

Forth側は、全8bit入力の加減算・有効なBCD値、CPUの主要な境界条件、5種類のブロック転送と長さ0（65536バイト）、退避スタック、ROM/RAM/バンク境界、384/768 KiBミラー、VRAMポートとDMA、パレット、スプライト反転・衝突・ライン上限、タイマー・IRQ・パッド、PSGのサンプル生成を確認する。

Python側は、オリジナルデモの5フレーム実行、画像の寸法・パレット・スプライトの特定画素、WAVの形式・サンプル数・発音、同一実行の再現性、512バイトヘッダ、ファイル名の空白、壊れたROM・引数・出力先、デフォルト60フレーム、ROM側のパッド応答を確認する。

自作デモ5フレームの結果:

- 画面: 256×240。画像データのSHA-256: `1a7bb23e2a794555c19d2c97e0f3c9633bc3b2272ee32761baa1f9f6c0d5caec`
- 音声: 48 kHz・16 bit・ステレオ、3996サンプルフレーム。PCMのSHA-256: `ee139a355ad5bf67dd69c349d343342662b347817d23778370a50301e67fa3fb`

ハッシュは回帰確認用であり、実機の正解画像・音声との一致を示すものではない。

## 外部CPUテスト

[SingleStepTests/huc6280](https://github.com/SingleStepTests/huc6280)、リビジョン `4ce378e04e243437e6f74dfe76c3cb7c70e45bf1` のv1データを利用。Mesenで生成されたベクトルであり、実機で全件測定したデータではない。データのライセンスは取得先のMIT Licenseを参照。

```sh
# 明示的に外部データをダウンロード（約178 MiB）
python3 tests/public.py --download --limit 2500

# 取得済みデータを使う。データはリポジトリに同梱しない
python3 tests/public.py --data /tmp/pce-vectors --limit 2500
```

結果: **627,508 cases, 0 failures**。

比較対象は、1命令実行後のA/X/Y/SP/P/PC、MPR、記録されたRAM、命令サイクル数。CPU単体のため、テスト専用のフラットな2 MiBバスを使う。ST0/ST1/ST2のI/O効果はこのハーネスでは比較せず、自前デバイステストと自作ROMで確認する。

データセットが1ケースにつきRAM/サイクルを最大500件に制限しているため、ブロック転送で200サイクルを超える12,492ケースは除外した。通常命令は除外していない。5種の転送、長さ0と退避スタックは別途Forth側で確認する。

TMA #0が参照する内部ラッチはベクトルの初期状態に含まれない。ハーネスは、データ生成元と同様、ケース間でラッチを保持する。バスの各ピン・ダミーアクセスの順序、周辺機器、割込み要求の正確な受付サイクルはこの比較の対象外。

生成された `build/public.fs` は全件で約455 MiBになる。`build/`と取得データはバージョン管理対象外。

## ホスト統合・性能

```sh
python3 tools/demo.py
xvfb-run -a sigma emu/pce/play.fs --mute --frames 3 build/demo.pce
xvfb-run -a sigma emu/pce/play.fs --frames 3 build/demo.pce
/usr/bin/time -f 'elapsed=%e seconds' \
  sigma emu/pce/play.fs --headless --frames 60 build/demo.pce
```

- Xvfb上で無音/音声デバイスありの起動・3フレーム実行・終了を確認。
- PPMを画像として目視し、背景タイルとスプライトを確認。
- 初期版ではROM読出しバンク表と背景タイル行の展開テーブルにより、デモ60フレームが約3.08秒から約2.27秒に改善した。タイミング修正後の再測定は約2.57秒、47,956音声サンプルフレーム。
- この数値はロードを含むヘッドレス実行時間で、GUIの約60 fps動作や音切れなしを保証しない。
- 実際のキーボードによる手動プレイ、スピーカーでの聴感確認、市販ゲームの起動・継続動作は未確認。

## 次の検証

1. VRAM競合と表示位相の実機比較を進め、DMA・IRQのタイミング精度を上げる。
2. スプライトのサイズ・反転・優先順位を組み合わせた期待画像を増やす。
3. PSGの各モードの周波数・ノイズ・LFOを独立した基準で照合する。
4. 入手・使用可能なゲーム/ホームブリューで互換性を検証する。
5. CPU・周辺機器の実行負荷と音切れを測り、実時間速度に近づける。

## 映像タイミングの修正と再検証

2026-12-13、次の処理を追加した。

- ブロック転送の固定費17サイクルと各バイト6サイクルで周辺機器を進め、VDC/VCEアクセスごとに1待ちサイクルを加算。通常I/Oの前にも時刻を同期し、転送中のIRQは命令終了後に受け付ける。転送固定費は先に計上しており、バスの各アクセスを1サイクル単位で再現したものではない。
- CSH/CSLの最終サイクルは切替後の分周で進める。
- BYR書込みで内部Yカウンタを再設定し、以降は走査線ごとに増加。フレームの最初の表示行でBYRを再ロードする。
- 表示開始行をVSW+VDS+3とし、RCR64は最初の表示行の直前、RCR65は最初の表示行とする。ラスタカウンタは垂直ブランキング中も進める。
- SATBはVBlank開始時にコピーし、完了フラグ/IRQは4走査線後に通知する。
- 各走査線の開始時パレットと書込み時刻を保存し、VCEの4/3/2マスタークロック/ドットに従って画素色を決定。行の右側での書込みが左側の色を変えてしまう問題を修正。

`tests/timing.fs` に回帰テストを追加。初期の回帰群は修正前のコミットで13件失敗し、修正後はすべて成功した。さらに転送5種・高速/低速・I/O例外時の後始末・映像アクセスの追加待ち・ドットクロック別のパレット変更境界を確認した。ブロック転送のCPU実装変更後にも外部627,508ケースを再実行して成功。

`tools/raster_demo.py` はIRQ1でBYRを書き換えるオリジナルROM。64×32画像の全2048画素を手書きの期待色配列と照合した。画面データSHA-256は `fff7e08a1c0d24a2c64f738696a4adbb9380314c4562d64f4c7022f3924ff7ab`。これはライン単位のモデルの検証であり、実機キャプチャとの一致を示さない。

## 提供されたCPU_Test ROM

ユーザーが `roms/CPU_Test/` に用意したChris Covell氏の **PC-Engine CPU Timing Test 1.0** をローカルで使用した。

ROM SHA-256: `63a568b8bda910cad744cac4661534e439913f80014aeac45bd69aa9c4518218`

```sh
python3 tests/compat.py roms/CPU_Test/CPU_Test_10.pce
# 保存済み画像からの再集計だけ行う場合
python3 tests/compat.py --analyze-only roms/CPU_Test/CPU_Test_10.pce
```

初期120フレーム実行後、パッド入力で2〜8サイクル・Xページを切り替え、SELECTでRAM/ROM実行を切り替えた。計670フレームを実行して16画面を保存し、16種のヘッダの違いも確認。ROMの左右キーは端で停止するため、Xから2へ戻るときは左を7回押している。

修正前は行全体が行末の色で塗られ、横方向の色変更を表示できなかった。パレット履歴を入れると境界が斜めになり、VDC/VCEの1待ちサイクルを追加すると2〜8サイクル命令ページの境界が概ね縦に揃った。

診断値は画像のy=64〜184で、隣接画素間の色変化が1か所だけある行のx位置。絶対的な表示位置や全命令の正確性を判定する基準ではない。

| ページ | RAM: 境界x範囲 | ROM: 境界x範囲 |
| --- | --- | --- |
| 2 | 24〜28 | 30〜34 |
| 3 | 27〜31 | 25〜29 |
| 4 | 28〜31 | 30〜32 |
| 5 | 28〜29 | 27〜28 |
| 6 | 27〜31 | 30〜34 |
| 7 | 30〜31 | 29〜31 |
| 8 | 24〜29 | 27〜32 |
| X | 5〜277 | 6〜277 |

Xページは長さの異なるブロック転送とVRAMアクセスを含み、単一境界の範囲を他ページと同じ基準では評価できない。VRAM待ちスロット・ビジー・表示開始位相の実機比較は未完了。全ページを起動・操作・描画できた結果であって、タイミングテスト全項目合格や市販ゲーム互換を示すものではない。

画像は `build/cpu-test-{ram,rom}-{2,3,4,5,6,7,8,x}.ppm`、寸法・境界位置・画像ハッシュは `build/compat-report.json` に保存する。ROMおよび付属素材はGit管理対象外。

## スプライト・VRAMポートの修正と再検証

2026-12-13、`tests/sprites.fs` と `tests/vram.fs` を追加した。

- 16/32画素幅、高さ16/32/64（高さ指定3の64画素も含む）、左右/上下反転の32組合せを画素で照合。4bppパターンは透明色を含む4×4セルの異なる色で構成し、パターン番号・位置・属性の未使用ビットも検証した。
- 上・左・右でのクリッピング、透明スプライト、背景の色0と不透明色、SATB順の優先順位と背景に対する優先順位、sprite 0の衝突を検証した。
- 32画素幅のスプライトは16画素ずつ選択し、残り枠が1つなら画面上の左半分を残す。左右反転時も、選択する元パターンの順序を維持する。
- 画面外や透明のスプライトも選択枠を消費し、16枠ちょうどではオーバーフローしない。衝突/オーバーフローのフラグは該当IRQを有効にした場合にだけラッチする。無効中のイベントが、後の有効化で再発しないことを確認した。
- VDCデータ上位ポートの読出しは、レジスタ2が選択された場合だけ次のVRAMワードをプリフェッチする。未使用ポート1は0を返す。VWR低位データは、他レジスタの低位書込みとは独立したラッチに保持する。
- `$8000..$FFFF`ワードへのCPU/DMA書込みを無視し、下位VRAMを上書きしないようにした。ポインタは16bitで加算する。領域外読出しは、直前の有効なVRAM読出し値を保持する暫定オープンバスモデルであり、実機の正解値として検証したものではない。

修正前は回帰群で18件失敗し、修正後はすべて成功した。従来の読出しバッファテストは、明示的にレジスタ2を選択してから連続読出しするように更新した。

`tools/sprite_demo.py` はCPUからVRAM/SATBへパターンを転送するオリジナルROM。16画素幅と32画素幅の2種類を生成し、高さ16/32/64と4種の反転の組合せを表示する。どちらも256×240の全61,440画素をPython側の期待配列と照合した。

| ROM | 画像データSHA-256 |
| --- | --- |
| sprites-16.pce | `e44f8755bc7ff349b1265cc68a67457d6fe8d17e91fbec66f0415c88322e6336` |
| sprites-32.pce | `69e16d0ca2783ed0efa323f1fa7c3198b5c79b5c3463a15d7f67ff4c8b779b16` |

提供されたCPU_TestについてもRAM/ROMの全16ページを再実行。670フレームを完走し、上表の色境界範囲は前回と同じだった。CPUコアには今回変更を加えていないため、外部CPU単体ベクトルの627,508ケースは前回の結果を継続して参照する。

残る制限は、実際のVRAM待ちスロット、DMAの転送過程とビジー期間、スプライトのフェッチ時間不足やドット単位のIRQ発生位相である。

## PSGデジタルモデルと音声出力の修正

2026-12-13、音源を整数のPSGクロック（マスター/6）で進める方式へ変更した。出力は48 kHzの有理数時刻における点サンプル。出力時刻とレジスタ書込みの直前で未処理クロックを反映するため、サンプル間の波形書換え・DDA更新・周波数変更も扱う。

- 波形の書込みと再生は同じ32ワードのアドレスカウンタを使用し、再生中のR6書込みは現在の波形サンプルだけを更新する。停止中は書込み後に位置を進め、DDAのラッチは波形RAMと分離する。
- ノイズはスタック不足を修正し、bit 0/1/11/12/17の18bit LFSR、seed=1で生成する。チャンネルやノイズ出力が無効でも内部カウンタは進む。131,071回のシフトでseed=1へ戻ることを確認した。
- ノイズ周期はNF=31で32クロック、他は(31-NF)*64。波形の周波数値0は4096、LFO周波数0は256倍とするモデル。初期位相や混在モードには実機未確認の部分がある。
- LFOは第2チャンネルの波形を倍率1/4/16で加算し、12bitの周波数へ反映する。両チャンネル有効時に変調し、TRGは第2チャンネルの位置をリセット・保持する。第2チャンネルは自動消音しない。変調用に使って音を出さない場合は、そのチャンネルの音量を0にする。
- 音量は3段の減衰を合成し、balance level表と1.5dB段階の数式で計算する。最低レベルは無音とする。

レジスタの初期回帰群は修正前に10件失敗し、修正後はすべて成功。追加の内部クロック・LFO・ノイズ周期テストも成功した。

### 独立したクロック参照モデル

`tests/audio.py` は1 PSGクロックずつ進むPython参照モデル。Forth側はタイマー期限をまとめて処理する別のアルゴリズムを使う。波形、6音同時発音、DDA、ノイズ、LFOの3段階とリセット・ゼロ周波数、任意のレジスタ更新列、音量・左右バランスの全16×16×32組合せを比較した。比較対象は両チャンネルの16bit PCMバイト列であり、実機録音との比較ではない。

```sh
python3 tests/audio.py
# 生PCMとケースごとのサンプル数・ハッシュ: build/audio/
```

| ケース | ステレオサンプルフレーム数 |
| --- | ---: |
| six-waves | 500 |
| live-wave | 284 |
| dda | 228 |
| noise | 851 |
| lfo-1 | 523 |
| lfo-2 | 523 |
| lfo-3 | 523 |
| lfo-zero-wrap | 424 |
| balance-sweep | 8,202 |
| register-trace | 688 |

合計 **12,746フレーム（25,492個の16bit値）** がバイト単位で一致した。balance-sweepは正負のDDA値と左右の異なるレベルを交互に使う。

### バッファと送出

PCMバッファが満杯なら消費用コールバックへ渡し、コールバック未設定/未消費の場合は`-4706`で停止する。CLIではWAV/PCM出力に接続する。1秒・48,000フレームの定数DDAを生成し、64 KiBの内部バッファを複数回またいでも、192,000バイトを順序・内容とも欠落なくWAVへ保存できた。

音声デバイスが部分書込み/空き待ちを返す場合、送出が進むたびに連続待ち回数をリセットする。以前は累計31回の待ちで、送出が進んでいても誤ってタイムアウトしていた。`tests/host-audio.fs`は64回の空き待ちを挟む部分書込み、進捗なし31回での停止、デバイスエラー伝播、PCMのアドレス/残量/内容を841件で確認した。

### CPUから発音するROM

`make audio-demo`でオリジナルの4 ROMを生成する。

| ROM | 動作 |
| --- | --- |
| audio-wave.pce | 6つの三角波、左右3音ずつの和音 |
| audio-dda.pce | タイマーIRQで32ステップのDDAを送る |
| audio-noise.pce | 第5・第6チャンネルの異なるノイズ周期、左右分離 |
| audio-lfo.pce | 第2チャンネルを変調源にした第1チャンネルのビブラート |

各20フレーム実行し、WAV形式、正負の発音、非クリッピング、左右の一致/分離を確認。タイマーDDAの上向きゼロ交差から推定した周波数は **218.02 Hz**（理論上は約218.48 Hz、測定区間の整数周期数による誤差を含む）。Xvfb上でも音声デバイスありの起動・送出・終了を確認した。

精度改善後の通常デモ60フレーム再測定は **約2.80秒**、47,956サンプルフレーム。PCEの実時間速度には達しておらず、長時間再生の音切れ・聴感の確認は継続する。アンチエイリアス、アナログ再構成フィルタ、HuC6280/HuC6280AのDC特性差、特殊なDDA/ノイズ/LFO混在状態の実機照合は未完了。

PSG変更後にも提供CPU_Testを120フレーム起動し、RAMの2サイクル命令ページの画像が前回の全16ページ検証時のハッシュと一致することを確認した。CPU/VDCコードに変更はないため、全16ページと外部CPU単体ベクトルの再実行は行っていない。


## セッション再実行と終了エラーの処理

同じSigmaプロセスで`PCE-PLAY`を再度呼び出すと、以前は停止フラグとWAVバイト数が残った。開始時に両方を初期化し、同じ2フレーム実行を再現できるよう修正した。停止入力を受けた反復では追加のフレームを実行しない。

`HOST-CLOSE`の例外を捕捉してから`CLOSE-WAVE`を必ず試行し、元の実行エラー、ホスト終了エラー、WAV終了エラーの順に報告する。PCM終了のiorは無視せず呼出元へ伝播し、失敗したハンドルは再試行のため保持する。リソースが残った状態の新規`PCE-PLAY`は`-4707`で拒否し、`COMMAND`も残存ハンドルを上書きしない。再試行可能なPCM終了エラーについてはSigmaのローカル`docs/INTEGRATION_ACCEPTANCE_1057_DOCS_AUDIT.ja.md`に記載された契約を参照した。

- 音声モックに終了失敗(-528)・ハンドル保持・再試行成功・二重終了防止・PCMフック解除の10チェックを追加。音声出力テストは計851件成功。
- 統合テストに同一プロセスの再実行、停止フラグの初期化、画像保存失敗後のWAV終了、WAV作成失敗後の再実行、残存リソースの拒否を追加。正常2回と画像保存失敗時のWAVがヘッダーを含めて一致し、データ長も確認。統合テストは計94件成功。
- Xvfb上で実際にウィンドウと音声デバイスを開く3フレーム実行を同一プロセスで2回実施。各2397サンプル、終了時のハンドル/ウィンドウ状態とスタック深さ0を確認。人によるキーボード操作と実デバイスの切断は未検証。
- 全`make test`が成功。CPU・映像・PSGモデルの変更はなく、既存の画面/PCMハッシュは一致。外部CPUベクトルの前回成功結果は保持し、再実行していない。

提供CPU_Testも120フレーム再実行し、96279サンプルを生成。RAMの2サイクル命令ページの画像ハッシュは前回と一致した（`4bb9673cdae994531d867fefafc7e5d7ca6d952d908c4187c163f87555c8cf15`）。全16ページの再検証ではない。


## コア性能の切り分け（#1939）

`make benchmark`（`python3 tools/benchmark.py`）でオリジナルの通常デモと6音波形ROMを計測する。各60フレームを新しいSigmaプロセスで3回実行し、起動・ROMロード・リセットを除くループ内の`UTIME`差の中央値を取る。ウィンドウ/PCMデバイス/WAV/PPMへの出力は含まない。PCMバッファは明示的に消費する。測定データ・CPU終了状態・ソースとSigmaバイナリのSHA-256を`build/benchmark.json`へ保存する。

本体ソースを変更せず、一時的なForth診断プログラムで音声進行と描画を個別に省いて比較した。

| 診断条件 | 通常デモ60フレーム | 6音波形60フレーム |
| --- | ---: | ---: |
| 全処理 | 2.8763秒（20.86 fps） | 1.6996秒（35.30 fps） |
| 音声進行を省略 | 2.2336秒 | 1.2101秒 |
| 走査線描画を省略 | 1.9837秒 | 1.3800秒 |
| 音声進行・走査線描画を省略 | 1.4576秒 | 0.8988秒 |

全24実行でCPUのPC/A/X/Y/SP/P・サイクル数、マスタークロック、フレーム数の終了状態が各ROMの通常実行と一致し、スタック深さも0。診断変種では画像や音声の正しさは判定しない。描画省略は衝突/overflowイベントも抑制するため、同じ比較を任意のゲームへ一般化しない。差分は相互作用や測定の揺らぎを含み、単純加算した正確な処理時間ではない。

通常デモでは描画省略の差が約0.89秒で、音声省略の約0.64秒より大きい。音声・描画を両方省いても通常デモは60 fps未満であり、CPU/バス等の負荷も残る。次の性能改善候補は`RENDER-LINE`の画素合成・アドレス計算と`DRAW-BG`のループ処理。

別途5フレームをSigmaの`--profile`で実行し、`build/benchmark-{demo,six-waves}-profile.txt`に演算数を保存した。通常デモのSELF上位は`RENDER-LINE` 13,885,422、`DRAW-BG` 10,496,640、`AUDIO-TICK` 6,908,713演算。プロファイルは初期化も含み、インライン化を無効にするため、時間測定とは区別する（Sigmaローカル`docs/USER_MANUAL.md`のProfile節を参照）。ツールの短縮実行（2フレーム・各1回）でも全8条件・プロファイル出力・終了状態の比較が成功。本体コードは未変更。


## 水平スクロールラッチと遡及描画の修正（#1924）

`SCROLL-THROUGH`を周辺進行へ接続し、BXR/BYRレジスタ値と現在行の描画状態を分離した。BYR書込みは保留し、次のY捕捉時点で適用してから増分する。先頭可視行ではBYRを再ロードする。BXRはX捕捉時点の値を保持する。行末の描画は捕捉済みの状態を使うため、表示後半の書込みで過去の画素が変わらない。

捕捉位置は参照モデルとしてHDW開始の34dot前（Y）、32dot前（X）を採用し、dot divider 4/3/2に連動させた。時刻に到達してから同時刻のI/Oを実行する順序である。特殊な水平タイミング、端点の同時書込み、CR表示許可、RCR IRQ水平位相、VDCの独立した水平ステート機械は未検証/未実装であり、実機のドット精度を保証しない。調査根拠と不確実性は`docs/investigations/video-timing.md`を参照。

`tests/timing.fs`に21チェックを追加。各dot dividerで表示終了後のBXR/BYR、BYRレジスタ非増分、X捕捉直前/直後の書込みを検証。修正前コミット`2e6832f`の本体に新しいForthテストを適用すると9件失敗し、修正後は688,039件すべて成功した。

`make scroll-demo`でBXR/BYRの2自作ROMを生成し、`tests/scroll.py`で各64×32の全画素を独立期待配列と照合する。IRQで150 NOP待ってから書き込む時刻は、フレーム1〜4の画面行16、位相1005/999/1005/999（表示終了448より後）。行16を変えずに行17から新しいスクロールが適用される。前版ではBXRの行16、BYRの行16/23/31で不一致を再現した。

| ROM | 画像データSHA-256 |
| --- | --- |
| scroll-bxr.pce | `593f12305c03303b3752287576ad0378d7196375227bf13c49fedd1f2cae86bf` |
| scroll-byr.pce | `2642d257aaa62aaaac2bfdc9e192b7823572971f4819cbd40072c4cc42f01ab8` |

既存のラスタ/BYR分割ROMも、行16の書込み位相63〜84がY捕捉56より後となるため、分割開始は行17へ変わった。行16の青を保持し、行17〜23が赤、24〜31が緑となる期待値を時刻に基づいて更新。新しい画像ハッシュは上記scroll-byrと同一である。旧ハッシュ`fff7e08a...`は以前の行単位モデルの記録として残す。通常デモ・スプライト2種・PCMの既存ハッシュは維持。`make test`はForth688,039件、host音声851件、PSG参照12,746フレーム、スクロール4,096画素、統合94件で成功した。

提供CPU_Testの全16ページも670フレーム再実行し、全画像のSHA-256・単一境界の座標範囲が前回レポートと一致した。実機の待ちスロット一致を判定するものではない。


## 特殊MWRモードの面選択（#1975）

背景VM=11ではCMでCG0またはCG1だけを読み、CG0なら色bit0/1、CG1ならbit2/3を使う。その他のVMは従来の4bppを維持する。`TILE-PIXEL`と`TILE-ROW`は同じモード解釈へ統一した。スプライトSM=01では、SATB pattern wordのbit0でSP0/1またはSP2/3を選び、どちらも色bit0/1へ詰める。サイズによるパターン整列・反転・パレット・透明・衝突の処理は選択した色に対して適用する。通常の3引数`SPRITE-PIXEL`は4bppパターンの補助語として維持。

採用根拠と資料間の差は[特殊VRAMモード調査](investigations/video-modes.md)を参照。CG1の色bit維持はMednafen/MiSTerと整合するモデルで、実機照合ではない。未選択面は`VR@`で読み出さず、暫定open-bus値も最後の選択面から更新する。VRAMスロット、CPU待ち、フェッチ時間不足、MWRラッチ位相は未実装のままである。

独立したForth回帰群は210,215チェック（独立ドライバのstack確認1件を含む）。VM4×CM2、SM4×pattern bit0、MWR上位byte、SCREEN8値の両軸wrap、SM01の全サイズ・4反転・両面64組合せ、捨てた面の透明/衝突とopen-busを確認した。旧版`4bc024a`では65,141件の不一致を再現し、新版で全成功。通常テストへ統合するとForth全898,253件が成功する。

`make modes-demo`で4 ROMを生成する。CPUがVDC/VCE/VRAM/SATBを設定し、静的な背景2面とスプライト2面（4反転）を表示する。`tests/modes.py`の独立した期待RGB配列と各64×32、全8,192画素が一致した。旧版では背景2種が各1,536画素、sprite pair0が768画素、pair1が960画素不一致となる。

| ROM | 画像データSHA-256 |
| --- | --- |
| modes-bg-cg0.pce | `88ce78fce450e9b07f6e0b884b361500428f04fa5d1205f54bf2496fa5d09744` |
| modes-bg-cg1.pce | `396c5641af673b162712054d053410abe2ed36017ee2090e167315561c68f699` |
| modes-sp-pair0.pce | `4d406e0fd80e4c6fca588234c7b3839b072c84bf9931a21506e7550fb9a1f862` |
| modes-sp-pair1.pce | `a2b791264c9fe822d1ea5ccce359357137268182a8cf1605085fa17c52060a3c` |

`make test`はForth898,253件、host音声851件、PSG参照12,746フレーム、スクロール4,096画素、特殊モード8,192画素、統合94件で成功した。通常デモ・スプライト2種・ラスタ・PCMの既存画像/音声ハッシュも維持。外部CPUベクトルの過去627,508ケース成功はCPU変更がないため再実行していない。

ホームブリューの選定と600フレーム継続検証も別担当で実施した。対象と利用条件は[選定記録](investigations/homebrew.md)、実行・入力結果とRUN操作の制限は[検証記録](investigations/homebrew-validation.md)にまとめる。第三者ROMはローカル参照だけで、通常の`make test`には必要ない。

特殊モードの最終コードでもPongの600フレームを追加1回実行し、全11地点が前回結果と一致した（`build/homebrew-modes-final/report.json`）。CPU_Testも120フレーム実行し、RAM2ページの画像ハッシュが前回と一致した。最終コードでの全16ページ再実行ではない。


## DMA開始予約と完了フラグ条件（#1981）

DVSSRは上位バイト書込みでSATB転送を予約する。低位バイトはソース値だけを更新し、選択・読出し・未使用ポートの操作では予約しない。VRAM DMAは従来どおりLENR上位バイト書込みで始まる。DV/DSの完了フラグは、完了時にDCR bit1/bit0が有効な場合だけラッチする。禁止中に終わった転送を後で有効化しても過去イベントは通知しない。データ転送自体はIRQ許可と独立して行う。根拠は[固定参照実装とのDMA比較](investigations/video-dma.md)。

新規`tests/dma.fs`の独立ドライバは32,943チェック成功（stack確認1件を含む）。DVSSR/LENR開始、LENR=0/1/ffff、4方向・16bit wrap・実装領域境界、完了時の許可切替・ACK・one-shot/repeatを検証。旧版`5deda7b`で同じ回帰群の13件失敗を再現した。既存の完了通知テストもDCRを転送前に有効化するよう更新し、過去イベントの後からの通知を期待しない。

`make dma-demo`でCPU側からDCR/VRAM DMA/statusを操作する自作ROMを生成する。各1word転送後には100 NOPの余裕を置き、禁止中の完了/その後の許可/許可中の次転送/ACK後の順にRAMへ`[0,0,16,0]`を記録。転送先2箇所が`$1234`、RAMの完了印`$A5`と成功値1、64×32の緑色全2,048画素を確認。画像データSHA-256は`b92349a4bd005864c879f55405257501775315f38a4648027360e7a64a0f64de`。旧版は最初の記録が16となり、赤色画面の全画素不一致を再現した。

`make test`はForth931,195件、host音声851件、PSG参照12,746フレーム、スクロール4,096画素、特殊モード8,192画素、DMA2,048画素、統合94件で成功。既存画像/PCMハッシュは維持。提供CPU_TestのRAM2ページ120フレームも画像一致。

Pongも600フレームを追加実行（`build/homebrew-dma-control/report.json`）。全11地点の画像・SATB・主要ゲーム変数・PC/サイクル/サンプル数は以前と一致した。全RAMハッシュは変わったが、差は`int_vdcStatus`（物理RAM offset `$11`）と残ったstackの`$1F4/$1F6`だけで、いずれも`$28`→`$20`。DCRでSATB完了IRQを許可していないときの余分なDS bitを除去した結果と整合する。[上流IRQ](https://github.com/freem/freem_pong/blob/e7236e05d304cafe5ac7341bbc05607e5c3172c4/src/lib/pce/irq1.asm)が読んだstatusを保存するため、全RAM一致と表現しない。

この変更は転送開始・完了通知の条件だけで、VRAMの即時コピーとSATBの4行遅延はまだ暫定モデル。段階転送・許可区間・CPU競合は後続タスクで進める。待ちテストは`DMA-COMPLETE-VRAM`/`DMA-COMPLETE-SAT`へ分離してある。


## VRAM DMAの読出し・書込み段階（#1982）

LENR上位書込みはコピーを完了させず、`VRAM-RUNNING`を立てて転送を予約する。`VRAM-DMA-TICK`でmaster clocksを進め、2dot後にソースを読出してバッファへ保持し、さらに2dot後に転送先へ書く。書込み時にSOUR/DESRを更新し、LENRを減分する。最後のwordでLENR=`$FFFF`、running解除、余剰クロック破棄、許可されていればDV/IRQをラッチする。読出し後にソースのVRAM値が変わっても、そのwordは保持したバッファの値を転送する。

`DEVICE-TICK`は転送中だけ走査線境界で区切ってDMAと映像を進める。通常のCPU命令/ブロック転送からもこの経路を通り、同じ時間を二重に計上しない。単体テストの`VRAM-DMA-TICK`直呼出しはDMA状態だけを進めるため、MASTER-CLOCKや音源の進行を検証するものではない。既存の転送結果テストは明示的な完了待ちhelperへ更新した。

`tests/dma-timing.fs`は独立ドライバで1,570チェック成功（stack確認1件を含む）。分周4/3/2のread/write直前・一致境界、読出し時レジスタ非更新/書込み時更新、2word途中、バッファ保持、idle/余剰時間、4wordを1tick/3tickずつ進めた場合の一致、LENR=ffffの最大長、完了時DCR許可と方向更新の採用モデルを検証した。旧版`6fe6c23`へ新しい観測用状態とtick=DROPの互換スタブだけを足した診断では186件の失敗を再現した。これは未変更の旧版をそのまま実行した結果ではない。

`make dma-timing-demo`で64word転送を行う自作ROMを生成する。CPUは転送開始後にstatusを読み、300 NOP後に再読出しし、さらにACK後を確認する。開始観測時点から18/1854/1890 master ticksでDV=0/16/0となり、1word4dot×64word=1024ticksという採用モデルの前後を識別する。開始観測はI/O後の待ちを一部含むため、同時刻の端点精度は判定しない。完了後にCPUのTAIで128バイトを読戻し、ROMの元データと比較。完了印・成功値・緑色全2,048画素も一致した。画像SHA-256は前のDMA制御ROMと同じ`b92349a4bd005864c879f55405257501775315f38a4648027360e7a64a0f64de`。

旧版`6fe6c23`の本体をそのまま使うROM試験では、早期DV=16、その読出しでACKしてしまうため後のDV=0となり、赤色画面を再現した。

この段階は非即時性とread/write周期の参照モデルまで。表示中の禁止区間、HSYNC先頭、SATBとの優先、CPUアクセス待ち、BSY、転送中にレジスタやドットクロックを書き換えた際の厳密なラッチ規則は未完了。DCR方向の途中変更は参照実装に倣うliveモデルとしてテストしたもので、実機照合の結果ではない。


段階VRAM DMA統合後の`make test`はForth932,764件、host音声851件、PSG参照12,746フレーム、スクロール/特殊モード/DMA2種の期待画像、統合94件がすべて成功。提供CPU_Testも120フレームのRAM2ページ画像が前回と一致。今回は全16ページの再実行や外部CPU単体ベクトルの再実行はしていない。

## ホスト入力・フォーカス外の終了と累積終了回数（#1931）

`python3 tests/host-input.py`で、専用Xvfb・X11/XTest経由の39チェックが成功。X/Z・大文字、Tab/Enter・4矢印の押下/解放、4キー同時、フォーカス喪失/復帰、Esc・ウィンドウ終了、停止後の追加フレーム抑止、同一プロセス再起動を検証した。通常の`make test`からは分離しており、物理キーやTk経路の手動試験ではない。

フォーカスがないウィンドウの終了要求を旧`HOST-INPUT`がfocus guardで無視する不具合を再現（STOPPED=0、余分な1フレーム）。終了要求の確認をguard前へ移し、累積値`WINDOW-CLOSES`の増加だけを検知する`HOST-CLOSE-SEEN`を設けた。`HOST-OPEN`で過去の累積値を基準化するため、以前の終了要求を再起動時に新規要求と誤認しない。既存の別描画セッションの未処理終了後からPCEを初起動する場合も検証した。programmatic `HOST-CLOSE`では観察した終了回数は増えなかった。

通常/非フォーカス終了はフレーム0で停止し、明示フォーカスありの次セッションは1フレーム実行して終了。細かな同期ゲートと検証範囲は[ホスト入力の記録](investigations/host-input.md)、観察結果は`build/host-input/report.json`。最終play.fs SHA-256は`817ad0e450ab8b54ba4a3c4636a436ffec663f7197b85b84164e38790a14f0ea`。音声デバイスはmuteの試験である。


## SATB逐次転送とクロック別完了（#1983）

`SAT-DMA`は予約を消費して開始時のDVSSRを捕捉し、即時コピーを行わない。`SAT-DMA-TICK`は1word=4dotで256wordを順番に更新し、最後のwordでrunningを解除して完了時に許可されていればDS/IRQをラッチする。固定4行の完了遅延を削除した。未完了時は供給された時間を消費し、完了後の余剰時間を返す。`VDC-DMA-TICK`はSATBを優先して余剰をVRAM DMAへ渡し、read済みのVRAM bufferや残り周期を保持して再開する。

`DEVICE-TICK`は行境界で処理を区切り、その境界でSATBが始まった場合も同じ呼出しの残り時間で進行する。SATBデータとIRQの基本完了時間は/4で4096、/3で3072、/2で2048 master ticks。これは転送を許可された時間の周期モデルで、表示/HSYNCの禁止区間は次タスクで追加する。

開始時のDVSSR捕捉は本実装で選択したモデル。途中のDVSSR変更は次回予約に反映し、実行中のsourceは変えない。参照Mesen2の`SatbBlockSrc`を各wordで参照する構造とは異なる部分があり、実機のソースラッチ規則を確認した結果ではない。途中の周波数・DCR/レジスタ更新と端点の厳密な挙動は追加検証事項。

`tests/satb-timing.fs`は独立ドライバで14,683チェック（stack確認1件を含む）が成功。3分周の先頭/途中/末尾、書換え前後、source捕捉、16bitwrapとopen-bus、1/3tick分割、reset、未使用時間、完了時許可、CPU周辺接続、SATB優先・同一chunkのVRAM再開を検証した。旧版`d1823fb`へ観測adapterとraw tickの互換スタブを追加した診断では156件の不一致を再現。未変更旧版の直接試験とは区別する。既存の4行期待も、3分周でfirst/last wordとIRQが同時に到着する周辺クロック試験へ更新した。

`make satb-demo`の自作ROMはVBlankをpollし、DSの早期/遅延/ACKをCPUで保存する。VBlank検出から30/4866/4902 master ticksでDS=0/8/0。4866は現モデル4096より後、旧固定4行5460より前である。SATB全256wordがVRAM元データと一致し、緑色全2,048画素も一致。旧版本体`d1823fb`は4866でもDS=0のため赤色画面となる。画像ハッシュは前のDMA ROMと同じ`b92349a4bd005864c879f55405257501775315f38a4648027360e7a64a0f64de`。結果は`build/satb/report.json`。

全`make test`が成功（Forth947,476件、host音声851件、PSG参照12,746フレーム、スクロール・特殊モード・DMA3 ROMの全画素、統合94件）。Pong600フレームの全11地点は前回DMA制御修正後の画像・全RAM・SATB・ゲーム状態・PC/サイクル/サンプル数と一致した（`build/homebrew-satb-clocked/report.json`）。提供CPU_Test全16ページも670フレーム再実行し、全画像ハッシュと境界範囲が前回に一致。実機のVRAM待ちスロット一致を判定するものではない。


## DMA許可区間・BURSTと表示許可のラッチ（#1984）

物理進行は`VDC-DMA-WINDOW-TICK`を通し、許可された時間だけraw DMAエンジンを進める。最初の可視行へ入る境界で通常DMAを止め、VBlank通知・SATB開始の同じイベントで再開する。各VCE行の先頭8dotは除外し、採用区間を`[8×divider,1365)`とした。途中のread値・残り周期・SATB位置は禁止区間でも保持し、許可が戻ってから再開する。

初期のSCANLINE範囲だけの判定では、最初の空白行の頭でVRAM DMAが先に進み、現実装のVBlank通知/SATB開始より早く完了する問題を独立ROMで発見した。`DMA-BLANK`を通知と同じイベントで更新し、VBlank pollがDVを先にACKしてしまう挙動とSATB開始より前の先行転送を解消した。現在の通知自体の水平位相・行境界は粗いモデルであり、P13の精度比較へ残す。

BURSTはフレーム境界で両表示bitがOFFなら捕捉する。途中でCRの表示bitを消すだけでは、すぐBURSTやDMA許可へ切り替えない。BURST中に表示をONにしても次のフレーム捕捉まで描画は禁止する。通常の背景/スプライト表示許可はY捕捉時点でラッチし、時刻付き描画に使う。`DRAW-LINE`等の静的補助語は従来のレジスタ直参照を維持。初期化はBURST=false、blank=trueのモデルで、電源投入時の回路状態を測定したものではない。

新規`tests/dma-windows.fs`の独立ドライバは10,120チェック成功（stack確認1件を含む）。3分周HSYNCの前/境界/後、read前/後の表示pause、可視移行/VBlankイベント、CR途中変更とBURSTの区別、フレーム捕捉/解除、時刻付き表示と静的補助語、SATB優先を含む6行の全275状態について1/3tick分割の一致を検証した。既存SATBの周辺接続テストも、許可された時間に対する周期と禁止時間を区別する期待値へ更新した。

`make dma-window-demo`のROMはBG表示をONにしたフレームを経て、frame1の画面行16・phase81で64word DMAを始める。開始1818ticks後（行17・phase534）もDV=0。VBlank検出23130ticks後（行33・phase6）もDV=0で、通知後の300 NOPを経た24960ticks後（行34・phase471）にDV=16、ACK後0となった。CPU読戻し128バイトと緑色全2,048画素が一致。旧版`1a8f71c`の常時許可モデルでは表示中にDV=16となって失敗した。画像ハッシュは従来のDMA成功画面と同じ。記録は`build/dma-windows/report.json`。

全`make test`が成功（Forth957,595件、host音声851件、PSG参照12,746フレーム、各自作画像、統合94件）。Pong600フレーム全11地点は前回の画像・全RAM・SATB・CPU状態と一致。提供CPU_Testも全16ページ670フレームを再実行し、全画像ハッシュと境界範囲が前回に一致した。

ここまででCPU要求のpending・BSY・追加wait・描画中のCPU専用枠はまだ未実装。DMAのraw tickは単体検証用で禁止区間を適用せず、機械全体はwindow経由で進める。HSYNCの正確な開始位相と端点、VBlank/ラスタIRQの水平位相、異常な表示レジスタ組合せは実機未照合の採用モデルである。


## CPU VRAM要求キューと追加待ち（#2015）

`emu/pce/vram.fs`でCPUのread/write要求・初期遅延・背景のCPU枠を管理する。MAWR/MARR/VWRのデータ書込みは先行read/writeを待ち、MARR高位とVWR高位は自分の要求を予約して戻る。VRR読出しはreadだけを待ち、reg2の上位読出しで次prefetchを予約する。statusは要求が残ればBSY=64を返すが、その読出しやIRQ ACKは要求自体を消さない。他のVDCレジスタ/VCE/ROM実行を要求待ちにしない。

通常のCPU実行中にも要求は進行し、ポートで追加待ちが必要な場合だけ3 master ticksの周辺進行を反復する。固定1CPU cycle（fast=3、slow=12 master）の映像ペナルティとは独立。`CYCLES`/`CLOCKED-CYCLES`へ追加master waitを二重計上せず、`CPU-WAIT-TICKS`に記録する。read buffer/MAWR/MARR加算とVRAM更新は要求の実行時。既存の同期VDC fixtureも、観察したい時点で明示的に`CPU-WAIT-ALL`するよう更新した。

初期delayは参照Mesen2の候補値（read /2=15・/3/4=24、write /2=12・/3=18・/4=21 master）を採用し、未選択の資料差と推測部分は[CPU待ち調査](investigations/video-cpu-waits.md)へ記録した。HSYNC先頭を禁止し、背景fetchのVM00では0/2/4/6、VM01/10では2/3、VM11ではCPU枠なしとする。背景域外/BURST/blankの交互dot枠はSATB/VRAM DMA動作中にCPUへ渡さない。一方、VDWでDMAが保留中でも背景CPU枠は使う。同じtickのDMA最終読書きとCPU要求を重ねない。スプライト専用fetch占有、要求初期遅延/端点の実機一致は未完了。

独立`tests/vram-access.fs`は893チェック成功（stack確認1件を含む）。3分周×VM4×8slot、初期delay・HSYNC・行末、同時要求read優先、DMA/SAT最終枠排他、INC4値と16bit/未実装領域、BSY/ACK/reset、全portのwait関係、例外後hook復元・CPU-ACTIVE解除、fast/slowの6固定cycles+追加master wait、TIA/TAIを確認した。

`make vram-demo`の2 ROMは65word DMA中にVWR高位を発行し、待たず戻る→直後BSY64→次低位アクセスが先行writeを待つ→BSY0→`$5678`読戻しを確認する。高位発行の追加待ちは0、後続低位の追加待ちはfast996/slow753 master ticks。slow753は3の倍数だが12の倍数ではなく、低速CPUの1cycleへ丸めていない。各I/Oの固定cycle増分は1のみ。全4,096画素が緑色と一致。旧版`c45bb18`ではBSY0・consumer wait0となり赤画面を再現した。旧版traceだけには未定義の待ち統計変数を0で補うshimを加え、デバイス本体は変更しない。

全`make test`が成功（Forth958,487件、host音声851件、PSG参照12,746フレーム、各自作画像、統合94件）。通常/スプライト/ラスタの画像は維持したが、通常デモのPCMは`ee139a355ad5bf67dd69c349d343342662b347817d23778370a50301e67fa3fb`へ変わった。同じROMを旧`c45bb18`と新coreで追跡すると、最初のPSG key-onはmaster82293/サンプル183からmaster91482/サンプル204へ9189ticks遅れた。VRAM初期化の待ちが音源開始時刻を変えた結果であり、PSG内部参照PCM12,746フレームの一致は維持。旧PCMハッシュは`8d8912ccb0dfbd9e2399cda804261be3f71a4bd905e266548675301206aaa09c`。

提供CPU_Testは全16ページ670フレームを完走し、ページ識別も成功。ただし全画像は以前と異なる。CPU命令単体は変更していないが、VRAM初期化とI/Oのmaster位相が変わるため、過去画像一致を成功条件にせず診断値として記録する。Xページの単一境界はRAM31〜40、ROM32〜40（各46行）。これは実機タイミング全項目合格を示さない。過去の外部CPU627,508ケース成功は継続参照し、今回は再実行していない。


CPU待ち追加後のPong差分も[記録](investigations/homebrew-validation.md)へ追記した。同じc443301固定ソースの600フレーム実行2回で全11地点が完全一致し、先行runとも一致。最初のRNG処理までの旧/新差10764masterは新CPU追加wait10764と一致し、最初のseed列とseed0→99の書込みは同じだった。その後の待機ループ中のRNG呼出回数がframe1で404/297へ分岐し、次serveも実測seed5/248から原本式により方向4/3へ変わる。画像破損や無害性を断定せず、時間依存を実測した経路として記録する。入力中2Pの2画素差は1P処理後・2P処理前の採取位置と整合し、解放後には両者一致。新600フレームの代表画像は`1436303f927a9ac37adc6b23294981345f32215af7e1415e7a945adf8252185a`、スコア1:1、master215397006、CPU70988214cycles、481395samples。

## VDCイベント許可とACKまでのIRQ保持（#2027）

[状態フラグ調査](investigations/video-status.md)で、メーカーHuC6270 Manual H7-4/H7-6/H7-11と4固定参照実装の合意を確認した。RR/VDもCR bit2/3許可時のイベントだけをラッチするよう修正し、禁止中のイベントを後から許可して再生しない。一度ラッチした低6bitはCR/DCRを後から無効化してもSR読出しまで残り、IRQ出力も保持する。BSYはCPU要求の状態から加え、IRQ原因やSR ACKのクリア対象にしない。

VBlankのイベント許可と、DMA-BLANK解禁・SATB開始は分離した。VBlank IRQが禁止されていても物理DMA進行は始まる。VBlankをpollする自作生成器3件は、CPU SEIを維持しつつVDCのVD許可を設定するよう修正（demo CRc0→c8、satb CR0→8、dma_window CR84→8c）。原本のCPU_Test/freem pongは対応するCR許可を既に使うため変更しない。

新規`tests/status.fs`は独立ドライバ336チェック成功（stack確認1件を含む）。全6eventの禁止後enable非再生、許可後disableでも保持、ACK、CPU SEI/IRQ1 maskとVDCラッチの独立性、複数原因OR、BSYだけなら非IRQ、非ACKポート、実際のCPU IRQ入口の非ACK、VBlank許可とDMAの独立を確認。旧版`c443301`の本体では31件失敗を再現した。

統合`make test`はForth958,822件、host音声851件、PSG参照12,746フレーム、各画像、統合94件で成功。通常/スプライト/ラスタとPCM ee139a35...は維持。修正後CPU_Testを120フレーム起動した画像は直前版のRAM2画像と異なり、IRQ状態と初期化位相に依存する診断のため過去画像一致を合格条件にしない。この段階では全16ページを再実行しておらず、厳密な実機タイミング合格も判定しない。


## 音声API異常時の後始末と再起動（#1932）

[音声異常系の記録](investigations/audio-errors.md)と任意の`tests/audio-errors.py`で、実PCM APIを含む88チェックが成功した。閉鎖済み/非所有IDへのWRITE/WAIT/CLOSEは実測`-521`、停止済みWRITE/WAITは`-534`、二重OPENは`-528`。`HOST-CLOSE`は`-521`がIDの失効を証明する場合にだけ保持を解除し、エラー自体は報告する。再試行可能なbusy/cancelや未分類のエラーではハンドルを保持する。

PCM closeはiorだけでなくhost/scope復旧でTHROWし得るため、ゼロ引数の局所処理をCATCHで包み、window後始末をした後に同じエラーを再送出する。`PCE-PLAY`の元エラー優先とWAV終了試行は維持。旧close条件を戻したコピーではstale IDが残って新規実行を2回とも`-4707`にする不具合を再現した。

実APIと明記したwrapper/mockを分け、WAV7個のRIFF/dataサイズ（各3240 bytes）、再起動2回、primary error優先、window/handle/FD解除を確認。unit音声は868件成功。物理unplug、実close busy/cancel/scope障害、実OPEN unavailableは誘発しておらず、実機障害全ケースの合格とはしない。最終play.fs SHA-256は`d4f91fc6642080c435d2a14d89726567157e84e8f50b08251ac8967211c0b8b4`。既存のホストキー39件も最終コードで成功（`build/host-input-after-audio/report.json`）。

最終`make test`はForth958,822件、host音声868件、PSG参照12,746フレーム、各期待画像、統合94件が成功した。

## 実時間出力の基準測定（#1933）

[ペーシング測定](investigations/playback-timing.md)の固定ソースで、private Xvfb・60フレーム各3回を測定。音声あり中央値3.3911秒（17.69 fps）、mute3.3866秒（17.72 fps）。全フレームのHOST-PACE余裕時間が負でsleep0、PCM-WAIT0、loop coreは約99.5%。音声全47956フレームは60回のWRITEで受理され、engine未消費queue799〜800、空バッファ59 episodeを観測した。物理device xrun/聴感/再生位置は未測定である。

CLI・出力フック・フレーム制御/異常系の初期統合は完了。速度不足と出力不足は解消しておらず、P14のコア性能改善と再測定で継続する。計測用の生成コピー/挿入箇所と公開APIの正確な意味は前掲文書へ記録した。

## PSG一次資料と未検証範囲（#1937）

[PSG精度調査](investigations/psg-accuracy.md)でメーカー14ページの原本を取得・ページ画像も確認し、通常DDA/共通counter/LFO倍率とsource可聴、freq0禁止・ノイズ特殊値未定義、gain/mute境界と各実装差を整理した。デジタル参照12,746フレーム一致を実機録音比較と混同せず、8つの独立試験案とROM/ADC/原本PCM/マーカー・drift/gain/DC/PSD/aliasの比較手順を記録。物理録音やアナログ再構成、全混在modeの実機一致は未完了のままである。

## コア高速化の統合検証（#1940）

[性能改善の記録](investigations/core-performance.md)を参照。4変更を並行実装し、固定ソースの60frames各3回で通常デモ17.94→19.67 fps、6音デモ27.53→31.37 fps。全8診断条件のCPU終了状態・sample数が変更前後で一致。971,118 Forth checks、音声・ROM・描画の全回帰も成功した。約60 fpsには未達で、実時間性能は継続課題。

## MWR反映時期と未完VRAM DMA取消

[メーカー資料との照合と採用モデル](investigations/video-accuracy.md)を参照。VM/SM/SCREENはVBlankで捕捉、CMはrender後に次行へ反映する。CPU slotもeffective VMを使用する。非BURSTの通常表示開始で未完VRAM DMAを取消し、次blankの自動再開と取消時DV発生を防ぐ。未規定の内部レジスタ/半word保持は暫定モデルとして区別した。

独立DMA取消526 checks成功（旧d936eb0は135 failures）、MWR38 checks成功。統合`make test`で971,683 Forth checks・868 host audio checks・PSG既存12,746＋新2,047 stereo frames・全自作ROM検証・94 integration checksが成功。96 render casesの1,879,648 bytes goldenも維持。render fixtureはraw/effectiveを同値に初期化し、pixel/fetch回帰と反映時期のunitを分けた。CPU命令自体は変更しておらず、外部627,508ケースは前回記録を参照。

高速化版の600frame連続再生では約19.3 fps、PCM API待ち/エラー0、engine empty599 episodes。実時間速度と音声供給不足は解消していない。上記映像修正より前の固定ソースでの測定であり、最新の全変更を同一測定条件で確認した数値と混同しない。

同じ映像修正後に提供CPU_Test_10.pce（既知SHA63a568b8...）を全670フレーム再実行し、RAM/ROM各2〜8/Xの16ページを取得。Xの単一色境界はRAM31〜40、ROM32〜40、各46 rows。自動チェックの完走・16ヘッダー識別は実機タイミング合格を意味しない。結果はbuild/compat-report.json、ROM/画像素材はGit対象外。

## CPUからの遅いCM書込みを行う自作ROM

`make mwr-demo`でCG0→CG1/CG1→CG0の2つのオリジナルROMを生成し、`python3 tests/mwr.py`で各64×32、合計4,096画素を独立期待RGBと比較する。frame1〜4の対象row16でphase999/1005（表示終端448より後）にCMを書き、現在行は旧pair・次行から新pairとなること、書込直後のraw/effective値が分かれていることをCPU/master traceで確認した。旧4fc70f1では両ROMともrow16の不一致を再現した。

画像SHA: CG0→CG1 `a55d9d486466c45631dac238d5deee06c49f521852858b15ccbe71e9b8cacd2c`、CG1→CG0 `63b0c79261340c5880b93dbed84526b2e27eccdbdd6f5bfa81d694eb245c79c6`。採用した行ラッチモデルのCPU統合検証であり、実機のdot境界測定ではない。

## PSG zero寄与短絡とFETCH候補の採否

[PSG実測](investigations/psg-zero-performance.md): CHANNEL-SAMPLEが0の時だけ左右GAIN計算を省く。before/after交互各3回の60frame通常buildでdemo 3.025049→2.934589秒（約3%短縮）、six-waves 1.858078→1.856744秒（揺らぎ内）。全12runのCPU/master/sample/stack一致。最終make testで971683 Forth checks、868 host audio checks、PCM14793framesと巨大tick3条件、全自作ROM/96renderケース/94integration成功。

[FETCH実測](investigations/fetch-performance.md): 3候補の18494意味チェックは成功したが、full PCEのlocal版短縮は約1.57%、stack版約0.58%。CPU単独generic busとの両立にも分岐が必要になるため、今回は本体へ採用しなかった。CPU命令コードは変更していない。

## 周辺イベント集約の試作と採用保留

[再現パッチ・実測・検証](experiments/README.md)を保存した。旧scalar版との15シナリオ、83scalar fields、全device memory/callback観測の56 snapshots（109624704 bytes）が一致。最終試作のsix-wavesは約23.6%高速化したが、通常demoの時間が約1.4%増えたため標準実行経路には採用しない。標準SYSTEMは78596fdから変更なし。

標準とパッチ適用コピーの両方で全make testを成功確認（Forth971683/971721、host868、PSG14793frames、全ROM、integration94）。benchmark全8診断条件の短縮実行も両版成功。ゼロtickの公開API反例は[計測記録](investigations/device-tick-profile.md)、SM別sprite fetchと未確定点は[調査](investigations/sprite-fetch.md)を参照。

## 二つのframe loopの標準AUTO採用

[設計・実測・制限](investigations/dual-frame-loop.md)を参照。従来scalarの命令/I/O hotpathに判定を追加せず、新engineと一時hookを別moduleへ分離。frame入口で2回warmup後probeし、I/Oが多いROMは旧loopを使う。cold RUN-FRAME/RESET入口のみDEFER接続し、PCM callback内は4hookを退避、callbackの再bindを上書きせず、handoffは元targetまで進める。

AUTO/強制BATCH各18scenario、36比較・118snapshot・93scalar fieldsと全mutable device arrays/callback観測が固定旧a8e9cacと一致。5種類の例外caseでは実BATCH進入も確認。追加38assertionsを含むmake testはForth971721、host音声868、PCM14793frames、全自作ROM/96renderケース/94integrationが成功。実入力39・音声異常88も成功。CPU_Test全670frames/16ページは保存済み旧版の画像/診断と全一致。

通常build60frame各3回では通常demo約20fpsで同程度、six-waves約31.7→38.6fps。600frame各3回では通常中央値約1.23%時間増（実行範囲は重なる）、six-waves約31.4→38.4fps。両方の全生値を保存し、小差を隠して一律の高速化とは扱わない。8診断条件を4frameで確認しwarmup後の経路と共通bodyのno-audio置換を実行した。常時約60fpsは未達。

## AUTO再判定と純sprite decode

[AUTOの再判定](investigations/auto-reprobe.md)は、成功したAUTO scalar呼出し64回の後に適格な入口で再probeする。強制engine・nested・foreign hook・失敗callの扱いを独立検証し、144frameの負荷変化ROMでも固定旧版と全state/PCM/配列が一致した。frame3/68はheavy、133でquiet判定、134からbatchへ復帰する。

[純decode分離](investigations/sprite-decode.md)では面wordからの色計算だけを分け、既存wrapperのVRAM読出し数・順序を保持した。96fixtureの1,879,648 bytesと読出しtraceが固定golden・旧版に一致した。両変更を含むmake testはForth973634、host音声868、PCM14793frames、全自作ROM、94integrationが成功。実機の取得窓や一般ROMの実時間動作は後続工程で確認する。

両変更を含む通常buildの600frame各3回では、固定2bc6711の強制scalarとの比較で通常19.71→19.73fps、6音31.38→38.30fps。全終了state一致。旧AUTOとの直接比較や再判定単独の効果とは区別する。生値・固定hash・再現コマンドは上記AUTO調査に記録。実時間性能gateは未達のまま。

## 実機確認の省略

ユーザー決定: PC-ENGINE本体・記録環境がないため、本体での映像/タイミング/音源比較は初期版の必須条件から除外する。PC-ENGINE本体との映像・タイミング・音源の比較は実施しない。確認待ちの作業として残さず、検証対象外とする。PC上の自動検証・実時間性能・音声供給の条件は維持し、PC上の聴感確認は本体比較と分ける。追加ROMはroms配下の提供済みHuCardを対象とする。 自動試験の成功は、実機との一致を保証するものではない。

## VCE白黒表示の採用

[VCE白黒表示の実装記録](investigations/vce-monochrome.md)を参照。全512色と制御履歴の独立14251checks、make testのForth987884/host868/PCM14793/94integrationが成功。96renderの固定golden・旧版との画素/state/VRAM readtrace一致。旧AUTO対新AUTOの60frame各3回では通常時間中央値約0.64%増（範囲は重なる）、6音は短縮。生値と条件を保存し、高速化とは扱わない。実機比較は実施しない。

## 提供Nyanjaアーカイブの分類

ユーザー指定roms配下の7zを一覧で分類した（#2234）。nyanja-demo-final.7z と nyanja-demo-final(1).7z は各134282131bytes、同SHA256 e6816a6df1e9d36d77ff6a0d01df1196f934b2edc1cfff37aa97f1b42e07cc5bで完全重複。内部はCUE818bytes・ISO3442688bytes・WAV11本のCD形式bundle。The Nyanja 1p PC Demo.7z は161036091bytes、SHA256 3df2582a0f6939459c3e9fb54a4ac4d5d7b181bfd1af70e3bb483108e72a40f8、EXE/DLLと素材を含むWindows版構成。いずれも.pce/README/license entryはない。アーカイブを展開・実行せず、CUE本文やISO内部の機種識別はこの分類に含めない。

現在の初期版は通常HuCard対象でCD-ROM²とWindows実行ファイルは対象外のため、エミュレーターの動作検証には使用しない。素材はGit対象外のまま保持し、既存CPU_Test・ホームブリューの検証を継続する。

## 静的sprite descriptor

[捕捉契約と実装](investigations/sprite-descriptor.md)に従い、SAT順16部分・行ID/世代・RAW/TIMED・RESET無効化を追加。旧rendererはそのまま使う。独立30358checks、全make testはForth1018241/host868/PCM14793/94integrationと96render golden/readtraceを含め成功。取得タイミング変更としては扱わない。

## 静的cache・提供ROM読込・実行の統合回帰

Forth2435111 checks、host868、生成ROMサイズ9262、隔離cache trace1416883、PCM14793frames、全自作ROM/96render golden-readtrace、106integrationが全make testで成功。旧24KiB拒否caseは8KiB単位受理の仕様へ合わせ、24KiBが実際に同じ画面/WAVを生成する正の検査と不正size拒否へ更新した。

[提供8本](investigations/provided-hucard-smoke.md)と[ZIP代表3本](investigations/provided-zip-smoke.md)はそれぞれ120frame・scalar/AUTO/idleを実行。計33runの入力ありscalar/AUTOで記録対象のCPU等終端・画面・全生成WAV・保存memory一致、WAV形式/sample数も検証。全ゲーム進行/物理音声/実機の合格とは区別する。

[性能基準](investigations/performance-baseline.md)と[採否分岐](investigations/performance-rules.md)も固定。通常headless coreの3ROMは19.93/38.05/25.66fpsで実時間未達のまま。

## 明示窓sprite取得unit

[契約と結果](investigations/sprite-fetch-unit.md)を参照。独立1699checks、1681case/17814snapshotの1master/固定/seeded chunk一致、各方式36768assertions。全make testはForth2436701/host868/ROMsize9262/cache1416883/fetch1699/PCM14793/106integrationと全ROM/96renderを含め成功。標準bus/VIDEOへ未接続であり、標準取得時刻を変更しない。

[待機契約](investigations/wait-loop-decision.md)は38case/76比較/348snapshotと全PCM一致でfixtureを準備済み。実加速はまだなく、AUTOの実加速必須負例が失敗し、FRAME2ではWAIT2でもbulk0を保つことを確認した。

## BRA selfのAUTO採用

[実装・生値・再現条件](investigations/bra-acceleration.md)を参照。86独立比較/398snapshot/全PCM一致と実進入assert、60/600frame各3回の旧AUTO比較で採用。600frameのsix-waves38.23→61.22fps、demo19.90→19.95/Pong25.06→25.16は小差で範囲重複。採用後make testはForth2436701/guard123/host868/ROM9262/cache1416883/fetch1699/1681chunk case/PCM14793/106integration等が成功。3ROM実時間・通常window/音声の終了gateは未達のまま。
