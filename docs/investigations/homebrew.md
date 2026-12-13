# 継続動作検証用ホームブリューの選定

調査日: 2026-12-13。対象タスク: #1935、子タスク #1946 / #1947。対象環境は標準PC-ENGINE/HuCard、FORTH/Sigma 0.15.2、パッド1台。ROMの実行検証は後続の #1936 で行う。この文書で確認した実作業は公開元・利用条件の照合、ソースの入手とビルドまで。

## 推奨対象

最初のゲーム継続動作検証には **freem pong のPCE通常ビルド**を使う。作者の公開ソースから32 KiBの通常HuCardを生成でき、CD-ROM²・SuperGrafx・特殊マッパーを必要としない構成で、MPR切替え、TII/TIA、VBlank IRQ、背景・スプライト、方向入力をまとめて観察できる。ソース中の処理と比較しながら不具合を切り分けられる。[作者リポジトリ](https://github.com/freem/freem_pong)、[PCE用リンク設定](https://github.com/freem/freem_pong/blob/e7236e05d304cafe5ac7341bbc05607e5c3172c4/src/link_pce.cfg)、[PCE初期化](https://github.com/freem/freem_pong/blob/e7236e05d304cafe5ac7341bbc05607e5c3172c4/src/lib/pce/reset.asm)

ただし、本作は2人用で、標準パッドの読み出しループは5台分を走査する。現在のエミュレーターは1台のみを扱うため、独立した2人操作やマルチタップの互換性を合格条件に含めない。上・下入力で1Pのパドルが動くか、実際に各スロットへ何が読み出されるかを別々に記録する。[パッド走査](https://github.com/freem/freem_pong/blob/e7236e05d304cafe5ac7341bbc05607e5c3172c4/src/lib/pce/readpads.asm)、[2人分の入力処理](https://github.com/freem/freem_pong/blob/e7236e05d304cafe5ac7341bbc05607e5c3172c4/src/game.asm)

| 候補 | 公開元・利用条件の確認 | 今回の使い方・選定理由 |
| --- | --- | --- |
| freem pong | 作者がコード・画像をPublic Domainとして公開し、代替としてUnlicenseを指定。固定したコミットのLICENSEも確認済み | 推奨。PCEソースビルドが成功し、描画・IRQ・入力・継続ゲームロジックの検証に向く。発音の検証には使わない |
| PCE_Mouse_Test | 作者リポジトリにMIT LICENSEとヘッダー付きROMあり | 将来の入力補助診断候補。ROM本体48 KiBは現ローダーの受理サイズ外で、そのままでは-4701となる構成。マウス・6ボタン・マルチタップも現在の対象外。今回は即実行候補にしない |
| Reflectron | 作者サイトにエミュレーター/フラッシュカードで無料ダウンロード・プレイできる旨の案内あり | 将来のゲーム候補。今回は再配布条件やソースを確認できたfreem pongを優先。Reflectronをオープンソース扱いにはしない |

利用条件の根拠: [freem pong README](https://github.com/freem/freem_pong/blob/e7236e05d304cafe5ac7341bbc05607e5c3172c4/README.txt)、[Unlicense本文](https://github.com/freem/freem_pong/blob/e7236e05d304cafe5ac7341bbc05607e5c3172c4/LICENSE)、[PCE_Mouse_Test README](https://github.com/dshadoff/PCE_Mouse_Test/blob/b9098ebc408dad90d5ee995d1a40086140cc20fb/README.md)、[MIT LICENSE](https://github.com/dshadoff/PCE_Mouse_Test/blob/b9098ebc408dad90d5ee995d1a40086140cc20fb/LICENSE)、[Reflectron作者ページ](https://www.aetherbyte.com/aetherbyte-reflectron_for_pc-engine_and_turbografx-16.html)。第三者の一覧サイトやROM集からは入手しない。

## 入手・ビルド結果

固定したfreem pongのコミット: `e7236e05d304cafe5ac7341bbc05607e5c3172c4`。

リポジトリの`bin/`は`.dummy`のみで、PCE ROMはビルドが必要。作者の`make pce`を変更せず実行した。ca65/ld65がシステムに存在しなかったため、このUbuntu環境のcc65パッケージを`build/`へダウンロード・展開し、そこにある実行ファイルをMakefileへ指定した。システムへのパッケージインストールは行っていない。[Makefile](https://github.com/freem/freem_pong/blob/e7236e05d304cafe5ac7341bbc05607e5c3172c4/Makefile)

- パッケージ: `cc65_2.19-2build1_amd64.deb`
- パッケージSHA-256: `48f05b9841c771d30d1126c2f70f41e15e1b3be72954c3c1c880115b5d53f35a`
- `ca65 --version`: `ca65 V2.18 - Ubuntu 2.19-2build1`
- 生成ROM: `build/homebrew-research/freem_pong/bin/freempong.pce`
- 大きさ: **32,768バイト**（ヘッダーなし）
- ROM SHA-256: `ee6d33951770a79eb042e7039e11cadf1bff5c0f1a2b58403a466baea65b89d3`

再現コマンド（リポジトリルートから、新規の取得先に対して実行）:

```sh
mkdir -p build/homebrew-research
git clone https://github.com/freem/freem_pong.git build/homebrew-research/freem_pong
git -C build/homebrew-research/freem_pong checkout --detach e7236e05d304cafe5ac7341bbc05607e5c3172c4
# ca65/ld65を利用できる環境なら、これだけでよい
make -C build/homebrew-research/freem_pong pce
```

このUbuntu環境で実行したローカルツールの用意とビルド:

```sh
(cd build/homebrew-research && apt download cc65=2.19-2build1)
dpkg-deb -x build/homebrew-research/cc65_2.19-2build1_amd64.deb build/homebrew-research/cc65
make -C build/homebrew-research/freem_pong pce \
  CA65="$PWD/build/homebrew-research/cc65/usr/bin/ca65" \
  LD65="$PWD/build/homebrew-research/cc65/usr/bin/ld65"
sha256sum build/homebrew-research/freem_pong/bin/freempong.pce
```

`apt download`のパッケージ名・版はこのUbuntu環境の記録で、他のOSの前提にはしない。作者のソースと生成ROMはすべてGit管理対象外の`build/`に置き、このプロジェクトへソースを流用していない。

補助候補も作者リポジトリから入手可能であることを確認した。PCE_Mouse_Testの固定コミットは`b9098ebc408dad90d5ee995d1a40086140cc20fb`、ROMは`src/pce_mouse.pce`（49,664バイト = 48 KiB + 512バイトヘッダー）、SHA-256は`8696ca8f62f10de204336c78deb82780809baaef5c7cc79199e2a2a744a3f167`。ローカル取得先は`build/homebrew-research/PCE_Mouse_Test/`。ただし現ローダーはROM本体が8 KiB以上の2の累乗または384/768 KiBのみを受理するため、48 KiBの本ROMはそのままでは読み込めない。未実行の静的照合による不適合であり、この調査ではROMのパディングやローダー変更を行わない（`emu/pce/bus.fs`の`LOAD-ROM`）。

## #1936で実施する継続検証の手順

1. まず入力なしで120フレームを実行し、フレーム数・終了状態・PPM/WAVを保存する。正常終了だけで互換性合格とはしない。
2. ウィンドウ経路、またはライブラリの`BUTTONS`を使い、1Pの上・下を各15フレーム入力して放す。パドル位置と画面の変化がソースの動作と整合するかを記録する。
3. さらに入力なしで少なくとも600フレームを進め、ボール・スコア・新しいサーブなどの状態が進むか、VBlank待ちで停止していないかを確認する。1台入力に起因する2P側の挙動は分けて記録する。
4. RUNの立上がり・解放・再入力を与え、停止/再開を観察する。5スロット走査と2人分の入力処理の影響を確認してから判定する。
5. 同じ入力列を新規プロセスで再現し、画面ハッシュ、RAMの主要ゲーム状態、フレーム数を比較する。CPU速度や描画位相の実機一致は、この手順だけでは判定しない。

最初のヘッドレス実行例（まだ実施していない）:

```sh
sigma emu/pce/play.fs --headless --frames 120 \
  --ppm build/freempong-120.ppm --wav build/freempong-120.wav \
  build/homebrew-research/freem_pong/bin/freempong.pce

# ウィンドウ経路: 上/下=パドル、Enter=RUN、Esc=終了
sigma emu/pce/play.fs build/homebrew-research/freem_pong/bin/freempong.pce
```

## 判定時の注意点

- 作者READMEにはタイトル画面からRUNで開始する説明があるが、固定コミットの`game_setup`は`inGame=1`を設定して直ちにゲームへ入る。Enterを押さないと始まらないという期待値にしない。RUNはゲーム内でpauseを操作する。[実際のgame_setup](https://github.com/freem/freem_pong/blob/e7236e05d304cafe5ac7341bbc05607e5c3172c4/src/game.asm)、[PCEのRUN処理](https://github.com/freem/freem_pong/blob/e7236e05d304cafe5ac7341bbc05607e5c3172c4/src/game_pce.asm)
- 音源の初期化コードはあるが、共通の`sound_PlayFrame`と`sound_PlaySound`は`RTS`のみで、ゲームのセットアップは全音を停止する。この版の無音をエミュレーター不具合と判定せず、PSG発音の合格にも使わない。音声は既存の自作ROMで別に検証する。[音声処理](https://github.com/freem/freem_pong/blob/e7236e05d304cafe5ac7341bbc05607e5c3172c4/src/sound.asm)
- IRQ1はVBlankでCPU側SATBバッファからVRAMへ`TIA`で転送する。現在のVDC DMAは即時コピーであるため、見た目が動作してもDMA時間精度やVRAM競合の一致は保証しない。[IRQ1処理](https://github.com/freem/freem_pong/blob/e7236e05d304cafe5ac7341bbc05607e5c3172c4/src/lib/pce/irq1.asm)
- Pong側にも未実装機能と衝突判定に関する既知の制限がある。ソフト自身の制限とエミュレーターの未対応を区別する。今回の選定・ビルド成功を、起動・操作・継続動作の成功として記録しない。
