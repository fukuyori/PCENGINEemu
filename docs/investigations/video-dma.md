# SATB / VRAM DMAの時間精度調査

調査日: 2026-12-13。担当タスク: #1927、子タスク #1944 / #1945。対象は標準HuCard機のHuC6270。

現在のDMAは、転送結果を直ちに反映する機能モデルである。SATBの完了通知だけは4走査線遅延するが、転送途中のVRAM/SATBやCPUアクセス待ちは再現しない。次の実装では「開始予約」「実転送」「終了通知」を別の状態として扱う必要がある。本調査は仕様差分と検証ケースの整理までであり、以下のタイミングを実機で検証した結果ではない。

## 根拠と確度

| 資料 | 確認した内容 | 扱い |
| --- | --- | --- |
| [MagicEngine VDC documentation](https://magicengine.com/mkit/doc_hard_vdc.html) | LENR上位バイト書込みによる開始、DVSSR書込みと次回垂直同期でのSATB予約、DCR bit 0/1/2/3/4 | レジスタ概要の補助資料。DMA途中の時刻やバス調停の根拠にはしない |
| [VDC Reference Manual](https://datacrystal.tcrf.net/wiki/VDC_Reference_Manual) | IRQ許可と状態フラグの関係、表示/BURST状態、VRAMアクセス枠 | 原資料を転載した二次資料。検索インデックス経由で内容を確認。DCR反復ビットがbit 5と記された箇所など誤記・曖昧さがあり、単独では採用しない |
| [Mesen2 PceVdc.cpp](https://github.com/SourMesen/Mesen2/blob/c1fe01129dcfbaf80d69e006a72189fd4283d7e8/Core/PCE/PceVdc.cpp) | 下記の段階転送、実行許可、CPU待ち、完了フラグの参照モデル | commit `c1fe01129dcfbaf80d69e006a72189fd4283d7e8`。実装比較の根拠。実機仕様そのものとは区別する |
| [MAME huc6270.cpp](https://github.com/mamedev/mame/blob/3872a4f5489730bd0b980707d23de3a882443b99/src/devices/video/huc6270.cpp) | VBlank時の即時SATBコピーと4走査線後の通知 | commit `3872a4f5489730bd0b980707d23de3a882443b99`。同ファイル自身がSATBの時間精度、VRAM DMA、ドットクロック別速度を未完了事項として挙げるため、厳密な時間の正解には使わない |
| [HuDK VDC documentation](https://blockos.github.io/HuDK/doc/files/docs/vdc-txt.html) | 未実装VRAM領域へのDMA書込みが無視される点 | 現行の`VR!`の境界挙動を維持する根拠 |

Mesen2では`Exec`、`IsDmaAllowed`、`ProcessSatbTransfer`、`ProcessVramDmaTransfer`、`TriggerDmaStart`、`TriggerVerticalBlank`、`ProcessVramAccesses`、`ReadRegister`、`WriteRegister`を照合した。コードの転載はしていない。

同実装の要点は、SATB優先・1word=4dot、VRAM DMAは読出し/書込み各2dot、表示中停止（BURSTを除く）、HSYNC先頭8dotの禁止、CPU側VRAM操作の待ち、IRQ許可時だけの完了フラグである。DVSSRは上位バイト書込み時のみ予約される。同時DMAや途中のレジスタ更新の細部は、互換性用の参照挙動として扱う。

| VCE分周 | 1word分の許可された転送時間 | SATB 256wordの理想転送時間 |
| --- | ---: | ---: |
| /4（約5.37 MHz） | 16 master clocks | 4096 master clocks |
| /3（約7.16 MHz） | 12 master clocks | 3072 master clocks |
| /2（約10.74 MHz） | 8 master clocks | 2048 master clocks |

この表は上記参照モデルから算出した停止区間を含まない値である。開始から完了までの実時間には表示禁止区間やHSYNCの待ちが入り、常にこの時間で終了するという意味ではない。

BSYは特に未確定である。資料にはDMA実行中という説明がある一方、Mesen2の状態読出しは保留中のCPU VRAM read/writeをbit 6へ反映する。参照実装の待ち処理にも周期整列や初期遅延について推測である旨のコメントがある。BSYを単に「DMA中なら1」に変更したり、CPU待ち時間を無条件で移植したりする根拠は不足している。

## 現実装との差分

対象は[video.fs](../../emu/pce/video.fs)と[system.fs](../../emu/pce/system.fs)。

| 項目 | 現在の動作 | 次に確認・変更する単位 |
| --- | --- | --- |
| VRAM DMA開始 | LENR上位バイト書込みから`VRAM-DMA`を直接実行 | 即時完了と開始予約を分離し、低位バイトだけでは始まらない条件は維持 |
| コピー過程 | `LENR+1` wordをForthループで即時処理。SOUR/DESR更新とLENR=`$FFFF`、DVセットも同じ呼出し内 | 保持するread値、read/write位相、残word数を設けて時刻で進行 |
| VRAM転送方向・領域 | DCRのsrc/dst方向を反映。16bit wrap、`VR!`は`$8000`以上の書込みを無視 | 時間モデル追加後も境界・重なりコピーの結果を維持 |
| SATB予約 | DVSSRの低位・上位どちらを書いても`SAT-PENDING`をセット | 低位だけの予約可否を独立した回帰ケースにする |
| SATB開始 | `VIDEO-LINE`の`line=HEIGHT`でVBlankと同時に開始 | 走査線内の厳密なVBlank位相は表示タイミング作業と統合する |
| SATBデータ | `SAT-DMA`が256wordを即時コピー | 部分転送中に旧SATBと新SATBが共存する状態が必要 |
| SATB終了 | `SAT-DELAY=4`とし、4回の`VIDEO-LINE`後にDSをセット | ドットクロック依存の実転送終了へ置き換える。既存テストの「4行後」は暫定モデルの確認だったと明記 |
| DMA完了フラグ | DS/DVをIRQ許可に関係なくラッチし、`VIRQ-UPDATE`で出力だけゲート | 完了時のDCR許可条件、後から有効化した際の挙動を検証 |
| バス競合 | CPUの映像I/Oに1CPU-cycleの固定待ちのみ。DMA実行状態・CPU枠なし | 固定ペナルティとVRAMアクセス完了待ちを分離。ROM/RAMで動くCPU全体を停止させない |
| 同時転送 | VRAM DMAもSATB DMAも即時処理なので優先順位を表現できない | 同時に予約された場合の進行順と中断/再開状態を検証 |

`DEVICE-TICK`は渡されたmaster clocksをまとめて周辺へ進め、走査線境界で`VIDEO-LINE`を呼ぶ。DMAを時刻で進める際はこの呼出しと、`SYNC-CPU`を経由したI/O直前の同期を統合する必要がある。単にDMAループ内で`DEVICE-TICK`を再帰的に呼ぶ実装は、CPUのサイクル二重計上や描画との順序逆転を起こし得るため避ける。

## 現状を再現した観測

本体を変更せず、Sigmaでリセット後に次を観測した。

- DVSSRを選択し低位バイトのみ0を書き込むと、`SAT-PENDING=-1`となる。
- VRAM `$0100=$1234`、SOUR=`$0100`、DESR=`$0200`、LENR=0で上位を書き込むと、`MASTER-CLOCK=0`のまま転送先が`$1234`となり、DCR=0でも`VSTATUS=16`となる。
- VRAM `$0100=$BEEF`、DVSSR=`$0100`で`SAT-DMA`を呼ぶと、`MASTER-CLOCK=0`のままSATB先頭が`$BEEF`となり、`SAT-DELAY=4`となる。
- 観測プログラム終了時のスタック深さは0。

既存の[tests/timing.fs](../../tests/timing.fs)はSATBの即時コピーと4行後完了、[tests/vram.fs](../../tests/vram.fs)は転送先領域外の無視等、[tests/devices.fs](../../tests/devices.fs)は転送後の値を確認している。これらは現時点の回帰保証であり、実機の転送過程との一致を保証するものではない。

## 次の実装・検証ケース

#1928の実装開始時に、以下を成果ごとの子タスクへ分ける。1件が30分以上ならさらに分割する。表示ラッチを変更する作業とDMAスケジューラを変更する作業は、共通の`VIDEO-LINE`/`DEVICE-TICK`を触るため順番に統合する。

1. **開始・終了条件の小さな回帰群**: LENRの低位のみ/高位、LENR=0/1/`$FFFF`、DVSSR低位のみ/高位、DCRのone-shot/repeat、DS/DVの許可/禁止とstatus読出しACKを分離する。IRQ禁止中の完了を後で有効化しても過去イベントを再発行するかを明示する。
2. **VRAM DMAの段階転送**: 2wordを異なる値で満たし、最初のread前、read後write前、最初のwrite後、最終write後で転送先とSOUR/DESR/LENRを確認する。方向4組、16bit境界、重なり、未実装領域は従来の結果を維持する。
3. **SATBの段階転送と3クロック設定**: 旧SATBと新VRAMを異なる値で満たし、先頭/途中/末尾の更新時刻、完了直前/直後、DS/IRQを確認する。上表の理想時間に加えHSYNC禁止区間を横切るケースを設ける。転送中の元VRAM変更は、そのwordが読み取られる前後で結果が変わるかを検証する。
4. **許可区間と二重DMA**: VBlank中、VDW表示中、VDWに入る前からのBURST、表示中にCRを消しただけの状態を区別する。SATB/VRAM同時開始時の優先・再開と、表示に入って停止し次の許可区間で再開する場合を扱う。
5. **CPUアクセス競合のROM**: ROM/RAM内のループとVWR/VRRアクセスを別に測り、CPU全体の停止とVRAMだけの待ちを区別する。提供CPU_TestのXページは診断に利用するが、実機キャプチャや別の根拠がない境界の絶対サイクルは合格扱いにしない。

DMA途中でDCR/SOUR/DESR/LENR/DVSSRを書き換えた際の正確な再開始・ラッチ規則、BSYの実機定義、VBlankとDMA開始のドット位相、HSYNC先頭禁止区間の端点（`<`か`<=`か）は未確認事項として残す。これらは本調査の完了を妨げないが、DMA時間精度の完了条件から除外せず、後続の実機比較対象にする。
