# 標準HuCardの互換性確認範囲

2026-12-14、#2148。通常PC-ENGINE・NTSC・標準1padが対象。以下は記録した条件での確認結果であり、全ゲームの完走や全市販ソフトの互換性を保証する表ではない。ROMはローカル素材を使用し、配布しない。

| ソフト・試験群 | 起動・入力・継続 | 映像・音声の判定範囲 | 記録 |
| --- | --- | --- | --- |
| 自作CPU/映像/音源ROM | 全make test成功 | 独立期待画素・デジタルPCM参照・CPU状態の試験。物理出力とは区別 | [検証記録](VALIDATION.md) |
| CPU_Test_10 | HV0で670frame、RAM/ROM全16ページを識別 | 全16画像が従来記録と一致。色境界は診断値で、実機wait合格ではない | [起動条件](investigations/cpu-test-conditions.md)、[H/V比較](investigations/hv-capture.md) |
| freem Pong | HV0でcold2×RESET2、各600frame・11地点一致、上下入力成功 | 画像/RAM/SATB/CPU/clock/sample再現性。原本の音声処理は未実装。5pad読取りでRUN相殺、診断stubではpause/解除成功 | [最終検証](investigations/homebrew-final.md) |
| KEX / TalesOfTheUnemployed / alice_event / fumobinning / jurl / stun_pong / timefend | 各120frameの入力ありscalar/AUTOと無入力AUTOが完走 | 保存CPU値・画像・PCM・memoryのscalar/AUTO一致。stun_pongの入力による画像差はこの区間では観測なし | [提供8本](investigations/provided-hucard-smoke.md)（CPU_Testを含む） |
| Reflectron | 同じ120frameの3条件が完走し入力による出力変化あり | scalar/AUTOの保存出力一致、WAV形式/sample数確認 | [ZIP代表3本](investigations/provided-zip-smoke.md) |
| Bomberman / 1943 Kai | 120frameの3条件で導入画面まで進行 | scalar/AUTO一致。この区間の固定入力による出力差はなし。ゲーム開始・操作成功を認定しない | 同上 |

最終CPU_Test/Pongのcoreはbb8549f。提供8本/ZIP3本はそれぞれの記録に固定した過去coreの実行観測であり、今回のcoreで全件再実行した結果ではない。将来の性能変更も既定採用前に独立同値比較を行う。

最終互換性試験時の設定はFRAME AUTO、WAIT AUTO、POLL OFF、RENDER FAST ON、ST OFF、HV OFF。その後の性能判断でPOLL AUTO/POLL-RETRY ONとVIDEO-ERASE ONを既定へ採用した。PSG-GAIN-CACHEはOFFを維持。[採用条件](investigations/forth-optimization.md)を参照。HV1は独立参照試験には成功したが、通常ROMの画像差と既存Pong試験の失敗を残すため、既定採用しない。[映像位相の採用判断](investigations/timing-decision.md)を参照。

CD-ROM²、SuperGrafx、特殊mapper、マルチタップ、物理gamepad、ZIP直接読込み、状態保存、実機との比較、アナログ音質の一致は対象外または非対応。全ROMの実時間性能と連続音声供給は未達であり、互換性の観測完了を初期版全体の終了に読み替えない。
