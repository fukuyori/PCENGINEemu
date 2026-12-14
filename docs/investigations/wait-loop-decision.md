# 待機加速の初版対象

2026-12-14、#2157。[CPU状態契約](wait-loop-state.md)、[失効契約](wait-loop-invalidation.md)、独立準備fixture38case/76比較/348snapshotと全PCM一致を根拠に、実装へ渡す範囲を固定する。fixtureの一致はまだ加速の成功ではない。

初版は安全に読めるROM上のBRA -2、FT=0・TRANSFER=0、stock OPS[$80]とTIMES[$80]=2、default I/O/BLOCK、IRQ受理なし・canonical周辺状態に限る。認識用peekは各byteのmappingを個別に検証し、BUS@を呼ばない。永続したcode cacheは使わず、callback後と各chunkでcode/map/session/handler等を再検査する。

FRAME-ENGINE=0のcold入口から専用engineへ入り、1/2は既存scalar/強制BATCHを優先する。WAIT-ENGINE=2もこの優先順位とguardを迂回しない。通常CPU/I/O hotpathへ毎命令の判定を追加しない。prototypeはWAIT-ENGINE=1で無効を既定とし、#2161独立比較と#2162通常性能採否の後に既定を判断する。CLI設定は増やさない。

期限Dと1命令master量q=4dからN=floor((D-1)/q)を求め、N>=2のみ合成する。CPU終端と最後のSTEP-STARTを更新した後、旧DEVICEでNqを進める。BATCHの未flush pendingや一時I/O hookは使わず、eventを含む1命令は旧MACHINE-STEP-BODYで処理する。CPU-active・TOP-DEPTH・session・CATCH・nested・同targetへのhandoffは既存観測を保つ。code・mode・session・hookの認識が失効した時点から、元のtargetまで旧命令を実行する。latch待ちや期限N<2など一時的にbulkができない場合は、専用loop内で旧命令を1回実行して再試行する。cold候補認識とbulk可否を分け、毎行SCROLL-LATCHEDが0へ戻ることを候補失効と混同しない。

初回FTやTRANSFER残存は旧経路へ渡す。VDC pollはACK/5d→d→0tickを含むため後続#2163で別実装・採否判定を行う。Pongの乱数更新待機、RAM code、foreign mapping/hook、handler差替えはBRA加速の対象外とする。

実装段階は既登録#2159認識→#2160合成→#2161実進入付き独立比較→#2162性能採否の順。意味差や明確な通常AUTO退行があれば採用せず従来経路を維持する。実機比較や新しい未確認項目は追加しない。
