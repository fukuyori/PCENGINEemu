# 音量・左右balance・DC・帯域のデジタル比較手順（#2142）

2026-12-14。採用済みデジタルモデルの比較手順を固定し、独立期待値に対して13ケース、26,944 stereo framesのPCM全byteが一致した。実機・ADC録音・アナログ電圧・chip revisionとの比較は実施していない。将来の録音待ちを完了条件にはしない。

対象PSG SHA-256は `b32e5cc4a1c848842f013304265488b1ba44bdb609cb69327c5628dceeeb871f`。通常Sigma 0.15.2を使用し、PSG本体と既存oracleは変更していない。新規 [tests/audio-levels.py](/home/fuk/source/forth/PCENGINEemu/tests/audio-levels.py) は既存 `audio.Reference` やForthのATTENUATION配列を読み込まず、下記の採用ルールから期待値を作る。gain/中心/帯域モデルの選択自体は [psg-accuracy.md](psg-accuracy.md) の調査範囲に従う。

## 独立した期待値

balance nibble `b` の採用levelを `L(0)=0, L(8)=16, その他L(b)=2b+1` と定義する。channel音量は `v=0…31`、masterとchannelの左右nibbleを `m,c` とし、減衰量を `a=min(31,(31-v)+(31-L(m))+(31-L(c)))` とする。

- `a<31` のgainは `G(a)=round(8192×10^(-1.5a/20))`。試験側ではDecimal精度60桁・ROUND_HALF_UPで計算する。
- `a=31` はgain 0という採用ミュート境界であり、指数式の続きを使わない。
- raw DAC値 `r=0…31` の出力は、enabled時に `floor((r-16)×G(a)/32)`、disabled時に0。
- 左はbalance上位nibble、右は下位nibble。各channelで符号付きfloor整数化してから合計し、最後にsigned16へ制限する。

これは選択済みデジタル契約である。メーカーの全revisionでの実測gain曲線、漏れ、DAC非線形を保証する式ではない。

## gain sweepと左右の評価

DDAを使用して発振位相を除き、raw 0/16/31の3値を各設定で直接SAMPLEする。

| 掃引軸 | 設定数 | 固定条件 | PCM frames |
| --- | ---: | --- | ---: |
| channel AL | 32 | master/channel両balance FF | 96 |
| master左 | 16 | 右F、AL31、channel FF | 48 |
| master右 | 16 | 左F、AL31、channel FF | 48 |
| channel左 | 16 | 右F、AL31、master FF | 48 |
| channel右 | 16 | 左F、AL31、master FF | 48 |

各点の左右3値を `report.json` のsweep欄へ保存する。raw16は全設定で0。片側nibble0ではその側が完全ミュートとなり、反対側のFF出力を変えない。最大gainではraw0=-4096、raw16=0、raw31=3840 countsとなる。countsはソフトウェアPCMの整数単位であり、電圧ではない。

相対gainの指標にはraw31とraw0の差 `span=y31-y0` を使える。最大spanは7936、相対dBは非zero時 `20log10(span/7936)`、ミュートは数値dBへ変換せずmuteとして扱う。設定ごとの音量正規化は行わない。低gainでは量子化により指数の1.5dB刻みとspanから求めたdBが厳密には一致しないため、合格判定は上記整数式とのPCM全byte一致とする。

非一様なbalance段、ミュート境界、signed floorを独立に検出する。さらに `round-before-mix` はraw1と31の2channelをAL32設定で合成する。対称な±15でも各channelを先にfloorするため、低gainでは合計-1となり得る。これをADCのDCや左右漏れとは呼ばない。

## 中心値・ON・音量step

DDAの次の8区間を各256 sample保持する。書込み直後の最初のSAMPLEから新しい値になることを確認する。

| raw / AL / ON | 左右の期待値 |
| --- | --- |
| 0 / 31 / ON | -4096 |
| 16 / 31 / ON | 0 |
| 31 / 31 / ON | 3840 |
| 31 / 31 / OFF | 0 |
| 31 / 31 / ON | 3840 |
| 31 / 15 / ON | 指数式・整数化から計算 |
| 16 / 15 / ON | 0 |
| 16 / 31 / ON | 0 |

全2048 framesが一致した。各区間の期待値・先頭sample index・デジタルsettling_samples=0を記録する。現在のモデルはこの経路にDC除去filter、analog couplingの指数過渡、アナログ整定時間を持たない。この0はhost音声出力の待ち時間や聴感上の遅延を測った値ではない。

## 帯域・折返しと期待位相

32点の5bit sine近似 `round(16+15sin(2πi/32))` を通常waveへ書き、period `p=4,8,16,64,128,512` を各4096 sample測る。AL31、master/channel balance FF、LFO/noise無効。wave書込み完了時は位置0、ON時にtimer=pで開始する。

sample `n=1…4096` のmaster時刻を `t(n)=ceil(n×21477270/48000)`、wave indexを `floor(floor(t(n)/6)/p) mod32` と閉形式で求める。既存の1clock oracle、Forthのtimerまとめ進行、WTIMER/WINDEXの読出しには依存しない。このindexのwave値を上のgain式へ通して全PCMを比較する。

| period | 基本波 Hz | 48kHzで折返した基本波 Hz |
| --- | ---: | ---: |
| 4 | 27,965.195312 | 20,034.804688 |
| 8 | 13,982.597656 | 13,982.597656 |
| 16 | 6,991.298828 | 6,991.298828 |
| 64 | 1,747.824707 | 1,747.824707 |
| 128 | 873.912354 | 873.912354 |
| 512 | 218.478088 | 218.478088 |

指標は左右のmin/max、算術平均DC、平均を除いたAC RMS、および折返し基本波でのcos/sin投影peak振幅。振幅はPCM countsのまま保存し、帯域ごとに音量を合わせない。投影だけで平均を除く操作は解析上のDC/AC分離であり、保存PCMをDC filterへ通す処理ではない。

現モデルは点サンプルであり、再構成filterやanti-alias減衰を持たない。period4の20.035kHz成分はデジタル折返しで、実機の帯域・固有倍音ではない。短い有限窓が周期整数個を含まない場合の平均値や投影誤差も、そのまま参照と比較する。例えばperiod512の4096 sample窓の平均55.25 countsはこの位相・窓長の結果で、物理DACのDC offset測定ではない。

## 再現と判定

```sh
python3 tests/audio-levels.py
# 別のSigma・出力先を使う場合
python3 tests/audio-levels.py --sigma /home/fuk/bin/sigma --output build/audio-levels-repeat
```

試験はPSG sourceを出力先へコピーして固定し、生成Forth、13個のraw PCM、source/driver/PCMのSHA、全指標を `build/audio-levels` に保存する。第三者ROM、window、PCM機器、ネットワークは不要。通常make testからも実行する。外部環境は変更しない。

判定は13caseすべてのPCM全byte一致とstack cleanupである。今回の26,944 frames一致は、採用digital gain/DC/point-samplingモデルの実装検証として扱う。物理録音の校正やchip revisionごとのanalog一致へ拡張しない。
