# 評価上限と取得不足候補を分離する自作ROM

2026-12-14、#2124。`tools/sprite_fetch_demo.py`と`tests/sprite-fetch-rom.py`を追加。素材はすべて自作である。標準rendererの16部分評価と、[水平窓の参照モデル候補](sprite-fetch-window.md)による取得容量を別々に記録する。標準sprite取得clockは未接続であり、短い窓での欠落画像・不足IRQ・実機一致を合格にしない。採用判断は登録済み#2125へ渡す。

全ROMはHSR=`$0202`、HDR上位HDE=`3`、高さ32行、sprite Y=8〜23。HSW/HDS/HDEの全0設定を使わない。CPUはSM・VCE分周・幅を設定し、VRAM pattern/SATB source/paletteを準備して自動SATB転送を有効にする。CR=`$4A`でsprite、評価overflow、VBlankの各許可を設定し、CPUはSEIを維持する。16個は非重複配置、17個目は最後のspriteへ重ね、下位SATが勝つため画像を変えず評価overflowだけを分離する。patternの全4面・各sprite・4×4領域を識別でき、SM01ではpair0を下位2bitとして描く。

| ROM | SM | 分周 | 幅 | 選択部分 | 評価OR | 候補窓master | 候補完了部分 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| eval16-normal | 00 | 4 | 256 | 16 | 0 | 277 | 16 |
| eval17-normal | 00 | 4 | 256 | 16（候補17） | 2 | 277 | 16 |
| short16-sm0 | 00 | 4 | 272 | 16 | 0 | 213 | 13 |
| long16-sm3 | 11 | 2 | 256 | 16 | 0 | 821 | 16 |
| short16-sm3 | 11 | 2 | 512 | 16 | 0 | 309 | 9 |
| normal16-sm1 | 01 | 4 | 256 | 16 | 0 | 277 | 16 |
| normal16-sm2 | 10 | 3 | 256 | 16 | 0 | 549 | 16 |

候補容量は`H=48d, F=H+Wd, end=1365+H−16d`、窓長`1365−(W+16)d`と4/4/8/16dotコストから計算し16へclampした値である。HDEは記録するが、この候補式では使わない。HDE単独変更を窓モデルの独立検証へ数えない。/4・/2の行境界とbus gridの位相差も今回解決しておらず、予算採用とCPU bus共有採用を混同しない。

## 検査と再現

```sh
python3 tools/sprite_fetch_demo.py --case short16-sm0 build/sprite-short-sm0.pce
python3 tests/sprite-fetch-rom.py
```

既定5frames、7ROMそれぞれを固定sourceの無計測controlとtrace版で実行する。FRAME-ENGINE=1を明示し、既存scalarのDEVICE-TICKと各CPU bus chunkから実commit時刻を再構成する。traceの追加は`build/`のcopyに限り、元coreへhookやclock処理を追加しない。両版でCPU/master/sample終端、全保存RAM/VRAM/SATB/indexed pixels/FRAME-RGB、最終PPMが一致することを確認する。

全66,048画素を独立Python式と照合し、CPU RAMの累積ORを16候補=0、17候補=2として確認する。短窓候補2本も現標準描画では16個すべて表示されOR0である。これは取得不足が無いという証拠ではなく、標準rendererへその機能がまだ接続されていない段階の原本画像である。

CPUはVBlank検出ごとにsprite0/row0/plane0（VRAM `$4000`）へ同値`$0F0F`を書き込む。画像は変えず、port要求の時刻とCPU queueが実際にVR!するedgeの違いを記録する。初期転送の大量writeではなくRAM marker `$A5`後の明示writeを対象とする。reportにはrequest/commitのframe/master/line-phase/scanline/CYCLES/address/data、commitを含むDEVICE-TICK終端MASTERを保存する。実edgeはtick終端値をそのまま転記せず、各bus chunk内のservice phaseから求め、`master % 1365 == phase`、request以後・tick終端以前、address/data一致をassertする。

例: eval16-normalのframe1では要求master430200/phase225/scanline53、実commit434206/phase136/scanline56、tick終端434214。自動SATB転送との競合中でもstatus poll等は進み、要求時刻と実writeが一致しないことを示す。これは採用中のCPU queue/DMAモデルの観測で、実機のfetch直前/直後writeを保証するものではない。writeを異値にしたり表示中へ移す試験は、採用モデルに合わせて既登録の後続工程で扱う。

出力`build/sprite-fetch-rom/report.json`に全ROM/画像/source/Sigma/生成器/driver hash、制御値、CPU終端、全trace、候補容量を保存する。初回7本のcontrol/trace・全画素・OR・実write edge検査は成功した。ROM/画像は再生成可能で、`build/`は追跡対象外。新規core実装、標準描画の差替え、実機測定はこのタスクに含めない。
