# 明示窓のsprite取得clock unit

2026-12-14、#2119〜#2121。取得窓は呼出側が与え、水平registerからは推定しない。標準VIDEO、CPU/DMA bus、FRAME engineへの接続は後続#2126/#2129で行う。このunitを追加しただけでは標準描画の取得時刻を変えない。

`SF-START ( bank start end divisor -- )` はoperation-local clockを0にし、窓 `(start,end]` と固定master/dot divisor 2/3/4で取得する。bankはvalid・unsealed・取得maskがすべて0であること。active操作の上書き、無効なbank/範囲/divisorは-4710。空行と長さ0の窓はreadせずsealする。

| SM | 必要面 | read edge（部分先頭からのdot数） | 部分コスト |
| --- | --- | --- | ---: |
| 00 | 0/1/2/3 | 1/2/3/4 | 4 |
| 01 | descriptorが選ぶ0/1または2/3 | 2/4 | 4 |
| 10 | 0/1/2/3 | 2/4/6/8 | 8 |
| 11 | 0/1/2/3 | 4/8/12/16 | 16 |

これは既定の整列scheduleであり、実機の任意水平位相を確定するものではない。旧設計の0起点dot indexではなく、そのdotの終端までの距離を表す。

`SF-ADVANCE ( ticks -- )` は非負master数だけ進め、到達したedgeでSC-READ-PLANEを行う。完了または窓端でsealし、途中の面maskを残す。必要面とcropを分け、画面外でも取得を省略しない。`SF-NEXT-EDGE`は窓内の次read、無ければ0。まだactiveなら`SF-DEADLINE`は次readまたは窓端を返す。offsetと残window長を先に比較してsigned clockの加算wrapを防ぐ。

`SF-LAST-OWNED`は今回ADVANCEの終点がread edgeだった場合だけtrue。最後のreadでRUNNINGが消えても所有を残し、同edgeをCPUへ二重割当てしない。chunk内にreadがあっても終点がedgeより後ならfalse。`SF-LAST-READS`は呼出し内件数、`SF-READS`は操作の累計、`SF-READ-CLOCK`は実read時刻、`SF-DONE`は完全取得部分数。0tickは新たなreadを発生させない。

SC-CAPTUREはbank revisionを進める。active取得中に同じbankを再captureした場合、古い操作は次ADVANCEで停止し、新しいbankを勝手にsealしない。別bankのcaptureには影響しない。VIDEO-RESETはdescriptor/cache/fetchをまとめて無効化する。これらは内部操作の有効期間を表し、hardware registerを追加するものではない。

## 検証

- 独立edge試験1,699 checks：SM/pair/divisor別の直前・一致・直後、途中write、word0/mask、非選択面、未搭載VRAM/openbus、空/短窓、再capture、RESET、invalid入力、signed MAX近辺を検証。
- 1,681ケース・17,814 snapshotが1master、固定7master、seeded1..31masterで全byte一致。各方式36,768 assertions。SF状態、両bank、実readのaddress/value/edge列、0tick前後の所有を比較。call固有のLAST-READSは累積がtotalと一致することを検証する。
- 全make test：Forth2,436,701、host868、ROMサイズ9262、cache trace1416883、fetch1699、PCM14793frames、全自作ROM/96render/106integrationが成功。旧版との96render全1,879,648bytes・VRAM readtraceも一致。

```sh
python3 tests/sprite-fetch.py
python3 tests/sprite-fetch-chunks.py
```

結果と固定sourceはbuild/sprite-fetch-edges、build/sprite-fetch-chunksに保存。実機比較は実施しない。取得窓とbus優先は既登録後工程の採否に従い、このunitの一致だけで標準timed取得の対応完了とはしない。
