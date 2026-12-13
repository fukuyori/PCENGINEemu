# PSGの一次資料・混在モード・アナログ精度の検証範囲

調査日: 2026-12-13。タスク [P] #1937（子 #2035 / #2036）。開始21:06 JST、終了予定21:30 JST。

今回の成果は資料照合と後続検証の設計であり、音源のアナログ再現や実機一致の完了ではない。本体、テスト、第三者ROMは変更・実行していない。機能モデルはcommit `c443301`の`emu/pce/psg.fs`に固定して読む。同ファイルのSHA-256は`d445860e4feb93ab6d2de629f3dc6e2f570c0fba18dbaa71346b962289fa712e`。現行の既存検証記録・参照Pythonも読み取り照合した。

## メーカー資料を取得して確認した範囲

[HuC6280 CMOS Programmable Sound Generator Manual（PDF）](https://blockos.org/releases/pcengine/documentation/HuC6280%20-%20CMOS%20Programmable%20Sound%20Generator%20Manual.pdf)を直接取得できた。934,252 bytes、14 PDFページ、SHA-256 `2f463fd388cd64bc1bef79d259cf456c2c6d4bd8aaba25918b71f2443af6c04b`。参照用コピーはGit対象外の`build/psg-research/psg-manual.pdf`に保存した。PDFテキスト抽出に加え、下記のページ画像も確認した。印刷脚注のPS/P8等はOCRで揺れるため、ここでは表紙を1とするPDFページ番号を使う。

| PDFページ | 確認箇所 | 採用モデルとの関係 |
| --- | --- | --- |
| 5〜7 | R4の4モード、アドレスカウンタ初期化、波形書込手順、DDA時の波形RAM不変 | 通常の波形とDDAラッチの分離を支持。再生中のR6書込みの全副作用までは確定しない |
| 8〜10 | R7、LFOのTRG・両ch有効条件・sourceの発音、変調値と0/2/4bitシフト | source自動消音なし、倍率1/4/16を支持 |
| 11 | 波形・LFO・noiseの周波数式 | 通常のクロック比は整合。一方、波形周波数値0は使用禁止、noiseの5bit補数0は未定義と記載。現在のゼロ周波数/最高noise設定のモデルを確定する根拠にはしない |
| 12 | AL約1.5dB、左右/全体約3dB刻み、約45dBの出力範囲と漏れの可能性 | デジタルの厳密なゲイン表・完全ゼロ・アナログ漏れまで同一とは扱わない |

[Internet Archiveの同資料OCR](https://archive.org/stream/PCEDev/HuC6280%20-%20CMOS%20Programmable%20Sound%20Generator%20Manual_djvu.txt)および既存の[Scribd参照](https://www.scribd.com/document/813650987/HuC6280-CMOS-Programmable-Sound-Generator-Manual)とも照合した。転載の全文や図は本リポジトリへ追加していない。

## 比較に固定した実装・実験報告

- [MAME c6280.cpp](https://github.com/mamedev/mame/blob/3872a4f5489730bd0b980707d23de3a882443b99/src/devices/sound/c6280.cpp)、commit `3872a4f5489730bd0b980707d23de3a882443b99`。`sound_stream_update`、`c6280_w`、初期化・音量表を確認。
- [Mesen2 PcePsg.cpp](https://github.com/SourMesen/Mesen2/blob/c1fe01129dcfbaf80d69e006a72189fd4283d7e8/Core/PCE/PcePsg.cpp) / [PcePsgChannel.cpp](https://github.com/SourMesen/Mesen2/blob/c1fe01129dcfbaf80d69e006a72189fd4283d7e8/Core/PCE/PcePsgChannel.cpp)、commit `c1fe01129dcfbaf80d69e006a72189fd4283d7e8`。周期、R4/R6、noise、LFOの入力、音量、出力offset、delta再サンプリングを確認。
- [pce-devel/PCE_Soundtest](https://github.com/pce-devel/PCE_Soundtest/tree/a3c987d6caefe90d7abbd082002a823d22946af4)、commit `a3c987d6caefe90d7abbd082002a823d22946af4`。READMEにHuC6280/HuC6280Aのポップ/DC過渡の比較報告がある。今回の録音ではなく作者の報告として扱う。公開リポジトリにMITライセンスとROMがあることをページ上で確認したが、今回はROMを取得・実行していない。
- [MiSTer issue #148](https://github.com/MiSTer-devel/TurboGrafx16_MiSTer/issues/148)。revisionによるポップ差の報告と、減衰時間等の追加測定が必要という議論。[Mednafen pce.psgrevision](https://mednafen.github.io/documentation/pce.html#pce.psgrevision)も振幅中心とクリック音の差を明示する。機種名だけで個体のrevisionを断定する材料にはしない。

これらのソースや音源データは転載していない。参照エミュレーター同士の一致も実機一致の代わりではない。

## 現在のデジタルモデルと残る差

| 項目 | `c443301`のモデル | 比較結果・未確認点 |
| --- | --- | --- |
| クロック/PCM | master/6の整数進行、48kHzの有理数時刻で点サンプル | CPU速度切替とPSGクロックを分離する。CPUがVRAM待ちした分の実際のPSG書込時刻と、PSG単体の同じレジスタ列は別に検証する |
| 波形カウンタ/R6 | 書込と再生の共通位置。再生中は現在位置を書換え、停止中は書込後+1 | 固定Mesenも共通位置と再生中書換えを実装。固定MAMEにも同系統の処理があるが停止中位置のコメントは未確定。書込と読出しが同じPSGクロックになる端点は未実測 |
| DDA | 専用5bitラッチ、波形RAMとは分離。R4のDDA指定で位置をリセット | 固定MAMEはDDA 1→0で位置を戻し、固定MesenはDDA指定時のenabled状態で処理を分ける。ON/DDAの全遷移を同一の実機仕様としない |
| DDA+noise | noiseがDDAより優先 | 固定MAMEもnoise優先。固定MesenはDDA優先。メーカーの通常手順だけでは同時指定の勝者を断定できず、実機で切り分ける |
| noise | 18bit LFSR、seed=1、無効中も進行、NF=31だけ32 PSGクロック | 固定Mesenの自由走行/最高周波数分岐に近い。固定MAMEはenabled経路内で進行し、NF=31のreload値0を別扱いしない。電源投入・最初のshift・ミュート解除位相は未確定 |
| LFO通常 | 両ch有効時、source波形値−16をcarrierへ倍率1/4/16で加算。sourceは可聴 | 基本構成は手引きと整合。ただし固定MAMEはcarrier側処理でsourceカウンタを進め、固定Mesenは各chの出力/周期経路を使う。ON/OFFやTRG時の端点は同一でない |
| DDA+LFO | sourceがDDA中でも変調入力はsource波形RAM。carrierのDDA出力は波形発振しない | 固定MesenのLFO入力はsourceの現在出力なので、source DDA時に現在モデルと差が出得る。通常LFOの合格をこの混在ケースへ拡張しない |
| ゼロ/巻戻り | 波形0→4096、LFO周波数0→256、12bit wrap後0→4096 | 決定的なcounterモデル。使用禁止/未定義の設定までメーカー保証と表現しない |
| gain/ミュート | MAME型balance level表、1.5dB指数の丸め、合計減衰31で0 | 固定Mesenはbalanceを均等2段として合算し、減衰30以上を0にする。最小付近・balance中間値・丸めの差を別に測定する |
| 中心/量子化 | 全chに生データ−16、整数gain、各chで整数化後に和、16bitへ制限 | revision切替・アナログDC過渡・DAC非線形・漏れ・基板出力段の校正はない。固定Mesenにはrevision用offset選択がある |
| 帯域 | 点サンプル、再構成フィルタ/アンチエイリアスなし | 固定Mesenのdelta再サンプリングとは異なる。点サンプルの高域折返しを実機の倍音や固有音色として扱わない |

現実装の`CHANNEL-SAMPLE`、`PERIOD`、`PSG-WRITE`、`PSG-RUN`、`GAIN`と比較した設計上の差であり、新しい実機結果ではない。特にLFO用ch1/2とnoise用ch5/6は別で、同じchに「noise+LFO」を指定する組合せは存在しない。混在試験では対象chと観測経路を明示する。

現在のsigned中心をHuC6280Aの完全なアナログモデルとは呼べない。PCE_Soundtest作者は通常HuC6280でON/音量変更時のDC過渡、HuC6280Aでその差が小さい結果を報告している。Mesen/Mednafenのrevision選択もこの差を扱う。一律のDC除去だけで、出力段の過渡・帯域・個体差まで再現したことにはならない。

## 既存テストが保証する範囲

`docs/VALIDATION.md`の12,746ステレオフレーム一致は、Forthのまとめ進行とPythonの1クロック進行が**同じ選択済みデジタルルール**で同じPCMを作るという検証。実機録音との一致、全混在mode、アナログ音質の合格ではない。`register-trace`の乱数列に偶然混ざる設定も、各競合を意図して切り分けた実機試験の代わりにならない。

`tests/psg.fs`のDDAラッチ分離、live-wave、LFO source可聴、free-running noise、131,071 shiftの軌道は内部整合の回帰として維持する。性能改善時も、出力がミュートだからという理由でnoiseの内部進行を停止しない。wave位置、LFO source位相、master/6の余り、次の書込までの未処理時間を保持して比較する。

本調査では既存テストを再実行せず、成功件数は既存の記録を参照した。本体を変更していないため、調査結果からPCMハッシュが新たに一致したとは主張しない。

## 独立した自作ROMによる後続ケース

以下は今後のROM/録音を追加する単位であり、今回すでに作成・実行した成果ではない。各作業を30分以内の成果単位へ分け、レジスタ列、CPU master時刻、使用chip revision、ROM SHA-256を残す。

| ケース | 手順の設計 | 評価する差 |
| --- | --- | --- |
| 共通カウンタ/再生中R6 | ch3に非対称32値を入れ一定周期で再生。既知時刻にR6へ1点だけ別値を書き、停止→再開も別試行 | 変わる位置、位置の+1有無、反映の早遅。書込位相を1 PSGクロックずつずらす |
| DDA遷移 | ch3のwaveとDDAへ別値を用意し、ON/DDAの4状態を一辺ずつ遷移 | wave内容の保持、位置リセット、DAC保持値、ON/OFF時の過渡 |
| DDA+noiseの勝者 | ch5だけでDDAを定数/矩形にし、R7=0/NEを切替。noise周波数を2値で比較 | DDAの周期成分が残るか、noiseへ置換されるか。NE解除後にDDA最新値へ戻るか |
| LFO source DDA | carrier ch1を固定し、ch2のwave値を固定したままDDAだけ0/16/31へ変更 | carrier側帯/周期の差がDDA値と連動するか。ch2自身の可聴出力と分離して観測 |
| TRG/ON/ゼロ値 | 通常LFOでTRGを保持/解放、source ON/OFF、周波数0をそれぞれ独立に変更 | source位置、carrierの周波数、保持/再開時刻。未定義設定は観測結果として別欄へ保存 |
| noise自由走行 | ch5を一定時間ミュートし、ch6を時刻基準に保った試行と、noiseだけON/OFFする試行 | ミュート中の位相継続、seed、NF=30/31の周期差。非同期の初期位相は無理にゼロ一致させない |
| gain曲線 | 低域の対称波を1chだけ出し、AL32値、各左右balance16値、global16値を独立に掃引 | 相対dB曲線、ミュート境界、左右分離、低レベルの漏れ。区間ごとの音量正規化で差を消さない |
| 中心/帯域 | DDA 0/16/31保持とON/音量step、続いて高域の既知波形周期を段階的に変更 | DC過渡、時間定数、高域減衰、折返し。サンプル周期4の32点波形ならモデル基本波は約27.97kHzで、48kHz点サンプルの折返しが約20.03kHzへ現れ得る |

## 録音と評価の再現手順

1. 同じ自作HuCardを実機とエミュレーターへ用意し、録音開始用の短い既知マーカー、試験区間、無音区間、終端マーカーを入れる。既存`audio-wave/dda/noise/lfo`は通常経路の基準に使い、混在modeの合格とは分ける。
2. 実機の個体・基板・確認できるchip刻印と出力端子を記録する。機種名だけで6280/Aを決めない。同じ音声インターフェース・ゲイン・ケーブルでL/Rを録音し、AGC、OS音量補正、任意のイコライザーを無効にする。可能なら96kHz/24bitの未加工PCMを保存し、録音経路がAC結合かも記録する。
3. 各試行をリセットから3回以上行い、PCM原本のSHA-256、ROMハッシュ、実機・ADCの設定、時刻マーカー、レジスタ列を添付する。ライン出力のAC結合後の録音だけでチップ内部のDC電圧を断定しない。
4. エミュレーターは`--headless --wav`で同じ区間を記録する。実機のクロック/ADC driftをマーカーから推定し、時間合わせとリサンプリング方法を固定する。全体で1つのgain/offsetを使い、区間ごとに合わせ直して音量曲線やDC過渡の差を隠さない。
5. 通常波形は周期/位相・RMS・左右gain・倍音・step後の減衰を測る。noiseは位相の一致可否を明記し、PSDと自己相関、必要なら検出したbit列を比較する。高域は同じ帯域制限をかけた比較と、折返し成分の比較を別に残す。
6. 許容差は測定系と同一個体の再現幅から設定し、周波数誤差、gain誤差、瞬間ピーク、整定時間、折返し電力を別々に報告する。聞こえた/聞こえないだけで全項目合格にしない。加工後WAVだけでなく原本と解析手順を保存する。

PCE_Soundtestの公開ROMはrevision過渡の補助候補だが、同梱する前には固定版のライセンス全文・取得元・ROMハッシュを別途記録する。今回は資料上の候補提示までで、第三者ROMを取り込んだ新しい互換性結果は作っていない。

## 完了の扱い

#2035の一次資料/参照実装の照合と、#2036の未検証点・比較手順の整理はこの文書でレビューできる。現在のデジタルモデルの採用理由と、実機未確認の項目は分離できた。実機録音、revision別アナログ出力、全混在mode、帯域制限と低レベルの校正は後続作業であり、#1937の調査完了をもって音源精度全体が完成したとは扱わない。
