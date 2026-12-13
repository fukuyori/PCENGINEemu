# スプライトfetch期間・不足・CPU枠の検証条件

調査日: 2026-12-13。タスク [P] #2069。開始22:01 JST、終了予定22:25 JST。比較する本体は`78596fd`。今回は資料と固定参照ソースの調査だけで、本体変更、実機測定、ROM実行は行っていない。

メーカー資料は、評価上限とは別に水平blank内のpattern fetch不足をoverflow条件として記載する。しかし、比較した4実装は不足時のIRQ・CPU占有・fetch時間で一致しない。**16枠の評価、時間内に完了したpattern fetch、CPU用VRAM枠、overflowの発生時刻を別々に検証する必要がある。** SM別の容量だけをrendererへ追加しても、CPU待ちや途中VRAM書換えまで正しくなるわけではない。

## 一次資料と確度

[HuC6270 CMOS Video Display Controller Manual](https://blockos.org/releases/pcengine/documentation/HuC6270%20-%20CMOS%20Video%20Display%20Controller%20Manual.pdf)をローカルのPDF・画像で照合した。28ページ、1,497,291 bytes、SHA-256 `2bb87866b403632bf1ba1a6801ba82ba6f4a13f15e46835500e368e8da5ac6ab`。参照コピーはGit対象外の`build/video-research/vdc-manual.pdf`。下表の「仕様確認」は文書の記載を確認した意味で、実機の端点を測定した意味ではない。

| 箇所 | 確認した記述 | 採用上の制限 |
| --- | --- | --- |
| [PDF7 / H7-4](https://blockos.org/releases/pcengine/documentation/HuC6270%20-%20CMOS%20Video%20Display%20Controller%20Manual.pdf#page=7) | OR条件に表示個数、水平blank中のpattern fetch不足、CGXに伴うshift registerへのfetch不足を列挙 | 個数の英文は17を超えるという表現。一般的な16枠・17枠目検出とのずれを、この一文だけで解消しない。不足判定の正確なdotはない |
| [PDF11 / H7-8](https://blockos.org/releases/pcengine/documentation/HuC6270%20-%20CMOS%20Video%20Display%20Controller%20Manual.pdf#page=11) | SM別VRAMアクセス図、VBlank開始での反映、4clock modeでoddなhorizontal blanking periodsに注意 | 表にSM=10が2回あり01がない。画像でも重複を確認。奇数blankの数え方・破損画素は確定しない |
| PDF12〜13 / H7-9〜10 | HSR/HDRの期間符号化・反映 | VCE外部同期と内部horizontal stateの厳密な位相を、このレジスタ表だけでは決められない |
| PDF24、27 / H7-21、24 | pattern bit0による2面pair選択と下位色bitへの配置 | 色の意味は確認できるが、fetch不足時にどの面が残るかの保証ではない |

H7-8のアクセス図と固定参照から整理すると、16dot幅のpattern部分1個を以下の単位で数える。32dot幅spriteは2部分として別々に扱う。dotはVDC pixel clock、master clock数はVCE分周を掛けた値である。

| SM候補値 | 必要面 | 1部分の時間候補 | 根拠・留保 |
| --- | --- | ---: | --- |
| 00 | 4面 | 4dot | 一次図と参照一致 |
| 01 | pattern bit0で選ぶ2面 | 4dot | 符号01は4参照の一致を採用。一次表の重複を補う参照選択 |
| 10 | 4面 | 8dot | 一次図と参照一致 |
| 11 | 4面 | 16dot | 2つの連続character cycleで取得。開始characterの偶奇を無視できるとは確認していない |

ここでいう4/8/16dotは平均的な完了コストであり、任意の開始位相に対して`floor(blank/cost)`がそのまま実機の正解になると断言しない。4clock modeのodd blank注意も、奇数scanlineという意味へ置換しない。blankのcharacter単位数、開始位相、scanline番号の偶奇は別の試験条件にする。

## 固定参照の一致点と相違点

ソースは読取りのみで、転載・流用していない。無制限sprite等の互換性オプションを有効にした結果は比較対象から外す。

| 固定参照 | 評価・fetch | 不足時overflow / CPU枠の限界 |
| --- | --- | --- |
| [Mesen2 c1fe0112](https://github.com/SourMesen/Mesen2/blob/c1fe01129dcfbaf80d69e006a72189fd4283d7e8/Core/PCE/PceVdc.cpp) | `ProcessSpriteEvaluation`はSATを順番に評価し16dot部分へ分割。`LoadSpriteTiles`はSM別4/4/8/16dotで取得可能数を制限 | 評価上限のoverflowはあるが、fetch容量clamp自体からoverflowを立てていない。`ProcessVramAccesses`は選択数×SMコストだけsprite枠を占有。正確な位相には推測コメントがある |
| [Mednafen c6168b2f](https://github.com/libretro-mirrors/mednafen-git/blob/c6168b2f491486ed4a1c237113c75792f14729db/src/hw_video/huc6270/vdc.cpp) | `FetchSpriteData`は16部分まで取得し2面選択も扱う。一方、fetch counterはSMにかかわらず部分数×4 | HDS開始で残ったcounterは診断しリセットする。既に取得したpatternの時間不足切捨てや、その分岐でのORはない。CPU pending処理のsprite counter条件はコメントアウトされている |
| [MiSTer 4359da34](https://github.com/MiSTer-devel/TurboGrafx16_MiSTer/blob/4359da34a607d690cd8d87ed24ef74a907fabf79/rtl/huc6270.vhd) | SLOT selectorはSM別の面読出しを実行。`SPR_FETCH_EN`はsprite表示許可と検索結果による。SM11の面選択にcharacter counterの偶奇を用いる | HSYNC直後の部分characterを扱い、fetch開始/終了もhorizontal counterで決まる。確認したOR生成は評価上限条件で、fetch終了時の未完了をORへ結ぶ分岐は確認できない |
| [MAME 3872a4f5](https://github.com/mamedev/mame/blob/3872a4f5489730bd0b980707d23de3a882443b99/src/devices/video/huc6270.cpp) | `select_sprites`が16部分まで即時取得。SM01の2面には対応 | 時間予算・sprite専用CPU枠はない。選択数が16以上というOR条件で、17枠目検出の厳密な基準にもできない。時間精度はTODO |

Mesenのfetch予算は、水平blankを行境界で折り返す区間から求める。MiSTerはdisplay終了側から次のHDS側までの内部counterを用い、HSYNCの端数を処理する。両者を「常にHDEだけ」「常にHSW+HDSだけ」と短絡しない。Mesenの外部HSYNCによるdisplay打切り後の開始位置にも近似がある。

現在のCPU/DMAモデルがHSYNC先頭8dotを禁止していても、同じ8dotをsprite fetch予算から必ず引く根拠はない。例えば/4・256dot表示の単純な1行長では、表示幅+16dot以外は約69dotで、SM00の16部分=64dotを収められる。さらに8dotを機械的に除く式では16部分を切り捨ててしまう。この計算は不適切な予算式を発見する整合性検査であり、約69dot全体を実機で自由に使えるとの証明ではない。

## 現本体との差分

`78596fd`はMWRのVM/SM/SCREENをVBlankで捕捉し、CMを行で捕捉する。過去の[映像精度調査](video-accuracy.md)にあるMWR即時参照の指摘は、この版では解消している。特殊面の色配置は[特殊モード調査](video-modes.md)の静的試験を維持する。

`DRAW-SPRITE`は現行行の16dot部分を数え、残り16枠へwide spriteを切り詰める。反転、SAT順priority、透明色、衝突を扱う一方、patternは描画時に参照し、SM別の時間不足・専用bus占有・前行で取得したpattern cacheを持たない。既存の評価上限試験をfetch不足試験の代用にしない。

`CPU-VRAM-SLOT?`は背景fetch領域のVM別CPU枠と、それ以外の交互dotを扱うが、sprite専用占有がない。要求のない`CPU-VRAM-BUS-TICK`経路はDMAへ時間を渡すだけなので、描画時だけsprite処理を足すと、CPU要求がある場合とない場合でfetchの進行が変わる。新しい状態は両経路で同じ時間だけ進める必要がある。

CPUの予約初期遅延、要求ready後の枠待ち、固定I/Oペナルティは[CPU待ち調査](video-cpu-waits.md)と分離して維持する。sprite占有を理由にstatus、VCE、全命令を一律停止させない。

## 最小の実装単位案

1. **評価結果と描画結果の分離。** SAT順の16dot部分リスト、評価上限超過、対象行を保存する。wide spriteの両半分、X画面外、左右反転を明示し、既存16枠の独立期待値を維持する。厳密なSAT走査時刻は別段階とし、最初から推測値を増やさない。
2. **clockで進むpattern取得。** SM、有効表示許可、取得中部分・面・phase、取得済みmaskとcacheを持つ。VRAM参照は取得時に行い、描画で再読しない。全clockを通す経路とCPU pending経路を同じ進行関数へ接続する。現在のpixelごとのVRAM-OPEN最終値と異なる可能性を、単なる画像同値で隠さない。
3. **CPU枠との共有。** そのdotでspriteがbusを使用したかをschedulerが返し、同じ枠をCPUへ二重割当てしない。最後の面を読んでrunningが解除されたdotにも注意する。SATB/VRAM DMA、背景fetchとの優先順は別の明示表にする。未確認の優先順位を既存DMAルールへ暗黙に混ぜない。
4. **不足時の出力とOR。** 完全取得部分のみ描画するモデルはMesen型候補だが、partial面の残像/旧データやCGXの挙動は未確認。まず内部診断で選択数・完了数・未完了面を分け、OR追加とその時刻は実機または専用比較結果を得て独立変更にする。メーカーは不足ORを支持するが、4参照の多数決で位相までは決められない。

各段階で通常画像・特殊面・priority・collision・CPU待ちの回帰を分ける。従来の描画時VRAM読出し回数を永久に固定するのではなく、busモデルを変更した段階ではclockごとの取得順を新しい独立期待値として定義する。

## 自作ROMと独立期待値

| 試験 | 条件と観測 | 判定の分離 |
| --- | --- | --- |
| 評価上限 | 対象行に0/1/15/16/17部分。32dot幅が15枠目・16枠目を跨ぐ配置、左右反転、X画面外も用意 | 十分なblankで実行し、時間不足を混ぜない。部分ごとに異なる色/形を割当てSAT順の欠落を識別 |
| SM別容量 | 同じSATを00/01/10/11で表示。通常設定を基準にHSW/HDS/HDEを1つずつ変え、取得可能な部分数の境界を探索 | SM01のpairを両方試し、色面選択と所要時間を別検査。MWRはVBlankで設定し、次の有効frameを測る |
| 不足OR | 評価数を16以下に固定し、short blankで画像とstatus/IRQを記録。CR許可/禁止を別runにする | 評価overflowと区別。IRQ直前のSR読出しによるACK混入を避け、poll有無も別runにする |
| odd blank | blankの8dot character単位数を奇数/偶数へ変更。別に開始character位相、行番号偶奇、VCE /2,/3,/4を変える | 同じ総時間だけで同値としない。SM00/01とSM11を比較し、どの面・半分が欠けるかを画像で記録。破損模様の事前断定はしない |
| CPU占有 | sprite無/有、選択0/1/16、sprite許可OFF、BG OFF/ON、VM各値で同一位相のVRAM要求を発行 | status BSYと完了時刻を記録。未使用ポートへ同じ命令列を発行するcontrolと比較し、固定wait・要求初期遅延を校正 |
| 取得時刻 | 各面に識別wordを置き、予想fetch直前/直後にCPUまたはDMAで変更 | 画素と取得済み面を比較し、描画時参照への退行を検出。writeがbus待ちした実際の時刻も記録 |
| 競合 | SATB/VRAM DMA、sprite、CPU要求を同じ境界へ配置。要求なし経路とpending経路も比較 | DMA末尾とsprite/CPUの二重使用、chunk分割による結果差、reset後の残り状態を検出 |

ROMは通常の有効な水平設定から開始する。HSW=HDS=HDE=0等の無効設定を容量境界の根拠にしない。画像上のspriteを非重複に置いた容量試験と、sprite0衝突を観測する試験を分ける。未fetch部分がcollisionへ参加するかは専用試験にする。

独立unitは、明示したfetch窓・開始phase・SM・SAT記述から期待値を計算する小さなモデルを使う。最初の単純な整列ケースでは予算`K×cost−1 / K×cost / K×cost+1`で完了部分数を検査し、その後に奇数character位相を追加する。期待値を本体のcounterや取得済み配列から逆算しない。任意chunkと1master刻みの結果一致、分周変更を行わない各/2,/3,/4、line/frame跨ぎを必須にする。

物理的な窓や端点が未確定のケースでは、unitの採用モデル合格と実機合格を区別する。実機比較ができるROMは、ROM hash、レジスタ表、分周、起動方法、測定frame、IRQ/SR操作列、元画像を残す。Mesen/MiSTerとの差は観測結果として保存し、都合のよい方だけを正解に選ばない。

## 今回確定した範囲と次の判断

SM別コスト候補、一次資料が挙げる複数のOR原因、4参照の不足箇所、現本体のsprite専用枠欠落を整理した。実機のodd blank破損、partial面の残り方、fetch不足ORの発生dot、CPU/DMAとの厳密な端点は未測定である。次は「評価リストと取得cacheの分離」と「通常水平設定でのCPU枠/容量ROM」を独立成果として進め、未知の端点を同時に本体へ固定しない。
