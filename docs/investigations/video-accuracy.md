# 映像ラッチ・表示開始・特殊モードの一次資料照合

調査日: 2026-12-13。タスク [P] #1980。開始21:32 JST、終了予定21:55 JST。独立した資料調査であり、コード変更・実機測定・ROM再実行は行っていない。比較対象の機能はcommit `4fc70f1b276e2586d01dbd81fb95d0682112ea9b`の`video.fs` / `vram.fs` / `system.fs`。同時進行の性能改善があっても、この文書から別版のハードウェア一致を主張しない。

一次資料で、特殊背景CG1の色bit維持とspriteの選択pairの下位bit配置を確認できた。一方、現在のMWR即時参照や未完了DMAの次VBlankへの持越しは、手引きとの差分がある。正確なラッチのdot位置は手引きだけでは決まらず、既存の自作画像や提供CPU_Test画像を根拠に確定させない。

## 取得した一次資料

[HuC6270 CMOS Video Display Controller Manual（PDF）](https://blockos.org/releases/pcengine/documentation/HuC6270%20-%20CMOS%20Video%20Display%20Controller%20Manual.pdf)を直接取得した。28ページ、1,497,291 bytes、SHA-256 `2bb87866b403632bf1ba1a6801ba82ba6f4a13f15e46835500e368e8da5ac6ab`。参照用コピーと画像はGit対象外の`build/video-research/`へ保存し、本文のOCRだけでなく、下表の重要箇所はページ画像で照合した。

| PDFページ | 印刷ページ | 用途 |
| --- | --- | --- |
| [7](https://blockos.org/releases/pcengine/documentation/HuC6270%20-%20CMOS%20Video%20Display%20Controller%20Manual.pdf#page=7) | H7-4 | status、IRQ、VRAM DMA中止の記述 |
| 8〜10 | H7-5〜7 | VRAMポート、CR表示許可/BURST、RCR、BXR/BYR |
| [11](https://blockos.org/releases/pcengine/documentation/HuC6270%20-%20CMOS%20Video%20Display%20Controller%20Manual.pdf#page=11) | H7-8 | VM/SMの反映時機、フェッチ割当て、表の曖昧さ |
| 12〜14 | H7-9〜11 | SCREEN/CM、水平・垂直のレジスタ符号化と反映時機 |
| [15](https://blockos.org/releases/pcengine/documentation/HuC6270%20-%20CMOS%20Video%20Display%20Controller%20Manual.pdf#page=15) | H7-12 | LENR、DVSSR、blankを超える転送 |
| [21](https://blockos.org/releases/pcengine/documentation/HuC6270%20-%20CMOS%20Video%20Display%20Controller%20Manual.pdf#page=21) | H7-18 | CG0/CG1の出力色bit |
| 24、27 | H7-21、24 | sprite pattern bit 0、選択pairの出力bit |

ローカルの参照用スクリーンショットは`build/video-research/vdc-page7.png`、`vdc-page15.png`、`vdc-page-11.png`、`vdc-page21.png`、`vdc-page27.png`。例として`pdftoppm -f 15 -l 15 -scale-to 1800 -png -singlefile build/video-research/vdc-manual.pdf build/video-research/vdc-page15`で再生成できる。手引き全文や画像そのものは追跡ファイルへ転載していない。

## 確度と現モデルの対応表

「仕様確認」は取得したメーカー文書の記載を確認できたという意味で、実機で全条件の動作を測定したという意味ではない。「参照選択」は特定の参照実装から選んだモデル、「未確認」は資料間の不一致または未実装を示す。

| 対象 | 一次資料で確認できる範囲 | 現モデル・不足 | 確度 |
| --- | --- | --- | --- |
| BXR/BYR | H7-7の走査線単位の反映、表示中BYR書込後の次行は書込値+1 | `BG-X/BG-Y`を描画値と分離し、遡及描画の自作ROMを照合済み。ただし捕捉点は下記の参照選択 | 大枠は仕様確認、dotは未確認 |
| X/Y捕捉点 | 手引きでHDW前の厳密なdot数を確定できない | Y=HDW−34dot、X=−32dot。同時刻書込は捕捉が先。固定Mesenの近似値であり実機合格ではない | 参照選択 |
| RCR | H7-7では表示開始前の行を64として走査ごとに増分 | 64/65等の行番号は照合済み。IRQ比較を行末に置く水平位相は未確認 | 大枠は仕様確認、dotは未確認 |
| 表示開始の計算 | H7-9/10の符号化はHSW/HDSがN−1、VSWがN−1、VDSがN−2 | H開始=(HSW+1+HDS+1)×8dot、V開始=VSW+VDS+3。外部VCE syncに対する起点まで同じとは保証しない | 符号化は仕様確認、外部位相は未確認 |
| HSR/HDR/VPR/VDR/VCR更新 | H7-9〜11は各期間開始での反映を説明 | 本体に独立したH/V状態機械はなく、複数値をlive参照。WIDTH/HEIGHTはframe境界で更新し、512×256の出力上限もある | 未実装/未確認 |
| CRの表示bit/BURST | H7-6に次の水平表示期間での許可と、次frameでのBURST開始/解除 | 表示bitはY捕捉と共用、BURSTはVCE frame境界で捕捉。外部同期との正確な境界は未確認 | 大枠は仕様確認、捕捉点は参照選択 |
| MWR VM/SM/SCREEN | H7-8/9ではVBlank開始で有効になる | `TILE-ROW`、`DRAW-SPRITE`、BAT寸法、CPU枠判定がR09を直接参照。描画/バス用の有効値を分けていない | 仕様との差分あり |
| MWR CM | H7-9では次の走査線で有効になる | R09 bit7を描画時に直接参照。表示後半の変更が同じ行へ遡るケースをまだ保証しない | 仕様との差分あり |
| 背景VM=11 | H7-18はCG0を色bit0/1、CG1を色bit2/3へ出し、他面を0とする | 現CG1の0/4/8/12保持はこの記述に整合する。static ROM成功をラッチ/バス精度へ拡張しない | 静的色bitは仕様確認 |
| sprite 4色のpair選択 | H7-21/24はpattern bit0による面選択と、選んだ2面を色bit0/1へ出すことを示す | 現pair詰替えと整合。どのSM値かは次の表記問題を残す | 静的色bitは仕様確認、SM符号は参照選択 |
| SMのbit符号 | H7-8の取得画像では10の行が重複し、01の行が見当たらない | SM=01を2面とする指定はMesen/MAME/Mednafen/MiSTerの固定参照に基づく。文書表だけの確定値としない | 資料に曖昧さあり |
| spriteフェッチ不足 | H7-4/8にはフェッチ不足のoverflow、4clock modeとodd blankingに注意書き | 現実装は16枠の評価上限を扱うが、sprite専用バス占有やSM別フェッチ切捨てはない | 未実装/未確認 |
| DRAM refresh/無効設定 | H7-7にDR bit、H7-10にHSW=HDS=HDE=0の無効指定 | refresh出力やそのバス影響をモデル化せず、無効設定も必ず拒否する実装ではない | 対応範囲外/未確認 |
| CPU要求 | H7-4/5はCPU read/write由来BSYと、転送完了時のアドレス増分を説明 | queue機能とBSY/ACKは実装済み。初期遅延、3master刻みwait、CPU slot端点はMesenを主に選んだ値 | 大枠は仕様確認、詳細は参照選択 |
| VRAM転送中のVCE分周変更 | H7-5に実行中の分周変更を避ける注意 | 本体はlive分周の決定的動作をテストできるが、その試験を正規の実機操作の合格と呼ばない | 制限事項 |
| VRAM DMAのactive突入 | H7-4/12の取消・次blankへの非持越し | 現実装はrunning/残量を保持して次許可区間で再開。下記の重要なモデル差がある | 仕様との差分あり |

既存の[スクロール調査](video-timing.md)、[特殊モード調査](video-modes.md)、[CPU待ち調査](video-cpu-waits.md)、[DMA調査](video-dma.md)、[IRQ調査](video-status.md)には当時の実装状態も含まれる。この表はそれらの「未対応」という過去記述を丸ごと現状へ移したものではなく、静的画素・queue・IRQ実装後に残る点を再分類した。

## 参照実装とメーカー記述を混同しない

固定参照は[Mesen2 c1fe0112 PceVdc.cpp](https://github.com/SourMesen/Mesen2/blob/c1fe01129dcfbaf80d69e006a72189fd4283d7e8/Core/PCE/PceVdc.cpp)、[Mednafen c6168b2f vdc.cpp](https://github.com/libretro-mirrors/mednafen-git/blob/c6168b2f491486ed4a1c237113c75792f14729db/src/hw_video/huc6270/vdc.cpp)、[MiSTer 4359da34 huc6270.vhd](https://github.com/MiSTer-devel/TurboGrafx16_MiSTer/blob/4359da34a607d690cd8d87ed24ef74a907fabf79/rtl/huc6270.vhd)。今回コードは読み取りだけで転載していない。

Mesenの`ProcessHorizontalSyncStart`/`ProcessEvent`にはYの34dot前捕捉と、その2dot後のX捕捉がある。一方、同じ版にラッチ位置とRCR位相のどちらが原因か不明というコメント、各タイミング値をsyncで捕捉する推測コメント、CMラッチの自己代入がある。参照実装由来の値を「メーカーが34/32dotと規定」と言い換えない。

背景CG1の色bitは新たにH7-18で裏づけられたが、現rendererの全パレット・VRAM波形やVCEとの電気的な出力を実測したわけではない。spriteのpair選択も色bitの意味とSMの符号を分けて扱う。製造資料の表に曖昧さがある箇所を、都合よく1つのエミュレーターだけで補完しない。

## DMA取消記述の再確認

H7-4のDV説明は表示開始時に転送が "will be cancelled"、その場合 "no End Detect status will be generated" とする。H7-12は前後にblank/BURST中の実行とLENR高位書込みでのtriggerを説明し、blankを超えた残りについて "the rest data will not be transferred in the next vertical blanking period" と記載する。原文短引用は合計24語以内とし、該当2ページの画像も確認した。

この2箇所は「表示中だけ保留し、新しいtriggerなしに次blankで自動再開」とは整合しない。支持されるのは、未完了の実行要求の取消と、その取消によるDV未生成である。ただし、**LENRを0/FFFFへ強制変更すること、残ったSOUR/DESR値、read済みword bufferや端点の扱いまでは記載されていない**。「残量破棄」をレジスタの書換えまで含む仕様として断定しない。

| 比較対象 | 表示開始時 | 次blank |
| --- | --- | --- |
| メーカーH7-4/12 | 未完了転送の取消、取消時DVなし | 残りを自動転送しないという説明 |
| 固定Mesen2 | `SetVertMode(Vdw)`は`_allowDma=false`にするが`_vramDmaRunning`を消さない | `TriggerDmaStart`で許可が戻るため、runningが残れば継続 |
| 固定Mednafen | `VPHASE_VDW`で非BURSTなら`DMARunning=false`。この取消分岐でLENRを上書きしない | 開始時にpendingを消費済み。新要求なしでは継続しない |
| 固定MiSTer | `DMA_EXEC`を非BURSTのVDISP開始で解除。開始時に`DMA_PEND`を消費 | 新pendingなしでは継続しない。完了IRQ分岐とも別 |
| 現Forthモデル | `DMA-BLANK=false`で進行だけを止める。running/phase/残量を保持 | 次の許可区間で再開する |

したがって、現在の動作はMesen型の参照選択であり、メーカー文書と全参照実装が合意する仕様ではない。資料の記述を根拠に変更する場合も、境界を跨がない短転送と、途中で新LENRを書いた再trigger、BURST、SATB優先を区別して回帰する必要がある。

## 提供CPU_Test画像をground truthへ自動昇格しない

ローカル原本`roms/CPU_Test/readme.html`は、通常CPUサイクルの縦境界だけでなく、起動時のVDC/VRAM位相やカートリッジのメニュー初期化でXページの転送結果が変わり得ると説明する。画像には通常の実機、SSDS3経由の実機、Mednafen、MiSTerなど異なる比較対象があり、すべて同じ種類の実機基準ではない。

現コアが生成したPPM/PNGのハッシュ一致は、その版の回帰結果である。付属PNGも、取得経路、ROM版、モード、起動条件、拡大/クロップ、走査線/ピクセルの対応を確かめなければ、絶対的なdot時刻やレジスタラッチ位置の基準にならない。提供画像に見た目を合わせるために34/32dotやCPU slotを動かす作業は行っていない。作者の画像が有用であることと、現在の全ハードウェア条件を確定できることは別である。

## 後続タスクの具体案

以下は追加候補であり、この文書だけで実装完了にはしない。コードを共有する実装は順番に、独立ROM/期待値/資料照合は[P]で並行に分ける。

1. **MWR有効値を分離する設計とunit**：VM/SM/SCREENのVBlank捕捉、CMの行単位捕捉を別フィールドにする。CPU slot・BAT寸法・sprite plane・背景planeが同じ有効値を使う条件を整理し、書込レジスタ値と描画用値を区別する。静的な`DRAW-LINE`補助語と時刻付き実行も混同しない。
2. **MWRラッチの自作ROM**：現在行の表示終了後にCMを変更し、同じ行の画素は変わらず次行から切り替わることを全画素照合。VM/SM/SCREENはactive中変更→同frame不変→次VBlank後有効を別のROMで比較。初期化時のVRAM待ちも変わり得るため、既存ROMの時刻を無条件に維持する期待にしない。
3. **blankを跨ぐ長VRAM DMAの切分け**：非BURSTでblank時間より長い転送を1回だけtriggerし、次のactiveを経て2回目以降のblankで未転送tailが自動更新されるか、DVが後から立つかを観測する。初回blankの部分転送、2回目の持越し、新LENRでの再triggerを分ける。CPUが読めないSOUR/DESR/LENR内部値を実機の読出し結果として使わない。
4. **取消を採用する場合の最小実装・回帰**：適切なVDW開始で非BURSTの実行要求を解除し、取消だけではDVを作らない。LENR残値やread途中bufferは選択した暫定モデルとして記録。SATB完了、CPU要求queue、同じVRAM edgeの二重使用、再triggerを個別に確認する。実機の長転送結果と固定Mednafen/MiSTerの比較を先に行う。
5. **位相測定用ROMと取得条件**：無効タイミング設定を避け、dot divider 4/3/2でレジスタ書込時刻を境界の前後へ掃引する。描画マーカーとCPU状態を記録し、同時刻のどちらが先かは独立した未確認条件として扱う。VCE syncを含む独立H/V状態機械の設計は別単位に分ける。
6. **spriteの時間不足とrefresh**：SMごとの限られたblankでの欠落・overflow、奇数blankに関する条件、DR指定のCPU枠影響を独立して調べる。16枠上限のテストをフェッチ不足のテストと取り違えない。

#1980は「取得できた資料と現在のモデルの対応・未確認点を記録する」調査としてレビュー可能。MWRラッチ、DMA取消の判断、正確なdot位相、実機画像の同条件比較は後続項目として残す。

## 調査後に採用した修正

通常表示開始時の未完VRAM DMAは、非BURSTなら実行要求を解除し、次blankへ自動持越ししない実装へ変更した。取消だけではDV/IRQを生成せず、既存statusは保持する。SOUR/DESR/LENR/半wordのclock・bufferをそのまま残す点は、資料で規定されたreadback値ではなく採用モデルである。LENR上位の新たな書込みは新readから開始する。SATBの転送モデルは別に扱う。

MWRは書込み値とeffective値を分けた。VM/SM/SCREENは既存VIDEO-LINEのVBlank通知で、CMは現在行のrender後に捕捉して次行へ適用する。timed描画とCPU slotはeffective値を参照し、静的DRAW-LINE等はraw値を参照する。水平・垂直の厳密なdot端点や、同clockの書込み競合まで実測済みとする修正ではない。

`tests/dma-cancel.fs`の独立526 checksは成功し、旧d936eb0では135 failuresを再現。`tests/mwr-latch.fs`の独立38 checksも成功し、旧版のVM/CM/CPU slot即時反映との差を再現した。全体の`make test`は971,683 Forth checks、868 host audio checks、PCM/描画/全自作ROM・94 integration checksが成功。既存画像・PCMハッシュと描画golden（96 cases）は同じ。詳細はdocs/VALIDATION.md。
