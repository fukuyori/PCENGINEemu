# VDC/VCE同期とH/V設定の捕捉条件

2026-12-14、#2195。開始17:40 JST、終了予定18:00 JST。資料・設計のみ。本体変更、CPU試験、実機比較は行わない。#2196/#2197の実装範囲はrootが採否を決めてから確定し、#2198はその契約で検証する。既存の[起動条件](cpu-test-conditions.md)、[境界掃引](latch-sweep.md)、[refresh/無効設定の範囲](refresh-invalid-timing.md)と区別する。

## primaryの符号化と反映記述

[HuC6270手引き](https://blockos.org/releases/pcengine/documentation/HuC6270%20-%20CMOS%20Video%20Display%20Controller%20Manual.pdf)のPDF12〜14/H7-9〜11を照合した。保存PDFのSHA-256は`2bb87866b403632bf1ba1a6801ba82ba6f4a13f15e46835500e368e8da5ac6ab`。

| field | raw範囲 | 期間の長さ | 手引きの反映記述 |
| --- | --- | --- | --- |
| HSW (R0A low) | 5bit | (HSW+1)×8dot | HSW/HDS更新後、期間開始で有効 |
| HDS (R0A high) | 7bit | (HDS+1)×8dot | 同上 |
| HDW (R0B low) | 7bit | (HDW+1)×8dot | HDW/HDE更新後、期間開始で有効 |
| HDE (R0B high) | 7bit | (HDE+1)×8dot | 同上 |
| VSW (R0C low) | 5bit | VSW+1 line | VSW/VDS更新後、期間開始で有効 |
| VDS (R0C high) | 8bit | VDS+2 line | 同上 |
| VDW (R0D) | 9bit | VDW+1 line | 垂直display開始で有効 |
| VCR (R0E) | 8bit | VCR line | 垂直front porch開始で有効 |

VCRはNそのもの、VDSはN−2、他はN−1である。VCR=0を1lineへ変換しない。期間開始という記載から、全fieldをどの外部HSYNC/VSYNC端点で同時snapshotするかまで一意に決めない。以下のline/frame一括捕捉は、動的書込みまでprimaryの個別期間開始を完全再現するという主張ではない。

HSW=HDS=HDE=0は無効指定。表示終端がVCE行/frame外へ出る設定、内部再表示、refresh pin/追加占有、無効設定の破損は既存判断の非対応範囲で、今回推定実装しない。

## 固定参照の捕捉と同期

| 固定参照 | H/V捕捉 | 外部同期/262・263 |
| --- | --- | --- |
| [Mesen c1fe0112 VDC](https://github.com/SourMesen/Mesen2/blob/c1fe01129dcfbaf80d69e006a72189fd4283d7e8/Core/PCE/PceVdc.cpp) | horizontal sync開始でH値、vertical sync開始でV値をまとめて捕捉し、phase進入時にcacheからcounterをロード | 外部行境界でHClockを0へ戻す。外部sync後HSWは24/32dotの参照近似もあり、raw HSWの単純周期だけではない |
| [MiSTer 4359da34 VDC](https://github.com/MiSTer-devel/TurboGrafx16_MiSTer/blob/4359da34a607d690cd8d87ed24ef74a907fabf79/rtl/huc6270.vhd) | H値は内部HDE終了/HSYNCに応じて捕捉、V値は外部VSYNCでまとめ捕捉 | HSYNCでDOT/TILEを戻し部分characterを保持。7MHz補正や外部同期起点の固定HSWがある |
| [Mednafen c6168b2f VDC](https://github.com/libretro-mirrors/mednafen-git/blob/c6168b2f491486ed4a1c237113c75792f14729db/src/hw_video/huc6270/vdc.cpp) | HDS開始でH値をまとめ捕捉、VSW進入でV値をまとめ捕捉 | 外部HSyncと内部HPhaseを区別。H/V各periodへcacheから長さをロード |
| [Mesen VCE 同版](https://github.com/SourMesen/Mesen2/blob/c1fe01129dcfbaf80d69e006a72189fd4283d7e8/Core/PCE/PceVce.cpp) | CR bit2でScanlineCountを直ちに変更 | 262/263をVDCが参照。途中切替えまでframe固定ではない |
| [MiSTer VCE 同版](https://github.com/MiSTer-devel/TurboGrafx16_MiSTer/blob/4359da34a607d690cd8d87ed24ef74a907fabf79/rtl/huc6260.vhd) | CR bit2をfield境界でEND_LINEへ反映 | 次fieldの262/263を固定。dot enableもlineで再同期する |
| [Mednafen VCE 同版](https://github.com/libretro-mirrors/mednafen-git/blob/c6168b2f491486ed4a1c237113c75792f14729db/src/pce/vce.cpp) | CRへbit2を保持し、vertical blank退出時に次の期間長へ使用 | 1365master行、3line blankと残期間。途中writeの反映はMesenと同じではない |

VDC3参照の取得hashは[sprite窓調査](sprite-fetch-window.md)に記録済み。MiSTer VCE hashは`8f2d937798808f3be40c85d1de4292b3f5013c7138672abd9a997ec732d8a9a0`。VCEの保存メーカー手引きは7ページで、本文にbit2と全sync出力の説明が揃わないため、1365/262/263の全端点をそのPDFだけの確定値とはしない。

Mednafen VCE取得hashは`80e748d9a308812b2f3863541ca703d454c5c4871f10043ff3f66a10429c2dc5`。全参照は読み取りのみで、コードを転載しない。

## 現コアとの差分

現コアは1365masterごとにVIDEO-LINEを実行し、SCANLINEとFRAME#を進める。HORIZONTAL-STARTはraw HSRから即計算、VISIBLE-STARTはraw VPRのVSW+VDS+3、WIDTH/HEIGHTはDISPLAY-SIZEでraw HDW/VDWから更新する。DISPLAY-SIZEはRESETとframe wrapで呼ばれる。VCRによる内部periodはなく、262/263判定はCCONTROL bit2を行ごとにlive参照する。

そのためmidline HSR/VPR writeが同じ行/frameの起点を遡って変える余地がある。逆にWIDTH/HEIGHTはframe単位のままで、raw HDW/VDWの即時値と既に異なる。RAW DRAW-LINEはWIDTH/HEIGHTをfixtureが明示でき、WIDTH1/7等のHDWで表せない幅も使う。この静的APIを呼ぶたびにR11から幅を自動再計算する変更は行わない。

RCRはpre-visible行末で64へ戻し、その後各行末に増分/比較する現在モデルを維持する案とする。VBlank通知・MWR捕捉・SAT開始・DMA-BLANK変更も現行の同イベント順を保ち、H/V snapshot追加と同時にIRQのdotを変更しない。

## 初版候補A: line/frame一括捕捉

通常static設定を保つ最小モデルとして、H設定を外部line境界、V設定とVCE frame長を外部frame境界で捕捉する案を推奨する。Mesen/MiSTerのまとめ捕捉に近い構造だが、MednafenのHDS開始や、primaryの個別periodロード、外部同期起点まで一致したとはしない。

- raw VREG/CCONTROLはCPU低高byte writeで即時更新する。snapshotはrawとは別で、同じ行へ遡らない。
- H snapshotにはHSR/HDRの有効fieldを保存。次lineの開始H=8d(HSW+HDS+2)、物理HDW=(HDW+1)×8dotを導く。HDEは保存するが、内部再同期を生成する用途へ拡張しない。
- V snapshotにはVPR/VDR/VCRを保存。Vstart=VSW+VDS+3、V表示期間=VDW+1を導く。VCRは保存するが、frame内で内部VSWが再開するモデルにはしない。
- frame長はCCONTROL bit2から262/263を新frame開始で捕捉し、そのframe中は固定する。白黒bit7の履歴やdot divider bit0/1を同じframe捕捉へ巻き込まない。
- 一致端点では、終了する行/frameの処理と新snapshotが先、同時刻にCPUが行うbyte writeが後という既存同期順を採る。低byteだけ先に書いた場合のsnapshotは、その時点のraw word（新low/旧high）を使う。

### 初期化と交換順

RESETでH/V/frame-length snapshotをinvalidへ戻す。初回のtimed進行（0tickを含む）の入口で、fixture/起動codeがそこまでに書いたraw値をbootstrapする案とする。以後は既定のline/frame境界だけで捕捉する。直接VIDEO-LINEを使うlibrary fixtureにも、初回ensureを通せる入口を用意する。RESET直後にprogramがまだ何も設定していない場合は現在のraw初期値から決まり、新しい架空の起動phaseを加えない。

行末は旧snapshotでscroll/描画/IRQ/VBlank/DMAイベントを終え、次SCANLINEへ進め、旧frame長の末尾ならFRAME#を進めてV/frame長を捕捉し、次行用Hを捕捉する。CCONTROL bit2を現frame最終行で変更しても現frameを伸縮せず、次frame長へだけ反映する。これにより途中の262→263/263→262で現在frameの終了位置が遡らない。

独立期待値は262×1365=357630master、263×1365=358995master。RESET→raw bit2設定→初回0tickならその値で最初のframeを捕捉し、RESET→初回0tick→bit2設定なら最初のframeは元の262line、次frameから新値となる。同一clockの操作順を入れ替えずに比較する。

### host geometryを別にする

物理HDW/VDWと、hostのWIDTH/HEIGHT/cropは別概念である。通常static設定では一致するが、RAW fixtureの任意幅やactive中のHDW伸縮を混ぜない。候補Aではhost geometryのframe境界更新とRAWの明示寸法契約を維持し、timed側は以下のactive幅/crop契約を追加する。

- CPU BG枠はeffective Hstartと**物理HDW**から計算し、host WIDTHで期間を短くしない。出力cropの外にもactive期間がある場合、CPU枠は引き続き予約する。
- timedのBG/SP描画幅は`min(物理HDW, host WIDTH)`とする。物理HDWより右のhost pixelはBG index0/SPなしとして既存の色履歴で合成し、そのpixel用にVRAMを追加読出ししない。行開始時に残り部分をclearし、前行の画素を残さない。
- palette eventのbeam原点はeffective Hstartへ揃える。CPU枠だけnew Hstart、画素のevent時刻だけraw Hstartという混在を避ける。
- RAW DRAWは従来どおり明示WIDTHを使う。timed用active幅のhelperを分け、WIDTH1/7等の静的fixtureへ物理HDW制限を加えない。
- optional STはhost/effective寸法の一致を要求する現限定範囲を維持できる。不一致やraw/effective設定変更はcacheを使わず、同じtimed active幅の従来SP描画へ戻す。過去read/待ちを巻き戻さない。

これによりactive HDWの次行変更がCPU期間と画素で矛盾せず、PPM等の出力寸法はそのframe中固定になる。行ごとに異なる外部video幅や電気的blank波形、内部再表示を完全再現するという意味ではない。VDWはframe捕捉なので、host HEIGHTと物理VDWも同じframe原点で更新し、MAX-Hによるcropを分ける。timed effective値とframe出力寸法のAPIは区別し、同じ変数へ暗黙に上書きしない。

実装API名はroot採否後に確定する。必要な公開観測値はraw/effective HSR/HDR/VPR/VDR/VCR、timed Hstart/HDW、timed Vstart/VDW、捕捉frame長、valid/世代。RAW DRAWの既存WIDTH/HEIGHTとlive計算は維持する。STのsnapshot安定guard、CPU BG枠、scroll捕捉の参照先を揃え、異なるH原点を同時に使わない。

## 代案B: 個別period state

HはHSW→HDS→HDW→HDE、VはVSW→VDS→VDW→VCRのstateと残counterを持ち、各entryで対象raw fieldをロードする設計が可能。VCR0は時刻を進めない状態遷移として扱い、0lineを1lineへ変換しない。ただしcounterの追加だけでは現在の描画/IRQ/scrollとの同値を保てない。

例えばHSR0202ではHSW=24dot、HDW開始=48dotだが、現Y捕捉はHDW−34dot=14dotにある。HDSをHSW終了24dotで初めて捕捉して将来HDW位置を変更する設計では、過去14dotのY捕捉を再決定できない。先読みsnapshotか別ラッチ規則が必要になる。また小幅64/HDE0等では内部period合計が1365より短く、自由循環させると内部再表示・Vcounter/RCR複数回へ範囲を広げる。

代案Bを選ぶ場合の概算は60〜90分以上で、既登録#2196/#2197配下を「snapshot/API」「period/event境界」「scroll/SF/CPU/IRQ移行」へ実装単位で分割する必要がある。#2198のcounter/画像oracleもその契約へ合わせる。これは採否に必要な工数案で、新しいhardware確認義務や未確認taskの追加ではない。初版Aとperiod別の正確性を同時に主張しない。

## #2198へ渡す比較条件

初期raw設定→初回0tick bootstrap、RESET再bootstrap、Hの低高byte writeが境界前/一致/後、V値の現frame保持/次frame反映、bit2切替えの262/263固定、最初/最後の可視行とRCR64、VBlank許可/保持/ACK、SAT/DMA開始順、1master/任意chunkを比較する。通常static ROMの元画像/CPU_Test診断も維持する。active中混在幅や外部同期打切りを新しいgoldenへ置かない。

採否の分類は、期間符号化はprimary確認、一括捕捉/端点/262・263固定/timed active幅とhost cropの分離は参照モデル、内部再表示/無効設定破損/refresh追加占有/外部の動的geometry波形は非対応、採用モデルの実装/試験は既登録#2196〜#2198である。「未確認位相」を新たな実機確認待ちへ変換しない。

## root採用判断と固定API

rootは2026-12-14に候補Aを限定参照モデルとして採用した。#2196/#2197は`HV-ENABLED=0`既定の任意prototypeで実装し、#2198と既存ROMの起動差の確認後にrootが既定ONの採否を決める。個別periodと内部再表示は非対応。起動時に最初のCPU tickでframe0のV設定を捕捉するため、初期化中のVPR変更がframe1まで反映されない差は意図したモデル差として分ける。

正式な観測APIは次の通りとする。2196はH側から、2197はV/frame側を同じ契約で完成させる。

| API | 契約 |
| --- | --- |
| HV-ENABLED | variable。初期0、RESETで保持。0は既存経路、1は候補A |
| HV-HSR / HV-HDR | H snapshot wordのvariables |
| HV-VPR / HV-VDR / HV-VCR | V snapshot wordのvariables |
| HV-HVALID / HV-VVALID | snapshot valid。RESETで0、ensureで有効化 |
| HV-GENERATION | RESET世代。RESETで更新、frame/line番号と区別 |
| HV-HSTART ( -- master ) | timed Hstart。RAW HORIZONTAL-STARTとは分離 |
| HV-HDOTS ( -- dots ) | timed物理HDW。HV0経路では既存WIDTH契約 |
| HV-VSTART ( -- line ) | timed可視開始。HV0は現VISIBLE-STARTの意味 |
| HV-VDW ( -- lines ) | timed物理VDW。HV0は現HEIGHT契約 |
| HV-FRAME-LINES ( -- lines ) | 捕捉した262/263。HV0は既存live bit2判定 |
| HV-DRAW-WIDTH ( -- pixels ) | TIMED時だけmin(HV-HDOTS,WIDTH)、RAWは明示WIDTH |
| HV-ENSURE ( -- ) | HV1の初回timed進行入口でbootstrap。0tickも通る |

HV1でもvalid前のgetterはraw値から決定的に導き、timed進行の入口はensureを先に実行する。直接RAW DRAWを行うだけではtimed captureを開始しない。初回以後の低高byte/line/frame反映、RESET世代、active幅clipは上記契約を守る。

## 実装の回帰と既定値の判断（2026-12-14）

候補Aの任意実装について、`python3 tests/video-geometry.py` が549単体確認と36 ROM条件で成功した。分周2/3/4、262/263行、H開始/幅・V設定の変更について、CPUポートwrite/IRQ観測、行境界snapshot、独立RGB期待値を比較した。計測hook有無で終端CPU状態と画像が一致する。RESET、0tick bootstrap、低高byte境界、RAW描画とtimed cropの分離、1master刻みと一括進行も対象。詳細は `build/video-geometry/report.json`。この検証を `make test` へ追加した。

同じ固定source `build/hv-decision-source/emu/pce` でCPU_Testを各670frame実行した。HV0の16画像は既存 `build/cpu-test-2136/after-report.json` と全て一致。HV1では16種類のheaderを確認できたが、RAM 2〜8の7画像の色境界がHV0と異なる。RAM XとROM全8枚は一致した。各画像とcore SHAは `build/hv-decision-cpu-off/compat-report.json` と `build/hv-decision-cpu-on/compat-report.json` に保存した。この差は参照モデルを切り替えた際の観測結果であり、実機精度の改善と認定しない。

以上から **HV-ENABLEDは既定0を維持**し、候補Aは明示選択する限定参照モデルとする。既定ONへの移行を今回の成果には含めない。H/Vの正式互換性検証はHV0を使用する。

```sh
python3 tests/compat.py roms/CPU_Test/CPU_Test_10.pce \
  --source build/hv-decision-source --output build/hv-decision-cpu-off --hv 0
python3 tests/compat.py roms/CPU_Test/CPU_Test_10.pce \
  --source build/hv-decision-source --output build/hv-decision-cpu-on --hv 1
```
