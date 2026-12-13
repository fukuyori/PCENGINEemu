# CPUとVRAMアクセス待ちの参照モデル・検証ROM条件

調査日: 2026-12-13。タスク [P] #2008（親 #1985）。開始20:17 JST、終了予定20:35 JST。今回は資料・ソース照合と検証条件の設計のみ。本体やテストROMの実装、実機測定は行っていない。

**全VDC/VCEアクセスの1 CPU cycle固定ペナルティと、未完了のCPU VRAM要求を待つ追加時間を分ける。DMA動作中という理由だけでCPU全体や全VDCポートを停止させない。** 以下の詳細は採用候補の参照実装であり、実機で確定したタイミングではない。

## 根拠と採用範囲

| 根拠 | 固定版・確認した箇所 | 用途と制限 |
| --- | --- | --- |
| [Mesen2 PceVdc.cpp](https://github.com/SourMesen/Mesen2/blob/c1fe01129dcfbaf80d69e006a72189fd4283d7e8/Core/PCE/PceVdc.cpp) | `ReadRegister` / `WriteRegister`、`QueueMemoryRead/Write`、`ProcessVramAccesses`、`WaitForVramAccess`、描画フェッチとDMA | 主な互換性モデル候補。初期遅延・3 master clocks刻みの待ち・VDC周期との整列は同ソース自身が推測/未完成とする |
| [Mesen2 PceMemoryManager.cpp](https://github.com/SourMesen/Mesen2/blob/c1fe01129dcfbaf80d69e006a72189fd4283d7e8/Core/PCE/PceMemoryManager.cpp)、[同.h](https://github.com/SourMesen/Mesen2/blob/c1fe01129dcfbaf80d69e006a72189fd4283d7e8/Core/PCE/PceMemoryManager.h)、[PceCpu.cpp](https://github.com/SourMesen/Mesen2/blob/c1fe01129dcfbaf80d69e006a72189fd4283d7e8/Core/PCE/PceCpu.cpp) | 固定1 CPU cycle、`ExecSlow`、`ExecFastCycle`、`ProcessCpuCycle` | 固定ペナルティと追加waitの時計単位・実行順の区別 |
| [Mednafen vdc.cpp](https://github.com/libretro-mirrors/mednafen-git/blob/c6168b2f491486ed4a1c237113c75792f14729db/src/hw_video/huc6270/vdc.cpp)、[vdc.h](https://github.com/libretro-mirrors/mednafen-git/blob/c6168b2f491486ed4a1c237113c75792f14729db/src/hw_video/huc6270/vdc.h)、[vce.cpp](https://github.com/libretro-mirrors/mednafen-git/blob/c6168b2f491486ed4a1c237113c75792f14729db/src/pce/vce.cpp) | `DoWaitStates`、pending操作、`WS_Hook` | 独立比較。MAWR/VWR低位等の待ち条件がMesen2と異なり、唯一の正解にはしない |
| [HuDK VDCレジスタ](https://blockos.github.io/HuDK/doc/files/include/vdc-inc.html) | VWR低位ラッチ、上位書込み、busy flag | 基本機能の補助資料。busyをCPUアクセス枠待ちと説明する |
| [VDC Reference Manual](https://datacrystal.tcrf.net/wiki/VDC_Reference_Manual) | MARRの読出し予約、MWRのCPU/BAT/CG枠、BURST | 本文の直接取得は利用できず検索インデックスで照合。BSY/DMA等の記述の差・誤記もあるため、単独の根拠にしない |
| 提供CPU_Testのローカル原本 | `roms/CPU_Test/readme.html`、`source/Inst_X.asm`、`source/macros.asm` | 実測例・VRAM転送の試験条件。ROM素材は読み取り専用、Git対象外 |

Mesen2の固定コミットは`c1fe01129dcfbaf80d69e006a72189fd4283d7e8`、Mednafenは`c6168b2f491486ed4a1c237113c75792f14729db`。コードの転載・流用はしていない。DMAの開始・許可区間・SATB優先は[DMA調査](video-dma.md)、MWR/SMの各アクセス幅と描画面は[特殊モード調査](video-modes.md)を参照し、同じ共通スケジューラへ統合する。

## ポート別の待ち条件

次表の「待つ」は**既に存在するCPU要求**への追加waitを指す。すべてのVDC/VCEポートには、これとは別に現在の1 CPU cycle固定ペナルティがある。VDCのデータポートはoffset 2/3、選択レジスタは`VSELECT`で区別する。Mesen2の`WaitForVramAccess`は、呼び出された場合にpending read/writeの両方がなくなるまで待つ。

| CPU操作 | 追加wait条件（Mesen2） | 操作後に新しく予約するもの |
| --- | --- | --- |
| status読出し、offset 0 | なし | なし。IRQ/statusのACKと、pendingに基づくBSY表示 |
| 選択レジスタへの書込み、offset 0 | なし | なし |
| 未使用offset 1の読書き | なし | なし。読値0・書込み無視 |
| MAWR `$00`の低位/上位書込み | 先行read/writeがあれば待つ | なし。待ちが終わってからアドレスを変更 |
| MARR `$01`の低位書込み | 同上 | なし。読出しバッファを新たにロードしない |
| MARR `$01`の上位書込み | 同上 | 次のVRAM readを予約 |
| VWR `$02`の低位書込み | 同上 | なし。低位ラッチだけを更新 |
| VWR `$02`の上位書込み | 同上 | 低位ラッチと上位値のword writeを予約 |
| VRRとしてoffset 2を読む | pending **read**があれば待つ | なし。現在のread buffer低位を返す |
| VRRとしてoffset 3を読む | pending **read**があれば待つ | 現在のbuffer上位を返した後、reg `$02`選択時だけ次のreadを予約 |
| reg `$02`以外を選択してoffset 2/3を読む | 上と同じ | 次readを予約しない。既存bufferを返す |
| 他のVDCレジスタへの書込み、VCEアクセス | CPU VRAM要求を理由とするwaitなし | VDC VRAM要求は予約しない |

重要な非対称性:

- MARR高位/VWR高位は、先行要求を待ってから**自分の要求を予約して戻る**。自分が発行した要求の完了を同じポートアクセス内で待つモデルではない。
- DMA中でもCPU要求がなければ、MAWR/MARRのアドレス設定や最初のVWR高位書込みはDMA完了を待たない。後続のVWR低位が先行writeを待つことがある。
- pending writeだけがある状態のVRR読出しは、Mesen2ではそれだけを理由に待たない。上位readが次readを予約してread/writeが同時pendingになることもあり、そのモデルではread側が先に処理される。両者を無条件に排他的としない。
- MAWR/MARRの加算、VRAM書込み、read bufferの更新は要求が実際に処理された時点の動作と分ける。途中のMAWR/MARR書込みが先行要求を待つ条件を省くと、先行データが違うアドレスへ向かい得る。

MednafenではMAWR書込みとVWR低位は待たず、MARR高位/VWR高位とVRR低/高読出しがbusy全体を待つ。VRAMアドレスを要求の発行時に保存・加算する構成も異なる。したがって、Mesen2の低位待ちだけをMednafenの発行時加算へ足す等、異なるモデルを部分的に混ぜない。上表を採用するならその旨を互換性の記録へ残し、差の出る低位/高位の単独操作を検証する。

## 固定ペナルティと追加時間

Mesen2では全VDC/VCE読出しの前に1 CPU cycleを進め、書込みとST0/ST1/ST2ではポートの操作後に1 CPU cycleを進める。この順序は現在の`MACHINE-IO@` / `MACHINE-IO!`と対応する。PSG・タイマー・パッド・IRQポートにはこの映像用固定ペナルティを広げない。

`ExecSlow`はfast tickを4回呼ぶため、固定1 CPU cycleは高速時3、低速時12 master clocks。一方、Mesen2の追加waitは`ExecFastCycle`を反復し、低速CPUでも3 master clocksずつ周辺を進める。`PceCpu::ProcessCpuCycle`を経由しないため、CPUの命令サイクルカウンタとマスター時刻を同じ値として扱えない。追加waitを既存の`VIDEO-WAIT`の反復へ単純に置換すると、低速時の12 master clocks量子化になり、同参照モデルとは異なる。

初期の要求遅延も同実装の仮説である。

| VCE分周 | read予約後の初期遅延候補 | write予約後の初期遅延候補 |
| --- | ---: | ---: |
| /2 | 15 master clocks | 12 master clocks |
| /3 | 24 master clocks | 18 master clocks |
| /4 | 24 master clocks | 21 master clocks |

これは追加waitの総時間ではない。遅延後にもCPU枠やDMAの終了を待つ場合があり、発行後の通常CPU実行や固定ペナルティ中にも要求は進行する。`Exec`内の処理順と3 master clocks刻みで判定が行われるため、表の値をそのままCPU命令へ足さない。実機の初期遅延・周期整列が確定した数値としてREADMEや合格条件へ書かない。

## CPU要求へ与えるVRAM枠

Mesen2候補の判定は「表示しているか」だけでなく、垂直状態、実際の背景フェッチ範囲、spriteフェッチの残り、BURST、DMA状態を使う。

- 垂直表示範囲外、BURST、または描画フェッチが不要な区間では、原則として1 dotおきにCPU要求を処理する。SATB/VRAM DMAの実行中はこのCPU処理を禁止する。
- 背景フェッチ範囲では、VM=00はフェッチループ内の0/2/4/6、VM=01/10は2/3、VM=11はCPU枠なし。これはフェッチループの0始まりindexであり、scanline先頭からの`phase & 7`へ直接読み替えない。開始位相も合わせて定義する。
- 背景フェッチ外でsprite有効なら、そのsprite数とSM別4/8/16 dotの占有が終わるまで待つ。占有が終わった後は1 dotおきに戻る。0 sprite・sprite禁止と、単に出力が透明である場合を混同しない。
- 参照版の背景フェッチ範囲はHDWそのものより広い。`displayStart-16 dot`から`displayWidth+16 dot`分を確保し、物理scanline末尾で切る。`ProcessVramAccesses`にはscanline 14〜255という参照実装固有の条件もあり、レジスタで作る垂直状態と同一視しない。
- HSYNC先頭8 dotはCPU要求も禁止する候補。同版のCPU判定は`< 8 dot`、DMA判定は`<= 8 dot`で端点が異なる。両者を無根拠に揃えず、境界前/境界/境界後を別に記録する。
- VDW中にCRの表示bitを消しただけでは、次の適切なラッチ時機までBURSTとして扱えない。BURSTに入る前提と許可区間は前掲のDMA調査と共有する。

DMAが進む区間ではSATBがVRAM DMAより優先される。CPU要求の処理もこの所有権を踏まえて行い、DMAとCPUが同じVRAM枠を二重使用しない。特に参照版は、VDWの背景/spriteフェッチ側の分岐ではDMA-runningだけによるCPU禁止を行っていない。DMAがVDWで保留中でもCPU用フェッチ枠は使えるため、「runningフラグが消えるまでCPUを待たせる」という単一条件へ縮約しない。VM=11の表示フェッチで一時的にCPU枠がなくても、通常の水平/垂直タイミングでは後の解放区間まで周辺を進めて待つ。常時CPUを停止させるフラグへ変換しない。

BSYの候補はpending read/writeの有無であり、単純なDMA-runningではない。status読出し自体は停止せず、下位のIRQ/statusをACKしてもpending要求を消さない。HuDKとMesen2/Mednafenはこの解釈に近いが、DataCrystalのDMA-busyという表記との差は残る。DMAだけ動いてpendingなし、pendingだけありDMAなしの2条件を分け、実機確定値として扱わない。

## Forthへ統合する位置

対象は[system.fs](../../emu/pce/system.fs)と[video.fs](../../emu/pce/video.fs)。DMA workerは並行して段階転送へ更新中なので、以下は現在の関数境界を使った設計案である。

1. `MACHINE-IO@` / `MACHINE-IO!`の冒頭の`SYNC-CPU`を維持し、そのI/O時点までの基礎CPU時間を先に進める。読出し前/書込み後の既存`VIDEO-WAIT`も残す。ST0/ST1/ST2は現在TIMES=4＋固定wait=1で5 cyclesなので、TIMES側へさらに1を加算しない。
2. `VDC@` / `VDC!`内で上表に一致する時だけ、CPU VRAM要求を待つフックを呼ぶ。VDC全ポートを`VRAM-RUNNING`で一律に止めない。VRAMアクセスを生む高位操作はqueueへし、低位ラッチ・read buffer・予約アドレス/データ・残遅延・要求種別を保持する。
3. queueの進行は`DEVICE-TICK`からの動画スケジューラで行う。待ち側は`MACHINE-STEP`を再帰呼出しせず、周辺の時刻だけを進める。タイマー・PSG・走査線・スクロールラッチ・DMA・IRQ状態は進行し、現在のCPU命令/ブロック転送の完了までは割込みを新たに実行しない。
4. 追加waitをmaster clocksで進めるなら、最初の`SYNC-CPU`で基礎時間を消費した後、追加分だけ`DEVICE-TICK`を呼ぶ案がある。この追加分を再び`CYCLES`×`STEP-DIVISOR`として命令末尾へ計上しない。CPU `CYCLES`と追加master待ちの意味を別に記録する。整数CPU cycleへ丸める案を選ぶ場合は、低速時に参照版と異なることを明記する。
5. ブロック転送は既存の17固定cycles＋各byte6cyclesと、各映像I/Oの固定1cycleを維持する。各byteのI/Oから入る追加waitが`CLOCKED-CYCLES`や命令末尾の残りへ二重計上されない条件をテストする。待ち中の`CPU-ACTIVE`例外解除も維持する。
6. `VDC!`を直接呼ぶfixtureはCPU命令ではない。新しい非同期queueの観察は、明示的な周辺進行と組み合わせて行う。従来の「高位書込みの呼出し直後にVRAMが更新済み」というfixtureを、そのまま実機の期待値として残さない。

## 新規検証ROMの具体案

以下は**未生成・未実行の設計**。通常HuCard、SEIで割込みを抑え、MPR0=`$FF`、MPR1=`$F8`、CSHを初期条件にする。ROMのコードとデータは`$E000`/`$E400`、RAMコードとデータは`$2800`/`$2600`等へ分ける。実行場所ROM/RAMと転送元ROM/RAMを独立に変える。表示は標準の水平/垂直設定を使い、変更する条件を一つに絞る。

| 目的 | 実行する機械語の例 | 比較条件 |
| --- | --- | --- |
| MAWR=`$3000`、VWR選択の準備 | `03 00 13 00 23 30 03 02` | ST0/1/2の組。準備時間は単一データ操作の測定窓から外す |
| MARR=`$3000`、VRR選択の準備 | `03 01 13 00 23 30 03 02` | 高位書込みがreadを予約するため、直後と十分待った後を分ける |
| VWR低位/高位を単独比較 | `A9 5A 8D 02 00` / `A9 A5 8D 03 00` | 同じSTA absoluteの未使用port `$0001`への書込みを固定ペナルティ込みの対照とする |
| VRR低位/高位を単独比較 | `AD 02 00` / `AD 03 00` | `AD 01 00`（未使用port読出し）と`AD 00 00`（status読出し）も測る。返値は別のRAMへ保存 |
| VRAMへの3byte TIA | `E3 00 E4 02 00 03 00` | `$E400→$0002/$0003`。長さ1/2/3/4で、最初の高位発行と次低位の待ちを分ける |
| VRAMからの3byte TAI | `F3 02 00 00 26 03 00` | `$0002/$0003→$2600`。最初のprefetchと、高位readが予約する次prefetchを分ける |

切り分ける順序:

1. **固定waitの保存**: DMAなし、要求なしでVDC選択/未使用/status/VCEを測る。高速/低速それぞれの既存1cycleと、PSG/タイマー/パッド/ROM/RAMに追加がない条件を先に固定する。VCEのRMWは従来の読書き2回分を維持する。
2. **発行と消費の非対称**: VWR高位の初回はqueueして戻り、次低位が先行writeを待つ条件を作る。MARR高位直後のVRR低位、十分待った後の低位、上位を読んだ後の次低位を比較。VRR非選択時はbuffer読出しだけでMARRを進めない。MAWR/MARR低位だけの変更も独立に行う。wordアドレス`$7FFF/$8000/$FFFF`と自動加算1/32/64/128も分け、未実装領域への要求でもqueueを処理し終える条件と、従来の領域外書込み無視を保つ。
3. **要求の背後でCPUが進むか**: queue後にROM/RAMの演算・status読出し・PSG/タイマー操作を挟み、それら自身がDMA/VRAM要求完了待ちにならないことを確認。直後に待ち対象ポートへ触れた場合だけ差が現れるかを測る。タイマーや走査線が追加wait中にも進むかを確認する。
4. **DMA競合**: 長いVRAM DMA、SATBのみ、両方の3条件で同じ単独ポート列を実行。最初のwrite予約は戻るが次低位で待つ、read予約の後にVRRが待つ、statusは返るという区別を観察する。DMA終了とpending要求完了は別時点とする。VDWでDMAが保留されている時にも、CPU専用枠があれば要求が進むケースを含める。
5. **フェッチ枠**: 背景のみ、spriteのみ0/1/16枠、両表示、BURST、VDW中に表示を消すだけの条件を分ける。VCE /4・/3・/2、VM 4値、SM別占有を変え、BG開始/終了、sprite終了、HSYNC 8dot境界を横切るよう開始位相を掃引する。
6. **ブロック長**: TIA/TAIを1/2/3/4byteで分解後、`$32/$33/$6A/$D9/$DA`などの長い転送へ進む。非VRAMのTIA/TAI対照は17+6N cycles、VRAM側は固定penaltyだけなら17+7N cycles。その上のmaster時刻差が追加waitの候補。ただしread/write準備・色マーカー・末尾の未完了要求をどこに含めたかを必ず記録する。

VCEのパレット変更を始点/終点マーカーにする場合は、CTAをあらかじめ設定し、両側の同じVCE操作の固定waitを含む測定窓を揃える。MAWR/MARR準備を窓内に含める版と、除外する版を別に用意する。DMA/read要求を始める直前のPAD・status読出し等を位相調整へ混ぜず、NOP（2 cycles）とSAX（3 cycles）等のRAM/ROM内だけのパディングを使う。

NOPだけの位相掃引では到達する剰余が偏る。高速CPUの命令境界は基本的に3 master clocks単位なので、VDC分周ごとの位相とcold boot時の相対位相を記録する。3 master clocks量子化の参照実装に一致しただけで、実機のRDY解放位相を確定したとは扱わない。

## 提供CPU_Testの利用と残る未確認点

原本のXページは、`RD_VRAM`がMARR高位を書いてからreg2を選択し`TAI video_data,$2600,N`を実行する。書込み側はMAWR設定後に`TIA $8000,video_data,N`を実行する。長さはread/writeが`$32/$33`、`$6A/$6A`、`$DA/$D9`。その前のRAM転送群と、VCEへの色変更も一緒に含まれているので、Xページの色境界だけを個々のポートwaitへ直結させない。

作者のローカル`readme.html`は、cold boot時のCPU/VDC相対状態やEverdrive/SSDS3の起動メニューによってVRAM転送時間が変わると説明する。同梱の`8M_XL.png`はメニューなし実機、`8MSSDS3RAM_XL.png`はSSDS3経由、MiSTerやMednafenの画像は別の比較対象として示されている。全画像を同じ初期条件の実機期待値として混ぜない。現在の提供ROM検証記録は維持し、今後CPU waitを入れた時の差分をcold boot/メニュー状態と分けて比較する。

未確認のまま残す項目は、CPUバスの実I/O位相、RDY解除の端点と低速CPU時の量子化、read/write予約の初期遅延、MAWR/VWR低位で本当に待つか、VRRがpending writeだけを待つか、HSYNCの`<`/`<=`、DMA中のBSY定義、境界付近の同時read/write順序、要求中にCRの自動加算量を変えた時の反映時機である。採用する互換性モデルに対する自動回帰と、実機仕様の確定を別に管理する。
