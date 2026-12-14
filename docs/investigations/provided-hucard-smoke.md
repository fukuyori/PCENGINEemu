# 提供8本のHuCard実行観測

2026-12-14、#2237。各ROMを120frame、固定入力ありscalar/AUTOと無入力AUTOの3条件で実行した。8本24runが完走・stack0で、入力ありのscalar/AUTOはCPU・時計・画面寸法等の終端13値、PPM、WAV、保存RAM/MPR/VRAM/SATB/PIXELSが一致した。WAVは48kHz/2ch/16bit、全生成sample数に一致する。

この結果は実行観測とengine同値比較であり、全ゲーム進行・全device内部状態・物理音声・実機一致の合格ではない。比較対象外のCPU/device内部値はJSONに明記。固定入力はframe41〜50 RUN、71〜80 RIGHT、81〜90 I、それ以外は入力なし。無入力との変化はこの区間の観測であり、各ボタンの全機能の保証ではない。

| ROM | scalar/AUTO | 入力で画像変化 | 入力でPCM変化 | 入力で保存memory変化 |
| --- | --- | --- | --- | --- |
| CPU_Test_10.pce | 一致 | あり | なし | あり |
| KEX_v1.01.pce | 一致 | あり | あり | あり |
| TalesOfTheUnemployed_PartyVersion.pce | 一致 | あり | あり | あり |
| alice_event.pce | 一致 | あり | なし | あり |
| fumobinning.pce | 一致 | あり | あり | あり |
| jurl.pce | 一致 | あり | なし | あり |
| stun_pong.pce | 一致 | なし | なし | あり |
| timefend.pce | 一致 | あり | なし | あり |

最終画面の一覧も目視した。CPU_Testの診断画面、KEXの盤面、TalesのDAY表示と建物、aliceの背景と人物、fumobinningの名前入力、jurlのタイトル、stun_pongのSTUN FEST、timefendの地形とキャラクターを観測した。表示があることを全画素の期待値一致とは読み替えない。

## 再現と成果物

```sh
python3 tools/provided_roms.py --frames 120 --compare-idle --output build/provided-roms-new
```

実行済み出力は `build/provided-roms-2237-r2/report.json`、固定source/入力、各条件.fs/.log/.ppm/.wav/.binとcontact-sheet.png。source全13fileとSigma hashはJSON。観測tool SHA-256: `3dfa59d143c68a682d5033af6cb3bb94dac6098cb3901d38fb40f75ea89e37e9`。

最初の一括runはCPU_Test完了後にexit143で終了したため、途中分を8本完了の根拠にせず新規出力先で全件再実行した。再実行は全件exit0で、途中終了は再現しなかった。ローカル素材はGitへ追加しない。実機比較は実施しない。
