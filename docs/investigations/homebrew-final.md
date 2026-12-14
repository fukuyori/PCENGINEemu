# freem Pong最終検証（#2147）

2026-12-14。H/V・PSGの確定後に同じsourceを固定し、原本ROMのcold start・同一process RESET・入力・600frame継続を比較した。準備工程#2276と正式実行#2277へ分割した。正式結果は末尾に記録する。

## 固定した対象と判定

ROMは既存選定と同じfreem/freem_pong `e7236e05d304cafe5ac7341bbc05607e5c3172c4` の通常PCE build、32,768 bytes、SHA-256 `ee6d33951770a79eb042e7039e11cadf1bff5c0f1a2b58403a466baea65b89d3`。第三者ROM・sourceをGitへ追加しない。権利・入手・生成条件は [homebrew.md](homebrew.md)、過去の実行と時間依存の乱数は [homebrew-validation.md](homebrew-validation.md) を参照。

`tests/homebrew.py` の既存600frame入力列を維持する。boot120→Down15frame→release3→Up15→release3→RUN2→release3→observe5→RUN2→release3→600まで入力なし。入力はホスト物理キーではなくBUTTONSに設定する。

各11地点で画像、全8KiB RAM、先頭3spriteのSATB、主要ゲーム変数、PC/MASTER/CYCLES/sample数を採る。上下移動、画像変化、clockとball/gameの進行、解放後のRAM/SATB整合を確認する。同じsource・同じ入力のcold/RESET間ではこれらの記録全体の完全一致を要求する。描画/SATB転送とゲーム更新は非同期なので、移動途中の一時的な位置差をアドレス破損とは判定しない。

追加した `--reset-repeat 2` は、ROMを一度だけloadした同一Sigma processでRESETから同じ600frame列を2回実行する。Forth helperは再定義せず、保存先をreset-1へ分ける。既定値1は従来の単一RESETと同じ。coldの `--repeat 2` と併用すると2process×2passの4列を比較する。

## RUNの制限と診断software stub

原本 `src/lib/pce/readpads.asm` はX=0…4で5台のPAD状態を読む。現SYSTEMのPAD@は一つのBUTTONSを返し、PAD indexを分けない。そのためstockでは同じRUN triggerが1Pと2Pへ入り得る。

原本 `src/game.asm` のgame_InputsGameはX=0の入力処理後、X=1の入力処理を呼ぶ。`src/game_pce.asm` のhandlerは、非pauseならRUNでgamePaused=1、pause中ならRUNで0へ戻す。ゲームloopはpause中にpaddle/ball更新を飛ばす。同一RUNが2回処理されるとpause→解除が同じ周回で相殺される、というソース上の経路がある。stock試験はpause_verifiedの観測値をそのまま記録し、未対応の独立PAD機能を合格としない。

`--single-player-stub` はこの固定ROMのpad読取り中のXを利用する**診断専用IO@ wrapper**である。port $1000だけでSYNC-CPUを行い、X=0は既存PAD@、それ以外は未押下63を返す。他portは元MACHINE-IO@へ渡す。ROM/RAMを書き換えず、コアへmultitap実装も追加しない。foreign IO hookになるため既存加速guardの対象外となる。

stub試験では1PのRUNだけを通し、pause保持・再RUN解除、pause観測中のball座標不変を要求する。これは原本ソフトの入力分岐を切り分ける試験であり、実multitap・物理pad・ホストkeyboard対応の合格には用いない。原本ROMの5台ループ以外へこのX依存stubを一般化しない。

## 正式実行手順

rootがH/V/PSG依存の確定とCPU枠返却を通知した後、`emu/pce`を `build/homebrew-final-source/emu/pce` へ固定する。stockとstubの両runはそのcopyを指定する。各実行自身も全FSをrun-N/emulatorへ再copyし、SHAをreport.jsonへ保存する。

```sh
python3 tests/homebrew.py build/homebrew-research/freem_pong/bin/freempong.pce \
  --emu-root build/homebrew-final-source --repeat 2 --reset-repeat 2 \
  --output build/homebrew-final-stock
python3 tests/homebrew.py build/homebrew-research/freem_pong/bin/freempong.pce \
  --emu-root build/homebrew-final-source --repeat 1 --single-player-stub \
  --output build/homebrew-final-single-player
```

原本の音声処理は未実装のため、PongをPSG発音の検証には用いない。PCMは既存通り各frameと満杯callbackで破棄し、sample進行のみ記録する。実行時間には画像/状態保存を含み、純coreやwindow/audio性能の値とは区別する。実機・ADC比較、新しい待ち条件・義務は追加しない。

## 正式実行結果

H/Vは既定OFFを維持する判断を確定した。同じ `build/hv-decision-source/emu/pce` をstock・stub双方の固定sourceに使用した（上記手順の `--emu-root` をこのpathへ置換）。各runのcore SHAを含む `build/homebrew-final-stock/report.json` と `build/homebrew-final-single-player/report.json` に結果を保存した。両reportの全core SHAは一致する。

- stock: cold process 2回、それぞれ同一processでRESETから600frameを2回。計4列、各11地点の画像・RAM・SATB・CPU/clock/sample記録が完全一致した。上下入力、画像変化、ゲーム進行、stack均衡の検査に成功。2processの経過時間は49.06秒、47.99秒。原本5pad読取りの既知制限により、両processで `pause_verified=false`。
- single-player software stub: 600frameを1回実行し、上下入力、RUNでpause保持・再RUN解除、pause観測中のball座標不変に成功。`pause_verified=true`。経過時間26.69秒。実multitapや物理入力の合格ではない。
- 全正式列の終端はframe600、master215,397,006。保存処理を含み、並行する他試験の影響もあるため、上記経過時間を性能判定に使わない。

別枠でHV1の600frameも観測したが、既存の「採取したball座標が3種類以上」という条件を満たさず、試験は失敗した。bootの(37,127)と以降の(32,132)の2種類にとどまる一方、2P得点は0→1→3、timerも進行しており、ゲーム停止と断定しない。失敗時の画像/RAM/SATB/stdoutは `build/homebrew-hv-on/run-0`、採取状態とcore SHAは `build/homebrew-hv-on/diagnostic.json` に保存した。判定条件を緩めて合格へ変更していない。HV1の通常互換性を認定せず、正式結果はHV0のものとする。
