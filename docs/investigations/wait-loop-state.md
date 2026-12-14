# BRA selfとVDC pollのCPU状態遷移

2026-12-14、契約の固定sourceは `081f4ae5eab91c4723f08cba858d837acb776099` のcpu / opcodes / system / frame / video。git showで読取り、コード変更・重い実験・実機比較は行っていない。[採用基準](performance-rules.md)と[oracle](performance-oracle.md)を使う。以前の[計測](performance-baseline.md)の命令率は候補選定の根拠で、今回基準の速度や安全に省ける割合へ読み替えない。

初版の実装対象候補はROM上の安定した`BRA -2`だけ。VDC pollは後続工程用の状態契約として定義し、PongのRAM flag待機＋randNumは対象外にする。

## 共通の入口と観測点

以下のCは最初の命令前のCYCLES、pは16bitの命令先頭PC、dはFASTが非0なら3、0なら12。FASTの値自体を0 / 1へ正規化しない。通常MACHINE-STEP-BODYは各命令前にSTEP-START=CYCLES、STEP-DIVISOR=d、CLOCKED-CYCLES=0、CPU-ACTIVE=trueを設定し、IRQ-VECTORを確認してからSTEPする。

STEPはopcodeをfetchしてTIMESを加え、TRANSFERへPのFT bitを保存してPからFTを消す。その後opcode handlerを実行する。命令後にCPU-ACTIVEを0へ戻し、未反映cyclesをDEVICEへ渡す。したがって同じPCへ戻る命令でも、OPCODE / TRANSFER / STEP-START等は不変とは限らない。

bulkの入口はcanonicalな周辺状態、未処理pending=0、IRQ-VECTOR=0であること。既に受理すべきtimer / VDC IRQがある場合は旧経路へ渡す。FIやIRQ maskで抑制される既存IRQは、少なくとも旧IRQ-VECTORと同じ判定を使う。IRQ確認をframeごとへ減らさない。

固定版はFIが0の場合にtimer（mask値`$04`）を先に、次にVDC（mask値`$02`）を確認し、vectorはそれぞれ`$FFFA` / `$FFF8`。受理時はSTEPを呼ばずINTERRUPTへ入るため、OPCODEとTRANSFERを新opcode用に書き換えない。戻りPCをpushし、stack上のPはFB clear、CPUのPはFD / FT clearかつFI set。通常のRAM stack / ROM vectorなら8cycles、SPは3減る。mappingによるI/Oやそのwaitを含め、IRQ entry全体は旧経路へ委ねる。

## BRA selfの1命令

コードはpの`$80`と(p+1)&65535の`$FE`。固定sourceのTIMES[$80]は2、taken BRANCHが2を加えるため、常に4 CPU cycles。このscalarにはpage越えの追加cycleはない。

| 状態 | 1命令終了後 |
| --- | --- |
| PC | p |
| CYCLES | C+4 |
| STEP-START | C |
| STEP-DIVISOR | d |
| CLOCKED-CYCLES | 0 |
| CPU-ACTIVE | 0 |
| OPCODE | `$80` |
| P | 旧PのFTだけclear、他flagは同じ |
| TRANSFER | 旧P & FT（0または32）。旧TRANSFERそのものではない |
| A / X / Y / SP / FAST / MPR-LATCH / MPR / RAM | 変更なし |

fetchは2回それぞれPCを16bit wrapする。p=`$FFFF`ではoperandを`$0000`から読み、branch後は`$FFFF`へ戻る。p=`$FFFE`でも同じ4cycles。8KiB MPR境界をまたぐ場合、2byteを連続したhost memoryとして読まない。pの各byteアドレスを個別にwrap→MPR→read mapへ解決する。

## BRA selfのN命令

eventを含まないN>=1命令の終端はCYCLES=C+4N、STEP-START=C+4(N−1)、OPCODE=$80、PC=p、STEP-DIVISOR=d、CLOCKED-CYCLES=0、CPU-ACTIVE=0。PはFTだけclear、TRANSFERはN=1なら旧P&FT、N>=2なら0になる。

**STEP-STARTをbulk開始時のCのまま残さない。** 最後の命令の開始値が必要で、callback / 例外 / 次のSYNC-CPUでも比較する。

初版はP&FT=0かつTRANSFER=0に限定する。これならPとTRANSFERを保ったまま上記の安定遷移を使える。初回FT付きやTRANSFERが残る入口は旧targetまでhandoffする。旧命令を1〜2回実行してから再試行する案、一般式で初回も合成する案は比較候補だが、最初の実装に必須にしない。public STEPでは元の初回FT動作を保つ。

ROM guardは全byteのread mapを検証し、書込みmapなし・ROM領域内・有効なpage / sizeであることを確認してからC@する。BUS@でpeekしない。OPS[$80]がstock handler、TIMES[$80]=2であることも候補engine内で確認する。コード / MPR / map / size / session / hooksはstrict境界とcallback後に再検証し、永続した認識cacheだけを信用しない。RAM自己書換えは初版対象外。

## event手前の上限

初版はCPU VRAM read/write pending、VRAM DMA running、SATB DMA runningを不適格とする。scroll両latch済み、通常範囲のclock、stockまたは明示的に所有するhookという既存条件も引き継ぐ。

canonical stateから次sampleのceil((21,477,270−SAMPLE-CLOCK)/48,000)、ON timerの3072−TIMER-CLOCK、lineの1365−LINE-CLOCKの最小距離をDとする。BRAのmaster量q=4dに対し、N上限はfloor((D−1)/q)。N>=2の場合だけ実bulkとして数え、0 / 1や期限一致・越えは旧命令へ戻す。

この範囲ではsample生成、timer decrement、VIDEO-LINE、scroll捕捉、VRAM serviceが発生しない。MASTER / LINE、sample clock / PSG pending、ON timer clockを進めても、PCM callbackやIRQを新たに発生させない。CPU終端を更新した後に旧DEVICEでNqを進める方法、共通peripheral bodyを使う方法を選べるが、MASTERを二重加算しない。

次にeventを跨ぐ**命令**は旧MACHINE-STEP-BODYで実行する。Dの瞬間で命令を割ったり、bulkへその1命令まで含めたりしない。旧DEVICEは命令全体のMASTERを加算し、timer→audio→videoの順を持つためである。BRAのsample callbackはCPU-ACTIVE=0、PC=p、CYCLESはそのstrict命令の終端、STEP-STARTはその命令の開始、LINEはcurrent video進行前の値を見る。

DMA / CPU要求が不適格なのは、既存の排他条件を省略しないためである。将来のsprite fetchは[登録済み#2126/#2129](../ROADMAP.md#2126-sprite取得をtimed描画と共有busへ統合)の予定・実行中期限が共通horizonへ接続される境界に従う。単に透明 / 非表示だったことからsprite取得の占有を消さない。これは既登録工程との依存で、新しい未確認項目を追加するものではない。

## VDC pollの3命令契約

後続の対象形はROM上のLDA abs / AND #mask / BEQ -7で、operandがMPRを通してVDC status（IO bank、VDC範囲、low2bit=0）へmappedされている場合。RAMのVBlank flagやVCE / timer等の読出しへ一般化しない。全code byteは16bit wrapと各MPRを独立に検証する。

| 命令 | cycles | 終端PC | STEP-START | CLOCKED-CYCLES | 終端OPCODE |
| --- | ---: | --- | --- | ---: | --- |
| LDA abs status | 5+固定wait1=6 | p+3（16bit） | C | 6 | `$AD` |
| AND #mask | 2 | p+5（16bit） | C+6 | 0 | `$29` |
| taken BEQ / BNE | 2+taken2=4 | p | C+8 | 0 | branch opcode |
| not-taken branch | 2 | p+7（16bit） | C+8 | 0 | branch opcode |

LDAはoperand fetch後、5cyclesをSYNCし、1cycleのVIDEO-WAITをSYNCしてからSRを読む。SRはVSTATUSとCPU busyを返し、VSTATUSを0にしてVIRQを更新する。その後>AがAとN/Zを更新し、CPU-ACTIVE=0にしてtailのDEVICE-TICK 0へ進む。この5d→d→ACK→0tickを、eventを跨ぐ6dの単一処理へ置き換えない。

LDAの同期中のcallbackは、PC=p+3、OPCODE=$AD、CPU-ACTIVE=true、Aはまだ旧値、PはFT clear済みだがLDAのN/Z反映前、CLOCKEDは5または6を観測できる。最終tripの状態だけ合わせてもこの時点を省けない。ANDはLDAがFTをclearした後なので、通常のwhole-tripではTRANSFER=0でAを対象にする。途中ANDから入るT-modeを同じ契約へ含めない。

SRの初回nonzero / ACK / IRQ変化はstrictで処理することを推奨する。安定反復を合成する入口はSR=0、VIRQ=0、CPU busyなし、同maskでBEQがtakenになる状態へ限定できる。そのN周終端はCYCLES=C+12N、STEP-START=C+12N−4、OPCODE=$F0、PC=p、CLOCKED=0、A=0、Z=1、N=0、FT=0、TRANSFER=0で、他のCPU / MPR状態を保つ。

BNEはACK後のSR=0ならfall-throughするため、初版の安定した反復候補ではない。観測器がBEQとBNEの両signatureを数えたことを、両方を一括加速できる根拠にしない。VDC pollは12d単位のevent手前だけを合成し、期限付近はLDA / AND / branchをそれぞれ旧命令として実行する。

## engine選択と外れた場合

推奨はcold RUN-FRAME入口で専用wait engineを選び、不適格なら既存AUTOへ渡す構成。初版はFRAME-ENGINE=0だけを対象にし、1のscalar指定と2の強制BATCH指定は両方とも既存dispatchへ戻す。旧MACHINE-STEP-BODY / ADVANCE / IOへ毎命令のguardを追加する案は、前試作の通常Pong等への退行要因を再び持ち込むため初版には使わない。

BRA初版はBATCH pending / hookを再利用せず、canonicalなchunkから旧DEVICE-TICKへNqを渡す方法を優先する。FRAME-TOP-DEPTH=0、FRAME-LIVE / PAUSED / PENDINGなしで入り、専用frame中はTOP-DEPTHを保持する。eventを跨ぐ1命令は元のMACHINE-STEP-BODYで通す。pendingを残さないのでPCM / IO / BLOCKを新たにbindする必要がなく、callback内のpublic STEP / zero tickと、TOP guardで旧scalarへ入るnested RUNの観測を維持できる。

入口session、frame target、元depthを保存し、CATCH後にCPU-ACTIVE=0、depth復元、MASTER / FRAME終端のcold記録を行う。RESETやcallbackでsessionが変わった場合、次chunkを合成せず同targetへhandoffする。旧AUTOのwarmup / 分類counterが専用engineの間に進まない私有差は許容するが、device・hook・callback状態の差は許容しない。

専用engine内で候補が外れた場合は、保存した同じframe targetまで旧stepを反復する。新しくRUN-FRAME-BODYを呼んでtargetを作り直さない。targetのdata-stack形も旧loopと合わせる。公開STEP / zero tickは変更しない。PongのwaitVBlankはrandNumとseed書込みを含み、両候補の適格guardから外す。

callback前にはcanonical stateを保証し、任意PCM callback・hook pause / ownership復元・rebind保持・nested RUN・public STEP・primary THROW優先を既存契約のまま守る。strict currentがTHROWした部分状態を巻き戻さず、処理済みbulkを再tickしない。callback後に変更されたmapping / handler / flag等で不適格になれば旧targetへhandoffする。

## fixture用APIと引継ぎ

root合意のAPIはWAIT-ENGINE=0 AUTO / 1 OFF / 2限定強制。2でもguard・期限・foreign hook不適格を迂回しない。初版は既存FRAME-ENGINE=1 / 2の両指定を優先し、WAIT2でも迂回しない。CLI追加は前提にしない。

WAIT-ENTRIESは専用engineへの進入、WAIT-BRA-BULKSはN>=2を実合成した回数、WAIT-BRA-INSTRUCTIONSはそのN合計。単にmode2を選んだだけでは加速成功としない。WAIT-管理counter / pointerはモデルsnapshotから除外し、CPUのOPCODE等を私有値として隠さない。RESETで診断を初期化し、必要なケースだけ進入 / bulk counterをassertする。

独立fixtureはFAST / slow / CSH / CSL後、page / 16bit wrap、FT初回とTRANSFER残存、IRQ受理 / masked、sample / timer / lineの期限前・一致・越え、DMA / VRAM pending不適格を含む。callbackではMASTER / LINE / CPU-ACTIVE / PC / CYCLESだけでなくSTEP-START / STEP-DIVISOR / CLOCKED-CYCLES / OPCODE / TRANSFER / MPR-LATCH / Pも比較する。mapping / code変更、foreign hooks、rebind後THROW、nestedのtarget超過、公開STEP / zero tick、Pong型RAM副作用loopのfallbackも対象にする。

2155の期限 / guard設計と2156の独立fixtureへ上記状態式とAPIを共有済み。2157の契約採否後に別工程でBRA実装を評価する。本書は実装完了や速度向上を報告するものではない。

準備段階では2156が現coreで38case×AUTO/BATCH、76比較・348snapshotの整合を確認した。FT初回callbackのTRANSFERは32、pollはLDA6cycles / CLOCKED6→AND2→taken BEQ4、BNEのACK後fall-throughも独立に確認した。未実装coreへ`--require-acceleration`を付けるnegative試験が失敗することも確認しており、fixture成功だけを加速実施の証拠にしない。
