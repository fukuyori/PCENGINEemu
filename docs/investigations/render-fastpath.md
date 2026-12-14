# spriteのない行の合成条件

#2169の条件は、既存のBG描画とsprite評価・取得・SP-LINE生成をすべて終えた後のSPRITE-COUNT=0に限定する。SATB、選択枠、overflow/collision、VRAM read/openbus、SF進行を省略しない。透明/画面外でも評価countが残る行は初版短絡の対象にしない。

短絡するのは最後のBG/SP合成だけ。spriteが0ならBG indexをそのままPIXELSへ保存し、従来と同じRGBを出す。timed palette/control eventは同じpixel phaseで再生し、mono処理も同じ位置で適用する。背景・spriteが両方無効な行の既存backdrop経路は維持する。

初版prototypeはRENDER-FAST=0とし、下記検証と性能比較の後、#2172で既定1を採用した。0で従来合成へ戻せる。counterは診断用RENDER-FAST-ROWSでCPU/device stateではない。実機比較や新たな確認義務を追加しない。

実装と独立検証: `tests/render.py --fast on` は固定goldenの1,879,648 bytesと完全一致し、96行中46行で短絡が動いた。`tests/render-fast.fs` はsprite未選択、透明、画面外、通常表示、collision、17個目のoverflowについて、3分周・4mode・palette event有無・mono有無を組み合わせる。ON/OFFの全8画素、BG/SP配列、status/IRQ/openbus/event位置を比較し、選択countと短絡回数を独立期待値で確認する。1,153条件すべて成功。追加で従来のmono独立oracleをONで実行し14,250条件、失敗0、stack0。これらはPC RGB参照モデルの検証であり、実機比較は行わない。

mono oracleも同じstandalone試験に組み込み、`sigma tests/render-fast.fs`で合計15,403条件を再現できる。

性能は固定した同一sourceのRENDER-FASTだけをOFF/ONとし、通常Sigma、AUTO/BRA既定、POLL/STはOFFで比較した。各600 frames×交互3run、起動/出力を除くcore内UTIME中央値。全runでCPU/master/sample/stack終状態が一致。結果は`build/render-fast-performance.json`にsource/ROM/binary/toolのhash付きで保存した。

| ROM | OFF fps | ON fps |
| --- | ---: | ---: |
| demo | 18.687 | 18.878 |
| six-waves | 58.188 | 58.488 |
| freem-pong | 24.045 | 24.907 |

demoとsix-wavesの時間範囲は重なり、この小差を確実な改善とは扱わない。PongはOFF 24.239–25.229秒、ON 23.953–24.094秒で全3runの範囲が分かれた。3ROMの中央値に悪化がなく、独立一致検証とPongの改善を根拠に採用する。約60fpsの実時間達成や通常window/audioの最終合格を示すものではない。
