# 隔離Sigma nativeビルドと最小試験（#2175）

2026-12-14。既存native試作の隔離ビルドは成功した。最小整数・DO・CASEでnative進入を確認した一方、PC-ENGINEのdemo/six-waves/freemPong各2frameではnative進入が全て0だった。既存機構をONにするだけで、この観測区間のエミュレーター処理が機械語へ移るという根拠は得られなかった。

[対応範囲調査](sigma-native-coverage.md)とSigmaの試作停止・製品非採用方針を維持する。allowlist/backendの変更、外部Sigma作業ツリー・既定バイナリの変更、製品への組込みは行っていない。

## 固定条件

| 対象 | 条件 |
| --- | --- |
| Sigma source | clean `d35b101c96d513b19a6fb4e5390d4216af8b8c9d` をgit archiveで `build/native-probe/source` へexport |
| compiler | `zig version` = `0.17.1` |
| ビルド | `-Doptimize=fast -Dnative-code=l1 -Dnative-code-limit-mib=16 -Dnative-code-proof=true -j1`、その他は元buildの既定 |
| prefix | `build/native-probe/sigma-l1-proof` |
| local cache | `build/native-probe/cache` |
| global cache | `ZIG_GLOBAL_CACHE_DIR=…/build/native-probe/global-cache` |
| 生成binary SHA-256 | `3d20f058d39efcc887b8926e254518ab856e23c27705a17095f62ceb85597c8b` |
| 既定binary SHA-256 | `/home/fuk/bin/sigma` は作業前後とも `7c60d811d1fb7eb5de04801ec93ebe2c81f2eb3b4f7f07d66eb97b43a75c59ad` |

CLIの `zig build --global-cache-dir` はこのZigで未対応だったため、環境変数による同じ隔離cache指定へ修正した。ソース修正は不要だった。作業後も外部SigmaのHEADは同じで、worktree変更なし。

native有無は同じ生成binaryを `--native-code-proof-report` 付きで起動し、対照だけ `--no-native-code` を加えた。proofビルドは実進入を確かめるためのもの。製品用L1と異なる処理・計数を含むため、実行時間を製品の速度効果へ換算していない。

## 最小Forth試験

全7件のON/OFFで正常終了し、結果・stack depth 0が一致した。OFFのnative entryは全て0、ONでもinvalid_executionsは全て0。

| 内容 | ON entry | 解釈 |
| --- | ---: | --- |
| 長さ5の整数1+ helperと検算 | 1 | 通常短語inline上限4を超える認証済み整数経路へ進入 |
| 通常DO/LOOPとIによる和 | 1 | この通常loopの対応を実証 |
| CASE/OF/ENDCASE | 1 | このCASEが対応Opへlowerされた場合の対応を実証 |
| CATCH/THROW | 1 | VM側CATCHから子FAILへ進入（vm_to_native=1）。CATCHを含む語全体のnative化ではない |
| DEFER→DUP | 0 | 動的targetを使う親語はVM |
| localsを使う整数語 | 0 | locals付き語はVM |
| VARIABLEへの!/@ | 0 | メモリー操作を使う語はVM |

## PC-ENGINE最小試験

同じForth sourceと同じbinaryのON/OFFを比較した。エミュレーターは `build/native-probe/pce-source` に凍結し、FRAME-ENGINE=0、その他は当該sourceの既定。105個のmodel scalarと比較ハーネスの全配列（RAM、MPR、VREG、VRAM、SATB、palette、画面、PSG、PCM等）を保存した。source/ROMのSHAと比較対象一覧は `build/native-probe/report.json` にある。

| ROM | frame数 | ON entry | ON/OFF snapshot |
| --- | ---: | ---: | --- |
| demo | 2 | 0 | 1,957,760 bytes全一致 |
| six-waves | 2 | 0 | 1,957,760 bytes全一致 |
| freemPong | 2 | 0 | 1,957,760 bytes全一致 |

各ケースはプロセス初回の2frameである。steady状態・長時間の全経路を観測した結果ではない。demoのROM SHAは `519b3f30c13ec23acc30a263e6170fdb936116fb0d64e22b4587e1d873bb1bbe`、six-wavesは `5061c028c5dcd9a1637cbfb08594f2edbe668eb26e4bdaf12f3bbc317915f17c`、Pongは `ee6d33951770a79eb042e7039e11cadf1bff5c0f1a2b58403a466baea65b89d3`。第三者ROMを追加配布していない。

この範囲のentryが0である以上、ON/OFFの時間差をnative実行による高速化とは呼べない。source由来のmemory/locals/EXECUTE/DEFER制約と整合する。純整数のpositive controlが進入したため、単にビルド水準や生成上限の指定を忘れたことによる全case entry0ではない。

## 再現

準備済みの隔離sourceを使う場合のbuildコマンド（絶対prefix/cacheを指定する）。

```sh
cd /home/fuk/source/forth/PCENGINEemu/build/native-probe/source
ZIG_GLOBAL_CACHE_DIR=/home/fuk/source/forth/PCENGINEemu/build/native-probe/global-cache \
zig build -Doptimize=fast -Dnative-code=l1 -Dnative-code-limit-mib=16 \
  -Dnative-code-proof=true -j1 \
  --prefix /home/fuk/source/forth/PCENGINEemu/build/native-probe/sigma-l1-proof \
  --cache-dir /home/fuk/source/forth/PCENGINEemu/build/native-probe/cache
cd /home/fuk/source/forth/PCENGINEemu
python3 tools/native_probe.py
```

`tools/native_probe.py` は最小7件を自分で生成し、既存の隔離binaryでON/OFF比較する。ビルドや外部Sigma変更は行わない。PCEの2自作ROMは `build/performance-baseline/{demo,six-waves}`、Pongは `build/homebrew-research/freem_pong/bin/freempong.pce` が前提。`--sigma` と `--output` で隔離binary・出力先を指定できる。各stdout/stderr、実進入・Op計数、snapshotをbuild下へ保存する。実機表示/聴感や実時間性能の試験ではない。

#2175は子#2265（準備）、#2266（隔離build）、#2267（最小試験・記録）へ分割した。root性能測定とCPU使用を直列化し、build前の待機を含めた進捗をCLIへ記録した。

## 採否（#2176）

rootは本エミュレーターの速度改善候補として既存nativeを採用しないと決定した。純整数のpositive controlが動く隔離buildでもPCEの観測3区間はentry0であり、source上のmemory/locals/EXECUTE/DEFER制約も主要経路へ適用できない理由になる。2frameの観測を全steady経路の証明とはしないが、製品へ組み込む効果の根拠は得られていない。

proof計数の時間を速度比較へ換算せず、効果を実証できない機能を有効化するためのproofなし再buildや製品binary置換は行わない。backend開発を再開せず、Sigmaの既存試作停止方針と通常VMを維持する。採用済みBRA/描画短縮とForth側の改善を継続し、最終実時間gateは登録済み#2177/#2194で別判定する。
