# 提供ZIP内HuCard代表3本の起動観測

2026-12-14、#2238。開始14:00 JST、終了予定14:15 JST。[提供一覧](provided-roms.md)からReflectron、初代Bomberman通常Japan、1943 Kaiを選んだ。ゲームの全互換性合格を意味しない。素材はGit対象外のbuild配下だけへ書き出し、元ZIPを変更していない。

## 安全抽出と入力固定

`zipfile.ZipFile.getinfo`で指定.pceメンバーのサイズ8192〜1049088byteと非暗号化を確認し、`read`でCRC検証付きに取得した。出力名はメンバー名をパスとして使わず自分で固定し、`extractall`は使用しない。付属PDFや他メンバーは展開していない。3本とも512byte headerなし。

| 元ZIP | メンバー | byte | CRC32 | ROM SHA-256 | 固定出力 |
| --- | --- | ---: | --- | --- | --- |
| roms/Aetherbyte_Reflectron.zip | reflectron.pce | 262144 | `6a3727e2` | `ca418662637bacab78fa05dea0f346a876994ecc58b636d4121a4409c2979e48` | build/provided-zip-inputs/reflectron.pce |
| roms/pc-engine-romset-jp/Bomberman (Japan).zip | Bomberman (Japan).pce | 262144 | `9abb4d1f` | `43898012a25d837a94ea988e254edfbaa77a82465575d7a52c5ba1dba920362d` | build/provided-zip-inputs/bomberman.pce |
| roms/pc-engine-romset-jp/1943 Kai (Japan).zip | 1943 Kai (Japan).pce | 524288 | `fde08d6d` | `a733390f431744b9bf7f9ad06e849b67b909ffb19067624fd6c22bcf7408044f` | build/provided-zip-inputs/1943-kai.pce |

元ZIPのSHA-256:

- roms/Aetherbyte_Reflectron.zip: `08e876accdd9d4a56f979168734cc4110beaeb7e944d6d1218acffad0c809f4f`
- roms/pc-engine-romset-jp/Bomberman (Japan).zip: `f75166fd261161fb492a0c09612aab9b68858a93b97ab73f498cb0ff050e586e`
- roms/pc-engine-romset-jp/1943 Kai (Japan).zip: `de01bf21b707f50f9cf36a01a0b3dcaa7b5d9e0868f00842f4292f8cce821565`

再現用の抽出metadataは`build/provided-zip-inputs/metadata.json`。実行器は`tools/provided_roms.py`を使用し、各ROM/sourceを出力先へfreezeしてscalarとAUTOを比較する。120frameの固定入力は1〜40 idle、41〜50 RUN、51〜70 idle、71〜80 RIGHT、81〜90 I、残りidle。物理入力やプレイ完走の試験ではない。

```sh
python3 tools/provided_roms.py --rom build/provided-zip-inputs/reflectron.pce --rom build/provided-zip-inputs/bomberman.pce --rom build/provided-zip-inputs/1943-kai.pce --frames 120 --compare-idle --output build/provided-zip-smoke-2238
```



## 実行結果

3本×scalar/AUTO/無入力AUTOの9runすべて120frameまで例外なし、stack0。scalar/AUTO間は13個の終端scalar値とPPM/WAV/保存memoryのSHA-256が全件一致した。比較memoryはRAM/MPR/VRAM/SATB/PIXELSで、その他device内部全変数の一致を確認したという意味ではない。比較値はframe/master/cycles/PC/A/X/Y/SP/P/sample数/width/height/stack。

| ROM | 終端master | CPU cycles | PC (10進) | 画面 | sample frames | 入力対idleの差（画像/PCM/memory） |
| --- | ---: | ---: | ---: | --- | ---: | --- |
| reflectron.pce | 43080108 | 14319209 | 9939 | 256×224 | 96280 | あり/あり/あり |
| bomberman.pce | 43079406 | 14325218 | 20580 | 256×240 | 96279 | なし/なし/なし |
| 1943-kai.pce | 43098591 | 14348555 | 57513 | 256×240 | 96321 | なし/なし/なし |

全WAVは48,000Hz・2channel・16bitで、格納sample frame数とSAMPLE-COUNTが一致。これは生成ファイルの検証であり、host音声デバイスの聴感・underrunを測った結果ではない。

最終PPMは変換PNGでも目視した。Reflectronは入力ありでタイトルと機械背景、idleでcredit文字画面となり、この区間で入力の影響を観測できた。Bombermanは青空・雲と下端に建物のある導入画像、1943 Kaiは数字やPUSH I BUTTON文字のある導入画像だった。Bomberman/1943 Kaiはこの120frame区間で固定入力とidleの出力差がなかった。入力機能の不良ともゲーム進行の合格とも断定しない。実機画像との一致は比較していない。

AUTO/scalar一致PPM SHA-256:

- reflectron.pce: `65d3c3f4ca248508e0e2bac420c270f544da7a357842cb03b5b27254e9ed2181`
- bomberman.pce: `7131d5f54203f396e42f1623255bb8383e9ab8629b94e6a4d50d00ad2161696d`
- 1943-kai.pce: `42da299259f7e5c3916d0cfdc7e82f139d8f677f79db89325e9825c89c203b9b`

## 再現記録と範囲

実行結果の全hash、終端register、WAV情報は`build/provided-zip-smoke-2238/report.json`、使用coreは同ディレクトリ`source/emu/pce/`、実入力は`inputs/`、各runのFS/log/PPM/WAV/binを保存している。通常実行の進行速度を測る性能benchmarkではなく、各run所要時間を性能改善の証拠にはしない。

使用Sigma SHA-256: `7c60d811d1fb7eb5de04801ec93ebe2c81f2eb3b4f7f07d66eb97b43a75c59ad`。

freezeしたsource SHA-256:

| ファイル | SHA-256 |
| --- | --- |
| bus.fs | `e78c74241d4576e6dc6143a022aba464cbd372063dbb3a7c8351779c8073c296` |
| cpu.fs | `3245b7d0e6b983744a2d615ebb447f6d9b8e04f79dfa3592d280b1112c5485bc` |
| frame.fs | `857e6435040cc1bb1c2a2f9fd953c8b6b80cf778b51da9087d369a0369103f06` |
| opcodes.fs | `018d337166d36a6eb0770081d41fb4bcc9c6f8e7bbe8f40ff4be121354600731` |
| pce.fs | `b430091774d749180aa06d65fba74848cb7c45d81b3685d06cc0b072d28c0abc` |
| peripheral-body.fs | `9b9139e80ad297f7148d26491ed7d1f57ab11f97562dbd0b10f0f041259a39f7` |
| play.fs | `d4f91fc6642080c435d2a14d89726567157e84e8f50b08251ac8967211c0b8b4` |
| psg.fs | `b32e5cc4a1c848842f013304265488b1ba44bdb609cb69327c5628dceeeb871f` |
| sprite-cache.fs | `0c27cf6bee6c8e2849ad41f4f6a5a28788842613c0c701d247fb6487600f1254` |
| sprite-descriptor.fs | `cfe2522ada4ff3590c794aefd10dd2f84f062a1d45961f8b25879033608f487f` |
| system.fs | `8b0d1daeb0879aa43b5bb6106a276a8bd1c259e5f736cf25ab9b966dd3dc15d7` |
| video.fs | `e038c9df41b0f3ce2ec74ef226a4867098885bd2e99e66fca3201c9b3bef70f7` |
| vram.fs | `511df6a48004a7e070b8676663709bb11531ff6fb1dd00cf8be17cdaf2cafdc0` |

実行器tools/provided_roms.py SHA-256: `3dfa59d143c68a682d5033af6cb3bb94dac6098cb3901d38fb40f75ea89e37e9`。

今回の結論は、安全抽出した通常サイズHuCard3本が固定120frame条件で起動進行し、scalar/AUTOの保存出力が一致したこと。ゲーム完走、全機能、物理音声、window pacing、実機同等性はこの観測の対象外である。追加の未確認taskや実機測定義務は作らない。
