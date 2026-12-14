# 初期版終了までの登録済み工程

登録済み残工程: **93タスク（18工程群）**。先行実装の2098/2099は別に管理する。

2026-12-14 11:51 JST時点: #2098 AUTO再判定・#2099 純decode分離は全回帰・長時間性能測定を完了。#2201 白黒mode定義調査はdma_researchが11:48〜11:52に並行実施して完了。次は#2113 descriptor契約、#2150/#2151性能基準、#2202/#2203白黒実装・検証など、依存を満たす登録済みタスクから進める。実際の完了状態はtqueのauto集計で確認する。

対象は通常HuCard・NTSC・標準1pad。CD-ROM²/SuperGrafx/特殊mapper/ZIP/状態保存/マルチタップ/物理gamepadは初期版の終了条件に含めない。

すべて進捗auto。担当・依存・完了条件を先行登録し、着手時にJST開始/終了予定を表示、30分以上ならさらに分割する。未知の実機挙動は調査→採用/保留→対応範囲確定へ分け、未確認を合格にしない。

```mermaid
flowchart TD
  Current[現在のAUTO再判定・純decode] --> Graphics[descriptor・cache・取得clock・bus統合]
  Current --> Perf[profile・待機loop加速・合成・native採否]
  Graphics --> Compat[H/V・白黒・音源・ROM対応表]
  Perf --> Speed[3ROM実時間比の判定・達成確認]
  Speed --> Audio[queue・pacing・連続音声]
  Compat --> Final[最終固定版の回帰・文書・総合判定]
  Audio --> Final
  Final --> Push[最終commit・push・remote一致]
```

## 工程一覧

| 工程 | 登録タスク | 担当 | 前提 |
| --- | --- | --- | --- |
| 映像1 | #2112 [P] スプライトdescriptorと静的cacheを実装・検証 | dma_research | #2099 |
| 映像2 | #2118 [P] 明示窓によるsprite取得clockを実装・検証 | dma_research | #2112 |
| 映像3 | #2122 [P] 取得窓・競合優先・不足時の採用範囲を確定 | dma_research | #2112 |
| 映像4 | #2126 sprite取得をtimed描画と共有busへ統合 | dma_research | #2118, #2122 |
| 映像5 | #2131 [P] fetch不足IRQとodd blankの再現範囲を確定 | dma_research | #2122 |
| 映像6 | #2135 [P] 表示ラッチとCPU VRAM待ちの残差を検証 | dma_research | なし |
| 音源精度 | #2139 [P] PSG混在modeと音源比較の対応範囲を確定 | scroll_rom | なし |
| 互換性 | #2145 利用可能ROMの最終互換性と対応表を確定 | メイン | #2126, #2131, #2135, #2139, #2200 |
| 性能1 | #2149 [P] 最終性能改善の基準と残負荷を固定 | homebrew_research | #2098, #2099 |
| 性能2 | #2153 [P] 待機loop加速の副作用と停止境界を確定 | homebrew_research | #2149 |
| 性能3 | #2158 BRA self待機加速を実装・採否判定 | homebrew_research | #2153 |
| 性能4 | #2163 VDC status待機加速を実装・採否判定 | homebrew_research | #2158 |
| 性能5 | #2168 [P] sprite非表示rowの合成fastpathを比較 | dma_research | #2149, #2099 |
| 性能6 | #2173 [P] Sigma native-code試作の利用可否を検証 | homebrew_research | #2149 |
| 性能判定 | #2177 代表ROMの実時間性能を判定 | メイン | #2163, #2168, #2173, #2126, #2200 |
| 音声統合 | #2180 音声供給とpacingを実時間速度で仕上げる | homebrew_research | #2177 |
| 最終工程 | #2187 最終統合・初期版の終了判定 | メイン | #2145, #2180, #1893 |
| 映像7 | #2200 [P] VCE白黒出力と制御変更を実装・検証 | dma_research | なし |

P13とP14はP12初期統合後に並行可能とし、粗いP14→P13依存を解除した。最終統合はP13と性能/音声の達成を待つ。

## 終了を止める判定

- **#2194**: 3代表ROMの実時間比>=1.0。未達なら未完了のまま、profile/具体的改善タスクへ戻る。
- **#2186**: 定常音声供給・queue・pacing・API異常の終了基準。prerollで生成不足を隠さない。
- **#2192**: 互換性、全回帰、対応/未対応/未確認、文書を総合判定。
- **#2193**: 最終commit/pushとremote一致。

## 詳細な子タスク

各工程の未着手タスクは以下のとおり。[機械可読の対応表](tque-roadmap.json)にも保存。性能案が不採用でも、その判断は記録して次候補へ進む。最終実時間gateは実際に達成するまで完了にしない。

### #2112 [P] スプライトdescriptorと静的cacheを実装・検証

- **#2113 descriptor捕捉時の行ID・SATB・SM・表示許可を定義**（dma_research、依存: #2099）
  完了条件: frame/行世代、捕捉値、raw/timed APIの境界、RESET時の無効化を仕様化。

- **#2114 [P] SAT順16部分descriptorと反転・cropを実装**（dma_research、依存: #2113, #2099）
  完了条件: wide残1枠・画面外/透明の枠消費・全高さ・画面halfとpattern halfを保持。

- **#2115 [P] descriptorの独立幾何期待値を検証**（scroll_rom、依存: #2113, #2099）
  完了条件: 0/1/15/16/17枠、wide/反転/画面外/全高さを独立表と照合。

- **#2116 [P] 行世代と面mask付きdouble cacheを実装**（dma_research、依存: #2114, #2115, #2099）
  完了条件: 未取得と値0を区別し、封印後のVRAM/SAT変更が取得値を変えない。

- **#2117 [P] 静的snapshotと旧描画の画像・状態を照合**（scroll_rom、依存: #2116, #2099）
  完了条件: priority/collision/palette event/行不一致/前frame残存/RESETを比較。読出し数の変化を別に記録。

### #2118 [P] 明示窓によるsprite取得clockを実装・検証

- **#2119 [P] 面read順と取得maskのclock進行を実装**（dma_research、依存: #2112）
  完了条件: 入力窓でSM別整列scheduleを進め、read edge所有と完了状態を返す。実機未確定の窓は固定しない。

- **#2120 [P] read境界・途中write・openbusを独立検証**（scroll_rom、依存: #2112）
  完了条件: edge直前/一致/直後、非選択面未読、read後write不反映、未搭載VRAMを照合。

- **#2121 1masterと任意chunkの取得状態を照合**（メイン、依存: #2119, #2120, #2112）
  完了条件: /2,/3,/4、窓端点/行境界のcache/mask/read列/所有者が一致。

### #2122 [P] 取得窓・競合優先・不足時の採用範囲を確定

- **#2123 [P] 水平設定と取得窓の一次資料・固定参照を照合**（dma_research、依存: #2112）
  完了条件: 通常設定、pre-visible、最初/最終表示行の窓候補と参照差を表にする。HSYNC禁止の二重減算を避ける。

- **#2124 [P] 取得不足と評価上限を分ける観測ROMを準備**（scroll_rom、依存: #2112）
  完了条件: SM/分周/blank幅と実write時刻を記録し、16枠超過と短blankを別試行にする。

- **#2125 取得窓と優先順の採否・未対応条件を決定**（メイン、依存: #2123, #2124, #2112）
  完了条件: 一次確定/参照選択/未確認を分け、限定採用または保留理由を明記。未測定値を推定実装しない。

### #2126 sprite取得をtimed描画と共有busへ統合

- **#2127 行cache交換と最初・最後の表示行を接続**（dma_research、依存: #2118, #2122）
  完了条件: 対象frame/行IDで交換し、paletteは取得wordと分離。stale cacheを出さない。

- **#2128 CPU待ち無し・prefix・suffixの取得進行を接続**（dma_research、依存: #2127, #2118, #2122）
  完了条件: 全bus進行経路とCPU/DMA優先を選択表どおり接続。最終read edgeの二重割当てを防ぐ。

- **#2129 [P] sprite予定と実行中のbatch期限を接続**（homebrew_research、依存: #2128, #2118, #2122）
  完了条件: 開始/終了/read/cache交換の期限、または安全なscalar fallbackを実装。

- **#2130 timed取得のROM・chunk・公開APIを回帰検証**（scroll_rom、依存: #2128, #2129, #2118, #2122）
  完了条件: STEP/zero/THROW、CPU pending有無、BSY意味、十分な窓の期待画像を検証。新busを旧pixel読出し列だけで正当化しない。

### #2131 [P] fetch不足IRQとodd blankの再現範囲を確定

- **#2132 [P] partial取得・CGX・odd blankの再現条件を整理**（dma_research、依存: #2122）
  完了条件: ROM条件/固定参照の差/実機未取得事項を記録し、不足ORと既存16枠IRQを分離。

- **#2133 不足時動作の採否と制限を確定**（メイン、依存: #2132, #2122）
  完了条件: 確定範囲の変更を選び、未確認のpartial出力/IRQ dot/odd phaseは保留または未対応と明記。

- **#2134 採用した不足動作と既存IRQを回帰検証**（scroll_rom、依存: #2133, #2122）
  完了条件: 採用変更のみ独立期待値で検証。保留なら非変更・制限・判断根拠を照合する。

### #2135 [P] 表示ラッチとCPU VRAM待ちの残差を検証

- **#2136 [P] CPU_Testの起動条件と比較画像を揃える**（scroll_rom、依存: なし）
  完了条件: ROMhash、cold start/メニュー、SSDS3/他emulator資料を区別して同条件比較表を作る。

- **#2137 [P] latchとCPU VRAM待ちの境界掃引ROMを追加**（dma_research、依存: なし）
  完了条件: BXR/BYR/MWR/分周/ポートwaitの前後を実write時刻と画像で観測し、未確認位相を分類。

- **#2138 位相・初期遅延の採用値と残制限を確定**（メイン、依存: #2136, #2137, #2197, #2198, #2199）
  完了条件: 資料/実測/参照の根拠を残し、確定変更は回帰、未確認は対応表へ。

- **#2195 [P] VDC/VCE同期とH/V設定の捕捉条件を定義**（dma_research、依存: なし）
  完了条件: 水平/垂直counter、262/263行、register反映時期と未確認設定を一次資料/固定参照から整理。

- **#2196 確認した水平設定ラッチと同期を実装**（dma_research、依存: #2195）
  完了条件: 採用した通常H設定を実装し、無効設定の扱いと実機未確認端点を明記。

- **#2197 確認した垂直設定ラッチと同期を実装**（dma_research、依存: #2196）
  完了条件: 採用したVBlank/可視行設定を実装。最初/最後の表示行とframe交替を保持。

- **#2198 [P] H/V設定変更と262/263行の独立ROMを検証**（scroll_rom、依存: #2195）
  完了条件: 反映前後・初期値・RESET・RCR/IRQ・分周を独立期待値で比較。

- **#2199 [P] DRAM refreshと無効timing設定の対応範囲を確定**（dma_research、依存: なし）
  完了条件: 根拠不足の挙動を推定実装せず、対応/未対応/参照選択の範囲を記録。

### #2139 [P] PSG混在modeと音源比較の対応範囲を確定

- **#2140 [P] 再生中wave書込みとDDA遷移のROMを検証**（scroll_rom、依存: なし）
  完了条件: 非対称wave、書込位相、ON/DDA遷移ごとのregister列・PCMと採用モデルを照合。

- **#2141 [P] DDA・noise・LFO混在の独立ROMを検証**（scroll_rom、依存: なし）
  完了条件: 勝者/可聴source/TRG/ON解除とnoise自由走行を分離。未定義freq0を正規動作の合格にしない。

- **#2142 [P] 音量・左右balance・DC・帯域の比較手順を固定**（scroll_rom、依存: なし）
  完了条件: gain sweepと中心値stepを測り、デジタル参照と実機/ADC録音の評価を区別。

- **#2143 [P] 実機録音・実出力の取得可否と比較資料を確認**（scroll_rom、依存: なし）
  完了条件: 正当入手資料/測定環境/個体条件を記録。取得できなければ未確認として残し、一致を捏造しない。

- **#2144 PSGの採用モデルと実機未確認項目を確定**（メイン、依存: #2140, #2141, #2142, #2143）
  完了条件: 確定した不具合だけ修正し、PCM全参照・混在ROMを回帰。analog/revision/未定義設定の制限を明記。

### #2145 利用可能ROMの最終互換性と対応表を確定

- **#2146 [P] CPU_Test全16ページを同条件で最終検証**（scroll_rom、依存: #2126, #2131, #2135, #2139, #2200）
  完了条件: 670frames、設定/ROMhash/画像/境界値を保存。意図したtiming変更は根拠付き期待値で判定。

- **#2147 [P] freem pongの入力・再現性・継続動作を最終検証**（homebrew_research、依存: #2126, #2131, #2135, #2139, #2200）
  完了条件: 同じ入力列のcold start/RESET/長期状態、RUNの既知multi-pad制限とsoftware stubを区別。

- **#2148 標準HuCard対応表と未対応条件を確定**（メイン、依存: #2146, #2147, #2126, #2131, #2135, #2139, #2200）
  完了条件: 提供/合法ROMの起動・入力・画像・音声の合否をまとめ、市販未試験や対象外機能を合格にしない。

### #2149 [P] 最終性能改善の基準と残負荷を固定

- **#2150 [P] CPU・I/O・描画・PSGの残負荷を再計測**（homebrew_research、依存: #2098, #2099）
  完了条件: 3代表ROMでnormal buildの分解・呼出し・待機loop率とsource/Sigma hashを保存。

- **#2151 [P] 旧scalar oracleと採用判定の代表ROMを固定**（scroll_rom、依存: #2098, #2099）
  完了条件: CPU全状態・callback・bus・画素・PCM、通常window/音声・steady/起動込みの比較条件を固定。

- **#2152 性能の採用基準と不採用時の分岐を確定**（メイン、依存: #2150, #2151, #2098, #2099）
  完了条件: 通常ROM退行/意味差ならその案は保留。次候補へ進み、目標未達なら追加profileへ戻る条件を記録。

### #2153 [P] 待機loop加速の副作用と停止境界を確定

- **#2154 [P] BRA selfとVDC pollのCPU状態遷移を定義**（homebrew_research、依存: #2149）
  完了条件: PC/flags/OPCODE/TRANSFER/STEP_START/CYCLES、IRQ/SR ACK、default hook、sample/timer/line/DMA期限を定義。

- **#2155 [P] ROM自己書換え・MPR・RESET時の認識失効を定義**（dma_research、依存: #2149）
  完了条件: 初版cache無しまたは失効条件、非適格/foreign hookでのfallbackを仕様化。

- **#2156 [P] 待機加速の独立状態・停止境界ROMを準備**（scroll_rom、依存: #2149）
  完了条件: 周期途中event、速度変更、IRQ解除、ACK/flags、公開hook/例外観測をscalar oracleと比較可能にする。

- **#2157 待機加速の採用可能範囲を決定**（メイン、依存: #2154, #2155, #2156, #2149）
  完了条件: 副作用無しを証明できるpattern/状態だけ採用。pattern不一致/未確認時は旧loopへ。

### #2158 BRA self待機加速を実装・採否判定

- **#2159 安全なBRA self認識とfallbackを実装**（homebrew_research、依存: #2153）
  完了条件: fetchが副作用を持たないmapping、steady CPU状態、IRQ/期限条件を確認し、不一致は元処理。

- **#2160 BRA反復のCPU状態とclock一括進行を実装**（homebrew_research、依存: #2159, #2153）
  完了条件: 全iteration分のCPU状態/last step値とmasterを保持し、次eventを跨がない。

- **#2161 [P] BRA加速の全状態・event境界を独立検証**（scroll_rom、依存: #2153）
  完了条件: 初回/steady/IRQ/速度/全event/PCM例外/targetを旧scalarと比較。

- **#2162 BRA加速の通常build性能と採否を記録**（メイン、依存: #2160, #2161, #2153）
  完了条件: 通常ROM退行・意味差無しを確認。失敗は不採用理由を残し次候補へ。

### #2163 VDC status待機加速を実装・採否判定

- **#2164 VDC status pollの認識・ACK安全条件を実装**（homebrew_research、依存: #2158）
  完了条件: LDA/AND/branchのmapping・status/BSY/IRQ条件・読出し副作用を検証し、不一致fallback。

- **#2165 poll反復のflags・PC・cycle進行を実装**（homebrew_research、依存: #2164, #2158）
  完了条件: 最終flags/PC/OPCODE/STEP_STARTとI/O waitを保持、event前で打切り。

- **#2166 [P] pollのIRQ・ACK・再bind・自己書換えを検証**（scroll_rom、依存: #2158）
  完了条件: masked/unmasked IRQ、消えるstatus、MPR/ROM変更、hook/callback、全STATEを独立比較。

- **#2167 poll加速の互換性・性能と採否を記録**（メイン、依存: #2165, #2166, #2158）
  完了条件: CPU_Test・通常demo・homebrewで同値性と実時間への寄与を比較し、非採用なら理由を残す。

### #2168 [P] sprite非表示rowの合成fastpathを比較

- **#2169 [P] 評価・取得・描画を省略しない短絡条件を定義**（dma_research、依存: #2149, #2099）
  完了条件: sprite無し判定と評価/overflow/collision/SATB進行を分離し、palette eventの扱いを定義。

- **#2170 sprite無しrowのpixel合成を短絡**（dma_research、依存: #2169, #2149, #2099）
  完了条件: 取得や評価は維持し、indexed/RGB row生成だけを最適化。

- **#2171 [P] 全画素・状態・VRAM read列を旧版と照合**（scroll_rom、依存: #2169, #2149, #2099）
  完了条件: palette events、offscreen/透明sprite、全mode/分周で独立画像とstateを照合。

- **#2172 合成fastpathの通常build性能と採否を記録**（メイン、依存: #2170, #2171, #2149, #2099）
  完了条件: normal/多sprite/音声ROMで測り、不利なら保留。

### #2173 [P] Sigma native-code試作の利用可否を検証

- **#2174 native-code機能・命令coverage・制約を確認**（homebrew_research、依存: #2149）
  完了条件: release既定で無効のprototypeを既存Sigmaと区別。対応word/EXECUTE/locals/例外を確認。

- **#2175 隔離copyで対応buildと最小試験を実行**（homebrew_research、依存: #2174, #2149）
  完了条件: 外部のSigma作業ツリーや既定実行環境を変更しない。利用不可も根拠付き結果とする。

- **#2176 native利用の同値性・速度・採否を確定**（メイン、依存: #2175, #2149）
  完了条件: 実用可能なら固定oracle比較、不可ならForth案を継続。試作を必須依存環境へ無断置換しない。

### #2177 代表ROMの実時間性能を判定

- **#2178 3代表ROMの起動込み・定常速度を測定**（メイン、依存: #2163, #2168, #2173, #2126, #2200）
  完了条件: demo/six-waves/freem pongを通常window/音声経路とcoreで測り、各3回・600frame・hash・状態を保存。

- **#2179 実時間比の合否と未達時の次工程を判定**（メイン、依存: #2178, #2163, #2168, #2173, #2126, #2200）
  完了条件: emulated master時間/wall>=1.0（約60fps）をROM別に判定。未達ならprofileへ戻し具体的な追加taskを登録、単なるframe skipで達成扱いにしない。

- **#2194 3代表ROMの実時間比1.0以上を達成確認**（メイン、依存: #2179, #2163, #2168, #2173, #2126, #2200）
  完了条件: 3ROMすべて実時間比>=1.0を確認。未達は未完了に保ち、追加profile/改善へ戻る。

### #2180 音声供給とpacingを実時間速度で仕上げる

- **#2181 連続音声の合格基準と測定範囲を固定**（homebrew_research、依存: #2177）
  完了条件: steady queue/empty episode/deadline drift/APIエラー閾値、startup/drain除外、物理xrun/聴感未確認を区別。

- **#2182 preroll・queue水位・pacingを調整**（homebrew_research、依存: #2181, #2177）
  完了条件: 生成不足をbuffer増大で隠さず、実時間比達成後の書込み/待ち/遅延を調整。

- **#2183 波形ROMで10分連続再生を測定**（メイン、依存: #2182, #2177）
  完了条件: queue/engine episode/PCM量/壁時計ずれ/APIエラーを記録。実時間未達なら未完了のまま性能工程へ戻す。

- **#2184 DDA・noise・LFO ROMで連続再生を測定**（メイン、依存: #2183, #2177）
  完了条件: 追加10分の供給/遅延と混在modeを確認し、物理出力未確認を合格にしない。

- **#2185 [P] 実出力・聴感確認の結果と未確認を整理**（scroll_rom、依存: #2181, #2177）
  完了条件: 利用可能な録音/機器で結果を取得し、無い場合は環境と未確認範囲を明記。

- **#2186 実時間生成・音声供給の終了条件を確認**（メイン、依存: #2184, #2185, #2177）
  完了条件: 3代表ROMの実時間比>=1.0、定常queue供給とAPI異常無しを確認。未達なら完了にせず測定/性能taskへ戻す。

### #2187 最終統合・初期版の終了判定

- **#2188 検証対象のcode・Sigma・ROM・設定を固定**（メイン、依存: #2145, #2180, #1893）
  完了条件: 成果物hash、対応機種/OS/ROM/既知制限、依存とsourceを固定。

- **#2189 [P] 最終candidateの全自動回帰を実行**（scroll_rom、依存: #2188, #2145, #2180, #1893）
  完了条件: CPU参照627508の除外条件、自前/ROM/全state/PCM/画素を固定candidateで検証。

- **#2190 [P] 冷起動・RESET・終了・再起動・異常cleanupを検証**（homebrew_research、依存: #2188, #2145, #2180, #1893）
  完了条件: 実入力、WAV、PCM busy/stale/error、hook/handle残存無しを最終codeで確認。

- **#2191 [P] 実行手順・対応表・性能・制限・出典を更新**（dma_research、依存: #2188, #2145, #2180, #1893）
  完了条件: 第三者ROM非同梱、合法入手/自作生成、再現build/test、未対応と未測定を明記。

- **#2192 初期対応範囲の完了条件を総合判定**（メイン、依存: #2189, #2190, #2191, #2186, #2145, #2180, #1893）
  完了条件: 互換性・性能/音声・全回帰・文書を照合。未達を合格にせず必要な追加taskを登録。

- **#2193 最終commit・pushとremote一致を確認**（メイン、依存: #2192, #2145, #2180, #1893）
  完了条件: 承認済み範囲をcommit/pushしHEAD一致・作業tree・tque記録を確認。

### #2200 [P] VCE白黒出力と制御変更を実装・検証

- **#2201 [P] 白黒modeの色変換と制御反映を定義**（dma_research、依存: なし）
  完了条件: 全512色、制御bit、midline反映の一次資料/固定参照と採用値を記録。

- **#2202 白黒色変換と制御eventを実装**（dma_research、依存: #2201）
  完了条件: 既存palette履歴を保ち、全palette再書換えでevent上限を誤消費しない。

- **#2203 [P] 白黒512色と制御切替え前後の画素を検証**（scroll_rom、依存: #2201）
  完了条件: 通常色/白黒/元へ復帰、書込phase前後、既存色ROMと分周副作用を照合。

- **#2204 VCE変更の回帰と採用範囲を確定**（メイン、依存: #2202, #2203）
  完了条件: 通常色の画像と性能を保ち、白黒の独立期待値を確認。
