# FETCH命令フェッチ候補の実測と不採用判断

2026-12-13、21:45 JST開始。測定は21:51 JSTに実施。タスク #2066（名前を識別子とする）。本体は変更せず、`767d5d1`の固定コピーへ候補を入れて比較した。

**今回はFETCHの本体変更を採用しない。** local案は単体ループで約15〜16%短縮したが、通常デモ60フレームでは中央値約1.57%の短縮だった。CPU単独runnerとのgeneric互換、I/O副作用順序、compile-time分岐の維持負担に対して全体寄与が小さいため、root判断で測定を成果として確定した。小さいが観測された改善を「効果なし」と読み替えず、この条件を超える一般化もしない。

## 比較した候補

基準:

```forth
: FETCH PC @ BUS@ PC @ 1+ 65535 AND PC ! ;
```

local案（通常RAM/ROM/open-busではPCを1回読み、read-bank表から直接読む）:

```forth
: FETCH PC @ { address }
 address 65535 AND 13 RSHIFT MPR + C@ CELLS READ-BANKS + @ ?DUP IF
  address 8191 AND + C@ address 1+ 65535 AND PC !
 ELSE address 8191 AND IO@ PC @ 1+ 65535 AND PC ! THEN ;
```

stack案（同じ分岐をlocalsなしで処理し、既存BANKを使用）:

```forth
: FETCH PC @ DUP BANK CELLS READ-BANKS + @ ?DUP IF
  SWAP DUP 8191 AND ROT + C@ SWAP 1+ 65535 AND PC !
 ELSE 8191 AND IO@ PC @ 1+ 65535 AND PC ! THEN ;
```

既存READ-BANKSを毎回読むだけで、新しいMPR/page永続cacheはない。I/O分岐では従来通りIO@の後にlive PCを読み直す。I/O callbackがPCを変更した場合はその新値をincrementし、throwした場合はincrementしない。PCを先に進めてからBUS@を呼ぶ案は、callbackが見るPCと例外時の順序を変えるため候補から除外した。

## 測定条件と再現物

- Linux x86_64、FORTH/Sigma 0.15.2。SigmaバイナリSHA-256: `7c60d811d1fb7eb5de04801ec93ebe2c81f2eb3b4f7f07d66eb97b43a75c59ad`。
- `git show 767d5d1:<path>`で`emu/pce/*.fs`と`tools/demo.py`を各候補の固定ディレクトリへ抽出。各コピーはcpu.fsの上記1定義だけが異なる。
- `--profile`を付けず、普段のcompiler/native実行設定で測定。起動・初期化は`UTIME`の開始前、state保存は終了後に行う。
- rootからCPU測定枠の開始許可を受け、PSGとROMの重測定終了後に単独で実行。microは各5回、デモは各3回。奇数roundはbaseline→local→stack、偶数roundはstack→local→baselineの順。
- microは2,097,152回のFETCHとchecksum加算。PCの16bit空間を32回巡回する。ROM全体を`$A5`、RAMを`$3C`で満たす。混合のIO@は副作用のない定数90のhookであり、実デバイスI/Oの待ち時間は測っていない。
- 実デモは固定生成器から作ったROMを60フレーム、ヘッドレスのコアループで実行。PCMは明示消費し、ウィンドウ・音声device・画像/音声ファイル送出は測定区間に含めない。

再現用の固定ソース・Forth driver・比較スクリプトは`build/fetch-probe/{baseline,local,stack}/`、`build/fetch-probe/run.py`へ保存した。`python3 build/fetch-probe/run.py`で同じ順序の再実行ができる。`build/`はGit対象外なので、新しいcheckoutではこれらが自動作成されるわけではない。再構築時は上記commitの全コアを抽出し、FETCHを候補へ差し替えてから下記driverと同じ条件を使う。

micro driverの共通部分:

```forth
INCLUDE emu/pce/pce.fs ALSO PCE DEFINITIONS
65536 ROM-SIZE ! MAP-CART
ROM ROM-MAX 165 FILL RAM 8192 60 FILL
: MICRO-IO DROP 90 ; ' MICRO-IO IS IO@
\ ここに下表のMPR設定を1つ挿入する。
0 PC !
: MICRO UTIME DROP { started } 0 { sum }
 2097152 0 DO FETCH sum + TO sum LOOP
 ." RESULT " UTIME DROP started - . sum . PC @ . ;
MICRO DEPTH . CR BYE
```

| 条件 | MPR設定 |
| --- | --- |
| rom | `MPR 8 0 FILL` |
| ram | `MPR 8 248 FILL` |
| open | `MPR 8 128 FILL` |
| mixed | logical page 0〜7に順に`0,248,128,255,1,249,254,127`を`C!` |

デモdriverの測定本体は以下。ROMのロード・RESET後に呼ぶ。

```forth
: DRAIN 0 PCM-SIZE ! ; ' DRAIN IS PCM-FULL
: MEASURE UTIME DROP { started }
 60 0 DO RUN-FRAME DRAIN LOOP
 ." RESULT " UTIME DROP started - .
 FRAME# @ . MASTER-CLOCK @ . CYCLES @ . PC @ .
 A @ . X @ . Y @ . SP @ . P @ . SAMPLE-COUNT @ . VSTATUS @ . VIRQ @ . ;
MEASURE DEPTH . CR
```

元cpu.fsのSHA-256は`3245b7d0e6b983744a2d615ebb447f6d9b8e04f79dfa3592d280b1112c5485bc`、local案は`e48de5b93009a0613729d7a9743266a93f3348ed6693affcfadf37695f2702c9`、stack案は`2403376250a47c3304f2acd1c5cdec9d70de63f76dc236dfb293d73065f3231e`。全ソースハッシュ、実行順序、終了状態、生値は`build/fetch-probe/report.json`へ保存した。

既存の5フレームprofileにはFETCH 330,433回、BUS@ 381,368回、BANK 385,232回が記録されているが、これは呼出し数/演算数でありwall timeの内訳ではない。Sigmaの通常の短いcolon展開について、ローカル`src/core/inline_calls.zig`はstraight-lineかつ`max_body=4`という制限を持ち、FETCHの定義はその単純な展開範囲より長い。ただし、別のnative実行最適化もあるため、ソースの見た目だけでcall除去の速度を推測せず、通常設定の実測を採否の根拠にした。`SEE`に元の語名が表示されることだけでも、実行時の展開有無は断定しない。

## 意味保存の独立検証

各候補を含む完全なコアで、同一の18,494チェックが失敗0、終了時stack深さ0だった。

- 256種のMPR bank×8 logical page×offset 0/1/8191を、ROM/RAM/open bus/IOの独立した期待値と比較。IO呼出し有無も確認。
- PC=`$FFFF`の16bit wrap、および16bit外のPC入力からのaddress maskを確認。
- I/O callbackが読む元のPCとport、callback自身によるPC/MPR書換え、PC=`$FFFF`への変更後のwrapを確認。
- I/O callback内のthrowを伝播し、callbackが変更したPCをFETCH側で追加incrementしないことを確認。
- MPRを続けて変更し、直後のFETCHが新しいbankを使うことを確認。

デモの全9runはCPU終了状態、master clock、sample数が一致し、測定後に保存したRAM/VRAM/全PIXELS/全FRAME-RGBの連結SHA-256も`e8a42d5c3ff959b76a8822950147aafb7ffca14e1187f208909fd7f1e3154c62`で一致した。これは外部CPU全ベクトルや全ゲームの新規互換性検証ではない。

## 生値と結果

以下は秒、各セルは実行した順の生値。測定桁数と同じ絶対精度を保証しない。

| workload | baseline | local | stack |
| --- | --- | --- | --- |
| rom | 0.174535, 0.176058, 0.172214, 0.172986, 0.171070 | 0.143634, 0.144154, 0.145188, 0.144503, 0.144829 | 0.160384, 0.161118, 0.160402, 0.160717, 0.162669 |
| ram | 0.173180, 0.171263, 0.172748, 0.172642, 0.171914 | 0.144649, 0.145141, 0.144884, 0.145008, 0.145096 | 0.162287, 0.163754, 0.160857, 0.160352, 0.162399 |
| open | 0.173129, 0.172213, 0.171974, 0.170662, 0.172320 | 0.144469, 0.144069, 0.144357, 0.144491, 0.144670 | 0.160660, 0.163110, 0.159704, 0.160496, 0.162085 |
| mixed | 0.172059, 0.173868, 0.174349, 0.174956, 0.174459 | 0.146073, 0.145851, 0.149153, 0.149194, 0.148125 | 0.162209, 0.161554, 0.166295, 0.164380, 0.162301 |
| demo 60 frames | 3.017873, 3.014142, 3.022492 | 2.967008, 2.970619, 2.980711 | 2.998237, 3.012264, 3.000518 |

| 60frame中央値 | baseline | local | stack |
| --- | ---: | ---: | ---: |
| 秒 | 3.017873 | 2.970619 | 3.000518 |
| baseline比の短縮 | — | 1.57% | 0.58% |

local案のデモは3roundとも短縮し、roundごとの比は約1.38〜1.69%だった。stack案は約0.06〜0.73%で、実行間の揺らぎに近い。microの大きい比率を、エミュレーター全体の改善率として扱わない。

## 不採用の理由と残る設計条件

`tests/public.py`は独立した2 MiB MEMORY/MPR/BUS@のheaderからcpu.fsをロードし、READ-BANKSやBANKを定義しない。そのため、測定した候補をそのまま本体へ入れるとCPU単独モジュールの互換性を壊す。

採用する場合は`[DEFINED] READ-BANKS`（stack案ではBANKも）等によるcompile-time選択で元のgeneric FETCHを残すか、別のbind構成が必要になる。compile-time選択ならfull PCE側にruntime分岐を追加せず実現できる可能性はあるが、両方の構成を保守・検証する負担が生じる。実測はfull PCE構成だけなので、generic CPU側でも速くなるとは主張しない。

rootはこの保守負担と約1.57%の全体寄与を比較し、今回は本体導入を見送った。cpu.fs、MPR cache、公開CPUテストheaderは変更していない。I/O副作用順序・throw・全bankの意味保存は今後の候補にも必要な条件として残す。
