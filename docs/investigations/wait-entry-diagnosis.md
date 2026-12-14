# 通常ROMの待機engine拒否条件

2026-12-14、#2279。`build/poll-performance-source`の固定core（623924eと同一hash）を使い、通常STEP/IOを変更せず、各RUN-FRAME入口のPC・recognizer・guard条件を60 frames記録した。POLLだけ0（ON）とし、FRAME/WAIT AUTO、RENDER1/ST0を共通にした診断である。

| ROM | poll pattern認識入口 | guard許可 | 主な理由 |
| --- | ---: | ---: | --- |
| demo | 59/60 | 0/60 | 初期化後の全入口でCPU write pendingが残る |
| six-waves | 0/60 | 0/60 | BRA自己loopでありPOLL対象外。採用BRAが先に処理 |
| freem-pong | 0/60 | 0/60 | PCは限定poll patternではない。RNG等の副作用を保持する必要あり |
| CPU_Test | 0/60 | 0/60 | 限定poll patternではない |

demoのopcode/operandはAD abs / AND #$20 / BEQ −7と一致し、frame入口はbase/base+3/base+5のいずれか。stock opcode/times、ROM mapping、I/O target、default hook、sessionなど他の静的条件は一致する。初回はsetup中である。

## 拒否は一時的なbus状態

1frame終了時MASTER=357639/PC=57554ではSAT DMAが稼働し、CPU write要求も残っていた。そこからscalarのMACHINE-STEP-BODYだけを1000命令進め、各状態を記録した。

- 238命令後（MASTER=360489）、SAT DMAが完了する。
- 239命令後（MASTER=360501）、CPU writeが消化され、PCはpoll base57551、従来の全POLL guardがtrueになる。
- 入口からの差は2862master、約2.1line。frame全体ではなく最初の数行の条件である。

現在はcold entryのguardがpendingを見てframe全体を旧engineへ返すため、その後の適格な時間を再判定しない。guardを無条件に緩めてbusy中にbulkする変更はしない。

## 次の契約候補

静的なpattern/readonly mapping/opcode/hook/mode/session条件と、bulkできる動的条件を分ける。静的条件が成立している間は元の命令をstrictに1つずつ実行できるようにし、pending/IRQ/status/DMAがある間はbulkを禁止する。loopを外れた、mappingやhook等が変わった場合は同じframe targetへscalar handoffする。

動的条件が消えbaseに戻った時だけ、既存の次event手前までのPOLL bulkを再利用できる候補である。SRのACK、busy終了、IRQ割込み、AND/BEQ prefix、sample callback/THROWの途中観測を旧scalarと独立照合する必要があり、既登録#2281契約→#2282実装→#2283照合→#2284採否で扱う。通常STEPへ常時探索を追加せず、PongのRNG更新も省略しない。

結果は`build/wait-diagnosis/report.json`、元driver/各入口log/1000命令traceも同配下に保存した。診断の最初の追加driver実行で作業directoryを取り違え、編集中のH/V helper未定義で終了した分は結果に含めない。固定sourceをcwdにして再実行し、1000行とstack0を確認したtraceだけを採用した。速度測定ではなく、製品動作の修正もまだ行っていない。
