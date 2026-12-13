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
