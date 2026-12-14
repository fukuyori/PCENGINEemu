# スプライト取得cacheと描画の分離設計

2026-12-14、タスク [P] #2082。開始10:15 JST、終了予定10:40 JST。比較対象`a8e9cac`。本体変更・ROM実行・実機測定なし。本書は[fetch調査](sprite-fetch.md)を具体的な状態と変更単位へ落とす設計であり、新たなハードウェア確定値を追加しない。

最初に評価と描画を分け、その後に取得時刻を変える。16dot部分を単位としたdescriptorと面word cacheを作れば、評価上限、取得完了、表示crop、透明色、priorityを別々に検証できる。pixel描画はVRAMを読まない純粋なdecodeにするが、その移行はVRAM-OPENの意味を変えるため、画像同値だけで完了としない。

## 根拠の境界

[メーカーHuC6270手引き](https://blockos.org/releases/pcengine/documentation/HuC6270%20-%20CMOS%20Video%20Display%20Controller%20Manual.pdf)のH7-4は個数とfetch不足を別のoverflow原因として記載し、H7-8はSM別アクセス、VBlankでの反映、4clock modeのodd blank注意を記載する。参照PDFのhash、ページ画像の確認、SM表の重複は[既調査](sprite-fetch.md)に記録済み。SM=01を2面とする符号は、一次表だけの確定値ではなく複数参照の選択である。

固定参照は[Mesen c1fe0112](https://github.com/SourMesen/Mesen2/blob/c1fe01129dcfbaf80d69e006a72189fd4283d7e8/Core/PCE/PceVdc.cpp)、[Mednafen c6168b2f](https://github.com/libretro-mirrors/mednafen-git/blob/c6168b2f491486ed4a1c237113c75792f14729db/src/hw_video/huc6270/vdc.cpp)、[MiSTer 4359da34](https://github.com/MiSTer-devel/TurboGrafx16_MiSTer/blob/4359da34a607d690cd8d87ed24ef74a907fabf79/rtl/huc6270.vhd)、[MAME 3872a4f5](https://github.com/mamedev/mame/blob/3872a4f5489730bd0b980707d23de3a882443b99/src/devices/video/huc6270.cpp)。MesenはSM別容量制限を持つが、その不足からORを発生させない。Mednafenの時間counterはSM非依存、MiSTerはcharacter位相を使用、MAMEは時間予算なし。この相違を混ぜて架空の合意にしない。コードは転載しない。

## データを分ける

| 状態 | 必要な内容 | 含めないもの |
| --- | --- | --- |
| 行の識別 | frame世代、対象の表示行、valid、捕捉SM、表示許可 | 単なる配列indexだけで前frameの行と共有しない |
| 評価結果 | SAT順の最大16部分、選択数、評価上限超過の診断 | 時間不足数、crop後の画素数 |
| 部分descriptor | SAT番号、画面X、画面側half番号、pattern row base、横反転、palette、BG priority、sprite0識別、2面pair | 生きたSATBへの参照、後から変わるR09参照 |
| 取得cache | 部分ごとの4word、取得済み面mask、必要面mask、完了部分数 | decode済み色に混ぜたpalette RAM値 |
| 取得進行 | 対象部分、面順index、残master/位相、窓ID、稼働状態、当edgeのbus使用 | IRQの許可bitを完了より前に固定しない |
| 出力 | indexed sprite行、priority/collision情報 | VRAM再読、SAT再評価、fetch clockの進行 |

最大16部分×4wordのcacheを、取得側と表示側の2組持つ案とする。メモリの節約より対象行の取り違え防止を優先する。部分ごとのmaskを持てば、2面modeと未取得面を区別できる。初期値0でmaskを代用しない。word値0は正当な取得結果である。

palette番号はdescriptorへ保存し、VCE色値は既存のpalette event処理で出力する。横反転やcropのためにVRAM読出し順を逆転させない。SATBを評価後に書き換えた場合の厳密な実機捕捉時刻は未確認なので、最初はdescriptor作成時snapshotという採用モデルを明示する。

## アドレスと画面順

現本体と同じpattern整列を先に行う。32dot幅ではpattern bit0、32以上の高さではbit1、64高さではbit2をクリアする。縦反転後の行を`r`、sprite幅を`w`、画面左からの部分番号を`h`とする。

- pattern側の部分は非反転なら`h`、横反転なら`w/16−1−h`。
- 部分の面0アドレスは`(aligned_pattern + 2×floor(r/16) + pattern_half)×64 + (r mod 16)`。
- 4面のアドレスは面0に0、16、32、48を加える。VRAM busでの16bit wrap・未搭載領域は既存`VR@`へ委ねる。
- 非反転の画面内pixel `x=0..15`はbit`15−x`、反転はbit`x`。descriptorの画面Xは`SAT_X−32+16×h`。

評価で残り1枠のwide spriteを選んだ場合、画面左のhalfを残し、反転時は右側patternを使う。画像cropはこの後で行い、画面外のdescriptorを取得前に捨てない。透明なpatternも選択・取得コストを消費する。背景に隠れるpriorityも取得省略の理由にしない。

SM01はraw pattern bit0が選ぶ面0/1または2/3を読み、結果を色bit0/1へ詰める。必要maskはそれぞれ0011または1100。非選択面をVRAMから読むとopen busが変わるので、4面取得後の色maskで代用しない。

## 状態機械と時刻の契約

```text
EMPTY → SELECTED → FETCHING → SEALED → DISPLAYED
           │            │
           └ reset ─────┴──────────→ EMPTY
```

`SELECTED`はdescriptorが固定された状態、`FETCHING`は明示的な窓と面予定に従ってcacheを埋める状態、`SEALED`は対象行の取得結果を固定した状態とする。窓終了で未完了でもSEALEDへ進め、不足診断を保持する。SEALEDは全部分完了を意味しない。表示行IDが一致しないcacheを描かず、前行・前frameの残りを暗黙に使わない。

timed経路は次の表示行の取得側を準備し、表示開始境界で一致する行を表示側へ渡す。最初の可視行はpre-visible期間で準備する必要がある。既存の行末renderに合わせて「現在行を行末に取得」すると途中VRAM書換の意味が変わる。どの境界で評価するか・fetch窓の開始終了は別のschedule入力とし、初期cache導入と同時に推測dotを固定しない。

unit用の明示的な整列schedule候補は次表。相対dotは0始まり、読出しは各dot末端。これはscalar比較用の採用モデルであり、任意の水平位相に対する実機の全端点を保証しない。

| SM | 必要な読出し順 | 部分の相対読出しdot | 完了コスト |
| --- | --- | --- | ---: |
| 00 | 面0→1→2→3 | 0,1,2,3 | 4dot |
| 01 | 選択pairの低面→高面 | 1,3 | 4dot |
| 10 | 面0→1→2→3 | 1,3,5,7 | 8dot |
| 11 | 面0→1→2→3 | 3,7,11,15 | 16dot |

MiSTerのSM11はcharacter counterの偶奇も面選択に使用するため、この整列表をoddな開始位相へそのまま拡張しない。窓開始時に毎回phase0へリセットするモデルも未確認である。schedulerにはphaseを渡せる形を残し、奇数blankの期待値は実機調査待ちとする。

各read edgeで既存の`VR@`を1回だけ呼び、返値を対象wordへ格納してmaskを更新する。最後の面を取得したedgeもbus使用を返す。直後に稼働状態が消えてもCPUへ同じedgeを再配分しない。面間の非read dotをCPUへ開放するか、fetch期間全体を予約するかは別の占有ポリシーであり、コスト表だけから決めない。

未取得面を0扱いにして表示するか、部分全体を表示しないか、旧cacheを残すかは実機未確認。最初の時間モデルでは完全取得部分のみ表示する参照選択が可能だが、部分maskと診断は残す。不足ORはメーカー記述にある一方、位相とpartial面の扱いが未確定なので、既存評価overflowへ無条件ORする変更は別タスクとする。

## CPU/DMA・batchとの接続

共有bus進行関数は、各edgeについて所有者と実際のread/writeを返せる形にする。CPU待ちがない経路、初期delayをまとめるprefix、pending消滅後のsuffixのすべてでsprite取得を進める。現在のDMAだけを呼ぶfastpassへcacheを接続しないままにするとchunk不変性が破れる。

spriteとCPU、背景、SATB/VRAM DMAが競合した際の優先順は、horizontal窓・BURST・有効表示許可を含む明示表で別途決める。CPUのHSYNC禁止8dotをsprite予算へ二重適用しない。BSYはCPU pending由来のままにし、sprite取得をBSYへ加えない。status/選択/VCEアクセスはCPU queueの追加待ち対象へ広げない。

event batchingの期限には、取得開始/終了、次read edge、行cache交換を加える必要がある。初回実装ではsprite取得が予定または稼働している場合にbatch無効としてもよい。ただし無効化だけでno-pending bus経路の進行漏れは解決しない。RESETで両cacheと進行を消し、public step/DEVICE-TICK returnではscalarと同じ取得状態を観測できることを確認する。

## 最小変更と検証の切り出し

1. **純decodeとdescriptorの導入。** 4wordから16色indexを得る関数を作り、全高さ・幅・反転・pairを独立値で確認。最初は本番rendererを切り替えず、旧sprite関数との静的比較で形を確かめる。
2. **静的snapshotの比較経路。** 明示的に全descriptorを取得してから描画する実験経路を用意し、評価16枠・crop・priority・collisionの画像を比較する。この段階は読出し回数/VRAM-OPENが旧rendererと異なるため、時刻精度の改善とは呼ばない。raw DRAW-LINEは明示snapshotの静的APIとして維持できる。
3. **明示窓のclocked unit。** 整列scheduleとVRAM readログを入力し、cache・mask・open bus・途中write・chunk不変性を確認。水平レジスタから窓を導く変更はまだ含めない。
4. **timed描画・busへ接続。** 行ID付き交換、最初/最後の表示行、no-pending/prefix/suffix、CPU競合、batch期限をまとめて回帰。窓の参照選択を文書化し、通常設定の自作ROMと比較する。
5. **不足/odd blank。** 実機観測を集めてからpartial出力、CGX、OR位相を別変更にする。既存の16枠評価IRQを同時に変更しない。

## 独立期待値を作れる範囲

| 試験 | 独立した期待値 |
| --- | --- |
| decode | 面wordを1bitずつ立て、全16pixelの色を手計算。面0..3の単独色1/2/4/8、SM01はpair選択にかかわらず1/2 |
| 評価/反転 | SATの0/1/15/16/17部分とwide境界。画面half順、pattern half順、縦rowを別表にして比較 |
| 読出し順 | 面ごとに異なるwordを置き、整列scheduleのedge直前/一致/直後でmaskとreadログを比較。crop外でも同じread列 |
| 途中write | read前のwriteは新値、read後のwriteはcacheを変更しない。部分の各面を違う時刻に変更し、最終VRAM値からの再decodeを禁止 |
| open bus | 最後に実際に読んだword、未搭載領域による既存VR@の返値を追跡。SM01非選択面や描画だけでは値が変わらない |
| chunk | 1master反復と任意分割、窓端点、行境界、/2,/3,/4でcache・mask・busログを照合。read edge数と所有者も一致 |
| 表示 | 十分な窓で旧画像と一致。cache封印後にVRAM/SATを変更しても対象行のdescriptor/wordは変わらず、VCE palette eventは反映 |
| 無効化 | reset後に旧行を出さない。frame/行ID不一致を検出。CPU要求の有無でfetch完了数が変わらない |

ROMでは各16dot部分を別の識別色・形にし、SAT評価上限と短blank不足を別runにする。SM/VCE分周/水平設定の全値を記録し、MWR反映後のframeを測る。取得直前/直後のCPU writeは追加waitで時刻がずれるので、命令開始時刻だけで判定せず、実際のVRAM write edgeを記録する。実機ではそのedgeを直接観測できない場合、結果画像とbusy測定からの制約として扱う。

整列scheduleとsnapshot意味は独立unitの期待値を作れる。一方、odd blankの破損pattern、任意水平設定のfetch窓、partial面の残存、競合優先順位、fetch不足ORのdotは現資料で確定していない。固定scalar比較は同じ採用scheduleを異なるchunkで進めた一致を示すもので、未知のschedule自体の実機正しさを証明しない。

## 静的double cacheの実装結果

#2116/#2117でsprite-cache.fsを追加。2bankのheader/descriptor/4word/取得maskとsealed状態を分け、SC-CAPTURE/READ-PLANE/READ/SEAL/MATCH?/SWAP/DRAWを明示APIとした。SC-DRAWはSP-LINEと既存評価count/IRQ観測だけを生成し、既存標準rendererは変更しない。cache描画はVRAMを再読せず、palette値を保存しないため描画時点の色履歴を使える。RESETでdescriptor世代と両bankを無効にする。

root reviewで空行count0のDOを?DOへ修正。独立通常1416871checks、隔離VRAMtrace1416883checksが成功。旧SP/画像/status/IRQ/count、全size/flip/pair/crop、封印後write、paletteevent、bank識別、empty/partial/word0/RESETを検証。crop外の必要4面はcacheで4000/4010/4020/4030を1回ずつ読むのに対し旧描画は0read、SM01 pair1は4020/4030の2read、cache描画は0read。この差を明示し、取得時刻改善や標準描画変更とは扱わない。
