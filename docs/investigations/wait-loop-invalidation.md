# 待ちloop認識の動的guardと失効条件

2026-12-14、#2155。開始14:14 JST、終了予定14:35 JST。基準`081f4ae`の`bus.fs`、`cpu.fs`、`frame.fs`を読取り、共有sourceは変更していない。これは既存scalarの意味を保つ最適化候補の契約であり、実機比較や新規hardware仕様の追加ではない。

**初版はcode cacheを持たず、専用engineの各chunk入口で現在の実体を動的に検査する。** 通常CPUのFETCH、BUS@/BUS!、MACHINE-IO、scalar DEVICEへ書込監視やguardを追加しない。候補不一致は通常実行へ戻し、誤ったloopをskipしない。PongのRNG更新のように待機中もRAMへ意味のある副作用を持つloopは、初期対象から除外する。

## 認識用peekの条件

候補の命令byte、operand、分岐先に必要なbyteを、論理アドレスごとに解決する。先頭PCのhost pointerへbyte数を足す方法は使わない。

```text
logical = (PC + byte_offset) & 65535
page = logical >> 13
bank = MPR[page]
base = READ-BANKS[bank]
offset = logical & 8191
```

認識用の直接C@を許す条件は、ROM-SIZEが有効、WRITE-BANKS[bank]が0、baseがROM領域内の8KiB整列pageで、page全体が現在のROM-SIZE内にあること。具体的には`ROM <= base`、`base-ROM`が8192の倍数、`ROM-SIZE >= 8192`、`base-ROM <= ROM-SIZE-8192`を先に確認してから`base+offset`を読む。上限を加算してpointer overflowを招く比較を避ける。ROM-SIZEはROM-MAX以下かつ8KiB整数倍を確認する。

base=0はI/Oであり、ROMではない。OPEN-BUS、RAM、任意foreign pointer、writeable mappingも拒否する。bank番号が0〜127というだけでROMと仮定しない。逆にREAD-BANKS/WRITE-BANKSを無視してROM+CART-OFFSETへ直接置換しない。384/768KiBの配置や非2冪moduloは、既存mappingを解決した結果へ従う。

拒否時にBUS@、FETCH、WORD@で内容を試読しない。I/Oへmappedされたcodeを覗くとstatus ACK、VRR queue、pad等の副作用が発生する。認識拒否だけならPC、MPR、register、clock、open bus、queue、I/O callback回数を変えず、元のSTEPが本来のBUS@を実行する。

0x1FFFのopcodeと0x2000のoperandは別のMPRを使用する。0xFFFFの次byteは0x0000へwrapする。FETCH16も2回のFETCHなので、operandをhostの連続2byte loadに置き換えない。認識が必要とする全byteで同じ適格性を検査し、途中の1byteでも非適格なら候補全体を拒否する。

## cacheを持たない理由と再検査点

通常BUS!はROMへ書かないが、host callbackやForth利用者はROM配列を直接変更できる。TAM以外でもMPRへの直接C!、READ-BANKS/WRITE-BANKSの変更、LOAD-ROM、RESETが可能である。ROM書込禁止をcode不変の証拠にしない。

候補は専用engineの現在chunkだけに有効とする。前chunkで認識したPC、byte列、bank pointerを次chunkの正しさの根拠に使わない。特にPCM callbackを呼んだ進行から戻った後は、PCが同じでも全候補byteを解決し直す。旧byteが現在byteと同じなら新しい認識として再採用できるが、「dirty通知がないので継続」は不可。

任意callbackを跨ぐ処理は1つの不可分chunkにしない。callback前までに確定した状態をcanonicalにし、callbackから復帰した後のCPU実行/skipより前にguardを置く。callbackが同じROMアドレスへ新opcodeを書いた場合、次のchunkは新codeを実行するか認識拒否でscalarへ戻る。

## guardとfallbackの表

| 状況 | 次chunkへ進む前の条件・処理 |
| --- | --- |
| PCが候補entry以外 | 候補破棄、現在PCからscalar。元PCへ戻さない |
| 命令/operand/分岐先byte変更 | 全byteを再認識し、不一致ならscalar。旧認識によるskipをしない |
| MPR変更 | 各論理byteを再map。初版は8個全部のMPR比較による保守的な拒否も可 |
| READ-BANKS/WRITE-BANKS変更 | 現mappingのpointer・範囲・writeabilityを再検査。ROM領域外は直接読まない |
| ROM-SIZE/LOAD-ROM変更 | 現sizeとmappingを再検査。旧payload範囲を利用しない |
| RESET/frame session変更 | 現contextをabortしpendingを再利用しない。frame番号が同じ0へ戻っても旧認識は復活させない |
| foreign IO@/IO!またはBLOCK-TICK | 専用engineの入口で拒否しscalarへ。force指定でも未知bindingを上書きしない |
| PCM sink呼出し | hookを適切にpauseし、4hook identityをcallback前後で比較。復帰後はcode/MPR/PCも再認識 |
| callbackがhookをrebind | 新bindingを保持し現認識を破棄。cleanupで自分のwrapperだけrestore |
| callback内public STEP/DEVICE/nested RUN | callback入口はpendingなしの旧hook状態。復帰後再認識し、保存frame targetを超えたら追加frameを実行しない |
| IRQが実行可能 | 既存命令境界のIRQ選択を優先。認識だけを理由にIRQへ入る時点を遅らせない |
| callback/CPU/進行のTHROW | CPU-ACTIVEを0、pendingをclearしてcleanup、primary errorを優先し再THROW。失敗したchunkを再実行しない |

PCM sinkは任意targetを許容できるが、対象が変わっていないという理由だけでROM不変とは判断しない。同じcallbackが毎回ROM/MPRを変更する可能性もある。frame managerのsession/owned-hook検査は必要だが、code検査の代わりにはならない。

## loopの意味に関する入口条件

codeの形だけで無作用と判断しない。候補の各命令について、A/X/Y/SP/P/TRANSFER、RAM/VRAM、I/O読出し、IRQ ACK、CPU CYCLES・FASTにどの効果があるかを専用engineの契約へ含める。初版は認識対象を少数の明示した命令列に限定し、書込命令、TAM、速度変更、block転送、RNG更新、unknown opcodeを含む一般loopを対象にしない。

PのFTにより通常ALU操作がRAM側へ向かうTRANSFER modeも入口で拒否するか、専用契約で完全に扱う。OPS/TIMESの差替えを許す環境では、認識対象opcodeの現在xt/timingが期待値と一致することも専用入口で確認する。通常CPU実行へ監視callを追加しない。

poll先I/Oはcode peekと異なる。認識用peekは一切副作用を発生させず、実際のpollは既存読出しの意味を保つ必要がある。SRを読むloopにはACKがあるため、単に読出し回数を減らしても同じとはいえない。安全な期限までのCPU/周辺進行と、最後のpoll/分岐のregister結果を別途扱う。イベント・IRQ・callbackを跨ぐskipは許可しない。

## 専用engineへの最小接続案

1. RUN-FRAMEのcold選択でのみ候補engineを選び、通常scalarと現在batch経路は保持する。
2. canonicalな入口で、hook/session/CPU mode、codeの安全な直接peek、明示したloop形をguardする。
3. 許可された期限内の1chunkだけ処理する。callbackや境界を実行したら認識結果を捨てる。
4. 次chunk入口で全条件を再検査。不成立なら現在stateを保ち、保存targetまで通常実行へhandoffする。

この段階では、永続cache、ROM書込世代counter、FETCH/BUSの追加branchを導入しない。安全なskipが実装/計測上成立しない候補はscalarのままでよく、認識率を上げるために対象を拡大しない。

## #2156へ渡す独立fixture条件

- ROM codeのopcode/operandを別8KiB bankへ置く。1FFF/2000、FFFF/0000で異なるMPR、mirror、384/768KiB、非2冪bankを使い、安全な現在byte列だけを認識する。
- 一部code byteだけI/O/RAM/OPEN-BUS/foreign pageへmapし、拒否する検査自体がIO callback、status ACK、VRR queueを起こさないことを確認する。
- callback前は正しいloop、callback内でROM配列のopcode/operand直書き、MPR変更、PC変更、READ/WRITE-BANKS変更を各々行う。復帰直後の次chunkを旧認識でskipしない。
- 同一PC/frame番号のままRESET/session変更を行う。4hook単独/同時rebindとrebind後THROWで新targetが保持される。nested frameがouter targetを超える場合も追加frameを回さない。
- IRQ境界、CPU/PCM THROW、public zero/STEP、foreignIO/BLOCK、TRANSFER、Pong風RAM更新loopをscalar対照と比較する。認識counterだけでなく最終register/memory、I/O回数とcallback順を確認する。

以上は登録済み独立検証へ渡す入力条件で、新しい実機測定義務や未確認taskを増やすものではない。成立範囲は固定scalarモデルとの同値性であり、実機の待ちloop波形を測ったとはしない。
