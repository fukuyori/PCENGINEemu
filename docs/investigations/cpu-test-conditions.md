# CPU_Testの起動条件と画像比較

2026-12-14、#2136。提供ROM `roms/CPU_Test/CPU_Test_10.pce` は32,768 bytes、SHA-256 `63a568b8bda910cad744cac4661534e439913f80014aeac45bd69aa9c4518218`。素材・原本source・同梱画像は変更せず、Gitへ追加しない。

## 同じ条件で再現する自動回帰

`python3 tests/compat.py roms/CPU_Test/CPU_Test_10.pce`を使用した。ROMを直接LOADしてRESETし、起動メニューは通さない。120 frames後にRAMの2-cycleページを取得。RIGHTを5 frames押して20 frames離す操作で3/4/5/6/7/8/Xへ進む。LEFTを7回で2へ戻し、SELECTを1回でROM実行へ切り替え、同じRIGHT列を繰り返す。総670 frames、16枚。原本`CPU_Test.asm`の初期RAM設定とRIGHT/LEFT/SELECT処理に対応する。

実行設定は現在の既定AUTO、BRA AUTO、POLL OFF、ST OFF、描画短縮ON。画像は288×243のRGB PPM。RAM/ROM両方の全8ページのheaderがそれぞれ異なることもtoolが確認する。現在sourceの全core hash、素材hash、旧/新report、画像metadataは`build/cpu-test-2136/`へ保存した。

16枚すべての画素SHAとsingle-edge診断値が、保存済み`compat-report.json`と完全一致した。旧reportの元core hashは記録されていないため、固定した特定commitとの比較とは呼ばない。同ROM・同入力の既存回帰artifactとの一致である。XページはRAMで46 single-edge rows、x=31–40、ROMで46 rows、x=32–40。これらは色境界の診断値であり、実機の正しいVRAM待ち時間を認定する閾値ではない。

## 提供画像を混ぜない比較表

原本`readme.html`のcaptionと本文から次のように分類した。PNGの実寸を読み、HTMLの表示サイズとは区別した。

| 対象 | 起動・実行条件 | Xページの原本 | PNG実寸 | 今回の扱い |
| --- | --- | --- | --- | --- |
| 本エミュレーター | LOAD/RESET、menuなし、RAM/ROMを指定入力で選択 | `build/cpu-test-ram-x.ppm` / `cpu-test-rom-x.ppm` | 288×243 | 同じ入力の回帰比較 |
| 作者のPCE実機 | メニューなしPCE 8M Flash | `8M_XL.png` | 710×480 | 別条件の参照資料 |
| 作者のPCE＋SSDS3 | 起動menu経由、RAM test | `8MSSDS3RAM_XL.png` | 710×480 | menuなしと分離した参照資料 |
| Mednafen | 同梱時点のemulator設定 | `CPU_Test-0007.png` | 560×476 | 実機画像とは分けた参考 |
| MiSTer | 同梱時点のFPGA core設定 | `Mister_CPU_Test_0009.png` | 540×484 | Mednafen/実機と分離した参考 |

MiSTerのROM画像もDDR3とSDRAMを分ける。2-cycleはそれぞれ`Mister_CPU_Test_0014.png`と`Mister_CPU_Test_0022.png`で、両方270×242。RAM画像や他のROM記憶装置の画像と同じ期待値へ統合しない。

作者の説明ではmenuによるVDC/VCE/RAM初期化と電源投入時の相対状態がXページのVRAM転送へ影響する。通常RAM block転送とVRAM read/write転送を分ける必要がある。原本XコードはMARR/MAWRの準備と長さの違うTAI/TIAを含むため、1つの色境界差から個々のport waitを逆算しない。

同梱PNGには実機の全初期状態、取得位相、ROM payload hash、参照emulatorの全設定がそろっていない。これらの画像に対する絶対dot一致は検証対象外とし、後日の確認待ちにはしない。拡大率・crop・pixel対応も異なるため、単純な全画素hash一致を要求しない。物理実機比較は実施しない。

ラッチ/待ちの境界期待値は登録済み#2137と#2197–#2199の参照モデル・独立ROMで扱い、その採否を#2138でまとめる。本資料から新しい実機測定義務を追加しない。
