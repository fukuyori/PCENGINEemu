# PSGの採用モデルと検証範囲

2026-12-14、#2144。PSG source SHA-256 `b32e5cc4a1c848842f013304265488b1ba44bdb609cb69327c5628dceeeb871f`のデジタルモデルを維持する。独立検証で本体の不一致は検出されず、推定の音色調整・互換性修正は追加しない。

| 項目 | 採用するデジタル契約 | 根拠となる検証 |
| --- | --- | --- |
| wave更新とDDA | wave RAMとDDA latchを分離し、再生中の更新、ON/解除、index/timerを保持 | `psg-transitions.md`、各CPU write後の全278値とPCM |
| noiseとDDAの競合 | noise有効時はnoiseを出し、解除後は最新DDA値。無効/消音中もnoise内部counterを進める | `psg-mixed.md`のnoise-winner/free-runと異policy対照 |
| LFO source | sourceも発音し、変調入力はwave RAMの現在位置。DDA latchのDAC値とは区別 | source可聴/非変調DDAの左右PCM対照 |
| LFO TRG/ON | depth1/2/3、TRG保持/解除、両channel ONの条件を現モデルどおりに適用 | 3depthのTRG無視/sourceON無視対照と全内部状態 |
| 音量とbalance | 1.5dB指数gain、非一様balance段、mute端、各channelのsigned floor後にmix | `audio-levels.md`の独立Decimal式・全level/左右sweep |
| 中心値とstep | raw16を0、ON/volume変更は次のsampleへ反映、DC filterなし | raw0/16/31の2048frame stepとper-channel丸めmix |
| 出力sampling | master/6の発振clockと有理48kHz期限、点サンプル | 閉形式位相による6period・各4096frameの全PCM |

混在は21自作ROM、1,725 CPU writes、6,750 stereo framesで独立per-clockモデルと一致した。gain/DC/帯域は13ケース、26,944 stereo framesが、既存oracleやForthのgain表を読み込まない期待値と一致した。規則を意図的に変えた対照との差も必須にし、無音や未実行による偽合格を避けた。既存のPCM全参照/巨大tick試験も維持する。

一次資料が扱う機能と、競合条件について参照実装間で差のある選択は区別する。今回の一致は採用デジタル契約に対する実装検証であり、全chip revisionの実測値や参照実装全体の再現ではない。

アナログgain曲線、DAC非線形、出力段・coupling過渡、DC除去、reconstruction/anti-alias filter、聴感上の品質・実機音声一致は検証対象外とする。未定義のactive周波数0や特殊noise設定を通常域の合格根拠にはしない。点サンプルで生じる高域の折返しは現ソフトウェア出力の性質であり、実機固有の倍音と呼ばない。

実機・ADC録音比較は実施しない。非対応/対象外項目を後日の確認待ちへ戻さず、新しい実機taskも追加しない。host PCM queue、pacing、device lifecycleと連続再生は、既登録のhost音声工程で別に検証する。
