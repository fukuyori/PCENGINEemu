# CPUからのwave書込みとDDA遷移

2026-12-14、#2140。自作`tools/psg_transition_demo.py`と独立検証`tests/psg-transitions.py`を追加した。**9条件・459回の実CPUレジスタ書込み・2,481 stereo PCM framesで、選択済みデジタルモデルの状態と出力が一致した。** 実機・アナログ・聴感の比較は行っておらず、この成功へ含めない。PSG本体、既存`tests/audio.py`、SF/WAITは編集していない。

## 一次資料と採用モデルの境界

[HuC6280 CMOS Programmable Sound Generator Manual](https://blockos.org/releases/pcengine/documentation/HuC6280%20-%20CMOS%20Programmable%20Sound%20Generator%20Manual.pdf)、PDF6/PS-4のR4モード表は、ON/DDA=00のR6書込後increment、01のcounter reset、10の周波数に従う再生、11のcounter resetと直接D/A転送を説明する。PDF7/PS-5の通常手順とDDA時のwave RAM分離も[既存調査](psg-accuracy.md)に記録済み。原本SHA-256は`2f463fd388cd64bc1bef79d259cf456c2c6d4bd8aaba25918b71f2443af6c04b`。今回も保存済み原本の該当本文を照合した。

メーカーの通常書込手順は停止中を前提とする。再生中R6の現在位置書換え・位置を増やさない処理、DDA bit再指定と解除の細部をメーカー表だけで唯一の実機仕様と断定しない。[固定Mesen2 c1fe0112](https://github.com/SourMesen/Mesen2/blob/c1fe01129dcfbaf80d69e006a72189fd4283d7e8/Core/PCE/PcePsg.cpp)、[固定MAME 3872a4f5](https://github.com/mamedev/mame/blob/3872a4f5489730bd0b980707d23de3a882443b99/src/devices/sound/c6280.cpp)の共通pointer/DDA遷移の差は前掲調査で区別している。今回のoracleは、その中から現在採用しているデジタル規則を検証する。DDA+noise/LFOやchip revision・DC/aliasの新しい合格へ拡張しない。

## ROMの内容

発音はch3（R0=2）のみ。波形は`(7*i+3) mod 32`の非対称32値、周波数13、左右と主音量は最大。R4=`$40→$00`で書込位置を初期化し、R6へ32点をCPUで転送する。noise/LFO混在を避けつつ、無効chのnoise内部状態もoracleへ含める。

| モード | CPUで行う操作 | 観測する採用規則 |
| --- | --- | --- |
| active-wave | ON後にR6へ30/1/18、OFF中に17/9、再ON後28 | active R6はその瞬間の位置だけを変更し位置を増やさない。停止中は書込後+1。停止・再開も同じcounterを使う |
| off-wave | 停止中に29/6/24/11/2、再生・停止後19/8/25、再開 | 32点初期化後のwrap、連続停止中書込の位置、ON/OFFでの位相保持とtimer再設定 |
| dda-transitions | ON/DDAの00/10/11/01を順に経由し、別順序でも戻す。DDA R6へ27/5/29、waveへ別値 | DDA latchとwave RAMの分離、DDA指定/解除時index0、停止中DDA値の保持、wave再開と再生中書込 |

各モードは遅延NOPを0/1/5個追加した3条件。CSH中のNOP1個は6master=1 PSG oscillator clockであり、同じレジスタ列の書込位相をずらす。各ROMはRAM marker `$A5`を書いて終了loopへ入り、hostは有限の命令stepでそこまで実行した後、120,000 masterの音声tailを進める。phase値は実機位相の校正値ではない。

## 独立oracleと書込時刻

coreをcontrol/traceへ凍結し、trace copyのMACHINE-IO!だけに記録を加える。SYNC-CPU後、PSG-WRITE直後でMASTER/CYCLES/PC/LINE-CLOCK/port/valueを保存する。PSGポートにはVDC/VCEの固定VIDEO-WAITを加えない。両copyの最終CPU/master/PSG状態と全PCMが一致し、計測がエミュレート時間や出力を変えないことを先に確認する。FRAME-ENGINE=1を明示し、WAIT/SFの高速経路を測る試験ではない。

実CPUの完全なreg/value列をtest側の固定期待列と照合する。traceで取りこぼした書込みやROMの未実行を、同じtraceからoracleを作っただけで成功にしない。位相に依存するmaster時刻は観測入力として使い、CPU全命令の別タイミングoracleや物理クロック計測の代わりとはしない。

oracleは既存`tests/audio.py`のReferenceをread-onlyで再利用する。Forthのbulk PSG-RUNとは独立して1 oscillator clockごとに進め、48kHzの有理数sample期限で出力する。各CPU writeの直前まで進めて同writeを適用し、毎回278値を比較する。対象はglobal選択/音量/LFO、lazy pending/remainder/sample clock/sample数、全48 PSG register、全192 wave bytes、全6chのposition/wave timer/noise timer/LFSR/noise output。最後はPSG-SYNC後の全stateとPCM原本bytesを照合する。active/off/DDAの書込種別と前後position/waveもreportへ残す。

例えばactive-wave phase0では、master1392に値30、1413に値1を書き、両方ともposition5（timer7→4）だった。phase5ではmaster1422のposition5から1443のposition6へ進む。後者の+1は2書込みの間のoscillator stepであり、active R6自身のincrementではない。phase0のPCM SHA-256は`3430433441e96dc3ab6fb258846c87dff8e9d2112377f2c4122a2ea2d16e3571`。

## 再現と結果

```sh
python3 tools/psg_transition_demo.py --mode dda-transitions --phase 1 build/psg-dda-transition.pce
python3 tests/psg-transitions.py
```

既定9条件でactive/off各275 samples×3、DDA277 samples×3、計2,481 stereo frames（9,924 bytes）が完全一致した。全459 writeと9終端の278値tupleも一致。CPU制御・入力traceと全state/PCMのcontrol差は0だった。`py_compile`と`git diff --check`も成功。新規ハードウェア測定やPSG機能変更を伴わない。

`build/psg-transitions/report.json`にsource/Sigma/生成器/test/既存oracleのhash、ROM/PCM hash、全CPU write時刻、wave/index/timer/latch変化とcoverageを保存する。各copy・driver・元PCM・stdoutも同配下に残す。成果物は自作ROMから再生成でき、`build/`はGit対象外。実機比較はユーザー決定により検証対象外であり、今回の終了待ち項目へ追加しない。
