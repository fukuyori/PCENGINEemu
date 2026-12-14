# スプライト面wordの純decode分離

2026-12-14、tque #2099。取得時刻を持つ将来の行cacheで同じdecodeを使えるよう、VRAM読出しと色indexの計算を分けた。この変更自体ではcacheや取得clockを導入しない。

`SPRITE-DECODE4 ( p0 p1 p2 p3 bit -- color )` は4面の指定bitを色indexのbit0〜3へ、`SPRITE-DECODE2 ( p0 p1 bit -- color )` は2面をbit0〜1へ写す。bitの前提は0〜15。VRAM、palette、open bus、clockに触れない。

既存のSPRITE-PIXEL / SPRITE-TWOはpattern・row・colからのアドレス計算を保持し、VR@を従来どおりaddr、addr+16、addr+32、addr+48の順（2面では先頭2回）に実行してから純decodeを呼ぶ。透明色、反転、crop、SAT順、衝突とoverflowの扱いは既存描画側が受け持つ。

`tests/sprite-decode.fs` は独立したbit位置表と色bit表で、各面の単一bit、全色、全16列、VRAMとopen busの不変性、stack均衡を検証する。`tests/render.py` の96fixtureでは画素・RGB・状態とVRAM読出しのアドレス列を含む1,879,648 bytesが固定goldenと旧版に一致した。

```sh
sigma tests/run.fs
python3 tests/render.py --baseline /path/to/2bc6711-checkout
```

AUTO再判定と合わせた全体回帰はForth 973,634 checks、host音声868 checks、PCM 14,793 frames、全自作ROMと94統合checksが成功した。これは既存モデルの保持の検証で、実機のsprite取得窓や競合優先順位を確定するものではない。後続は登録済みのdescriptor、静的cache、取得clock、窓の採否、共有bus統合へ進む。
