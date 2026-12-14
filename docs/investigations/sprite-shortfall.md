# partial取得・CGX・odd blankの再現範囲

2026-12-14、#2131の子#2132。開始17:11 JST、終了予定17:20 JST。コード基準`623924e`。調査と既存fixture条件の整理のみで、本体変更・実機比較・CPU重測定は行わない。採否は#2133、採用範囲の独立回帰は#2134へ渡す。ST既定OFFを維持し、現optionalモデルと実機仕様の確度を分ける。

## 根拠を分離する

[メーカーHuC6270手引き](https://blockos.org/releases/pcengine/documentation/HuC6270%20-%20CMOS%20Video%20Display%20Controller%20Manual.pdf)はPDF7/H7-4で、個数、水平blank内のpattern取得不足、CGXに伴うshift registerへの取得不足をORの別原因として挙げる。取得PDFのSHA-256は`2bb87866b403632bf1ba1a6801ba82ba6f4a13f15e46835500e368e8da5ac6ab`。個数の英文は17を超える表現であり、現16部分枠と17枠目検出をこの一文だけから確定したとはしない。

PDF11/H7-8のSM表と注記は、SM11で2連続character cycleを使うこと、4clock modeとoddなhorizontal blanking periodsでspriteが正しく出ない場合があることを記載する。ただし灰色化や全消去などの破損模様、面の残存、OR発生dot、blankの数え方を定義しない。表のSM符号重複も[既調査](sprite-fetch.md)どおりで、SM01を2面とする符号は固定参照を採用している。oddを奇数scanlineへ置換せず、4clock modeを根拠なく単純な「SM00の4dotコスト」と同一視しない。

CGXの説明（H7-21以降のsprite属性節）は横に並ぶ2部分と反転の関係を示す。これはwide spriteを2個の16dot部分として幾何評価する根拠であり、途中面maskの出力値を規定するものではない。

| 固定参照 | 確認できるモデル | 不足/odd blankの根拠としての限界 |
| --- | --- | --- |
| [Mesen c1fe0112](https://github.com/SourMesen/Mesen2/blob/c1fe01129dcfbaf80d69e006a72189fd4283d7e8/Core/PCE/PceVdc.cpp) | SM別4/4/8/16dotの容量で描画部分数を制限。ORは評価上限の別flagから発生 | 容量clamp自体で不足ORを生成しない。面wordはまとめて読むためpartial maskの実機残存の証拠ではない |
| [MiSTer 4359da34](https://github.com/MiSTer-devel/TurboGrafx16_MiSTer/blob/4359da34a607d690cd8d87ed24ef74a907fabf79/rtl/huc6270.vhd) | SG slotで面を取得し、SM11はcharacter偶奇を面選択へ使用。CGXに応じて半分を進める | OR生成を確認した条件は評価full。fetch終了時に未完了を新ORへ結ぶ分岐は確認できない。DOTS_REMAIN等の状態を単純な奇数blank数だけへ縮めない |
| [Mednafen c6168b2f](https://github.com/libretro-mirrors/mednafen-git/blob/c6168b2f491486ed4a1c237113c75792f14729db/src/hw_video/huc6270/vdc.cpp) | 16部分評価、2面pair、fetch counter診断 | counterはSM非依存の部分数×4。HDSで残量を診断するが、既取得patternの時間不足切捨てや同分岐のOR生成を裏付けない |
| [MAME 3872a4f5](https://github.com/mamedev/mame/blob/3872a4f5489730bd0b980707d23de3a882443b99/src/devices/video/huc6270.cpp) | 16部分まで即時選択、2面pair | 時間不足モデルなし。個数OR条件にも他参照との差があるので、取得不足や位相の正解にしない |

固定sourceの取得hashとwindow/CPU gridの差は[窓調査](sprite-fetch-window.md)に記録している。今回これらのコードを転載・流用していない。

## 現モデルの再現範囲

`SF`は明示された(start,end]と固定分周で各面wordを取得し、必要maskと取得maskを別に持つ。窓末で封印し、`SC-DRAW-PART`は完全取得部分だけ描く。word0は取得済みと区別され、SM01は選択pairのみを読む。これらは実装された明示モデルで、partial面に実機で何が表示されるかという確定値ではない。

`SC-DRAW`のORはdescriptorの評価overflowだけから発生する。fetch不足の新ORは加えず、既存CR許可・status保持/ACKは維持する。STの自動窓は[採用判断](sprite-fetch-decision.md)のA/Dモデルに従い、DMA競合や設定変更は取消し・従来描画fallbackとなる。既実行read/open bus/CPU遅延は巻き戻さない。

| 状態 | 選択部分 | 完全部分/partial | 現出力とOR |
| --- | ---: | --- | --- |
| 十分窓、16個のnarrow | 16 | 全16 | 全表示、評価ORなし |
| 十分窓、17個のnarrow候補 | 16 | 全16 | SAT順16枠、評価ORのみ |
| 十分窓、15個narrow+wide | 16（候補17部分） | wideは画面左halfまで | 評価OR。横反転時は画面左halfに対応する右側patternを使用 |
| 1個wide、1部分だけ完全取得 | 2 | first=complete/second=未完 | 画面左halfだけ、取得不足ORは生成しない |
| 1個narrow、3面だけ取得 | 1 | mask0111/必要1111 | その部分を描かない。既取得wordは保存し、後からVRAMを再読しない |
| SM01 pair1の1面だけ取得 | 1 | mask0100/必要1100 | その部分を描かない。非選択面0/1は読まない |

## 独立期待値を作れる具体条件

以下は実機値の推定ではなく、現明示モデルのedgeとmaskを検証する表である。単位はmaster、start=0、1部分、各面には異なる非0 wordを置く。窓終点でreadが一致すれば、その面を取得する。

| SM・分周 | 窓budget | 完了mask | 完全部分 |
| --- | ---: | --- | ---: |
| 00・/4 | 3 / 4 / 8 / 12 / 16 | 0 / 1 / 3 / 7 / 15 | 0 / 0 / 0 / 0 / 1 |
| 01 pair0・/4 | 7 / 8 / 15 / 16 | 0 / 1 / 1 / 3 | 0 / 0 / 0 / 1 |
| 01 pair1・/4 | 7 / 8 / 15 / 16 | 0 / 4 / 4 / 12 | 0 / 0 / 0 / 1 |
| 10・/2 | 3 / 4 / 12 / 16 | 0 / 1 / 7 / 15 | 0 / 0 / 0 / 1 |
| 11・/2 | 7 / 8 / 24 / 32 | 0 / 1 / 7 / 15 | 0 / 0 / 0 / 1 |

wideでは同じ表を2部分へ順に適用する。SM00・/4でbudget16ならfirst mask15/second0、budget20ならfirst15/second1、budget32なら両15。十分窓で15narrow+wideを評価する試験と、選択2部分のwideを短窓にする試験を混ぜない。

取得済みmask7の後でVRAMを変えても3wordは変わらず、未取得面を0や現在VRAM値で補って描かない。OR許可ON/OFFでもfetch結果のmaskは同じにし、取得不足のために後許可でORを再生しない。既存の17候補評価ORとそのACKは別fixtureで維持する。

## ROM条件とodd blankの扱い

既存[7本の自作ROM](sprite-fetch-rom.md)の十分窓/16対17評価とshort16-sm0、short16-sm3を再利用できる。HSR0202・HDE3で全0無効設定を避け、/4・272dotはA予算213masterで完全13部分、/2・512dotのSM11は309masterで完全9部分となる。ST0の標準描画は16個を表示し得るので、ST1のoptional取得結果と同じ期待画像へ強制しない。

odd blankの調査入力は、同じdescriptorと予算で開始を8dotだけずらす明示窓、HDEを隣接するcharacter数へ変える固定設定、SM11と他SMの比較として定義できる。ただし現SFはstart基準の整列scheduleでcharacter偶奇を保持しない。同予算なら開始時刻をずらしても同じ面mask/画素となり、これは現モデルのoffset不変性であってodd blank現象の再現ではない。HDE単独変更も現A予算では同値で、実機でHDEが無意味という証明にはしない。

既存primary/refから特定の破損画素・面残存・OR dotを一意に選べないので、任意の奇数判定で面を消したり、窓末に一律ORを追加したりする変更は支持しない。#2133ではこの範囲を保留/非再現と明示する判断が可能で、資料不足を新しい実機測定義務や未確認taskへ変換する必要はない。

## #2133へ渡す採用候補

推奨は現optionalモデルのcomplete-only出力、partial word/mask保存、評価16枠ORの維持。取得不足ORの追加・発生dot、partial面残像、CGX専用不足IRQ、odd blank破損は非再現として保留し、ST既定OFFを継続する。これはメーカーが不足ORを否定するという判断ではなく、実装する値の根拠と対象範囲を区別した判断である。

## 採用判断（#2133）

rootは2026-12-14 17:18 JSTに上記の範囲を採用した。本体は既に「必要maskを満たした部分だけ描画し、不完全な部分の既読word/maskは保持する」動作なので、この判断のために新しいIRQや破損画素を加えない。CGXによる評価枠overflowと取得時間不足は分ける。取得不足OR/そのdot、partial面残像、CGX専用不足IRQ、odd blank破損は非対応とする。将来の実機確認待ちにはせず、物理実機比較は実施しない。ST既定0を維持する。採用範囲だけを既存#2134で独立回帰し、本体変更の必要がなければ文書と試験の変更で完了する。

#2134は上表のmask/complete-only、wide評価と取得不足の分離、既存IRQ許可/保持/ACK、同予算offset不変性、ST0の原本画像を独立値で確認できる。保留したhardwareの破損模様を新しいgoldenとして捏造しない。
