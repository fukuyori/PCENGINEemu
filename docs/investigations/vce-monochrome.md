# VCE白黒出力の定義と制御履歴

2026-12-14、タスク [P] #2201。開始11:48 JST、終了予定12:05 JST。後続実装は対象出力と参照式の選定後に行う。本書だけを追加し、本体変更・重い試験・実機測定は行っていない。ROADMAPの全512色、制御bit、midline反映、event上限を調査した。

**bit7をPC上の白黒表示へ反映する互換性モデルは定義できるが、メーカー資料から唯一の8bit RGB灰色式は確定できない。** 実機RGB端子、compositeのcolor burst抑止、エミュレーターのRGB画面を区別する。通常色の0〜255を維持する候補を以下に提示し、採用は別判断とする。

## 一次資料と観測資料

[HuC6260 CMOS Video Color Encoder Manual](https://blockos.org/releases/pcengine/documentation/HuC6260%20-%20CMOS%20Video%20Color%20Encoder%20Manual.pdf)を取得。7ページ、315,186 bytes、SHA-256 `c6f0d83a75898f3c1513ee5c152e9ce82bac689978e338974a59b9c4db39bd92`。Git対象外の`build/video-research/vce-manual.pdf`とOCRを保存し、PDF4/H6-2のレジスタ表は画像でも確認した。PDF5/H6-3はDCCの値00と01の分周を説明するが、bit7白黒、bit2の行数、10/11の詳細を本文で定義していない。レジスタ図のDCC欄を現行機の全bit機能の証拠としない。

一次資料で512×9bit palette、G/R/B各3bit、RGBと色差信号の別出力は確認できる。一方、現行機の白黒制御の厳密な反映dotやRGB変換係数は確認できない。[FurrtekのHuC6260解析](https://www.furrtek.org/?a=pceyuv)は、RGBの3bit DACとYUV用ROM/5bit DACという別経路を報告する実物解析である。PC上で通常RGBから灰色を計算する式を、このYUV ROMの実測値そのものとは呼ばない。

## 固定参照の相違

コードは読取りだけで転載しない。各URLは固定revisionを指す。

| 参照 | 白黒と制御の扱い | 制限 |
| --- | --- | --- |
| [Mesen2 PceVce.cpp c1fe0112](https://github.com/SourMesen/Mesen2/blob/c1fe01129dcfbaf80d69e006a72189fd4283d7e8/Core/PCE/PceVce.cpp)、[PceDefaultVideoFilter.h 同版](https://github.com/SourMesen/Mesen2/blob/c1fe01129dcfbaf80d69e006a72189fd4283d7e8/Core/PCE/PceDefaultVideoFilter.h) | CR bit7をGrayscaleへ格納。filterは設定paletteの8bit RGBから0.299R+0.587G+0.114Bを計算し、clamp後に整数化。bit0..1は/4,/3,/2,/2、bit2は262/263行 | custom palette・色調整で出力が変わる。メーカーの固定512色YUV表ではない |
| [Mednafen vce.cpp c6168b2f](https://github.com/libretro-mirrors/mednafen-git/blob/c6168b2f491486ed4a1c237113c75792f14729db/src/pce/vce.cpp) | default RGB成分は3bit値×36。灰色は0.300R+0.589G+0.111Bを四捨五入。custom白黒paletteも許容。CPU書込前にSyncしbit7変更で色cache更新 | default白は252、Mesen式と係数・丸めが異なる。cache全更新をこの本体のpalette eventへそのまま移植しない |
| [MAME huc6260.cpp 3872a4f5](https://github.com/mamedev/mame/blob/3872a4f5489730bd0b980707d23de3a882443b99/src/devices/video/huc6260.cpp) | bit7で灰色palette bank。Y=((66R+129G+25B+128)>>8)+16 | limited-range寄りで黒16/白235。現通常RGBの黒0/白255を変えるため、そのままの採用候補にはしない。pal3bit展開の差にも注意 |
| [MiSTer huc6260.vhd 4359da34](https://github.com/MiSTer-devel/TurboGrafx16_MiSTer/blob/4359da34a607d690cd8d87ed24ef74a907fabf79/rtl/huc6260.vhd) | CR bit7をBW端子へ出す。VCE moduleのR/G/Bはpaletteの3bit値を出す | module内にRGB灰色変換式はない。下流のBW/composite処理を見ずに、RGB画面の灰色式の合意へ数えない |

Mesenの[VDC描画 c1fe0112](https://github.com/SourMesen/Mesen2/blob/c1fe01129dcfbaf80d69e006a72189fd4283d7e8/Core/PCE/PceVdc.cpp)は描画区間で白黒bitを出力色へ付加し、MednafenはCPU書込前まで同期する。この構造は制御履歴をpixel側へ反映する参照根拠になるが、両者の粒度や実機内部遅延まで一致すると断定しない。

## 512色に対する採用候補

候補Aは**PC画面のRGB出力へbit7の効果を表す互換性モデル**とする。composite波形、color burst、実機RGB端子の再現を対象としない。入力`c=0..511`について全512値を同じ式で定義する。

```text
r3 = (c >> 3) & 7; g3 = (c >> 6) & 7; b3 = c & 7
R = floor(255*r3/7); G = floor(255*g3/7); B = floor(255*b3/7)
normal = (R<<16) | (G<<8) | B
Y = floor((299*R + 587*G + 114*B)/1000)
mono = (Y<<16) | (Y<<8) | Y
output = bit7 ? mono : normal
```

通常色は現本体の展開を維持する。灰色はMesen型の係数を有理整数式に固定する参照選択であり、浮動小数点の端数までMesenと全512色bit一致を保証したという主張ではない。丸めは切捨て、gamma補正なし。黒0、白255、赤のみ最大76、緑のみ最大149、青のみ最大29、黄225、cyan178、magenta105を独立値にできる。同じ入力から白黒を計算し、既に白黒化したRGBへ再適用しない。

候補Bは実機RGB端子に近い意味で色を維持し、BWを出力metadataだけにする方針。この本体は現在composite出力を持たないため、ユーザーの期待する白黒画面を提供するならAを明示採用するのが実用的。ただしハードウェア唯一式とは呼ばない。MAMEの16..235やMednafenの最大252へ通常色を揃える変更は今回に含めない。

## 制御bitとmidline契約の候補

| bit | 後続実装での扱い | 確度 |
| --- | --- | --- |
| 7 | PC画面の白黒選択。書込時点のphaseを履歴へ記録 | 機能は固定参照一致、RGB灰色式とdotは参照選択 |
| 2 | 既存262/263行の挙動を維持 | 固定参照に基づく既存モデル |
| 1..0 | 既存/4,/3,/2,/2を維持 | 00/01は一次記載、他は固定参照に基づく既存モデル |
| 6..3 | 白黒やpaletteに影響させない | 今回機能未確認。格納/readの既存挙動は変更しない |

既存MACHINE-IO!はSYNC後にVCE!、その後に固定VIDEO-WAITを実行する。白黒eventはVCE!が実際に呼ばれた`VIDEO-PHASE`で記録し、後置waitの終点へ移さない。同phaseのpalette/eventは書込順に処理する。出力sample位置がevent phase以上なら新modeを使用するという既存paletteの`<=`規則を共用する。書込phase直前のpixelへ遡らせず、行末以後は次行初期modeへ引き継ぐ。この端点は本体の決定的モデルであり、実機のpipeline遅延の確認値ではない。

bit7だけ変更した場合、dot分周・行数・palette RAM・CSELECTを変えない。bit7と他bitを同時に変更した場合は元の制御副作用を維持し、bit7履歴だけ追加する。midline分周変更のpixel座標精度は白黒機能だけで解決せず、既存の表示モデルの限界として分ける。

## palette eventを512倍消費しない設計

現本体は`COLORS`に9bit生値、`RGB`に通常色、`LINE-RGB`に行初期色を保存し、phase/index/RGBの履歴を最大1024件保持する。bit7変更を512回のCOLOR!で表すと、2回の切替えだけで上限を使い切り、palette RAMの履歴まで変えてしまう。

推奨は1回の有効なbit7変更を1件のcontrol eventにすること。palette eventと同じ順序列へ型または予約indexを追加し、行初期白黒modeと再生中modeを分ける。paletteイベントのpayloadとLINE-RGBは通常RGBのまま保持し、pixelの出力段でその時点のmodeを選ぶ。mode変更後のpalette書込も、通常RGBを保存するため、白黒解除で失われない。

通常色・eventなしの既存fastpathを維持する。白黒行だけ変換する、または通常/灰色lookupを用意する等は後続の性能比較で選ぶ。control変更のたびに512件を履歴へ追加しない。同じbit7値の再書込みはmode eventを増やさず、他制御bitの既存処理は省略しない。上限に本当に達した場合の既存THROWは維持し、historyを無断に捨てない。

## 後続の独立検証条件

- 全512入力で通常RGB・白黒・通常への復帰を別の整数oracleと比較。黒白、原色、色RAM上位bit、アドレス511→0を含める。
- 同じ行で通常→白黒→通常、palette書込→mode変更と逆順、同phaseの複数event、最初/最後のpixelの直前・一致・直後を比較する。期待値はevent時刻表から計算する。
- paletteを変更せずmodeを2回切り替えても1024eventを消費しないことを確認。既存palette履歴と混在し、mode復帰後も正しい色が残ることを確認する。
- bit7のみ変更時の分周・MASTER・行数・palette RAM・CSELECT不変を確認。bit0..2同時変更は既存副作用と区別して回帰する。
- raw DRAW-LINEは現制御の静的出力、timed描画は行初期modeと履歴を使う。RESET、行跨ぎ、frame跨ぎ、scalar/batch chunkで同じ結果になることを確認する。

今回の完了は仕様の確度、固定参照差、全512色の候補式、midlineと履歴の採用候補を記録したこと。実機RGB/compositeの白黒実測、YUV ROMを用いた色再現、厳密な制御pipeline位相は未確認として残す。#2202はrootが対象出力と式を選んだ後に開始する。

## 初期版での採用判断

2026-12-14、rootは候補Aを採用する。対象はPC上のRGB画面、式は上記の299/587/114整数係数・切捨てとし、通常色の展開と黒0/白255を維持する。制御履歴は1変更1event、既存phase端点を使う決定的モデルとする。ハードウェア唯一の灰色式・composite・厳密なpipeline位相を保証しない。実装と独立検証は登録済み#2202/#2203、回帰判定は#2204で行い、本調査の完了を本体対応済みとは扱わない。

## 実装・回帰の完了

13:40〜13:45 JSTに#2202/#2203/#2204を実施。予約index512のcontrol eventを使い、1回の有効なbit7変更を1件として同phase書込順と既存<=端点を保持した。LINE-MONOは行初期、SCAN-MONOは再生中mode。RGB/LINE-RGBは通常色のまま保存し、通常色・event無しのpixel loopを維持した。

独立試験14,251 checks（全512色、通常/白黒/復帰、切替端点、同phasepalette順、bit7副作用、raw/timed、行/frame、RESET、履歴上限）成功。全make testはForth987884、host音声868、PCM14793frames、全ROM/96render/94integrationで失敗0。96renderの1879648bytesとVRAM readtraceは固定goldenと変更前に一致。

旧AUTOと新AUTOの通常build60frame各3回、順序交互測定では、通常中央値3.066314→3.086079秒（19.57→19.44fps、時間約0.64%増、実行範囲は重なる）、6音1.614272→1.575244秒（37.17→38.09fps）。通常旧の生値3.072202/3.066314/3.064474、新3.046056/3.086079/3.124977秒。6音旧1.614272/1.579055/1.631446、新1.571941/1.575244/1.612374秒。全終了CPU/master/sample/frame状態が一致しstack0。速度改善の変更とは扱わず、通常色経路保持を確認した。結果と固定source hashはbuild/mono-core-comparison.json。

```sh
python3 tools/compare_core.py --baseline /path/to/7a5bc78-checkout --baseline-mode auto --frames 60 --runs 3
```

実機比較はユーザー指定により実施しない。PC RGBの参照モデルとして対応する。
