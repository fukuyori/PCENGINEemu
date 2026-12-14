# Sigma native-code対応範囲（#2174）

2026-12-14。PC-ENGINEの一般命令実行を速める候補を、既存Sigmaのソースから調査した。ビルド・性能試験・外部Sigma変更は行っていない。結論は、現在のnative試作を有効にするだけではCPU/PSG/描画の主要経路を変換できない。通常の短語inlineとnative生成は別機能である。

## 調査対象の同定

| 対象 | 同定 |
| --- | --- |
| 使用バイナリ | `/home/fuk/bin/sigma`、`--version` は `0.15.2` |
| バイナリSHA-256 | `7c60d811d1fb7eb5de04801ec93ebe2c81f2eb3b4f7f07d66eb97b43a75c59ad` |
| 参照ソース | `/home/fuk/source/zig/ForthSigma` |
| ソースHEAD | `d35b101c96d513b19a6fb4e5390d4216af8b8c9d`、調査時worktree変更なし |
| `build.zig` SHA-256 | `7e59a4f4eeda539cf8558d1f5e4ad8376547566d41bf0de513202c701cc41685` |
| `native_codegen.zig` SHA-256 | `245b8eadc9a14734637a4b1e039c3b4eef00659924e4bfc5ca5b9bcbf327eb14` |

バイナリの版表示とソースHEADは別の情報である。バイナリの元commitや全ビルド設定を、この一致だけでは保証しない。以下の既定値・実装条件は参照HEADのものである。対象までの親ディレクトリに適用されるAGENTS.mdは見つからなかった。

## 既存製品の位置づけ

Sigmaの[決定記録](/home/fuk/source/zig/ForthSigma/docs/DECISIONS.md:1193)には、2026-12-08にnativeコンパイルを試作までで止め、製品へ入れないと決定した記録がある。理由は既存実プログラムでのnative進入0、Arduboy対象拡大版のVM比5.5倍の時間、Linuxの速度基準未達である。これはSigma側の過去試験の記録であり、本エミュレーターをその条件で測定した結果ではない。

同記録はEXECUTE/DEFER高速化などが未実施で、再開時は実際のプログラムを速める方式の設計からやり直すとしている。[設計書](/home/fuk/source/zig/ForthSigma/docs/NATIVE_CODE_DESIGN.ja.md:1)の将来案より、現在コードのallowlistとこの最終決定を優先する。

## ON/OFFと公開インターフェース

| 層 | 条件・API |
| --- | --- |
| ビルド時の生成水準 | `-Dnative-code=off|l0|l1`。既定 `off` |
| 生成メモリー上限 | `-Dnative-code-limit-mib=N`。既定0は生成停止。native水準だけ変えても0のままでは生成されない |
| 証明用ビルド | `-Dnative-code-proof=true`。既定false。命令数や移行理由を記録し、製品用L1本体と異なる経路も使うため、性能値と実行証明を分ける |
| 実行時の無効化 | `--no-native-code`。生成を有効にした実行体でもVMへ戻す。逆向きの `--native-code=l1` という実行時enable APIはない |
| 証明の出力要求 | `--native-code-proof-report`。proof対応ビルドで `NATIVE-PROOF`、`NATIVE-OP`、`NATIVE-REASON` 等を出す。要求しただけでは証明ビルドにはならない |
| 既存VM高速ループ | `-Dfast-loop=on|off`、既定on。`--no-fast-loop` とnative無効化は独立 |
| Forth API | 公開の語単位 `NATIVE-ON`、語へnative指定するannotation、機械語ポインターを呼ぶAPIは、今回の実装・登録箇所にはない。定義完了時の自動認証・生成とVM入口判定で扱う |

根拠：[build.zig](/home/fuk/source/zig/ForthSigma/build.zig:21)、[CLI解析](/home/fuk/source/zig/ForthSigma/src/main.zig:2722)、[生成と入口](/home/fuk/source/zig/ForthSigma/src/core/native_code.zig:60)。LinuxとWindowsのx86_64がbackend対象で、LinuxはRW確保→RX保護のW^X方式。macOSや別ISAの汎用JITではない。

## 実装済み認証範囲

whole-wordの認証であり、不適格Opを一つ含む語を丸ごと部分コンパイルする仕組みではない。静的colon依存先にもclosure検査を行う。既に展開されたinline spanもnative認証では拒否する。

| Forth/VM機能 | 現在の扱い |
| --- | --- |
| 整数literal・xt literal・文字列literal、EXIT | 許可されたOp |
| DUP/DROP/SWAP/OVER/ROT/NIP/TUCK/2DUP/2DROP | allowlist対象 |
| `+ - * = <> < > 0= 0< AND OR XOR INVERT NEGATE 1+ 1- CELLS CELL+ 2* 2/ LSHIFT RSHIFT` | allowlist対象。除外ビルドのbuiltinは不可 |
| `/ MOD /MOD`、浮動小数点演算 | 現allowlist対象外 |
| IF/ELSE、BEGIN系の分岐 | 語内部を指すbranch/branch_zeroのみ。範囲外は拒否 |
| 通常DO/LOOP、I/J | do_loop/loopとindexを実装。通常loop frameのみ。`?DO`、`+LOOP`、LEAVE、DONEや拡張mode全般を包括的に扱うとはいえない |
| CASE | 独立の「CASE対応」設定はない。コンパイラーが生成した比較・スタック・分岐等が全てallowlist/closure条件を満たす場合に限る |
| locals (`{ ... }` 等) | `locals_size != 0` の語を拒否。実行入口でも `locals_frame != 0` はVM |
| `@ ! C@ C! +!`、`>R R> R@` | builtin識別処理はあるが、許可allowlistにないためwhole-word認証で拒否。識別できることを対応済みと読まない |
| VARIABLE/VALUE/DOES>/quotation | 通常データ語の呼出しを含め、直接constant以外を一般的に認証しない。quotation/DOES範囲は明示拒否 |
| 直接CONSTANT呼出し | 変更可能なFORWARDでなく、DOES/quotationを持たないconstantを許可 |
| 静的colon呼出し | 認証済みclosureが必要。自己再帰は扱うが相互再帰を拒否。未知のoriginや不足した依存先はVM |
| EXECUTE、DEFER経由呼出し | VM専用。DEFERの現在targetが単純でも認証しない |
| CATCH | allowlist対象外。VMでのCATCHから認証済み子語へ入る可能性と、CATCHを含む語全体のnative化は別 |
| THROW | builtin allowlistに含む。VM/native境界のエラーと継続処理を使い、単純なホストreturnには置換しない |
| EVALUATE/INCLUDE/KEY/ECHO/TYPE/TRAVERSE-WORDLIST/DEFER!、MARKER | mutation境界として特別扱い。世代確認・VM handoffがあり、任意のホストcallback全般のnative対応を意味しない |

根拠：[allowedBuiltin/vmOnlyOp/analyzeWord/analyzeClosure](/home/fuk/source/zig/ForthSigma/src/core/native_codegen.zig:56)、[通常loop試験の対象](/home/fuk/source/zig/ForthSigma/src/tests/native_loops_test.zig:22)。既存試験コードを読んだ範囲であり、今回そのZig試験を再実行したという意味ではない。

L0は各Opを検査付きhelperへ渡す水準。L1は対応するスタック・整数・分岐・通常loopの操作を直接生成し、前提不成立時は変更前に検査付きL0へ戻す。L2のスタック上部レジスター保持を既存機能として扱わない。

## 実行時制約とunsafeの扱い

入口ではworker、counted/profile等の計数実行、halted、native再入・所有済みsession、非通常loop frame等を拒否し、VMへ戻す。語先頭の正しいRunningと認証範囲が必要で、任意の途中PCから機械語を呼べない。限界・確保失敗などは生成停止/VM fallbackとなり、Forth定義成功をnative生成成功と同一視できない。

現実装に「unsafeにすればメモリー・locals・EXECUTEが生成可能になる」という公開切替はない。検査を省く製品APIもない。L1はスタック不足・容量などを検査し、検査付き経路に戻る。OSの実行ページやdictionary寿命の内部unsafe処理は、利用者が渡す任意ポインターの安全保証ではない。既存設計書の未完了な寿命・復元検証を、本調査で完了扱いにしない。

## PC-ENGINEへの適用見込みと次の判断

| 経路 | 現コードの障害 | 判断 |
| --- | --- | --- |
| CPU FETCH/BUS/STEP | PC等への@/!、READ-BANKS C@、OPS EXECUTE、IO DEFER | 直接native化の主候補にならない |
| PSG CHANNEL-SAMPLE/GAIN/SAMPLE | locals、レジスター/波形メモリー、除算、PCM callback | 水準をL1に変えるだけで主負荷が移る根拠がない |
| 描画・色・sprite合成 | 配列/byteアクセス、locals、制御語と依存closure | 同様。純整数小語が一部認証されても総時間改善は別途必要 |
| 純粋な長い整数スタック語 | allowlistのみ・localsなし・静的依存なら可能性あり | 証明用entry数で実進入を確認できる限定候補。既存通常inlineとの比較が必要 |

CPUの主経路は [cpu.fs](/home/fuk/source/forth/PCENGINEemu/emu/pce/cpu.fs:15)、[bus.fs](/home/fuk/source/forth/PCENGINEemu/emu/pce/bus.fs:20)、PSGは [psg.fs](/home/fuk/source/forth/PCENGINEemu/emu/pce/psg.fs:100)で確認した。Pongの乱数更新待機はRAM副作用があるため、native不適格を理由に待機ごと省くこともできない。

通常inlineは [inline_calls.zig](/home/fuk/source/zig/ForthSigma/src/core/inline_calls.zig:5)の `max_body=4`、localsなし、直線的短語のコピーである。通常ビルドでは利用され、profile/trace/coverageは呼出し保持のためinlineを止める。nativeの進入条件も計数実行で変わるので、計測用profileの速度や命令割合を通常native実行の証拠に転用しない。

後続#2175を行う場合は、外部既定Sigmaを置き換えず、プロジェクトbuild配下の隔離copyで同じsourceから生成する。現機構のままの限定試作なら、まずproof付き実行のPC-ENGINE対象語entry/Op数を確認し、別のproofなし実行で同じバイナリの `--no-native-code` 対照を取る。entryが0なら「ONにした」だけの速度差をnative効果と呼ばない。現時点では一般CPU高速化の主要案として採用する根拠がなく、Sigma側の新設計やallowlist拡大は今回の作業範囲に含めない。
