# 手元の全ROMのcore速度（2026-12-15）

demo・six-waves・Pongの3本以外も実時間に届くかを確かめるため、手元にある20本のROMのcore速度を測った。**実時間に届いたのは画面がほぼ空の音声テストROM 3本だけ**で、画面を表示するROMはすべて届かなかった。実際のソフトは実時間の約0.3〜0.5倍。

## 測定条件

- 対象: 0dd255f。sourceの既定設定（AUTO）で、window・音声出力なしのcoreだけを測った。
- 120frameのwarmup後、121〜240frameの120frameを各ROM 1回。時間は測定区間内のUTIMEのみ。
- 実時間比は、標準の1frame（demo/six-wavesの600frame=214,578,006 master clock）を仮定した概算。ROMごとのframe長の差は反映していない。
- **速度だけの測定**で、各ROMが正しく動いているかは確認していない。
- 1回だけの測定。ツールを作り直して再測定した値は、最初の測定と約2%以内で一致した。

```sh
python3 tools/speed_survey.py --output build/speed-survey-0dd255f
```

全ROMのSHA-256、core・Sigma・ツールのSHA、秒数と比は[集約JSON](speed-survey-0dd255f.json)に保存した。rawは `build/speed-survey-0dd255f/`。ROM本体はGitへ追加していない。

## 結果

| 種類 | ROM | 120frame秒 | 実時間比（概算） |
| --- | --- | ---: | ---: |
| 音声テスト（画面ほぼ空） | audio-noise | 1.387 | 1.44 |
| | audio-lfo | 1.411 | 1.42 |
| | audio-wave（six-waves） | 1.637 | 1.22 |
| | audio-dda | 3.565 | **0.56** |
| 自作の表示テスト | sprites-16 | 2.102 | 0.95 |
| | sprites-32 | 2.395 | 0.83 |
| | raster | 2.997 | 0.67 |
| | demo | 3.541 | 0.56 |
| | psg-init-demo | 3.544 | 0.56 |
| homebrew | reflectron | 3.746 | 0.53 |
| | jurl | 3.910 | 0.51 |
| | stun_pong | 4.101 | 0.49 |
| | timefend | 4.181 | 0.48 |
| | TalesOfTheUnemployed | 4.195 | 0.48 |
| | alice_event | 4.428 | 0.45 |
| | freempong | 4.536 | 0.44 |
| | KEX | 4.811 | 0.42 |
| | fumobinning | 6.025 | 0.33 |
| 提供された市販ソフト | bomberman | 5.768 | 0.35 |
| | 1943-kai | 6.403 | 0.31 |

## 分かったこと

- six-wavesの合格は、表示とCPUの負荷が軽いROMだからだった。代表3本のうちsixは例外で、demo・Pongのほうが実際のソフトに近い。
- Pong（0.44）は遅い例ではなく、homebrewの中では標準的な位置にある。市販ソフト2本は約0.3倍でさらに遅い。
- audio-ddaは0.56倍で、音声の仕上げ（#2180）で連続再生を測る予定のROMのうち、少なくとも1本は今のままでは実時間で再生できない。
- したがって「demoとPongの速度を制限事項として先へ進む」という整理は不十分で、制限は「画面を表示するソフト全般が実時間の約3〜6割」になる。

初期版の完了条件（#2194: 3代表ROMの実時間）をどう扱うかは未決定で、利用者の判断待ち。
