# freem pong の起動・入力・継続動作検証

実施日: 2026-12-13。対象タスク: #1936。環境: Linux x86_64、FORTH/Sigma 0.15.2フル版。

**起動、上下入力、600フレームの継続動作と再現性を確認した。RUNによるpause/解除は確認できず、完全な操作互換性の合格とはしない。** ROMの公開元・利用条件・生成手順・ソフト自体の制限は[選定記録](homebrew.md)を参照。

## 対象と再現コマンド

- freem/freem_pong、原本コミット `e7236e05d304cafe5ac7341bbc05607e5c3172c4` の通常PCEビルド。
- ローカルROM: `build/homebrew-research/freem_pong/bin/freempong.pce`（32,768バイト）。
- SHA-256: `ee6d33951770a79eb042e7039e11cadf1bff5c0f1a2b58403a466baea65b89d3`。
- 第三者のソース・ROM・バイナリはGitに追加していない。

```sh
python3 tests/homebrew.py build/homebrew-research/freem_pong/bin/freempong.pce
```

ツールは任意のローカルパスに置いた対象ROMを受け取り、ネットワークへの接続やROMの自動取得は行わない。既知のROMハッシュを照合してから、同じ入力列を新しいSigmaプロセスで2回実行する。異なるROMの固定アドレスを誤って解釈しないため、未対応のハッシュは実行前に拒否する。`make test`からは呼ばず、第三者ROMを通常テストの必須条件にしない。

各実行には、開始時に読み取った`emu/pce/*.fs`を`build/homebrew/run-N/emulator/`へコピーして使う。同じリポジトリで別作業が進んでも、実行中のソースを入れ替えない。実行したソースのSHA-256、11地点の画像・RAM・SATB・ゲーム状態、CPUサイクルとサンプル数を`build/homebrew/report.json`へ記録する。生成したシナリオとstdout/stderrも各実行フォルダーへ残す。

## 入力シナリオと結果

フレーム数はリセット後からの累計。入力は指定地点まで保持し、次の地点へ進める前に切り替えた。ホストの物理キーではなく、ライブラリの`BUTTONS`を使っている。

| 地点 | 累計フレーム | 入力 | 1P RAM Y | 1P SATB Y | スコア P1:P2 |
| --- | ---: | --- | ---: | ---: | --- |
| boot | 120 | なし | 168 | 168 | 0:0 |
| down | 135 | 下を15フレーム | 198 | 194 | 0:1 |
| down-release | 138 | 解放3フレーム | 198 | 198 | 0:1 |
| up | 153 | 上を15フレーム | 168 | 172 | 0:1 |
| up-release | 156 | 解放3フレーム | 168 | 168 | 0:1 |
| run-press | 158 | RUNを2フレーム | 168 | 168 | 0:1 |
| run-release | 161 | 解放3フレーム | 168 | 168 | 0:1 |
| run-observe | 166 | さらに5フレーム | 168 | 168 | 0:1 |
| run-again | 168 | RUNを2フレーム | 168 | 168 | 0:1 |
| run-again-release | 171 | 解放3フレーム | 168 | 168 | 0:1 |
| continued | 600 | 入力なしで継続 | 168 | 168 | 0:3 |

各地点で256×240のPPM、8 KiBのRAM、先頭3個のSATBスプライトを保存した。背景、スコア、左右のパドルとボールを表示し、上下入力で画像も変化した。2P RAM Yも同じ168→198→168の変化。入力後の安定地点ではRAMとSATBのパドル位置が一致した。

押下中のRAMとSATBの4画素差は、ゲームの更新、CPUのSATBアップロード、VDC自動転送が同時ではないことを踏まえ、観察値として記録する。この値を実機での正しい遅延と判定しない。テストは移動中にRAM/SATBの厳密な同時一致を要求せず、解放後の安定地点では一致を要求する。

120フレームから600フレームの間にボール位置・スコア・サーブ待ちの状態が進行し、VBlank待ちで停止していないことを確認した。600フレーム時点ではマスタークロック **215,397,000**、CPU **71,798,970サイクル**、音声生成 **481,395ステレオサンプルフレーム**。音声バッファは各フレームと満杯時に破棄しており、発音の検証ではない。

現行作業ツリーを固定した2回は、全11地点の画像ハッシュ、全RAMハッシュ、SATBハッシュ、主要ゲーム変数、PC・サイクル・サンプル数が完全一致した。実行時間は約25.40秒と25.49秒だが、画像/状態の保存を含むため、純粋なコア性能測定と区別する。

代表的な画像データのSHA-256:

| 地点 | SHA-256 |
| --- | --- |
| boot (120) | `37b3d0631d63dd1cb332da299941fe336ea491f0fa2965b8d9c79e9e22fb24c9` |
| down (135) | `2b728921838677a9e9882002bf261ad81912531d4b057d31efc93506c6a18fd3` |
| up (153) | `6ced7ee36fe2a2896e20fa19c1d04851b393878b57969fe951fb9489c5a870c6` |
| continued (600) | `ad92294688b5c4929f75f5b95fde818b915016da7a1f6ba19eef6f05fd5758d4` |

ゲーム変数のアドレスは、同じ固定ソースに`ca65 -g`と`ld65 -Ln`を使って得た。デバッグ情報付きビルドのROMハッシュが通常ビルドと一致することも確認した。主なアドレスは、ゼロページの`player1Y=$31`、`player2Y=$32`、`ballX=$34`、`ballY=$35`、通常RAMの`inGame=$243D`、`gamePaused=$243E`、`scoreP1=$2440`、`scoreP2=$2441`。RAMファイルは物理8 KiBを保存し、ゼロページは先頭、通常RAMはアドレスから`$2000`を引いたオフセットで解釈する。[上流のRAM宣言](https://github.com/freem/freem_pong/blob/e7236e05d304cafe5ac7341bbc05607e5c3172c4/src/ram_game.inc)

## RUN操作で判明した制限

RUNを押した地点と解放後を含む5地点で`gamePaused=0`のままだった。したがってツールは`pause_verified=false`を明示し、pause/解除の合格を出していない。

ROMの5台分のPAD状態には、同じ`08`（RUN）、`40`（下）、`10`（上）がそれぞれ反復して入った。ROMは1Pと2Pの入力処理を続けて呼び、RUNが入ると非pause状態からpauseへ、pause状態からは解除へ進む。このソースと観察結果は、1台の入力を両方のプレイヤーが読んでRUN操作が相殺される状況と整合する。1P/2P独立入力やマルチタップは現実装の対象外である。命令ごとの`gamePaused`書込みトレースや実機1台パッドでの比較は未実施なので、pauseが維持されないこと自体をCPU/VDCの不具合と断定しない。[PCEの入力処理](https://github.com/freem/freem_pong/blob/e7236e05d304cafe5ac7341bbc05607e5c3172c4/src/game_pce.asm)、[2人分の呼出し順序](https://github.com/freem/freem_pong/blob/e7236e05d304cafe5ac7341bbc05607e5c3172c4/src/game.asm)

音声処理は上流で未実装であり、今回のソフトをPSG発音の合格判定には使わない。物理キーボード、実音声デバイス、実機映像、厳密なDMA競合や表示位相の一致もこの試験の対象外。

## 旧版との独立比較

現行と並行して行われているスクロールラッチ変更から切り離して評価するため、コミット`2e6832f73802f90bb97f55a6c721340402cc87a6`の`emu/pce/`だけをGitから`build/`へ抽出し、同じROM・同じ入力列を実行した。共有作業ツリーのチェックアウトは変更していない。

```sh
mkdir -p build/homebrew-old-2e6832f
git archive 2e6832f73802f90bb97f55a6c721340402cc87a6 emu/pce | tar -x -C build/homebrew-old-2e6832f
python3 tests/homebrew.py build/homebrew-research/freem_pong/bin/freempong.pce \
  --compare-root build/homebrew-old-2e6832f
```

旧版も600フレームを完走し、現行の2回と**全11地点の記録が一致**した。RUNの制限も同じ。報告書の`comparison.matches_first_run=true`がこの比較結果を表す。実機と一致したという意味ではない。

追加確認としてPythonの構文チェックを行い、対象外の自作ROMを指定するとハッシュ不一致で実行前に拒否することも確認した。通常のネットワーク不要テストには変更を加えていない。

特殊MWR面選択の変更完了後にも、最終コードを固定して600フレームを1回追加実行した。全11地点の記録は上記の結果と一致。記録は`build/homebrew-modes-final/report.json`。

## CPU VRAM要求待ち導入後の再確認（#2026）

追加調査日: 2026-12-13。タスク [P] #2026（親 #2017）、開始案内20:53 JST、終了予定21:10 JST。前節までの「旧版と全11地点一致」はCPU要求キュー導入前の記録であり、以下が新しい待ちモデルでの結果。

```sh
python3 tests/homebrew.py build/homebrew-research/freem_pong/bin/freempong.pce \
  --repeat 2 --output build/homebrew-vram-repeat
```

ツールが開始時に読み取ったソース一式を各実行へコピーする既存機能を使い、別の状態フラグ修正が進んでも、2回とも同一ソースを実行した。600フレームを2回完走し、全11地点の画像・全RAM・SATB・ゲーム変数・PC・サイクル/サンプル数が完全一致した。先行した`build/homebrew-vram-access/report.json`の実行とも全地点一致し、使用ソースのSHA-256も同じ。記録は`build/homebrew-vram-repeat/report.json`、実行時間は約28.60秒と28.52秒（画像/状態の保存込み）。

旧DMAウィンドウ版の比較元は`build/homebrew-dma-windows/report.json`と、その`run-0/emulator/`。その全ソースのSHA-256はコミット`c45bb18f441766310fc827038ce4fa5696b5345f`と一致し、新版の凍結ソースはコミット`c4433017351d153190bb8677f378f1912cd957c1`と全て一致した。新旧で変わったソースは`video.fs`、`system.fs`、`pce.fs`と追加の`vram.fs`で、CPU命令・bus・PSG・playのソースは同じだった。最初の10地点（120〜171フレーム）は画像とSATBが全て一致したが、途中のRAMゲーム状態・PCには差があり、600フレームでは画面とゲーム経過も分かれた。

| 600フレーム地点 | 旧DMAウィンドウ版 | 新CPU VRAM待ち版 |
| --- | --- | --- |
| score P1:P2 | 0:3 | 1:1 |
| ball RAM X,Y / direction | 32,230 / 0 | 164,181 / 5 |
| master clocks | 215,397,000 | 215,397,006 |
| CPU cycles | 71,798,970 | 70,988,214 |
| stereo sample frames | 481,395 | 481,395 |
| 画像SHA-256 | `ad92294688b5c4929f75f5b95fde818b915016da7a1f6ba19eef6f05fd5758d4` | `1436303f927a9ac37adc6b23294981345f32215af7e1415e7a945adf8252185a` |

CPU待ちはマスター時刻を進め、従来の命令サイクルとは別に記録されるので、CPU cyclesの減少だけをCPU停止やフレーム不足とは判定しない。`RUN-FRAME`はフレーム境界そのものへCPUを強制停止する関数ではなく、命令/待ち処理を終えて戻る。今回も採取時のPCとマスター時刻が一致していない点を踏まえてRAMを比較した。

### 途中の2P位置は入力処理の途中で採取されていた

新しいDown地点では1P Y=198、2P Y=196、Up地点では1P Y=168、2P Y=170だった。独立した読み取りトレースでCPUのXレジスタも確認すると、次の状態になっていた。

| 地点 | 新PC / X | 原本ソースでの位置 | 解放後3フレーム |
| --- | --- | --- | --- |
| Down、135 frame | `$E6E0` / 0 | `game_InputsGame_pce`の終了ラベル、1P処理のRTS直前 | 1P/2Pとも198 |
| Up、153 frame | `$E6D8` / 0 | 同関数のRUN判定、1PのY更新後 | 1P/2Pとも168 |

原本はX=0で1Pの入力関数を呼び、戻った後X=1で2Pを呼ぶ。したがってこの2画素差は、1Pが今回の上下入力を処理済みで2Pが次の呼出し前、という途中状態と整合する。安定地点では両者が一致し、その間も画像/SATBは旧版と同じだった。2P座標の破損と断定する観測ではない。[2人分の呼出し](https://github.com/freem/freem_pong/blob/e7236e05d304cafe5ac7341bbc05607e5c3172c4/src/game.asm)、[各プレイヤーのY更新](https://github.com/freem/freem_pong/blob/e7236e05d304cafe5ac7341bbc05607e5c3172c4/src/game_pce.asm)

### 待機ループのPRNGが経過時間の影響を受けることを観察

原本の`randomSeed`はゼロページ`$41`、`randNum`は`$E269`、seedを書き戻す命令は`$E274`。初期化後の待機ループはVBlankを待つ間にも`randNum`を繰り返し呼ぶ。これは時間から直接seedを作るコードではないが、次の割込みまでに何回ループできるかでPRNGの進み方が変わる。[PRNGとwaitVBlank](https://github.com/freem/freem_pong/blob/e7236e05d304cafe5ac7341bbc05607e5c3172c4/src/freempong.asm)

凍結した旧/newコアへ同じROMと入力列を与え、CPUを1命令ずつ進める独立したForth観察器を`build/`に作成した。実際に`randNum`入口を実行する前に呼出しを数え、IRQへ分岐するステップはその呼出数へ含めない。観察のためにCPUレジスタやROM/RAMを書き換えることはせず、通常の`MACHINE-STEP`間でPC・seed・待ち統計を読む。240フレームまでのログは`build/homebrew-rng-trace/{old,new}.log`、最初のseed書込みを確認した短い実行は同フォルダーの`*-first-store.log`。

| 観察点 | 旧版 | 新版 |
| --- | ---: | ---: |
| 最初のPRNG入口のmaster clock | 295,059 | 305,823 |
| 同地点の追加CPU待ちmaster clocks | 0 | 10,764 |
| 最初のseed書込み後（両方0→99）のmaster clock | 295,101 | 305,865 |
| frame 1までのPRNG呼出数 | 404 | 297 |
| frame 1末尾のseed | 77 | 235 |
| frame 120までのPRNG呼出数 | 351,663 | 347,552 |
| frame 120末尾のseed | 212 | 219 |
| frame 240までのPRNG呼出数 | 706,489 | 698,345 |
| frame 240時点の追加CPU待ちmaster clocks | 0 | 979,707 |

最初の16回について、**同じ呼出し番号の入口seed列は完全一致**した。初期サーブも両方で呼出3回目後のseed=239、方向6。初回PRNG入口と最初のseed書込みの時刻差10,764は、その時点の追加待ち統計10,764と一致した。一方、最初のフレーム末尾で既に呼出数とseedが異なり、同じフレーム数であることが同じPRNG状態を意味しないことを確認した。

さらに次のサーブを、方向設定後のラベル`$E639`で観察した。

| 次のサーブ | 旧版 | 新版 |
| --- | --- | --- |
| frame / master clock | 203 / 73,232,514 | 204 / 73,236,519 |
| PRNG累計呼出数 | 600,196 | 593,272 |
| 方向決定後のseed | 5 | 248 |
| ball direction | 4 | 3 |

この時は両方`curServe=0`で、原本は更新後seedの下位2bitに3を足して方向を決める。実測値は`(5 & 3)+3=4`、`(248 & 3)+3=3`と一致した。待ちによる時間の変化がPRNG呼出数と後続のサーブ方向へ影響する経路を、ソースだけでなく実行ログでも確認できた。[サーブ方向の選択](https://github.com/freem/freem_pong/blob/e7236e05d304cafe5ac7341bbc05607e5c3172c4/src/game.asm)

この根拠は、600フレームの差を単に画像破損とみなすべきでない理由になる。ただし全ての差がPRNGだけで説明できることや、新しいVRAM待ちが実機と一致することを証明するものではない。ソフト自身にも衝突判定の既知の制限がある。同じモデル・同じ入力列での再現性、安定時の入力/RAM/SATB整合、採用した待ちモデルの独立テストを分けて評価し、物理互換性の完全合格にはしない。

RUNのpause/解除が1台入力の両プレイヤー処理で相殺される既存の制限は、新版でも`pause_verified=false`のまま。今回の調査ではROMや共有テスト/コアを変更せず、第三者データもGitへ追加していない。
