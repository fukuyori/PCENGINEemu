# ROM BRA selfの限定加速をAUTO採用

2026-12-14、#2159〜#2162。[状態契約](wait-loop-state.md)と[初版採否](wait-loop-decision.md)に従い、通常CPU/I/O hotpathを変えず、RUN-FRAMEのcold入口だけから専用loopを選ぶ。既定WAIT-ENGINEを0 AUTOへ採用した。1 OFFと2限定強制は診断用で、FRAME-ENGINE1/2のscalar/強制BATCHを上位に置く。CLI設定は増やさない。

安全な各byteのROM mapping、stock OP-80/TIMES2、FT/TRANSFER0、default I/O/BLOCK等を各chunkで再検査する。認識失効は元targetまで旧scalarへhandoffする。一時的なlatch/DMA待ちや期限N<2は元MACHINE-STEP-BODYを1回実行して再試行する。初回FTと公開STEP/DEVICE0は旧経路を維持する。

bulkはsample/timer/line等の期限手前だけで、CYCLESと最後のSTEP-START/OPCODE/DIV/CLOCKED/CPU-ACTIVEを合わせて旧DEVICEを進める。新たな4hookのbindやBATCH pendingは使わない。CATCH/nested/RESET/session/primary errorと同targetを維持し、RESETはWAIT modeを保持する。SF activeはbulk不可で、予定期限の追加接続は既登録#2129に含める。

## 独立比較と回帰

固定旧081f4ae scalarに対し43scenario×AUTO/BATCH=86比較、398snapshot、106scalarと明示全配列/ROM/OpenBus/SD/SC、全PCM3,017,800bytesが一致。AUTO eligibleでは実BULKS>=1をassertし、FRAME1/2はWAIT2でもBULKS/INSTRUCTIONS/ENTRIES0で旧指定engineへ進入する。callback後OPS/TIMES/FT/READ pointer/4hook変更、nested、THROW、FT初回、IRQ等を含む。

通常回帰は採用後AUTOでmake test成功。Forth2,436,701、host868、guard123、ROMsize9262、cache1416883、fetch1699、1681chunk case、PCM14793frames、96render、106integration。prototypeの既定OFF期待値をAUTOへ更新し、WAIT管理値を既存FRAME/BATCHと同様model scalar比較から除外した。CPU/device状態の比較は維持し、実加速counterは独立fixtureで別に必須判定する。

```sh
python3 tests/wait-loops.py --require-acceleration
```

## 通常buildの旧AUTO対加速AUTO

同一ROM/source/Sigmaを固定し、各3回の順序を交互にした。数値はcore内UTIME、起動/出力/window/物理音声を含まない。prototypeは測定時にWAIT0を明示し、候補の既定OFFを無言で変更した測定ではない。全runの終了CPU/master/sample/frame状態が一致しstack0。

| ROM | 60frame旧→新fps | 600frame旧→新fps | 600frame旧中央値→新中央値（秒） |
| --- | ---: | ---: | ---: |
| demo | 19.55→19.67 | 19.90→19.95 | 30.146002→30.072081 |
| six-waves | 38.47→61.49 | 38.23→61.22 | 15.694481→9.800408 |
| freem pong | 25.73→25.58 | 25.06→25.16 | 23.939795→23.844419 |

600frameの全生値（旧 / 新）:

- demo: 30.550941, 30.146002, 30.096560 / 30.072081, 30.590871, 29.964811
- six-waves: 15.694481, 15.742909, 15.620181 / 9.743646, 9.800408, 9.844429
- freem pong: 23.895012, 23.939795, 24.299463 / 23.844419, 23.725513, 23.928416

通常demo/Pongの小差は範囲が重なるため確実な改善とは呼ばない。six-wavesはCPU状態を維持して約60%のfps向上を確認。1本のcore実時間比が達成しただけで、3ROMの#2194や通常window/音声供給の終了条件を完了にしない。

```sh
python3 tools/compare_core.py --baseline build/wait-before --baseline-mode auto --baseline-wait-mode off --wait-mode auto --pong build/homebrew-research/freem_pong/bin/freempong.pce --frames 600 --runs 3 --output build/bra-core-long.json
```

基準は5faaf57、結果はbuild/bra-core-comparison.jsonとbra-core-long.json。全source/Sigma/計測器/ROM hashを保存。benchmarkはoptional descriptor/cache/fetch/waitもPCEと同順でincludeし、将来のguardを欠いた短縮coreと混同しない。実機比較は実施しない。
