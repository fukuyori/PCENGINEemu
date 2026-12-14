# 取得窓と共有busへ渡す採用範囲

2026-12-14、#2125。[固定資料の比較](sprite-fetch-window.md)と[7本の自作ROM](sprite-fetch-rom.md)を基に初期接続モデルを決める。実機比較は実施しない。資料間の差を新しい未確認項目へ変換せず、下記の参照選択と対象外条件に分ける。

窓は候補A、`H=8d(HSW+HDS+2)`、`B=H-16d`、`F=H+Wd`、前行原点の`(F,1365+B]`を選ぶ。通常の固定設定で`0<=B<F<1365`、crop前W<=512、表示区間が同一frame内へ収まる場合に限る。/3の別原点補正やHSYNC8dotの追加減算は行わない。headerのframe/line/generationで最初・最後の表示行も識別する。

共有busは候補Dの予約区間を選ぶ。必要部分数×SM costで占有する期間とCPUのline内dot区間が重なるときCPUを停止する。SFのexact-master readとCPUのendpointが異なる場合も、最終readの帰属dot終端まで所有を持ち越す。同じmasterのLAST-OWNEDだけで仲裁せず、未要求/prefix/suffixを含む全経路で同じcalendarを進める。

**SFをDMAより優先する規則は採用しない。** 固定MiSTerはSAT DMA→VRAM DMA→sprite→CPUで、他参照も一律SF最優先を支持しない。初期接続はDMA非競合行を対象とし、開始前のDMA active、窓途中のDMA開始、途中の分周/水平設定等の変更ではその行のtimed取得を取り消して従来描画へfallbackする。既に実行したread・CPU待ち・bus履歴は巻き戻さず、この描画fallbackを旧bus状態との同値とは呼ばない。直前readの所有は取消し後も帰属dot終端まで保持し、後から開始したDMA/CPUへ同じslotを二重に渡さない。

これはDMA競合時の部分面再取得や実機波形を再現したという採用ではない。DMAでSF時計を止めて窓を延長したり、read後にopenbusを元へ戻したりしない。通常のDMA/SATB/CPU待ち自体は既存経路を維持する。将来の競合モデルを黙ってSF最優先にせず、この初期モデルの範囲を文書へ残す。

初期接続では取得開始から対象行latchまでの表示許可・幅・SM・水平設定を保持する。途中変更等で捕捉条件が一致しない行、無効な行ID、範囲外水平設定は従来描画を使い、古いbankを表示しない。palette/白黒は取得wordから分離し、既存の時刻付き色履歴で描画する。

完全取得した部分だけをcacheから描く。不足maskを残すが、不足ORの新規dot、odd blank破損、partial面残像、外部sync打切り/内部再表示は今回の対象外とする。16枠評価ORと取得不足を混同せず、既登録#2131の採否へつなぐ。

後続は#2127の行接続→#2128の全bus経路/所有→#2129のbatchとWAIT期限→#2130の統合回帰。prototypeを任意に有効化して段階検証し、標準経路への採用は統合回帰後に行う。#2129ではSF予定開始/終了/read/cache交換の期限、または安全なscalar fallbackを両engineに適用する。
