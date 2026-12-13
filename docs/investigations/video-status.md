# VDC状態フラグ・IRQ許可・CPU側マスクの関係

調査日: 2026-12-13。タスク [P] #2018、子タスク #2019 / #2020。開始20:31 JST、終了予定20:50 JST。資料とソースの照合、既存実装の読み取り実行を行い、本体・テスト・ROM生成器・第三者ROMは変更していない。

**VD/RRを含む割込み状態bitは、VDC側で許可されたイベントが起きた時にラッチする。CPUのSEIやIRQ1マスクとは別である。** VDCで禁止中に過ぎたイベントを、後から許可しただけで再生するモデルは採用しない。一度ラッチした状態をCR/DCRの後の変更で再マスクするか、という問題も別に扱う。

## メーカー資料と固定参照版

メーカーの **HuC6270 CMOS Video Display Controller Manual**（28ページ）の印刷ページ **H7-4**、PDFの7ページ目「Status Register」を確認した。CR/DCRの許可された割込みが発生した時に対応するSR bitをセットしてIRQをアクティブにし、SR読出し後はBSY以外をクリアする、と説明される。印刷H7-6にはCR bit 0〜3の各許可、H7-11にはDCRの転送終了許可が載る。[マニュアルのミラーPDF](https://nas.skyw.top/OS-tool/RECURSOS-REPROMOD-%E7%AC%94%E8%AE%B0%E6%9C%AC%2BGPU%2B%E6%B8%B8%E6%88%8F%E6%9C%BA%E6%9D%BF%E7%BA%A7%E7%BB%B4%E4%BF%AE%E8%B5%84%E6%96%99%E5%A4%A7%E5%85%A8/Consolas/PC%20Engine%20GT%20%28Turbo%20Express%29%20-%20Handheld/HuC6270%20-%20CMOS%20Video%20Display%20Controller%20Manual.pdf#page=7)

同PDFはwebの本文抽出で確認した。独立した実機測定ではなく、ミラーの文書を一次資料として参照したもの。直接ダウンロードはHTTP 403となったため、ローカル保存物のSHA-256や版番号を確認したとは扱わない。DataCrystalの[転載テキスト](https://datacrystal.tcrf.net/wiki/VDC_Reference_Manual)の導入文とも整合するが、同ページにはBSY等の説明が不正確な部分があり、メーカー本文を優先する。

| 参照実装 | 固定コミットと確認箇所 | VD/RRの発生時許可 |
| --- | --- | --- |
| [Mesen2 PceVdc.cpp](https://github.com/SourMesen/Mesen2/blob/c1fe01129dcfbaf80d69e006a72189fd4283d7e8/Core/PCE/PceVdc.cpp) | `c1fe01129dcfbaf80d69e006a72189fd4283d7e8`。`TriggerVerticalBlank`、`IncrementRcrCounter`、`ReadRegister`、`WriteRegister` | CR3/CR2を確認してからstatusをラッチしIRQを立てる |
| [MAME huc6270.cpp](https://github.com/mamedev/mame/blob/3872a4f5489730bd0b980707d23de3a882443b99/src/devices/video/huc6270.cpp) | `3872a4f5489730bd0b980707d23de3a882443b99`。`handle_vblank`、`hsync_changed`、status読出し、CR書込み | 同じ。SATBの時間・許可サンプル時点は下記の通り別の制限あり |
| [Mednafen vdc.cpp](https://github.com/libretro-mirrors/mednafen-git/blob/c6168b2f491486ed4a1c237113c75792f14729db/src/hw_video/huc6270/vdc.cpp) | `c6168b2f491486ed4a1c237113c75792f14729db`。`DoVBIRQTest`、RCR比較、`Read`、CR書込み | 同じ |
| [MiSTer HuC6270 RTL](https://github.com/MiSTer-devel/TurboGrafx16_MiSTer/blob/4359da34a607d690cd8d87ed24ef74a907fabf79/rtl/huc6270.vhd) | `4359da34a607d690cd8d87ed24ef74a907fabf79`。`IRQ_VBL`、`IRQ_RCR`、`SR_LATCH`、`IRQ_N` | 同じ。各IRQラッチがSRとIRQ出力の元になる |

各実装のコードは参照のみで転載・流用していない。実装間で発生するドット位相は一致しないため、今回の合意点は「イベント時の許可と状態ラッチ」であり、発生時刻の実機一致ではない。

## 状態bitと許可の対応

| SR bit | 原因 | VDC側のイベント許可 | 状態の扱い |
| --- | --- | --- | --- |
| 0 (`$01`) CR | sprite 0の衝突 | CR register `$05` bit 0 | 許可された衝突をラッチ |
| 1 (`$02`) OR | sprite overflow等 | CR bit 1 | 許可されたoverflowをラッチ |
| 2 (`$04`) RR | ラスタカウンタとRCRの比較成立 | CR bit 2 | 許可された比較イベントをラッチ |
| 3 (`$08`) DS | VRAM→SATB転送終了 | DCR register `$0F` bit 0 | 完了時の許可を使うMesen2/Mednafen/MiSTerモデル |
| 4 (`$10`) DV | VRAM→VRAM転送終了 | DCR bit 1 | 完了時に許可されていればラッチ |
| 5 (`$20`) VD | VBlank開始 | CR bit 3 | 許可されたVBlankイベントをラッチ |
| 6 (`$40`) BSY | CPUに応答するVRAM read/writeのbusy | 割込み許可とは別 | IRQを発生せず、SR読出しではクリアしない |

DSについて固定MAME版は転送開始時にDCR0を見て4行後の通知を予約するため、完了直前に許可を切り替えたケースの正解には使わない。他の3実装は転送が実際に完了する時点の許可を使い、現コアの段階転送と一致する。詳細な時間モデルは[DMA調査](video-dma.md)を参照。

VDは「現在VBlank期間中」という常時のレベルbitではない。許可された開始イベントがラッチされた記録なので、SRを1回読んだ後は、まだVBlank期間中でも次のイベントまで0である。同様に、RCR値の書込みやCR2の後の有効化だけで、既に過ぎたラスタ比較を新たなイベントにしない。

BSYはメーカーH7-4がCPUのVRAMアクセス状態と説明し、IRQを生じないと明記する。DMA-runningだけでbit 6やIRQを立てない。CPU要求待ちの扱いは[CPU/VRAM待ち調査](video-cpu-waits.md)と統合する。

## ラッチ後の許可変更とACK

発生時のゲートと、発生後のIRQ出力は分ける必要がある。固定した4実装では次の挙動が一致する。

1. 禁止中のイベントはSRへ残らない。後から許可しても、過去のイベントを再生しない。
2. 許可中にイベントをラッチした後は、CR/DCRの許可bitを消すだけではSR bitをクリアしない。
3. 同じ状態のIRQも、CR/DCRの現在値で再マスクして落とさず、SR読出しACKまたはリセットまで保持する。
4. SR読出しはbit 0〜5のラッチをまとめてACKし、IRQ出力を落とす。BSYのbusy条件はACKで消さない。
5. 複数のイベントがACK前に起きればSR bitはORで残る。同じ原因の繰返しを件数としてキューするわけではない。

根拠は、Mesen2のCR/DCR書込みが許可値だけを更新しstatus/IRQをクリアしないこと、MAME/MednafenがイベントでIRQを立てSR読出しで下げること、MiSTerの`IRQ_N`が現在のCR/DCRではなく各IRQラッチのORから生成されること。メーカー本文のSRラッチと読出しクリアの説明とも整合する。許可変更とイベント/ACKが同じドットで競合する端点は実機未照合であり、境界から離れた回帰ケースと区別する。

## CPU側の許可とは別である

VDC側の許可、CPUのIRQ1マスク、CPUステータスのI flagは異なる段階。

- VDCのCR3を1にすれば、CPUがSEIでI=1でもVDはラッチし、IRQ1入力も立ち得る。CPUがISRへ分岐しないので、ソフトはSRの`$20`をpollできる。
- CPUの`$1402` bit 1=1でIRQ1をマスクしても、VDCのSRやIRQ出力を消さない。`$1403`のIRQ1状態と、CPUが割込みへ入るかを別に確認する。
- CPUの`$1403`への書込みはタイマーIRQのACKであり、VDCのACKの代わりではない。VDCのSRを読む必要がある。

CPU側の区別は[HuC6280 Hardware Manual](https://www.scribd.com/document/813650886/HuC6280-CMOS-8-bit-Microprocessor-Hardware-Manual)のI flag/IRQ disableと、現`system.fs`の`MACHINE-IO@` / `IRQ-VECTOR`の構成でも確認できる。VDCのイベント許可を「CPUがIRQを受理するか」に置き換えない。

## 現コアとの差分と修正候補

調査時の`video.fs`では、衝突/overflowとDS/DVは発生・完了時に許可を確認する一方、`VIDEO-LINE`のRR=`4 STATUS+`とVD=`32 STATUS+`は無条件。そのためCR2/CR3が0だったイベントがSRへ残り、後でCRを許可すると現在の`VIRQ-UPDATE`によってIRQが発生し得る。

また、現`VIRQ-UPDATE`はSRを現在のCR/DCRで再マスクするため、許可されたイベントのラッチ後にCR/DCRを無効にするとIRQだけを落としてしまう。発生時ゲートの追加と、ラッチ後のIRQ保持は別の修正・テスト単位とする。

採用候補は、RR/VDの発生時にCR2/CR3を確認し、IRQ出力はラッチ済みSRのbit 0〜5のORで作る方式。BSYをIRQへ混ぜない。SR読出しとリセットによるラッチ解除は維持する。

調査時の既存コードをSigmaでそのままロードし、CPU命令や時間測定を使わず`VIDEO-LINE`とレジスタ更新で状態を観察した結果:

| 操作 | VSTATUS | VIRQ |
| --- | ---: | ---: |
| CR3=0のままVBlank開始 | 32 | 0 |
| 新イベントなしでCR3を1にする | 32 | -1 |
| CR2=1でRCR64イベント | 4 | -1 |
| ACKせずCR2を0にする | 4 | 0 |

観察後のスタック深さは0。これは現実装の差分の再現であり、上記の値を新しい仕様の期待値にはしない。

**VBlankの物理進行をCR3でゲートしてはいけない。** SATB予約の開始、DMA許可区間、走査線・フレーム、描画の切替えはVDのIRQ/status許可と独立に進める。Mesen2でも`TriggerDmaStart`は`EnableVerticalBlankIrq`の条件の外、MAMEでもSATB転送はCR3の条件の外にある。状態bitだけを許可時にラッチする。

## 自作ROM生成器への影響

VDをpollする自作ROMは、コア修正と同時にCR3を許可しなければ待ちループから進めなくなる。SEIを維持したままCR3を追加でき、ISRを新たに用意する必要はない。同じ長さの即値だけを変更する案なら、命令数やデータ/ラベルの配置を変えずに済む。

| 生成器 | 現在の設定と使用法 | 必要な対応 |
| --- | --- | --- |
| `tools/demo.py` | 最後のCR=`$C0`、主ループでSR `$20`をpoll | **`$C0→$C8`**。SEIはそのまま |
| `tools/satb_demo.py` | 初期CR=0、SATB予約後にVDをpoll、DCR0=1でDSもpoll | **初期CR=`$0008`**等でVD許可。表示bit 6/7は0を維持 |
| `tools/dma_window_demo.py` | CR=`$84`、VD→RR80→VDをpoll | **`$84→$8C`**。CR2のRR許可を維持しCR3を追加 |
| `tools/dma_demo.py` | CR=0、DCR1を禁止/許可してDVを検証 | 変更不要。VDを待っていない |
| `tools/dma_timing_demo.py` | CR=0、DCR1=1、固定待ち後にDVを検証 | 変更不要。VDを待っていない |
| `tools/raster_demo.py` | CR=`$84`、RRだけのISR | 変更不要。不要なVD IRQを追加しない |
| `tools/scroll_demo.py` | CR=`$8C`、VD/RR両方をISRで区別 | 既に両方許可済み |
| `tools/sprite_demo.py` | CR=`$40`、DCR4でSATB repeat、状態はpollしない | 変更不要。SATB転送はCR3と無関係に動作すべき |
| `tools/modes_demo.py` | CR=`$80`または`$40`、静的描画 | 変更不要 |
| `tools/audio_demo.py` | CR=0、VD pollなし、DDAはタイマーIRQ | 変更不要 |

`tools/benchmark.py`、`tests/smoke.py`、`tests/host-input.py`等が`make_demo()`を呼ぶ場合は新しいCR即値を自動的に受け取る。ROMデータのSHA-256は変わるが、IRQをCPUへ受理させない条件では従来の画面/PCM結果の維持を確認する。SATB/DMAウィンドウの統合テストは、生成器修正と同時に再実行する。状態を直接注入するForth fixtureは、「禁止中に発生したイベント」と「以前許可されてラッチ済みのイベント」を混同しない。

## 第三者ROMの読み取り照合

- 提供CPU_Testは`source/macros.asm`の`SCREEN_OFF=$0008`、`SCREEN_ON=$00C8`、`BG_ON=$0088`で、VD許可を残す。`CPU_Test.asm`は`vec_on #VSYNC`と`BG_ON`を使う。したがって今回のVD発生時ゲートに合わせて原本ROMを変更する必要はない。
- 固定したfreem pong（`e7236e05d304cafe5ac7341bbc05607e5c3172c4`）は、ゲーム開始時に`VDC_CR_VBL|VDC_CR_SPR|VDC_CR_BG|VDC_CR_INC_1`=`$00C8`を設定してからVBlankを利用する。`game.asm`ではCPU側IRQ1も許可してCLIし、`irq1.asm`でSR読出しACKを行う。こちらも原本変更不要。[上流ゲーム設定](https://github.com/freem/freem_pong/blob/e7236e05d304cafe5ac7341bbc05607e5c3172c4/src/game.asm)、[IRQ1](https://github.com/freem/freem_pong/blob/e7236e05d304cafe5ac7341bbc05607e5c3172c4/src/lib/pce/irq1.asm)

どちらも今回読み取り確認のみで、第三者ROMの再実行や実機との新しい比較は行っていない。

## 修正時の回帰条件

1. RR/VDそれぞれで、禁止中イベント→後で許可→新イベント前、という順を作り、SR/IRQとも0のままであること。カウンタ・物理VBlank・DMA開始は進むこと。
2. 許可中イベント→SRにbitあり・IRQあり→CR/DCRの当該許可を消す、という順で、ACK前のSR/IRQを保持すること。再許可だけで新たなイベント件数を作らないこと。既存COL/OR/DS/DVについても同じ保持条件を確認する。
3. SRを1回読むと原因bitを返して0〜5をまとめてACKし、直後の2回目は同じ原因を返さないこと。VD期間中という理由だけで再セットしないこと。BSYはこのACKで消さず、IRQへ含めないこと。
4. RRとVD、VDとDS等をACK前に重ね、許可されたbitだけがORで残ること。CR/DCR禁止中の別イベントを混ぜないこと。
5. VDCは許可したまま、CPU SEI/IRQ1マスクをそれぞれ切替え、SR/IRQ1入力状態は残りCPUのベクタ選択だけが抑制されること。VDC SR読出し以外のCPU IRQ/timer ACKでVDCラッチを消さないこと。
6. RR/VD許可を切り替える時刻をイベントより十分前/後に分けて確認した後、同じドット境界付近を別ケースにする。今回の調査は厳密なIRQ位相の修正と混ぜない。
7. CR3=0のままでもSATB転送予約・repeat、DMA許可/停止、フレーム進行と描画が継続すること。VD pollを使う3生成器は上表のCRを修正したうえで、既存画像/PCMとデータ転送の期待値を回帰する。

一次資料・4参照実装の一致から発生時ゲートを採用する根拠は強い。一方、許可変更とイベント/ACKの同時競合、正確なRR/VDドット位相、極端な表示設定のタイミングは今回実機測定していない。ラッチ後のIRQ保持についても参照モデルに対する回帰と実機確定を区別して記録する。
