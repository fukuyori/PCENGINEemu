# エミュレーター側の追加案の選別結果

2026-12-17、#2924。作業4「未検討の具体案だけを選別する」。対象はWindows/After Burner IIのForthコードである。試作・追加profile・速度測定は行わず、既存の文書・生成器・Git履歴・現行コード・保存済み測定を照合した。Sigma本体の高速化は調べていない。

同日、利用者が「これで終了する」「すべて完了にして」と指示したため、この選別をもって検討終了。追加の試作・測定は予定しない。関連タスクの完了は検討の終了を表し、未実施作業や速度改善の成功を意味しない。

## 結論

**現時点で作業5の隔離試作へ進める候補は選定しなかった。** 描画に新しい切り口と既存案の小拡張は見つかったが、通常core速度比1.10以上、主対象の実時間比1.0以上につながる効果の根拠は不足している。効果を実測して0と判定したのではなく、実装前の選別で継続条件を満たす見込みを示せなかったという判断である。

基準は[Windows直列再測定](windows-speed-remeasurement.md)の通常実時間比約0.572、必要速度比約1.749。目標を下げたり、他ROMの改善へ主対象をすり替えたりしない。既存の[採否一覧](emulator-optimization-inventory.md)の候補は、そのまま新案として数え直さない。

## 調べた新しい切り口

### 1. spriteの可視区間を先に決める

確認済み: [DRAW-SPRITE](../../emu/pce/video.fs)は選択された16/32画素をloopし、毎画素 `screen-x 0 crop-width WITHIN` で描画可否を判定する。crop外ではVR@を実行しない。静的cache側のSC-DRAW-PARTも同様の画素内判定を持つ。

案: 正常な幅に限り、選択済みの画素数NとX位置から、表示する元の画素indexの区間を先に決める。開始を `clamp(-xx, 0, N)`、終端を `clamp(crop-width-xx, 0, N)` とする方向である。区間内だけを元の順序で実行し、画素ごとの範囲判定を外す。これは既存の行base計算移動や、SPRITE-ROW?による縦範囲の事前判定とは異なる変更である。

保持する必要がある条件:

- 評価枠のcountとoverflowはclip前のまま。画面外spriteも枠を消費する。
- 横flipは元のindexから計算し、wide spriteの片側残存を維持する。
- crop外のVRAM readを増やさず、可視画素のread順・回数、collision/priorityを維持する。
- 空区間を正しくskipし、RAWな幅や不適格条件は従来経路に残す。符号付きmin/maxだけで、現行WITHINの任意入力の挙動を置換したと仮定しない。

新しさの確認: 今回参照した調査文書・隔離生成器・renderer/descriptor/cacheと関連Git履歴では、このloop区間化自体の比較・採否記録は見つからなかった。過去の全作業で未検討だったと保証するものではない。

※推測です: crop外の反復と可視画素の判定を減らせる可能性があるが、区間準備費用が加わる。VRAM read・decode・SP-LINE更新の本体は残る。対象ROMでの実際のcrop外反復数や、その処理時間は未計測であり、合格ラインを裏付ける速度見込みはない。**今回は試作候補へ選ばない。**

### 2. spriteの固定出力bitをloop外で組み立てる

確認済み: DRAW-SPRITEの新規entry書込みでは、palette shift、sprite色の256、priorityの1024、sprite 0識別の512を画素ごとに組み立てている。attrとsprite番号はそのDRAW-SPRITE呼出し内で固定されている。

案: これらの固定bitだけを呼出し内で一度作り、非透明色とのORに使う。既存entryの衝突判定や、VRAM read・色decodeは変えない。属性をdescriptorへ抽出する処理は既存のSD-SELECTにあるため、属性の事前抽出そのものを新案とはしない。今回の差分は通常rendererでのpacked出力bitの組立てを外へ出す部分に限る。

※推測です: 非透明で新規entryを書く画素では反復演算を減らせる可能性がある。一方、透明/既存entry/全画面外のspriteでも準備費用は発生し得る。対象ROMでの各枝の頻度と速度への寄与は未確認。既存案の小拡張であり、全体1.10倍や実時間到達につながる根拠は不足する。**今回は試作候補へ選ばない。**

## 他に確認して除外した案

| 案 | 選別結果 |
| --- | --- |
| BGの正常8画素tileだけを固定展開する | 既存の不採用案にfull8pixel/col0の分岐とBG-EIGHTがある。表を使わないloop展開という差は作り得るが、既存案の小拡張で、独立した大幅改善の根拠はない。[初回比較](forth-optimization-next.md)、[生成器](../../tools/forth_candidates.py) |
| FETCH16の同pageの2byteをまとめて読む | mapped FETCHの短縮と同じ領域であり、page/16bit境界・IO・callback/PC順序を保持する必要がある。既存FETCH案の派生を未検討の大きな候補として扱わない。[既存の契約](core-next.md)、[不採用理由](fetch-performance.md) |
| noiseの連続進行を多段更新でまとめる | NOISE-STEPの反復と同じLFSR/NOUT終端を得る方向は考えられるが、方式とraw状態の互換条件は未確定。下記の対象ROMの計数から大幅改善を示す根拠はなく、具体方式を試作する前に対象から外した。[現行PSG](../../emu/pce/psg.fs) |
| VRAM仲裁のservice edge集約、BLOCK-MOVE種別分離、永続cache/汎用命令列合成 | 既に未試作案として記録済み。新しい候補とは数えない。[既存一覧](emulator-optimization-inventory.md) |

## 保存済みの観測から分かる範囲

[frame121〜240の通常Forth profile](../measurements/windows-core-cost-profile.json)では、DRAW-SPRITE 123,329 calls、SPRITE-PIXEL 2,492,166 calls、DRAW-BG 26,880 calls、TILE-ROW 839,310 calls、FETCH16 473,608 calls、ADVANCE-NOISE 201,578 calls、NOISE-STEP 8,839 callsだった。これは呼出し回数であり、今回の2案が省ける演算数・処理時間ではない。NOISE-STEPのSELFは428,709、全SELFは2,487,964,971演算で、演算密度も主対象の大幅改善を示す材料にはならなかった。SELFをwall時間割合に換算しない。

既存の[描画除外診断](windows-core-cost-screening.md)では、通常比0.576、sprite除外0.733、BG除外0.640、最後の画素合成除外0.627。これらは画素やread等を変え得る診断で、厳密な高速化上限ではない。ただし局所的な条件・定数計算の移動だけで約1.75倍を期待する根拠も得られていない。個別の除外差や過去案の小改善を足し合わせて見込みを作らない。

今回の検索で独立した比較記録が見つからないことと、速度効果が有望であることは別である。新規性だけを理由に作業5へ進めない。

## 作業範囲と検証

確認範囲はエミュレーターのbus/cpu/system/video/psg/sprite descriptor/cache、既存改善文書、toolsの隔離生成器、関連Git履歴と保存済み測定。元のcore hashを固定manifestと照合し、文書の相対リンクを確認した。本体・設定・ツールは変更していない。新しい性能測定や動作同値性試験を実施済みとはしない。

Sigma側の新案探索は行っておらず、issueへ登録する新しいSigma高速化案もない。今回の作業4から作業5のタスクや試作を登録・開始していない。
