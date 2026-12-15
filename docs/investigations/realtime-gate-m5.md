# 代表3ROMの実時間判定（Apple M5）

2026-12-15、#2194。ユーザー決定により判定機をApple M5（macOS 27.2.1、Sigma 0.15.2）とし、HEAD 2543ca0で測定した。判定基準はユーザー承認により「core と定常区間（frame 11〜600）の両方が1.0以上」に改め、3本ともPASS。

## 手順

M5上で次を実行し、結果を`~/syncthing/m5-gate/`経由で受け取った。Pongは`~/syncthing/freempong.pce`（sha256 ee6d3395…b89d3）を使った。

```sh
python3 tools/compare_core.py --baseline . --frames 600 --runs 3 --mode auto --pong freempong.pce --output build/m5-gate/core.json
python3 tools/playback_probe.py --native-display --frames 600 --runs 3 --control-runs 3 --mode audio --output build/m5-gate/demo
python3 tools/playback_probe.py --native-display --frames 600 --runs 3 --control-runs 3 --mode audio --rom build/audio-wave.pce --output build/m5-gate/six-waves
python3 tools/playback_probe.py --native-display --frames 600 --runs 3 --control-runs 3 --mode audio --rom freempong.pce --output build/m5-gate/freem-pong
python3 tools/realtime_gate.py --core build/m5-gate/core.json --playback build/m5-gate --variant after --require-pass
```

`--native-display`はXvfbの代わりに実画面へwindowを開く（2543ca0で追加）。集約toolはsource/ROM hash、全model state、audio device、PCM APIエラー0、原本frame/sample数を照合した。

## 結果

3run中央値の実時間比。

| ROM | core | window+audio loop全体 | 原本process | 定常frame 11〜600 | 初期10frame |
| --- | ---: | ---: | ---: | ---: | ---: |
| demo | 1.5177 | 0.9999 | 0.9912 | 1.0114 | 0.33〜0.62 |
| six-waves | 3.5194 | 0.9998 | 0.9914 | 1.0045 | 0.76〜0.79 |
| freem-pong | 1.1215 | 0.9991 | 0.9900 | 1.0136 | 0.54〜0.55 |

PCM empty episodeは各run 1〜3回（demo 2/2/3、six 2/3/1、Pong 2/3/3）。起動直後かどうかは未確認で、聴感はユーザー確認待ち。#2180で扱う。

## 基準の変更

window+audio loopはHOST-PACEで実時間に合わせて待つため、全体の比は1.0を超えられない。起動直後の遅いframeが入る分だけ全体で1.0をわずかに下回る（0.9991〜0.9999）。これはエミュレーターの処理能力不足ではないので、loop全体の比は記録のみとし、合否はcore（処理能力）と定常区間（実時間に追従しているか）で判定する。

- 既定: core・定常frame（`steady_frames`）がともに1.0以上。
- `--include-window-loop`: 12-15午前の基準（core・loop全体・定常）。M5ではFAIL。
- `--include-process`: 当初の基準（core・loop全体・原本process）。

Linux機（以前の測定、`build/realtime-gate`）は新基準でも3本FAILのまま（demo core 0.32など。高速化後のLinux値はdemo約0.56、Pong約0.47）。判定機をM5としたため#2194の合否には使わない。

集約結果は`realtime-gate-m5-2543ca0.json`、raw一式は`build/m5-gate/`。
