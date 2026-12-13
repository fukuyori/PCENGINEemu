# 周辺イベント集約の試作

標準実行経路への採用は保留した。通常デモの60frame実行時間が約1.4%増加したため、標準の`emu/pce/system.fs`は78596fdのscalar版を維持する。6音デモの改善を全ROMの改善とは扱わない。

| 通常build・各60frame・交互3回の中央値 | scalar | 最終試作 |
| --- | ---: | ---: |
| demo | 2.923560秒 / 20.523fps | 2.964230秒 / 20.241fps |
| six-waves | 1.866488秒 / 32.146fps | 1.509611秒 / 39.745fps |

[測定値・ソースとSigmaのSHA](event-batching-results.json)には全12runとCPU終了状態を保存した。起動・ファイル・window・物理音声を含まないUTIME。profileは無効。各runのmaster/cycles/CPU/sample/stackが一致した。前後の実行を交互にしているが、一般的な速度や他環境での差を保証する値ではない。

[試作パッチ](event-batching.patch)はcore、共通compile-time body、38個の追加assertion、通常テストへの比較追加を含む。標準へは適用しない。`tools/benchmark.py`だけは、試作bodyを含む場合にもno-audio診断を生成できるよう対応した。

## 検証

- 78596fd固定版との15シナリオ、83 scalar fields、全mutable device memory、callback観測を照合。56 snapshots / 109,624,704 bytesが一致。
- custom IO/BLOCK、PCMからのpublic step・入れ子frame、hook差替え、CPU/PCM THROW、VRR高read後queue、公開zero tickを含む。
- 標準版の`make test`: Forth971,683、host音声868、PSG14,793 frames、全ROM・94integration checks成功。
- パッチを別の作業コピーへ適用後の`make test`: Forth971,721、上記比較と全既存検証が成功。両方の画像・PCMハッシュを維持。
- 両版のbenchmark全8診断条件を2frames/各1回で実行し、profile生成・CPU状態比較・共有bodyのno-audio置換を確認。この短縮実行を性能値には使わない。

これは現在のデジタルモデルとの同値比較であり、実機精度の証明ではない。ゼロtickの副作用は[実測記録](../investigations/device-tick-profile.md)、設計は[イベント集約設計](../investigations/event-batching.md)を参照。

## 再現

検証用worktreeで適用し、標準作業ツリーと区別できる。

```sh
git worktree add --detach build/event-repro HEAD
cd build/event-repro
git apply --check docs/experiments/event-batching.patch
git apply docs/experiments/event-batching.patch
make test
mkdir -p build/scalar-reference
git archive 78596fd emu/pce | tar -x -C build/scalar-reference
python3 tests/event-batching.py --baseline build/scalar-reference
python3 tools/benchmark.py --frames 60 --runs 3
```

無指定の`tests/event-batching.py`は同じcanonical coreのbatch無効/有効を比べる。`--baseline`指定では別の固定scalarソースを参照する。通常の標準版ではこの診断は`make test`へ追加していない。

次の採用条件は、I/Oの多い経路でも追加分岐・関数呼出しの負担を抑え、同じ状態比較を通したうえで通常デモの退行を解消すること。閾値64は試作の負荷判断であり、ハードウェア仕様ではない。
