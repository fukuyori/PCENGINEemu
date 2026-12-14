# sprite取得と共通busの接続

`ST-ENABLED=0`を既定に保つprototype。CPU要求なし、初期遅延prefix、要求処理、要求完了suffixの全経路を`ST-BUS-TICK`へ接続する。行のscroll latchを処理した後、前行Fで次行のdescriptorを捕捉する。取得・終了・DMA・latchの境界までまとめて進め、1 masterごとの常時走査はしない。

選択したA窓/D予約モデルに従い、予約期間はCPUへ配分しない。最後のreadがCPU dotの途中なら、そのdot終端まで所有を持ち越す。DMA開始・設定変更・cache再捕捉で取消し、既読word/mask/openbusと過去の待ち時間は巻き戻さない。取消後も所有済みdotはCPUとDMAの双方へ重複配分しない。標準ONの採否はbatch/待機加速の接続と統合検証の後に決める。

`python3 tests/sprite-bus.py`は独立per-masterモデルと1/97/large chunkを比較する。55ケース、各810 snapshots（合計2,430）、107 scalarsとcache/VRAM/request/DMA/PSG配列、各1,680 bus eventsのaddress/value/timeが一致した。read1408後のdot1409持越し、CPU1413、DMA取消、初回/最終行、二重bank、RESET、設定変更も含む。

追加DMA持越しfixtureは`DMA-BLANK`を明示的に許可したarbiter検証である。通常初期counter形のCLOCK0とnear-ready人工状態CLOCK3を使う。通常描画の同じ行でこのDMA競合が起きたという結果ではない。所有済み1409でcounterが進まず、CLOCK0なら1413 read/1417 write、CLOCK3なら1410 read/1414 writeとなることを確認する。

carry修正後の`make test`はForth 2,436,750条件と106 integration checksを含め失敗0。標準OFFの画素/PCM goldenも一致。物理実機比較は検証範囲に含めず、実施しない。
