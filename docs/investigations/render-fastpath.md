# spriteのない行の合成条件

#2169の条件は、既存のBG描画とsprite評価・取得・SP-LINE生成をすべて終えた後のSPRITE-COUNT=0に限定する。SATB、選択枠、overflow/collision、VRAM read/openbus、SF進行を省略しない。透明/画面外でも評価countが残る行は初版短絡の対象にしない。

短絡するのは最後のBG/SP合成だけ。spriteが0ならBG indexをそのままPIXELSへ保存し、従来と同じRGBを出す。timed palette/control eventは同じpixel phaseで再生し、mono処理も同じ位置で適用する。背景・spriteが両方無効な行の既存backdrop経路は維持する。

prototypeはRENDER-FAST=0。counterは診断用RENDER-FAST-ROWSでCPU/device stateではない。旧版との96fixtureの画素/state/readtraceと実短絡counterを比較し、通常3ROMの旧/新AUTO性能を測った後、#2172で採否を決める。実機比較や新たな未確認項目を追加しない。

実装と独立検証: `tests/render.py --fast on` は固定goldenの1,879,648 bytesと完全一致し、96行中46行で短絡が動いた。`tests/render-fast.fs` はsprite未選択、透明、画面外、通常表示、collision、17個目のoverflowについて、3分周・4mode・palette event有無・mono有無を組み合わせる。ON/OFFの全8画素、BG/SP配列、status/IRQ/openbus/event位置を比較し、選択countと短絡回数を独立期待値で確認する。1,153条件すべて成功。追加で従来のmono独立oracleをONで実行し14,250条件、失敗0、stack0。これらはPC RGB参照モデルの検証であり、実機比較は行わない。
