# 初期版の検証対象（#2188）

2026-12-15に固定。以後の最終回帰（#2189）・起動/終了検証（#2190）・文書更新（#2191）・総合判定（#2192）はこの対象で行う。コードを変えた場合は、この表を更新してから検証をやり直す。

## コード

| 項目 | 値 |
| --- | --- |
| commit | `a863c1970414de00e3950fff07c8800bb7bbbbcd` |
| `emu/` tree | `0515c9db4ae988c3da829612647bc1a207e1638a` |
| `tools/` tree | `428118d89eca7b9dc607b9151b1a8f68a661c6a9` |
| `tests/` tree | `fbbe95743e80ea3706ad61551528d8e17d70ebdb`（f0883d0でauto-reprobeテストを修正。emu・toolsは不変） |
| `Makefile` blob | `6c867e98b5de6c7e2616063cb16dc1111cee4be1` |

`emu/`・`tools/`・`tests/`・`Makefile`は2e8265c（起動時音切れ対策）以降変更なし。M5の音声計測（2e8265c・e98499e・9c13f6c）と同じコードである。#2189以降の文書だけのcommitは対象を変えない（上のtree値で確認する）。

## 実行環境

| 環境 | OS / CPU | Sigma | sigma実行ファイルsha256 | 用途 |
| --- | --- | --- | --- | --- |
| Linux | Linux 7.0.0-48-generic x86_64 | 0.15.2 フル版 | `7c60d811d1fb7eb5de04801ec93ebe2c81f2eb3b4f7f07d66eb97b43a75c59ad` | 自動回帰・headless計測 |
| Apple M5 | macOS 27.2.1 (26B131) arm64 | 0.15.2 | `ab7080538a2d5c959bbc5a80331297e75ba293041d836c5d441d7992b5c2e5af` | 実時間ゲート・音声供給・聴感（[realtime-gate-m5.md](investigations/realtime-gate-m5.md)） |

Sigmaへの改造・追加ネイティブモジュールなし。Sigmaのsource側は0.15.3まで進んでいるが、検証は0.15.2で行う。Windowsは未確認（ZIP配布物の確認は記録のみ）。

## ROM

第三者ROMはリポジトリに含めない（`.gitignore`で`/roms/`・`*.pce`・`*.zip`を除外）。利用者が合法に入手したものを使う。自作ROMは`make demo audio-demo`などで生成する。LinuxとM5でsha256一致を確認した。

自作（生成物）:

| ROM | sha256 |
| --- | --- |
| build/demo.pce | `519b3f30c13ec23acc30a263e6170fdb936116fb0d64e22b4587e1d873bb1bbe` |
| build/audio-wave.pce（six-waves） | `5061c028c5dcd9a1637cbfb08594f2edbe668eb26e4bdaf12f3bbc317915f17c` |
| build/audio-dda.pce | `61feb48797bcb152e8052e7be10aab310e17d2833e6c4afb36eaab766cb17a95` |
| build/audio-noise.pce | `e64e832b366f13ae0743a581e85afccb8cdd4a03055f42d4c5f7f2551374520f` |
| build/audio-lfo.pce | `e1423d1c6910d39f6f842066e959d12326d1620c33573246966366a34d3712d7` |
| build/raster.pce | `b6864d3ac33059b5d067fb8f85a58f620c25e95321eb09b059f44420ed4e7af4` |
| build/sprites-16.pce | `e1e353580133f2c01b7464d4c932b323362430b82710677a315dc45f06c6b874` |
| build/sprites-32.pce | `9025b187e3120f2c8a576d329ff13bd149eebc979d30246041a2b1216f3bec6f` |
| build/psg-init-demo.pce（Linuxのみ） | `648804a714a0f16dae5e7db4cdefcd232e907c5217d36bf565559b961aed8165` |

第三者（入手元と利用条件は[provided-roms.md](investigations/provided-roms.md)・[homebrew.md](investigations/homebrew.md)）:

| ROM | sha256 |
| --- | --- |
| freempong.pce（freem pong、固定commitからbuild） | `ee6d33951770a79eb042e7039e11cadf1bff5c0f1a2b58403a466baea65b89d3` |
| CPU_Test_10.pce（Linuxのみ） | `63a568b8bda910cad744cac4661534e439913f80014aeac45bd69aa9c4518218` |
| KEX_v1.01.pce | `dd0800dc5e38ed320293b59910d0b2a1f02990744e8eaca75ffd596378f343b8` |
| stun_pong.pce | `20aea0151312d7d766359388ea37b318ac4d11d665708983a2ca37018927fac0` |
| alice_event.pce | `d8f96c9cba549e9cec612b30acc654e08068fc56324677633a4f12725fa63ae4` |
| fumobinning.pce | `6825285b9fd83cb106d610bcc44e9f3dcacf77f6ee762c709d6c99a8bffa9698` |
| jurl.pce | `59cac8a608eb62ca05151892baf1299e119148794b428b91caf6627f0cfc1db6` |
| timefend.pce | `5dbf8d9c7966ccac64fe8eeef93119521a8921c80dda2f4fc2b1dad9a7fe20b4` |
| TalesOfTheUnemployed_PartyVersion.pce | `1d9fc02f1c0a1f6738d37fec63deca62d4b8a4009ae0c0cc4cd5aeee57e4167b` |
| Aetherbyte_Reflectron.zip | `08e876accdd9d4a56f979168734cc4110beaeb7e944d6d1218acffad0c809f4f` |
| bgs_agbic_v01.zip | `adb1ed2eb0c797d156fedd0df93af4e468d891a3b2d86a74e3f3e3e57dbb5587` |
| FX Unit Yuki Demo.zip | `a38d737f55f22063d164925ecf0a827693c205f331269a6a8f9e512d2f7cd7bf` |
| Nantettatte_Engine.zip | `bf5dd6b42fb3f1d8db723fd12f8f6f77b2fa8a597165ad9fd90d8bdffd8e784f` |
| ninjabutai_demoV1-1.zip | `82aed27fca842d92ee6932ac73989b9add00289a566a7749f26419bdc73280ab` |
| After Burner II (Japan) (En).zip（M5のみ、ユーザー所有） | `ddffd9bd93df90bc4b115d402e13de7de23f9034b8ded51a70f29580388ac072` |

## 設定

- 標準HuCardのみ（[COMPATIBILITY.md](COMPATIBILITY.md)）。CD-ROM・SuperGrafx・Arcade Cardは対象外。
- 音声: 48000 Hz stereo s16、device queue 8192 frame、起動時無音7168 frame。
- 実時間ゲート: M5でcore比・定常frame比≥1.0（3代表ROM：demo・six-waves・freem pong）。
- 音声ゲート: `tools/audio_gate.py`既定（起動60 frame除外）。[audio-criteria.md](investigations/audio-criteria.md)。
- PC-ENGINE本体との比較は行わない（ユーザー決定）。

## 既知の制限（固定時点）

- After Burner IIはM5でも実時間比0.82で、音が割れる。
- KEXの「音が時々止まる」聴感は、計測上の途切れなし。休符か音源再現の差かは未確定。
- 混在音源modeの10分連続計測は未実施。
- Windows未確認。

## 総合判定（#2192、2026-12-15、ユーザー承認）

初期版は制限付きで完了とする。完了条件（互換性の対象範囲P13、M5での代表3ROM実時間、連続音声供給、全自動回帰、文書）をすべて満たした。

完了条件の外に残す制限:

- Linux x86_64では実時間未達（ROMにより約0.3〜0.85倍）。
- After Burner IIはM5でも0.82倍で、音が割れる。
- KEXの「音が時々止まる」聴感は、休符か音源再現の差か未確定。
- Windows未確認。混在音源modeの10分計測は未実施。音声機器の物理的な抜き差しは未再現。
- PC-ENGINE本体との比較は行わない（ユーザー決定）。
