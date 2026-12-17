# エミュレーター側の既存改善候補と採否

2026-12-17、#2923。対象はWindows上のエミュレーターForthコード。既存の調査・採否・現行コードを照合した一覧であり、新しい候補の選別・試作・測定は行っていない。Sigma本体の高速化調査は含めない。

現行coreは[固定manifest](../task-optimization-baseline.json)の `emu/pce/*.fs` と同じ。以前の文書に「次の候補」「既定OFF」「未反映」とあっても、その後の採用記録と現行コードを確認する。下表の採用は当時の条件での判断であり、今回のWindows/After Burner IIで各変更の単独効果を再測定した意味ではない。

## 現行コードに含まれる処理

| 系統 | 候補・処理 | 現行の扱いと根拠 |
| --- | --- | --- |
| CPU実行 | 命令ごとの保護をframe loop単位へ移す | 実装済み。公開MACHINE-STEPの保護は残す。[通常coreの改善](core-performance.md)、[system.fs](../../emu/pce/system.fs) |
| CPU/周辺 | VRAM要求の初期delay・HSYNC等のservice不能区間をまとめる | 実装済み。read優先、DMA最終edge排他を維持。[core-performance](core-performance.md)、[vram.fs](../../emu/pce/vram.fs) |
| CPU/周辺 | scalarと別のBATCH frame経路、AUTO分類と再probe | 採用済み。共通scalarへ毎命令の判定を追加した旧案とは別。FRAME-ENGINE=0。[二経路の採用](dual-frame-loop.md)、[再probe](auto-reprobe.md)、[frame.fs](../../emu/pce/frame.fs) |
| CPU待機 | ROM上のBRA selfの限定合成 | 採用済み。WAIT-ENGINE=0 AUTO。次event手前まで、公開STEP/不適格経路は従来どおり。[BRA採用](bra-acceleration.md)、[wait.fs](../../emu/pce/wait.fs) |
| CPU待機 | VDC pollの一時busy後の再試行 | 採用済み。POLL-ENGINE=0、POLL-RETRY=1。初回の既定OFFは後に更新された。[採用記録](forth-optimization.md)、[wait.fs](../../emu/pce/wait.fs) |
| CPU待機 | poll位置判定・mapping検査の重複を減らす | 採用済み。c5c5510で区間のoffset/基点検証へ整理。[後続採用記録](steady-71c73d6.md)、[wait.fs](../../emu/pce/wait.fs) |
| CPU待機 | 条件を限定したRAM flag待ちのSPIN合成 | 実装済み・既定有効（SPIN-ENGINE=0）。安定したLDA/CMP＋分岐と対応counterだけを扱う。単独のWindows速度採否は今回未測定。[README](../../README.md)、[wait.fs](../../emu/pce/wait.fs)、[独立試験](../../tests/spin-loop.fs) |
| 描画/BG | tile単位展開、行base・palette event有無の分岐移動 | 実装済み。全VRAM read列と画素を維持。[core-performance](core-performance.md)、[video.fs](../../emu/pce/video.fs) |
| 描画/sprite | 行にかからないspriteをDRAW-SPRITE呼出し前に除く | 採用済み。0dd255fのSPRITE-ROW?。後述の行base計算移動とは別。[後続採用記録](steady-71c73d6.md)、[video.fs](../../emu/pce/video.fs) |
| 描画/合成 | sprite評価countが0の行の合成短縮 | 採用済み。RENDER-FAST=1。sprite評価・read・collision等は省かない。[合成条件と採用](render-fastpath.md)、[video.fs](../../emu/pce/video.fs) |
| 描画/zero | clear済みzero tileの書込み、黒い非表示行の出力を省く | 採用済み。VIDEO-ERASE=1。[個別採用](forth-optimization.md)、[video.fs](../../emu/pce/video.fs) |
| 描画/solid | 色付き非表示行を完成済みprefixのMOVEで埋める | 採用済み。SOLID-RGBは正常幅だけに使用しevent等は従来経路。[比較と採用後回帰](forth-optimization-next.md)、[video.fs](../../emu/pce/video.fs) |
| 音声/tick | 次sampleに届かない短tickの除算を省く | 実装済み。大tickはsample単位の従来経路。[core-performance](core-performance.md)、[psg.fs](../../emu/pce/psg.fs) |
| 音声/mix | 値が厳密に0のchannelの左右GAIN計算を省く | 実装済み。sample生成とwave/noise/LFO進行は維持。[単独測定と参照比較](psg-zero-performance.md)、[psg.fs](../../emu/pce/psg.fs) |
| 音声/mix | register行参照とmaster balance等の共有 | 採用済み。a4d376aでCHANNEL-SAMPLE相当と左右gainを同じ行から計算。初回のgain共有単独見送りと区別。[後続の比較・採用](steady-71c73d6.md)、[psg.fs](../../emu/pce/psg.fs) |

上記はエミュレーターのForth側の機構であり、Sigma VM自体の改修ではない。条件付きSPINを、任意のRAM更新loopやPongの乱数処理の省略へ一般化しない。

## 不採用・見送り・既定OFFの候補

| 系統 | 候補 | 判断と根拠 |
| --- | --- | --- |
| CPU/FETCH | mapped memory経路の局所統合（local/stack案） | 全体寄与が小さく、CPU単独構成やIO callbackのPC/THROW順序を保つ負担に対し採用せず。[不採用理由](fetch-performance.md) |
| CPU/flags | NZのN/Z更新を一括化 | oracle・外部vectorsは成功したが通常測定は小差・範囲重なり。未反映。[比較と採否](forth-optimization-next.md) |
| CPU/IRQ | FI判定後のIRQ source空判定 | 状態試験成功、速度差は範囲重なりで見送り。現行のIRQ順序の正しさの修正とは区別。[比較と採否](forth-optimization-next.md) |
| 描画/BG | 64 KiB固定表で2画素ずつ展開 | demoで明確な退行。不採用。[比較と採否](forth-optimization-next.md) |
| 描画/合成 | BG全画素を書いてからspriteが勝つ画素だけ上書き | 既存合成との差が出ず戻した。[後続採用記録の末尾](steady-71c73d6.md) |
| 描画/sprite | 16画素片の行base計算をloop外へ移動 | golden/exact read列一致。Windows再測定のAfter Burner IIは1.016295倍で最低1.10倍未達。不採用。旧0.24%差を現在値としない。[現在の採否](windows-speed-remeasurement.md) |
| 音声/gain | PSG減衰index cache | 試作は既存。PCM/raw表/callback等を照合したが速度効果を確認できず、PSG-GAIN-CACHE=0。[個別測定と採否](forth-optimization.md) |
| 音声/gain | 初回のcacheなし左右gain共有単独案 | #2304では小差・範囲重なりで見送り。後のa4d376aはregister行処理等も合わせた別変更で採用済み。「gain共有は全部未実装」と読まない。[初回](forth-optimization-next.md)、[後続](steady-71c73d6.md) |
| CPU/周辺 | scalar共通経路へ判定を足す旧イベント集約試作 | 同値性を確認したがdemoで約1.4%退行し不採用。採用済みの別frame engineと区別。[旧試作](event-batching.md)、[後続](dual-frame-loop.md) |
| 描画/取得 | 既存timed sprite取得ST1の既定採用 | 実装・fixtureは既存。WindowsでST0より約4倍遅く、CPU待ち/PCM等の意味差もあり高速化として不採用。ST-ENABLED=0。[現在の採否](windows-speed-remeasurement.md)、[状態差](windows-sprite-model.md) |
| 音声/並列 | 既存タスク機能でPSG計算を分離 | Windows通常比約0.572、音声除外診断約0.627。目標に届く根拠がなくT01で見送り。k/固定費測定やworker核は未実施。[工程状態](../TASK_OPTIMIZATION_PLAN.md)、[現在値](windows-speed-remeasurement.md) |
| 描画/並列 | 既存タスク機能で映像計算を分離 | 描画除外診断約0.948、音声・描画除外約1.088。管理費用/意味保存込みで実時間へ届く根拠がなく、別実装計画へ進めず。[実施記録](task-optimization.md)、[現在値](windows-speed-remeasurement.md) |
| 周辺/zero | DEVICE-TICK 0を無条件にreturnする | scroll/DMAが動く公開操作の反例を確認済み。意味が変わるため採用しない。[観測と反例](device-tick-profile.md) |

「小差」「範囲の重なり」による見送りは、効果が数学的に0という証明ではない。今回の合格ラインを下げたり、同じ候補を根拠なく再試作したりしない。

## 既に記録された未検証・未試作の範囲

| 候補・範囲 | 確認済みのことと不足する根拠 |
| --- | --- |
| CPU VRAM仲裁を初期prefixの先のservice候補edgeまでまとめる | 初期delay/HSYNC prefixは実装済み。残り区間のread優先・DMA最終edge・取得所有等を保つ追加案は未試作で、通常速度の効果根拠なし。[#2892](windows-core-profile.md) |
| BLOCK-MOVEの種別判定をbyte loop外へ移す | 既に記録済み。TOTALはBUS/周辺/描画も含み、判定を外す削減量ではない。隔離比較は未実施。[#2892](windows-core-profile.md)、[120frame調査](windows-core-cost-screening.md) |
| 永続page/命令cache、汎用CPU命令列の合成 | HuC6280側の命令列をForthで処理する案で、Sigma VM命令の融合ではない。live MPR/公開配列変更/IO/IRQ/callback/例外の観測契約と、費用込みの大幅改善が未確認。既存BRA/POLL/SPINを未実装案として再提案しない。[既存候補の整理](windows-core-cost-screening.md) |
| 明示的な静的sprite snapshotの通常経路利用 | sprite-cache自体は実装・試験済み。read回数/VRAM-OPEN履歴が変わるため、従来rendererの意味保存と速度採用の根拠は別途必要。[cache設計](sprite-fetch-cache.md)、[既存評価](windows-core-profile.md) |
| 背景・合成のさらに広い統合/出力削減 | 除外診断は実施済みだが、意味を保つ具体的な書換えと効果は未検証。除外差を厳密上限や削減可能量にしない。[通常処理の調査](windows-core-cost-screening.md) |

この欄は既存の未確認事項の記録であり、実装予定・次の候補選定・新たな着手指示ではない。#2923では再評価や試作をしていない。

## 古い記録と現在の扱い

- Linux x86_64/Sigma 0.15.2等の過去の採否は、その当時のsource/設定/ROM条件での結果として読む。Windowsの期待速度へ流用しない。M5の過去記録を今回の測定条件に含めない。
- POLLの初回不採用は[初回評価](poll-validation.md)時点の結論。後にretryと位置判定整理が採用され、現行はPOLL AUTOである。
- [初回比較](forth-optimization-next.md)のgain共有見送りだけでは、後続のregister行共有の現在状態を説明できない。現行コードと[後続採用記録](steady-71c73d6.md)を照合する。
- 採用済みSPRITE-ROW?の事前判定と、今回不採用のsprite行base計算移動を混同しない。
- Windowsの行base/ST0-ST1/基準値は[直列再測定](windows-speed-remeasurement.md)を現在値とする。以前の速度データは履歴で、画像/state/PCM等の検証とは別に扱う。
- 過去の[既存native機能の適用評価](sigma-native-trial.md)は進入0で見送り済み。新しいnative backend開発やSigma VM高速化の計画に転用しない。[今回逸脱したVM調査](windows-sigma-vm-sampling.md)と関連7JSONは対象外参考であり、本一覧の改善成果には数えない。

目標はWindows/After Burner IIの意味を維持した実時間到達。最低速度比1.10、最終実時間比1.0等の[合格ライン](../TASK_OPTIMIZATION_PLAN.md)を維持する。今回行ったのは文書・tque・既存候補の整理までであり、速度改善や全回帰の新しい成功を報告する作業ではない。

後続の作業4は#2924で別に実施した。[追加案の選別結果](emulator-new-candidate-screening.md)では、spriteの可視区間化・固定出力bitの組立て等を照合したが、合格ラインへつながる効果根拠がなく試作候補は選定しなかった。これは上記#2923の既存採否を変更するものではない。
