# 静的スプライトdescriptorの捕捉契約

2026-12-14、#2113。開始13:40 JST、終了予定14:00 JST。基準は`7a5bc78bea85de2921eaeeb8922e31e957563dde`のHEAD版`video.fs`で、並行変更中のworking treeを基準にしない。本書のみ追加し、本体・試験は変更しない。[取得cache設計](sprite-fetch-cache.md)の最初の構造分離を定義する。取得窓、clock進行、bus占有、fetch不足出力/IRQは登録済み後続工程へ渡し、ここでは変更しない。

## 最小契約

descriptor作成は、明示された対象行と捕捉値から最大16個の16dot部分を作る静的操作とする。VRAM patternを読まず、描画せず、clockを進めず、status/IRQを直接変更しない。選択数と評価上限超過を別の結果として返す。評価結果が0個でも有効な空の行であり、未初期化とは区別する。

捕捉後のdescriptorはSATB、MWR、表示許可、幅の再読で内容を変えない。一方、VCE色RAM値、pattern面word、VRAM-OPEN、CPU pendingはdescriptorへ取り込まない。これにより幾何、色decode、取得時刻の変更を別々に比較できる。

## 行の識別と有効期間

行headerは`valid / generation / kind / frame / line / width / sm / display_flags / count / overflow`を持つ。具体的なForth名や配列配置は実装で決めてよい。

| 項目 | 定義 |
| --- | --- |
| generation | resetを跨ぐ再利用を防ぐ内部世代。frame番号と独立させ、VIDEO-RESET時に進めるか、すべての保存先validを必ず消す。両方を行ってもよい |
| kind | RAWとTIMEDを区別。rawの静的snapshotをtimed取得済み行と誤認しない |
| frame | 対象表示frameのFRAME#。作成処理を実行したframeとは限らない。後続の先行取得では呼出側が対象frameを渡す |
| line | 出力上の表示行0起点。SCANLINEそのものではない。現在のtimed経路ではSCANLINE−VISIBLE-STARTに対応 |
| width | 作成時の有効な描画幅。後からWIDTHが変わっても当該descriptorのcrop範囲を変更しない |
| valid | 作成開始でfalse、headerと全有効entryの格納完了後にtrue。count=0でもtrueにできる |

timed行を使用する側はgeneration/kind/frame/lineが要求と一致することを確認する。保存配列のindex一致だけでは不足する。将来のdoublecacheも両bankを同じ規則で扱い、表示側への交換をdescriptor作成の副作用にしない。

RESETで旧行を無効にし、frame番号が再び0になっても古いdescriptorを再使用しない。世代増分を使わない最小実装なら、全descriptor/cache保存先のvalidを消すことが必要条件である。毎回明示的に作成して使うraw APIもRESET後の保存結果を無条件再利用しない。

## 捕捉する入力

| 入力 | RAW | TIMED |
| --- | --- | --- |
| 対象行 | 呼出側の静的な表示行 | 呼出側の対象frame/表示行 |
| SATB | 作成操作で参照したSAT wordの値 | 同じ。今回は明示的な作成操作時snapshotというモデル |
| SM | R09 bits3:2の現在値 | MWR-LATCH bits3:2の有効値 |
| 表示許可 | R05の現在値 | DISPLAY-ENABLEの捕捉値（BURSTなら既存処理により0） |
| 幅 | WIDTHの現在値 | 対象行へ渡された幅 |

呼出側がこれらの値を確定してからdescriptorを作る。単一操作中にcallback、DEVICE-TICK、SAT DMA進行を呼ばないため、途中SATB変更を観測する余地を作らない。entryは必要な値をコピーし、SATBへのポインタを保存しない。捕捉後のSATB書換えやSAT DMA完了は次の作成にだけ影響する。

SM=01はraw pattern bit0による2面pairも保存する。他のSMは4面として必要maskを決められるが、4/4/8/16dotの取得進行をdescriptor作成で消費しない。表示許可はsprite bit6で評価の有無を決め、許可OFFならcount=0、overflow=falseの有効行を作る。許可OFF後にR05をONにしても保存済み空行を遡って再評価しない。

TIMEDのDISPLAY-ENABLEは現本体ではY latch時、MWR-LATCHのSMはVBlank時に更新される。ここではその既存値を入力として利用するだけで、SAT評価の実機dotや次行取得開始dotを新たに規定しない。後続工程が作成位置を移す際も、この入力契約は維持できる。

## SAT順と部分entry

SAT番号0〜63を順番に評価し、対象行がspriteの垂直範囲に入るとき、16dot部分を画面左から追加する。16部分まで保存し、それを超える候補があればoverflow結果をtrueにする。幅32で残り1枠なら画面左halfのみを残す。画面X、透明pattern、BG priorityで評価枠を節約しない。pattern内容はこの段階で読めない。

各entryにSAT番号、画面X、画面側half、面0アドレス、横反転、palette番号、BG priority、sprite0識別、pair/必要面maskを保存する。spriteの高さはattr値00=16、01=32、10/11=64として現モデルを維持する。縦反転を適用したrowと、幅/高さによるpattern整列をdescriptor作成時に確定する。

アドレス式は[cache設計のアドレス節](sprite-fetch-cache.md#アドレスと画面順)と同じ。横反転では画面half順を逆転せずpattern halfを逆転する。部分内のbit選択も反転させる。画面XはSATの10bit値−32、Yは10bit値−64を維持する。面0アドレスは後のVR@で16bit wrapする既存規則と整合させ、descriptor作成でVRAMの搭載範囲へaliasしない。

cropは保存されたwidthに対する表示処理で行う。画面外部分もdescriptorに残し、静的描画時には画面外pixelのVR@を増やさない。descriptorを作ったという理由でcrop外までpatternを先読みする変更は、この構造分離に含めない。

## raw/timed APIの責務

実装は共通の静的builderに明示的な捕捉値を渡す形を推奨する。RAW/TIMEDは入力を選ぶ薄い入口にし、builder自身がTIMED-PALETTEのlive値を参照して途中で挙動を変えない。

- raw DRAW-LINEは呼出時のR05/R09とSATBからその都度静的な行を作る。clocked cache、前行のsnapshot、未完了fetchを待たない。既存の静的検証入口として維持する。
- timed経路は対象行のheaderと捕捉値を明示して作り、同じ行IDのdescriptorを使う。現行の行末renderから取得時刻を移すことは今回行わない。
- pure builderはoverflowを結果として返すだけ。既存のstatus/IRQ許可判定や衝突は描画・イベント側の責務に残す。描画に統合する変更では既存発生順/許可条件を別途照合し、builder呼出しだけでIRQを発生させない。
- pattern面wordの取得は別操作。静的経路で旧読出し順を維持する段階と、後続のsnapshot/cache段階を混同しない。VRAM-OPENとread traceの比較範囲をその変更単位ごとに明示する。

## 登録済み後続工程へ渡す受入条件

幾何の独立試験では0/1/15/16/17部分、wide残1枠、全サイズの上下左右反転、画面左右crop、画面外/透明候補の枠消費を確認する。capture後にSATB/R09/R05/WIDTHを変更しても保存entryとheaderが変わらず、新しいcaptureだけが新値を使うことを確認する。

行ID試験では同じlineでframe違い、RESETを挟んだframe0、RAW/TIMED違い、valid=falseと有効count0を区別する。後続doublecacheは最初/最後の表示行を含め、この契約に基づいて交換する。取得窓・odd blank・fetch不足IRQは既登録工程の境界であり、この文書の完了に追加の実機測定や新タスクを要求しない。

本書の完了条件は、静的descriptorの入力、保存値、有効期間、raw/timedの責務を実装と独立期待値へ渡せること。snapshot時刻は本体の明示的な呼出し位置に基づくモデルとして扱い、実機のSAT走査位相が新たに確定したとは主張しない。

## 実装・検証結果

#2114/#2115で静的moduleを追加。SD-BUILD(frame line width sm flags kind)、SD-RAW(line)、SD-TIMED(frame line)がheaderと最大16部分を作る。SD-H/SD-Eで捕捉値を参照できる。VIDEO-RESETのcold hookからSD-RESETを呼び、保存値とvalidを消去し世代を更新する。既存rendererは置換せず、このmoduleを明示呼出しした場合にだけdescriptorを作る。

独立30358checks（stack確認を含む）で、手計算alignment/row表を使い全高さ・wide・flip・全row、枠境界、画面外/透明、RAW/TIMED、捕捉後変更、RESET、clock/status/IRQ/VRAM open/CPU pendingへの副作用なしを確認。全make testはForth1018241、host868、PCM14793frames、全ROM・96render golden/readtrace・94integrationが成功。前段白黒表示の検査も含む。取得cacheと取得時刻への接続は登録済み後続工程で行う。
