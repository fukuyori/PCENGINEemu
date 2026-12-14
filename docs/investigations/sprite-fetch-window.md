# 水平設定から与えるsprite取得窓の候補

2026-12-14、#2123。開始14:39 JST、終了予定15:00 JST。current側は読取り時`5faaf57`の`HORIZONTAL-START`、1365master行、CPU背景枠と、明示窓unitの契約を比較した。本体変更・性能測定・実機比較なし。[取得調査](sprite-fetch.md)、[cache設計](sprite-fetch-cache.md)、[descriptor契約](sprite-descriptor.md)を前提とする。#2125の採否へ渡すモデル選択案であり、新しい測定義務は追加しない。

## 一次資料で決まる部分

[HuC6270手引き](https://blockos.org/releases/pcengine/documentation/HuC6270%20-%20CMOS%20Video%20Display%20Controller%20Manual.pdf)のPDF12/H7-9はHSW/HDS、PDF13/H7-10はHDW/HDEをcharacter cycleで指定し、各N−1符号化と期間開始での反映を説明する。HSW=HDS=HDE=0は無効指定である。PDF11/H7-8はspriteのSM別アクセスとodd blank注意、PDF7/H7-4は水平blank内fetch不足のOR原因を記載する。

保存PDFは1,497,291bytes、SHA-256 `2bb87866b403632bf1ba1a6801ba82ba6f4a13f15e46835500e368e8da5ac6ab`。資料は外部VCE同期との全位相、現在unitの各面read端点、奇数blankの破損画素までは決めない。下の式をメーカーによる唯一の式とはしない。

## 固定参照と取得hash

各URLのraw内容をGit対象外`build/video-research/window-*.txt`へ取得した。コードは転載しない。

| 固定参照 | SHA-256 | 今回の用途 |
| --- | --- | --- |
| [Mesen c1fe0112 PceVdc.cpp](https://github.com/SourMesen/Mesen2/blob/c1fe01129dcfbaf80d69e006a72189fd4283d7e8/Core/PCE/PceVdc.cpp) | `6eac0af99e353cd26c7895efb03e84e6022989cb322f9d9223d45cec71cac086` | display終了から次BG開始までの循環予算、SM別容量、pre-visible評価 |
| [MiSTer 4359da34 huc6270.vhd](https://github.com/MiSTer-devel/TurboGrafx16_MiSTer/blob/4359da34a607d690cd8d87ed24ef74a907fabf79/rtl/huc6270.vhd) | `1f0e25e3be8a7eccb5e45378538e61261f6109a30ff7dac8b2da31afee4987cb` | character/dotによるfetch開始終了、7MHz補正、line境界の端数 |
| [Mednafen c6168b2f vdc.cpp](https://github.com/libretro-mirrors/mednafen-git/blob/c6168b2f491486ed4a1c237113c75792f14729db/src/hw_video/huc6270/vdc.cpp) | `b4cc84c02b7c566e113c86daa9fb7a1c9c02bf34bd5260dadbc28e2ec5cf6f69` | HDS/HDE/HSW phaseと外部syncの相違、fetch counterの制限 |
| [MAME 3872a4f5 huc6270.cpp](https://github.com/mamedev/mame/blob/3872a4f5489730bd0b980707d23de3a882443b99/src/devices/video/huc6270.cpp) | `fe98433f4058ef3e2984eb26bd06ec0dd079fe1f2dcaecb10d486efa3e913bde` | sprite評価の補助比較。時間不足予算の正解にはしない |

Mesenは通常HDW終了でsprite取得開始を記録し、次BG開始までを行境界で折り返して予算化する。BG開始はdisplay開始16dot前、終端はdisplay終端に対応する。外部syncがHDWを打ち切る場合には別の約36dot開始があり、ソース自身が近似としている。外部sync直後のHSWは/3で32dot、他で24dotとなり、全条件でHSWレジスタから単純計算した値ではない。

MiSTerは`HDISP_END_POS`のdot7でfetchを開始し、`HDS_END_POS−2`のdot7で停止する。HSW/HDS/HDWの位置式に7MHzの1character補正が入る。HSYNCの部分characterとSM11のcharacter偶奇も扱うため、単に1行の空きdot数だけでは端点まで一致しない。

Mednafenは内部phaseと外部syncを分け、HDS開始で残るsprite counterを診断する。一方、counterはSMにかかわらず4×部分数で、既に取得したpatternを時間不足で切り捨てる正解ではない。MAMEも即時選択/取得であり、これらをSM別窓の多数決へ含めない。従って4参照で全端点が一致するという結論にはならない。

## current互換の窓候補A

単位はすべてmaster clockとし、`d`は固定VCE分周2/3/4、`L=1365`、`hsw=HSR&31`、`hds=(HSR>>8)&127`、`hdw=HDR&127`とする。

```text
W = 8 × (hdw + 1)                  # 表示dot幅（crop上限で丸めない）
H = 8 × d × (hsw + hds + 2)        # current HORIZONTAL-START
B = H − 16 × d                    # 次行BG fetchの開始
F = H + W × d                     # 前行display終了/fetch開始
start = F
end = L + B                       # 次行までunwrap
budget = end − start = L − d × (W + 16)
```

前行の開始をoperation clock0とし、SFへ`(F,L+B]`を渡す。SFの最初のreadはstartそのものではなくSMごとの最初の整列edgeである。SFはline境界を知らないため、callerが前行/次行の進行を同じoperation clockへ連結する。別案としてoperation原点をFへ移して`(0,budget]`にしても予算は同じだが、read絶対時刻へFを戻す責任はcallerにある。

適用候補は、固定設定・固定分周で、0<=B<F<L、Wが現在の出力上限512dot以内、V表示区間がframe内に収まる通常例に限定する。外部syncでdisplayが打ち切られる設定や、同一外部行で内部displayが再開する設定へこの式を拡張しない。各期間のlive更新やHDEを含む完全な内部counter実装でもない。

HDEはメーカーが規定する期間値だが、この限定式には明示的に現れない。次の外部行までの余りを窓として用いる参照選択のためであり、HDEが実機で無意味という主張ではない。HDE変更だけでこの予算式が正しいと判定しない。

## 通常設定と短窓の数値

下表はすべてHSR=`0202`、HDE=0。容量欄は選択16部分を前提に、完全取得可能数を`min(16,floor(budget/(cost×d)))`で計算した整列モデルである。costはSM00/01/10/11で4/4/8/16dot。取得途中の面maskはSFが保存し、容量未満をただちにIRQへ変換しない。

| d | HDR | W(dot) | H | F | B | SF end=L+B | budget(master) | SM00/01/10/11の完全部分数 |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 4 | 001F | 256 | 192 | 1216 | 128 | 1493 | 277 | 16/16/8/4 |
| 3 | 001F | 256 | 144 | 912 | 96 | 1461 | 549 | 16/16/16/11 |
| 2 | 001F | 256 | 96 | 608 | 64 | 1429 | 821 | 16/16/16/16 |
| 4 | 0021 | 272 | 192 | 1280 | 128 | 1493 | 213 | 13/13/6/3 |
| 4 | 0023 | 288 | 192 | 1344 | 128 | 1493 | 149 | 9/9/4/2 |
| 2 | 003F | 512 | 96 | 1120 | 64 | 1429 | 309 | 16/16/16/9 |

「通常設定なら必ず16個」はSMに依存する。/4・256dotは4dot modeで16個を収めるが、16dot modeでは4個に限られる。この差を評価16枠のORと混ぜない。十分な窓の評価試験は/2・256dot、または/4・256dotのSM00/01等を使える。短窓試験は選択数を16以下に保ち、/4・272dotのSM00等で評価上限とは別の容量差を作れる。

## 7MHz・HSYNC・CPU枠との対応

HSR0202の/4,/2では、currentのH=48dotはMesen外部sync後24dot HSW+24dot HDSに対応する。/3ではMesen/MiSTerの補正を含むHは56dot相当となり、currentの48dotから8dot=24masterずれる候補がある。両端を同じ量ずらす限り通常のbudgetは変わらないが、途中VRAM書込とread絶対時刻の結果は変わる。

候補Bとして/3にH/B/Fを24masterずらす参照モデルも選択できる。しかし現SCROLL/CPU BG枠のHORIZONTAL-STARTと異なる原点を導入するため、初回採用ではAのcurrent互換を推奨する。Bを同時に導入して画像や待ち時間が変わる理由を曖昧にしない。HSWが2以外の値でも、Mesenの外部sync後固定24/32dotをそのまま一般式へ読み替えない。

current CPU背景領域は`[max(H−16d,0), min(B+(W+16)d,L))`でVM別枠を扱う。通常例では`[B,F)`となり、その補区間からsprite窓候補を得る。CPU service endpointはphase>=Lを次行HSYNCへ誤配分せず、HSYNC先頭8dotを禁止する。これらはCPU/DMAの既存採用ルールである。

**sprite予算からHSYNC8dotをさらに引かない。** 例えば/4・256dotの277masterから32masterを引くと4dot modeが15部分へ減り、16部分を収める通常モデルと整合しなくなる。SFの窓とCPUサービス許可区間は別の条件として残す。bus優先やCPU枠をこの資料調査だけで変更しない。

### 行を跨ぐread anchorと共有CPU grid

予算式とread edgeのanchorも別に選ぶ必要がある。L=1365は/4と/2で割り切れない。HSR0202・/4のSFをF=1216から連続4masterで進めると、次行のreadはphase=3 mod4になる。current CPUは毎行phase=0 mod4をedgeとする。/2でも次行は1 mod2へずれる。/3はLが割り切れるため、この種類のずれはない。従ってSF-LAST-OWNEDとCPU endpointが同じmasterだった場合だけCPUを止める方式では、共有dotの所有を正しく表せない。

固定[MiSTer VCE huc6260.vhd](https://github.com/MiSTer-devel/TurboGrafx16_MiSTer/blob/4359da34a607d690cd8d87ed24ef74a907fabf79/rtl/huc6260.vhd)のclock生成は、`H_CNT=LINE_CLOCKS−1`でCLKEN counterを0へ戻し、enableを立てる。VDCもHSYNCでDOT/TILE counterを戻し、部分characterのDOTS_REMAINを保持する。これは全frameを単純な連続master/divで数える構造ではない。VCEは2730の内部clock単位を使うため、current1365masterのphaseへソース数値をそのままコピーしない。

このVCEソースの取得SHA-256は`8f2d937798808f3be40c85d1de4292b3f5013c7138672abd9a997ec732d8a9a0`（固定revisionは上表MiSTerと同じ）。

Mesenも行末にHClockを0へ戻し、CPU許可は行内HClock/divを使う。一方、spriteの容量/占有は行を跨ぐelapsed/divで計算し、面wordはLoadSpriteTilesでまとめて取得する。個別readを連続gridに実行する現SF unitの証明にはならない。両参照とも、current CPU gridとSFのexact-master ownershipを同一視する根拠にはできない。

現CPUスケジュールを変えない接続候補は次のように分けられる。

| 候補 | 取得時刻とCPU仲裁 | 採用上の意味 |
| --- | --- | --- |
| C: SF edgeを保持し共有dotへ帰属 | SFの面read/cache更新は現unitの連続edgeを維持。read時刻tを、その行のCPU dot区間(g−d,g]へ対応させ、次のendpoint gでCPUを使わせない | 窓budget/完全部分数を維持する明示モデル。単なる同master比較より広い所有状態が必要で、物理的な単一clock波形の確定ではない |
| D: fetch予約区間でCPUを止める | 選択部分数×SM costの予約区間と重なるCPU dotを停止し、cacheの面read時刻はSFへ委ねる | Mesen型の期間占有に近い保守的モデル。面間の空きclockをCPUへ開放しない。容量を減らす必要はない |
| E: lineごとにread gridを再整列 | 面/部分の進行状態を保持したまま次行dotへread予定を再anchor | 現SF unitの固定連続edge契約を変更する別選択。容量/partialmaskの端点も変わり得るので、窓予算だけの採用と混ぜない |

Cでは次行の正のphaseについて`g=L+ceil((t−L)/d)×d`のようにCPU endpointへ帰属させる。readがちょうどCPU edgeならそのedge自身を所有する。前行末と次行初頭の区間はlineごとに区切り、CPUが禁止される端点へ無理にserviceを追加しない。予約は最終read後も帰属endpointまで保持し、短いADVANCE呼出しを跨いで持ち越す。呼出しのLAST_READSやLAST_OWNEDだけでは、その持越しを表せない。

初回窓判断はAを選び、CPUへ接続する際にはCまたはDを別の明示仲裁契約として選ぶ案を推奨する。scalar CPUのphase式を変えること、8dotを追加で窓から削ること、位相差を無視してexact-master所有だけ使うことは、この選択には含めない。これは#2123/#2125の既存接続判断の具体化であり、新しい確認taskを要求しない。

## pre-visible・最初/最後の行

対象表示行yのdescriptorは、前行の評価結果を取得してyで使うという行ID契約にする。SF窓の前行が可視かどうかと、対象行が可視かどうかを分ける。

- y=0はpre-visible行の後半Fから最初の可視行Bまでで準備する。currentのVISIBLE-START直前の行を使い、descriptorのlineは−1ではなく対象0を指定する。
- 中間yは前の表示行からyへunwrapし、対象frame/line/generationを一致させる。
- 最終y=HEIGHT−1も直前行から同じ窓を使う。最後の表示行の後半で作った次行HEIGHTを、可視最終行へ取り違えない。
- BURST/表示許可OFF、RESET、frame世代、SM捕捉はdescriptor/headerの既存契約に従う。VBlankでのMWR反映をこの窓式が再定義しない。

Mesenはvisibleに加えてpre-visible評価を明示し、MiSTerもVDISP境界とfetch条件を分ける。この大枠を採用できるが、現在VIDEO-LINEの行末処理と同じ瞬間に全取得したことにしてはいけない。取得時刻とtimed描画の接続は既登録の後続工程で扱う。

## #2125への選択案

初回は候補Aを明示的な通常設定モデルとして採用し、SMコスト/完全部分/partialmaskをSF unitへ委譲する。snapshotによる完全取得部分のみの出力は別判断として記録し、窓採用と不足OR位相の変更を一括にしない。HSYNC禁止の追加減算と、/3絶対原点の補正は初回に混ぜない。

短窓は上表の固定値で容量差を再現できる。#2124のROMは現標準rendererの16枠評価と画像を観測する段階と、窓接続後に取得不足が変わる段階を区別する。現rendererに不足画像がないことをROM不良とも実機合格とも判定しない。

極端なHSR/HDR、外部同期打切り、内部再表示、odd blankの面残存と不足ORの正確な時刻は、この限定モデルの対象外として記録する。既登録工程の採否境界を明確にするもので、新しい未確認taskや実機比較義務は作らない。

## #2125支援: 同時sprite/DMA/CPUの優先

同じ固定ソースでcall順とguardも追跡した。SFを最優先にすると接続しやすいという実装上の理由を、参照合意の根拠にはしない。

| 固定参照 | 具体的な順序と条件 | spriteとの同時使用を決める範囲 |
| --- | --- | --- |
| Mesen | `Exec`はSAT runningならSAT処理、else VRAM DMA、その後Draw/CPU pending処理。両DMAは`IsDmaAllowed`で表示中を抑止しHSW先頭を除外。CPU処理はfetch予約期間やDMAを見て待つ | sprite面wordはLoadSpriteTilesでまとめて読むため、同一bus edgeにおけるSF対DMA優先の直接証拠ではない。通常VDWのDMA禁止とBURSTのsprite無しで重なりを減らす構造 |
| Mednafen | chunkでsprite counterを減算した後、SAT counter>0ならRunSATDMA、else DMA runningならRunDMA。CPU pending条件はSATなし・DMAなし・mystery phaseなし | sprite counter条件はCPU判定でcomment out。sprite面とSAT内容に即時copyがあり、同一read edge仲裁の正解にはできない |
| MiSTer | SLOT selectorは初頭部分NOP、SAT DMA、VRAM DMA、BG fetch、sprite fetch、通常CPUの順にelsif。CPU slotのRAM muxもSAT DMA→VRAM DMA→CPU | 同時activeならDMA側を明示優先。spriteのSG slotが選ばれなければ当該面読出しは行われない。部分完了はSG1/SG3など実slotで進む一方dot counterは進むので、単純な全read予定の後送りとも同一ではない |

MiSTerのVRAM DMAはBURSTまたはVDISP外で開始し、非BURSTのVDISP突入で解除する。SAT DMAはVDISP終了検出で開始する。従って通常状態ではsprite/DMAの期間が分離されることが多いが、pre-visibleの長いSAT転送や極端な期間設定まで重ならないと保証しない。currentにもpre-visible候補窓中のDMAや、窓途中の新LENR要求があり得る。

初版の選択肢としては、**A窓/D予約区間をDMA非競合の行だけへ適用し、競合があれば既存標準行へfallbackする限定接続**が、現在のSF固定予定edge契約を維持しやすい。開始時だけでなく窓中のDMA開始も検出し、その対象行で新cacheを使わない。片側で既に発生したSF read/open busを巻き戻せるとはしないため、接続範囲とfallback時のbus副作用も明示する必要がある。

DMA優先そのものを導入するなら、SFへ「calendarは進むがbusを取れないedge」の扱いを与える判断が必要になる。SF-ADVANCEを呼ばず時計を止めるだけでは、水平窓も後ろへ延びてしまう。逆に通常SF-ADVANCEを呼んでから競合readを無かったことにすると、VRAM-OPENと途中VRAM書込順を取り消せない。skip/defer/partial出力のどれを採るかを既存#2125の範囲で決める。

よって、同時active時にSF>既存SAT>VRAM DMA>CPUという順序が資料で一致したとはいえない。競合を含む一律SF優先を採る場合は独自の参照選択となり、MiSTer順序との差を残す。今回の判断支援はこの差と限定案の記録までとし、新しい実機義務・確認taskは追加しない。
