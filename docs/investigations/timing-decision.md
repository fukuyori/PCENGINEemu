# 映像位相・初期遅延の採用範囲（#2138）

2026-12-14。#2136/#2137/#2195〜#2199の結果をまとめ、標準HuCardの初期版は既存のHV0を既定とする。期間別counterや新しい初期遅延を推定して加えない。物理実機比較はユーザー方針により実施しない。

| 対象 | 初期版で採用する動作 | 根拠・検証 |
| --- | --- | --- |
| 行・frame | 1365 master/行、VCE bit2による262/263行 | 既存同期モデル。HV1だけframe開始時の行数を捕捉する |
| BXR/BYR | H開始の32/34dot前で捕捉。最初の可視行でYをロード、以後は保留writeと増分を適用 | [境界掃引](latch-sweep.md)の94 ROM・192,512画素、低高byte commit、分周2/3/4。唯一の実機位相とはしない |
| MWR | VM/SM/SCREENはVBlank、CMは次行へ反映 | 既存MWR試験とCM境界掃引 |
| CPU VRAM | 発行とconsumer待ちを分離。固定penaltyと追加3master刻みの待ちを区別 | 境界掃引とfast/slow VRAM ROM。CPU_Test色境界からwaitを逆算しない |
| H/V設定 | HV0既定。HV1は行H/frame Vの一括snapshotを明示選択する限定参照モデル | [実装・独立検証](hv-capture.md)の549確認・36 ROM条件。CPU_Test HV1は7画像で差、Pong HV1は既存座標数条件に失敗したため通常互換性を認定しない |
| RCR/VBlank | 現行の行末イベント位相と許可時ラッチ・ACKまで保持を維持 | H/V独立ROMと既存IRQ/DMA回帰。水平IRQ位相の実機一致とは区別 |
| DMA | 既存SAT優先・段階転送と通常表示開始時の未完VRAM DMA取消し | 既存DMA/SAT/CPU bus回帰。新しい初期遅延は追加しない |
| sprite fetch | STは任意OFFを維持。完全取得部分を描画し、評価と取得不足を区別 | sprite bus/integration/shortfallの独立回帰。取得不足の追加IRQ、odd blankの破損画素は非対応 |

[refresh/無効timingの分類](refresh-invalid-timing.md)に従い、refreshによる追加占有、VRAMの物理劣化、無効設定の破損、外部同期打切り・内部再表示は非対応。転送途中や走査線途中の分周変更を固定分周試験の成功から一般化しない。これらを新しい実機確認待ちへ変更しない。

bb8549fのcoreで全make test、H/V独立試験、CPU_Test 670frame・全16画像の既存結果一致、Pong cold2×RESET2の一致を確認した。CPU_Testの色境界は参照モデルの回帰値であり、実機タイミング合格値ではない。原本・拡大画像・異なるboot条件の混在を避ける手順は[CPU_Test条件](cpu-test-conditions.md)に固定した。
