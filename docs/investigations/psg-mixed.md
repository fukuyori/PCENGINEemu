# DDA・noise・LFO混在の独立CPU ROM検証

2026-12-14、#2141。`tools/psg_mixed_demo.py`と`tests/psg-mixed.py`を追加した。7条件×NOP位相0/1/5の21自作HuCardで、1,725回のCPU書込みと全6,750 stereo PCM frames（27,000 bytes）が独立per-clockモデルに一致した。毎writeと終端でPSG全278値を照合し、control/trace copyのCPU終端・PSG状態・PCMも一致した。PSG本体は変更していない。

## 比較する規則と根拠の境界

[HuC6280 PSG Manual](https://blockos.org/releases/pcengine/documentation/HuC6280%20-%20CMOS%20Programmable%20Sound%20Generator%20Manual.pdf)のPDF6〜7/PS-4〜5はDDAとwave RAMの分離、PDF8〜10/PS-6〜8はnoise/LFO、両channel ON、TRG、sourceの発音と変調を扱う。資料hashと固定[Mesen2 c1fe0112](https://github.com/SourMesen/Mesen2/blob/c1fe01129dcfbaf80d69e006a72189fd4283d7e8/Core/PCE/PcePsgChannel.cpp)/[MAME 3872a4f5](https://github.com/mamedev/mame/blob/3872a4f5489730bd0b980707d23de3a882443b99/src/devices/sound/c6280.cpp)との差は[既存調査](psg-accuracy.md)に記録済み。

今回の合格は採用中のデジタル規則の整合であり、参照実装の多数決やメーカーによる全混在端点の保証ではない。特にnoise優先/DDA優先、source DDAをLFO入力とするか、noiseを無効中に進めるかは参照間に差がある。実機・アナログ・聴感比較は行っていない。ユーザー決定による実機の検証対象外を、終了待ち項目へ戻さない。

## 分離したROM

| 条件 | 操作と選択済み期待 | fixtureの識別力 |
| --- | --- | --- |
| noise-winner | ch5でDDA=7、NE ON、DDA=29、NF変更、NE OFF。NE有効中はnoise、解除後は最新DDA値。停止/再ONも含む | DDA優先へ変えた対照と37 sample frames差 |
| lfo-source | ch1 carrierを左、ch2 sourceを右へpan。LFO中もsourceを自動消音しない。source OFF/ONとLFO解除を含む | sourceをLFO中だけmuteする対照と14 frames差 |
| lfo-source-dda | ch2をDDAへ変更し0/16/31、waveへ復帰。sourceのDAC値は右へ出るが、carrier変調入力はwave RAM/current positionを使う | DDA latchを変調入力にする対照と293 frames差（carrier側の差） |
| lfo-trigger-1/2/3 | 各変調倍率1/4/16でTRG保持→解放、再TRG、source OFF/ON、LFO解除。保持中source position0、source OFF中はLFO非active | TRG無視は305〜318 frames差、source ON条件無視は23〜294 frames差 |
| noise-free-run | ch5左/ch6右を同NFへ設定し、ch5だけchannel OFF/ON、NE OFF/ON。mute/NE解除中もnoise counter/seedは進む | 同NF後の6write地点でch5/ch6のtimer/seed/output一致。無効中noiseを止める対照と245〜246 frames差 |

対照はfixtureが規則を実際に区別できるかを調べるための、意図的に異なるPythonポリシーである。他エミュレーターを完全再現したモデルとは呼ばない。各対照のPCMが選択済み出力と異なることを必須assertし、無音や未実行のためどの規則でも同じになる偽合格を防いだ。

## 定義域と時刻

使用するwave周波数は11/7/64/128/512、LFO dividerは3、noise NFは28/30（5bit補数が0となる31を使わない）。LFO carrierは倍率1で48以上、倍率16でも256以上の周期域を使い、12bit wrapで0になる条件を合格根拠にしない。未使用・停止中のregister初期値0を、active周波数0の試験へ数えない。

全素材は自作8KiB ROM。既存assemblerでCPUのLDA/STA/NOPと有限プログラムを生成する。NOPを1個増やすとCSH中6master=1 PSG clockずれる。wave RAMは非対称32値、DDA値・noise・sourceを左右とmodeで識別する。ROMはRAM `$A5` marker後に終了loopへ入り、120,000 masterのtailまで比較する。

[再生中wave/DDA試験](psg-transitions.md)の凍結copy/実CPU write記録を再利用した。SYNC-CPU後の実MASTER/CYCLES/PC/line-phase/reg/valueを記録し、test側で独立に記述した全reg/value列へ照合する。欠落writeをoracleへ渡し損ねて両者とも成功する構成にしない。master時刻はCPUの観測値であり、独立CPU命令タイミングや物理clock校正の代わりではない。

既存`tests/audio.py`のReferenceをread-onlyで使用し、1 oscillator clock単位と有理48kHz sample期限で進める。各write後にglobal/channel/LFO、pending/remainder/sample clock、全register/wave RAM/index/wave/noise timer/LFSR/outputの278値を比較する。最後はPSG-SYNC後の全stateとPCM原本を比較する。noiseのmute中にも内部進行を照合し、最終音量が0という理由でstateを省略しない。

## 再現・結果

```sh
python3 tools/psg_mixed_demo.py --mode noise-winner --phase 1 build/psg-mixed-noise.pce
python3 tests/psg-mixed.py
```

21条件すべてでstate/PCM/control比較と異policy対照が成功した。`build/psg-mixed/report.json`にsource/Sigma/生成器/test/既存oracle・trace helper hash、ROM/PCM hash、全CPU write時刻とindex/timer/seed、coverageと対照差を保存する。copy・driver・元PCM・stdoutも同配下。成果物は自作生成でき、`build/`はGit対象外である。

この完了は既登録の勝者・可聴source・TRG・ON解除・noise自由走行を分離したデジタル検証まで。新しい実機義務や、他の混在・音色全般の合格を追加していない。
