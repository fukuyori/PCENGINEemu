# timed sprite取得と実行engineの統合検証

`tests/sprite-integration.py`は同じshared-bus実装のFRAME1/AUTO/FRAME2を比較する。旧pixel単位VRAM readの時刻を正解とはせず、bus時刻の独立モデルは`tests/sprite-bus.py`、十分窓の画像は独立画素期待値で確認する。

19ケース・3engineで各83 snapshots（合計249）、129 scalarsと明示配列、各915,588 bytesのPCMが一致した。ST0のBRA/POLLはそれぞれ4,018/3,738 bulkへ実際に進入し、ST1では両forceを含め加速0。予定開始・稼働中・取消後の残carryを保つため、初版はSTが必要な間scalarへ戻す。

途中のenable/disable/cancel/reset、nested実行、public STEP/zero、hook再bind、THROWを含む。BSYはCPU requestを表し、sprite取得自体をCPU busy扱いしない。5種類のhost fixtureと自作CPU ROMのlong SM3画像は8,192画素の独立期待値に一致した。早期callbackを確実に呼ぶfixtureではPCM bufferにsynthetic prefixを入れるため、その部分を通常ROM生成の録音と扱わない。各fixtureのprefill byte数はreportに保存する。

再現: `python3 tests/sprite-integration.py`。初回結果は`build/sprite-integration/report.json`。初回固定sourceでは描画短縮はOFFで、別途そのON/OFFの画素・state・readtrace一致と既定ONの全makeも成功している。参照モデルの統合検証であり、物理実機比較は実施しない。

既定ST0を維持する。不足時のIRQとodd blankの採否は登録済み#2131の範囲で決定する。ここまでの統合成功を、これらの再現や一般HuCard互換性の完了には置き換えない。
