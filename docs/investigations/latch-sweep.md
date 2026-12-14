# ラッチとCPU VRAM待ちの境界掃引ROM

2026-12-14、#2137。開始17:24 JST、終了予定17:45 JST。自作ROMと独立画素式による採用モデルの確認で、実機測定ではない。本体変更なし。既存`scroll_demo.py`/`mwr_demo.py`へ任意NOP数・固定分周・consumer probeを追加し、既定引数で生成する4本の元ROMはbyte列が変更前と一致することを確認した。

## 条件と観測点

`tests/latch-sweep.py`はBXR、BYR、MWRのCM bitを、VCE分周/2,/3,/4とVRAM consumer probe有無で組み合わせる。各18groupはまずCPU書込phaseを測ってNOP中心を選び、中心前後を掃引する。consumer待ちでphaseが不連続になる場合だけ範囲を拡張し、全groupで対象境界の前後を確保する。固定source copyを使用し、元coreへtrace hookを加えない。

CPUはRCR80のIRQ後にNOPを実行し、BXR=8、BYR=0、またはCMをCG0からCG1へ切り替える。VB IRQでは次frame用に元の値へ戻す。HSR0202、64×32出力、HDE0/VCR3で、全0無効水平設定を使わない。分周は初期化時に設定し、そのROM内では固定する。

採用モデルの水平開始はH=48d。BXRのX捕捉はH−32d=16d、BYRのY捕捉はH−34d=14d、CMは次行の開始である。対象は表示行17付近。低byteと高byteは別々に記録し、同じ値のBYR高byteでもpendingを再設定する意味を独立oracleへ含める。書込phaseと捕捉phaseが一致する場合は、同期処理による捕捉が先、CPU書込が後という既存モデルを用いる。

traceはcopy内のVDC!を包み、実際の処理が終わった直後・MACHINE-IO!の後置固定waitより前のphaseを記録する。単にI/O命令の入口やreturnのMASTERを実commit時刻として転記しない。記録はframe/表示行/phase/低高port/byte値/追加wait累積/raw register。画像oracleは観測された捕捉値ではなく、byte値とwrite時刻表から独立にraw registerと各行のscroll/CMを再構成する。

consumer probeはMARR高byteでread要求を発行し、その直後のMARR低byteで先行readを待つ。issueは自身の要求を待たず、consumerの追加waitは3master単位。両操作のentry→returnは追加waitを除いて高速CPU5cycle=15masterであることを確認する。request後のMAWR/VRR/VWR全機能を新たに網羅したとはしない。

## 結果

最終実行は17:36:52 JSTまでに完了。94本の掃引ROM、192,512画素が全件独立期待値と一致。18groupすべてが境界前/一致または後を跨いだ。各groupの校正ROMには無traceのcontrolも与え、CPU/master/sample/wait終端と画像が一致した。追加issue/consumer assertも成功、全driverのstackは0。

下表の差分は最後に完成したframe4の低byte実commitについて、対象境界からのmaster差を列挙したもの。0は捕捉と同phaseで、そのwriteは次の対象へ反映される。consumerの待ち範囲は全記録frameにおける追加master数。

| 対象 | d | consumer | 境界差(master) | 追加wait(master) |
| --- | ---: | --- | --- | --- |
| bxr | 2 | なし | -11, -5, 1, 7, 13 | probeなし |
| bxr | 2 | あり | -14, 16, 16, 16, 16 | 0, 3, 6, 9, 12, 15, 18 |
| bxr | 3 | なし | -12, -6, 0, 6, 12 | probeなし |
| bxr | 3 | あり | 6, 6, 6, 6, 12, -21 | 9, 12, 18, 24, 30 |
| bxr | 4 | なし | -19, -7, -7, 5, 5 | probeなし |
| bxr | 4 | あり | -1, -1, -1, 8, 8 | 12, 15, 18, 24, 30 |
| byr | 2 | なし | -13, -7, -1, 5, 11 | probeなし |
| byr | 2 | あり | -10, 20, 20, 20, 20 | 0, 3, 6, 9, 12, 15, 18 |
| byr | 3 | なし | -12, -6, 0, 6, 12 | probeなし |
| byr | 3 | あり | -15, 12, 12, 12, 12 | 9, 12, 18, 24, 30 |
| byr | 4 | なし | -11, -11, 1, 1, 13 | probeなし |
| byr | 4 | あり | 7, 7, 7, 7, 7, 7, 16, -29 | 12, 15, 18, 24, 30, 36, 42 |
| cm | 2 | なし | -12, -12, 0, 0, 12 | probeなし |
| cm | 2 | あり | -15, -3, -3, 9, 9 | 0, 3 |
| cm | 3 | なし | -6, -6, 6, 6, 18 | probeなし |
| cm | 3 | あり | -9, -9, 3, 3, 15 | 9, 12 |
| cm | 4 | なし | -9, 3, 3, 15, 15 | probeなし |
| cm | 4 | あり | -21, -6, 3, 3, 3 | 12, 15, 18 |

例えば/3 BXR consumerはNOPを変えてもwriteが境界+6へ止まる区間があった。HSYNC/CPU枠と要求readyの関係であり、NOP数からwrite時刻が常に線形に変わると仮定してはいけない。そのgroupは境界−21も実際に観測して前後を確保した。これは実機の測定値ではなく現CPU queue/slotモデルの結果である。

## 対応範囲の分類

| 対象 | 分類 | 根拠・試験の範囲 |
| --- | --- | --- |
| BXR H−32d / BYR H−34d | 参照モデル | 本掃引で低高byteの実commitと各行全画素を照合。実機唯一の位相とは主張しない |
| CMの次行反映 | 参照モデル | 本掃引のCM0→1で行境界前後の全画素を照合。逆向きは既存tests/mwr.pyを維持 |
| MWR VM/SM/SCREENのVB捕捉 | 参照モデル・既存回帰 | 本掃引はCMを対象とし、VM/SM/SCREENは既存tests/mwr.fsのlatch確認へ分類。新たな全field境界ROM合格を主張しない |
| 固定分周/2,/3,/4 | 参照モデル | 全18groupに含む。clock単位と捕捉phaseをmasterへ変換 |
| MARR発行/consumer待ち | 参照モデル | 非blocking issue、追加3master刻み、固定penalty分離。VWR write経路・fast/slow機能は既存tests/vram-access.pyの範囲 |
| 転送中・midline分周切替えの正確な表示 | 非対応 | 固定分周の掃引から一般化せず、新たな挙動を推定実装しない |
| 外部同期・期間別H/V捕捉 | 登録済み#2195〜#2198 | 本掃引の固定設定で一般的なhorizontal/vertical counterを確定しない |
| refresh占有・無効timing設定の破損 | 非対応 | rootの既存対応範囲判断へ従い、新規の破損画像を生成しない |

従来の曖昧な「位相が未確認」という説明を、この参照モデル・非対応・登録済み工程の分類へ置き換える。新しい実機測定義務や追加の未確認taskは作らない。提供CPU_Testはrootの起動条件資料/既存診断比較に従い、この自作画像を実機goldenへ昇格しない。

## 再現と保存物

```sh
python3 tests/latch-sweep.py --sigma sigma
```

`build/latch-sweep/report.json`へ全ROM/PPM hash、18group、全write/issue/consumer時刻、終端値、source各file/Sigma/生成器/test hashを保存。sourceの無trace本体とtrace copyのhashを区別する。各.pce/.fs/.ppm/.logはbuild配下にあり、ユーザー提供素材を使用しない。現在の通常CPU/IO/VDC/VCE本体は変更していない。

今回の終端比較はframe/master/CYCLES/PC/sample/追加wait/stackとPPMで、全device内部変数を比較したという意味ではない。任意ROMの全互換性や物理画面/音声の品質を保証しない。
