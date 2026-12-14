# 採用した取得不足動作の独立回帰

2026-12-14、#2134。採否は[取得不足の判断](sprite-shortfall.md#採用判断2133)に固定した。新規`tests/sprite-shortfall.fs`と`tests/sprite-shortfall.py`で23,478 checks、失敗0・stack深さ0を確認した。ST0の既存自作7ROMも計66,048画素と評価ORが独立期待値へ一致した。本体は変更していない。

## 固定した期待値

- SM00/01 pair0/01 pair1/10/11の明示budget表を、0起点と8dot移動の両方で照合。42条件で必要mask/取得mask/全plane word/完了数と16dot出力を独立値から確認する。
- mask7の後にVRAMの全4面を変更しても3word/maskは保持し、未取得面を補完しない。sealedへの再READは無効で、不完全な部分は透明。plane0が取得済みzero、plane1がFFFFの完全取得では色2を出すため、zeroを未取得と混同しない。
- wide選択2部分のbudget16/20/32で、maskは15/0、15/1、15/15。非反転・反転と同budgetのoffset移動を含む12条件で、画面左からの完全取得部分だけを表示する。取得不足だけではORを増やさない。
- 15narrow（画面外）+wideは候補17部分・選択16部分で評価overflowとなる。wideは画面左halfのみ残り、横反転では右patternを使う。これは取得不足2部分試験と別の4条件で、既存CR許可・禁止後enable非再生・許可後disableでもIRQ保持・SR ACKを検証する。
- descriptorとSF取得だけではIRQを発生させず、SC描画の評価ORのみを維持する。IRQ操作後も取得済みmask/wordとread数は変えない。

表や同budget offsetの成功は、選択済みの整列scheduleの検証である。実機のodd blank破損やpartial面残像を再現したものではない。取得不足OR/そのdot、CGX専用不足IRQ、odd blank破損は採否どおり非対応とし、新しい実機確認待ちへ戻していない。

## ST0の原本画像

[既存7ROM](sprite-fetch-rom.md)の十分窓16/17対照、short16-sm0/short16-sm3、SM01/10/11を通常CPU経路5framesで再実行した。ST既定0をForth unitでもassertし、short候補を含めて既存16枠の原本画像・OR0/2を維持した。ST0の画像をST1の取得不足出力へ強制的に揃えない。

```sh
python3 tests/sprite-shortfall.py
```

結果は`build/sprite-shortfall/report.json`。source/Sigma/test/期待値fixture/ROM/画像hash、チェック件数を記録し、固定copy・driver・stdoutを同配下へ保存した。`build/`はGit対象外。初回のテスト自身のheader引数によるstack残りだけを修正し、最終版は全チェック成功した。`py_compile`と`git diff --check`も成功。性能・物理実機の比較は本回帰の対象にしない。
