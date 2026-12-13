# 参照資料

仕様の確認と検証に次を利用しました。

- [HuC6280 CPU / 命令表](https://shu.emuunlim.com/download/pcedocs/pce_cpu.html): 命令・アドレッシング・基本サイクル。
- [PC Engine Memory Mapping](https://nakardo.github.io/emu-docs/PC%20Engine/hw.html): MPR、RAM、I/O、割込みベクタ。
- [HuC6280命令一覧](https://www.2a03.jp/~minachun/pce/huc6280_opmap.html): 命令・フラグの補足。資料間に差がある細部は外部CPUベクトルで照合。
- [VDC Reference Manual](https://datacrystal.tcrf.net/wiki/VDC_Reference_Manual): VDCのレジスタ、表示、DMA。
- [HuC6270 VDC notes](https://github.com/drhelius/Geargrafx/blob/main/skills/geargrafx-debugging/references/huc6270_vdc.md): VRAM読出しバッファとレジスタの確認。
- [HuC6280 PSG register documentation](https://magicengine.com/mkit/doc_hard_psg.html): PSGレジスタの参照先。PSGの実装精度は今後も検証が必要。
- [SingleStepTests/huc6280](https://github.com/SingleStepTests/huc6280): Mesen由来の外部CPUテスト。MIT License、データはリポジトリに同梱せず明示的な取得で利用。
- [FORTH/Sigma](https://github.com/fukuyori/ForthSigma): Forth方言・ファイル/引数・GFX-RGB・PCM APIの確認。

CPUと周辺機器の実装はこのリポジトリ用に作成したものです。自作デモは `tools/demo.py` から生成でき、第三者のゲーム素材やROMデータは含みません。

映像タイミングの追加確認では、[MAME HuC6270](https://github.com/mamedev/mame/blob/master/src/devices/video/huc6270.cpp)のBYRカウンタ・ラスタカウンタ・SATB完了通知と、[Mesen2 PCE memory manager](https://github.com/SourMesen/Mesen2/blob/master/Core/PCE/PceMemoryManager.cpp) / [CPU](https://github.com/SourMesen/Mesen2/blob/master/Core/PCE/PceCpu.Instructions.cpp)のVDC/VCE待ちサイクル・速度切替の挙動も参照した。実装コードの転載は行っていない。

ローカルの `roms/CPU_Test/CPU_Test_10.pce` は、ユーザーが用意したChris Covell氏の **PC-Engine CPU Timing Test 1.0**。付属readme/sourceを確認し、RAM/ROMのページ操作と画像による診断に使用。検証結果は `docs/VALIDATION.md` に記載し、提供データ自体はGit管理に含めない。

スプライト選択の16画素単位の上限、衝突/オーバーフローフラグ、VRAMポートの読出し・ラッチ条件は [Mesen2 PceVdc](https://github.com/SourMesen/Mesen2/blob/master/Core/PCE/PceVdc.cpp) と照合。実装領域外への書込みが無視される点は [HuDK VDC documentation](https://blockos.github.io/HuDK/doc/files/docs/vdc-txt.html) でも確認。領域外の読出し結果には資料・実装間で差があるため、最後の読出し値を保持する暫定モデルとして扱う。
