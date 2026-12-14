# 提供済みROMの一覧と実行条件

2026-12-14、#2235。開始13:52 JST、終了予定14:05 JST。素材は`roms/`を`Path.rglob`で走査した。Gitignore対象を除く`rg --files`だけでは一覧にならない。全8個の展開済み.pceをhash計算し、323個のZIPは中央目録だけ読んだ。ZIPメンバーを展開・hash計算・実行していない。3個の7zも展開・実行していない。提供素材をGitへ追加しない。

基準コードは`d82d3305e5a5a9c56e02b812a0691588a678213c`の`emu/pce/bus.fs`。以下の受理判定はこのコードから導いたサイズ判定であり、ゲームが起動・描画・音声・入力に合格した結果ではない。

## 現LOAD-ROMとmapperの範囲

- 直接ロードできる入力は展開済みの生ROM。ZIP/7z/CUE/ISOを直接処理する機能はない。
- ファイル長が8192以上かつ1MiB+512以下で、長さを8192で割った余りが512なら先頭512byteを無条件で飛ばす。この判定はheader内容を識別していない。
- header除外後は8192byte単位、かつ2冪サイズまたは384KiB/768KiBに限る。非2冪の72/80/88/320KiB等は現在拒否する。素材を自動paddingして合格扱いしない。
- ROM領域は1MiB。通常cart bankをサイズに応じてmirrorし、384KiBと768KiBに専用offsetを持つ。特殊bank切替mapper、cart RAM、CD-ROM、SuperGrafxの第2VDCはこのloader/mapで対応しない。サイズ受理と必要hardware対応を分ける。

## 展開済み.pce全件

512欄は現loaderの長さ規則に一致する意味で、header内容の保証ではない。SHA-256は元ファイル全体。payload SHAは512byteを除いた入力の識別用で、素材を書き換えていない。

| パス | 元byte | 512欄 | payload byte | サイズ受理 | SHA-256 |
| --- | ---: | --- | ---: | --- | --- |
| roms/CPU_Test/CPU_Test_10.pce | 32768 | なし | 32768 | 可 | `63a568b8bda910cad744cac4661534e439913f80014aeac45bd69aa9c4518218` |
| roms/KEX_v1.01.pce | 262144 | なし | 262144 | 可 | `dd0800dc5e38ed320293b59910d0b2a1f02990744e8eaca75ffd596378f343b8` |
| roms/TalesOfTheUnemployed_PartyVersion.pce | 131584 | あり | 131072 | 可 | `1d9fc02f1c0a1f6738d37fec63deca62d4b8a4009ae0c0cc4cd5aeee57e4167b` |
| roms/alice_event.pce | 90624 | あり | 90112 | 拒否 | `d8f96c9cba549e9cec612b30acc654e08068fc56324677633a4f12725fa63ae4` |
| roms/fumobinning.pce | 73728 | なし | 73728 | 拒否 | `6825285b9fd83cb106d610bcc44e9f3dcacf77f6ee762c709d6c99a8bffa9698` |
| roms/jurl.pce | 262144 | なし | 262144 | 可 | `59cac8a608eb62ca05151892baf1299e119148794b428b91caf6627f0cfc1db6` |
| roms/stun_pong.pce | 82432 | あり | 81920 | 拒否 | `20aea0151312d7d766359388ea37b318ac4d11d665708983a2ca37018927fac0` |
| roms/timefend.pce | 82432 | あり | 81920 | 拒否 | `5dbf8d9c7966ccac64fe8eeef93119521a8921c80dda2f4fc2b1dad9a7fe20b4` |

512byte除外でhashが変わる4件:

| パス | payload SHA-256 |
| --- | --- |
| roms/TalesOfTheUnemployed_PartyVersion.pce | `b701dc884af6201a914961a2103fcfb1fb29f653593d155c8eabc8a04f322c15` |
| roms/alice_event.pce | `fd0e498d720f166960ad2610abd0cd0939b4856db17bfd34601e4f3557926152` |
| roms/stun_pong.pce | `e67a49ac2c91c06fc40b88ce000048c3a56e7045983ba046b4dbb870cc42a320` |
| roms/timefend.pce | `900e8c25bd294d9c47344254afe714a57e98bbb7e4ad25118bc67759dfa750ba` |

サイズ受理4件はCPU_Test、KEX、Tales、jurl。stun_pong/timefend/alice_event/fumobinningの拒否は起動後のCPU/VDC互換性とは別のloader制限である。

## ZIP集計と対象分類

ZIP323件は全件目録を読めた。通常ファイル352件、暗号化flag0件。拡張子は.pce322、.wav23、.pdf4、.iso1、.cue1、.txt1。圧縮解除後のサイズだけを参照し、CRC検証や内容形式の検証は行っていない。

| .pce元byte | 件数 | 現サイズ規則 |
| ---: | ---: | --- |
| 131072 | 6 | 受理候補 |
| 131584 | 1 | 受理候補 |
| 262144 | 106 | 受理候補 |
| 327680 | 1 | 拒否 |
| 393216 | 71 | 受理候補 |
| 524288 | 119 | 受理候補 |
| 786432 | 9 | 受理候補 |
| 1048576 | 8 | 受理候補 |
| 2621440 | 1 | 拒否 |

322個の.pceのうち320個がサイズ上の通常HuCard候補。例外は`ninjabutai_demoV1-1.pce`の327680byte（320KiB、非2冪）と`Street Fighter II' - Champion Edition (Japan).pce`の2621440byte（2.5MiB、上限超過）。候補320個に特殊hardwareが不要と保証していない。

`FX Unit Yuki Demo.zip`はCUE/ISO/WAVのCD系構成で、通常HuCard実行候補から除く。PDF/TXTは付属資料で実行入力ではない。ZIP/member名に`.sgx`、`(SGX)`、`SuperGrafx`を含むものは0件だったが、拡張子だけではSGXを識別できないため、SGX対応済みという結論には使わない。cart RAMや特殊mapperの必要性もサイズ/名前だけで自動判定しない。

7zの3件は次の通り。大きなCD系素材を一括展開しないため、今回は外側の名前/サイズだけ記録した。未処理を新規実機測定義務にはしない。

| パス | byte |
| --- | ---: |
| roms/The Nyanja 1p PC Demo.7z | 161036091 |
| roms/nyanja-demo-final(1).7z | 134282131 |
| roms/nyanja-demo-final.7z | 134282131 |

## 次に実行する代表候補

これは提供素材内からの実行順提案で、面白さや機能対応の評価ではない。

1. `roms/KEX_v1.01.pce`と`roms/jurl.pce`: 256KiB、headerなし、直接入力可能。まず展開操作を介さず共通の短時間run条件で画像/CPU停止/音声/入力の観測を作る。
2. `roms/TalesOfTheUnemployed_PartyVersion.pce`: 128KiB+512byteで、既存header除去の経路を通す比較候補。
3. `Aetherbyte_Reflectron.zip`の`reflectron.pce`: 256KiBのZIP内候補。実行時はこのメンバーだけGit対象外のbuild配下へ取り出し、取り出した内容hashを記録する。
4. `Bomberman (Japan).zip`内.pce（256KiB）と`1943 Kai (Japan).zip`内.pce（512KiB）: 異なるサイズの標準HuCard候補として短時間観測へ追加する。起動合格を予告しない。

CPU_Testは既存CPU検証の対照で、未実行のゲーム代表と混ぜない。初回は同じcore revision、ROM元hash/実行payload hash、RESET、frame数、入力列、engine選択、画面/PCM出力条件を固定する。タイトル表示、入力応答、継続描画、音声、例外を別項目で記録し、短時間起動だけで全機能合格と書かない。既登録の互換性工程へこの一覧を入力し、新規の未確認機能や測定義務を増やさない。

## ZIPメンバー全一覧

再現用の中央目録。パスは`roms/`相対。内容を実行・展開した一覧ではない。

| ZIP | メンバー | 非圧縮byte | 拡張子 |
| --- | --- | ---: | --- |
| Aetherbyte_Reflectron.zip | reflectron.pce | 262144 | .pce |
| Aetherbyte_Reflectron.zip | Reflectron Manual.pdf | 1201726 | .pdf |
| FX Unit Yuki Demo.zip | FX Unit Yuki Demo/01 FX Unit Yuki Demo.wav | 7117196 | .wav |
| FX Unit Yuki Demo.zip | FX Unit Yuki Demo/02 FX Unit Yuki Demo.iso | 4761600 | .iso |
| FX Unit Yuki Demo.zip | FX Unit Yuki Demo/03 FX Unit Yuki Demo.wav | 20015564 | .wav |
| FX Unit Yuki Demo.zip | FX Unit Yuki Demo/04 FX Unit Yuki Demo.wav | 18714908 | .wav |
| FX Unit Yuki Demo.zip | FX Unit Yuki Demo/05 FX Unit Yuki Demo.wav | 1886348 | .wav |
| FX Unit Yuki Demo.zip | FX Unit Yuki Demo/06 FX Unit Yuki Demo.wav | 1655852 | .wav |
| FX Unit Yuki Demo.zip | FX Unit Yuki Demo/07 FX Unit Yuki Demo.wav | 43751948 | .wav |
| FX Unit Yuki Demo.zip | FX Unit Yuki Demo/08 FX Unit Yuki Demo.wav | 16816844 | .wav |
| FX Unit Yuki Demo.zip | FX Unit Yuki Demo/09 FX Unit Yuki Demo.wav | 40219244 | .wav |
| FX Unit Yuki Demo.zip | FX Unit Yuki Demo/10 FX Unit Yuki Demo.wav | 39541868 | .wav |
| FX Unit Yuki Demo.zip | FX Unit Yuki Demo/11 FX Unit Yuki Demo.wav | 38085980 | .wav |
| FX Unit Yuki Demo.zip | FX Unit Yuki Demo/12 FX Unit Yuki Demo.wav | 39866444 | .wav |
| FX Unit Yuki Demo.zip | FX Unit Yuki Demo/13 FX Unit Yuki Demo.wav | 13168892 | .wav |
| FX Unit Yuki Demo.zip | FX Unit Yuki Demo/14 FX Unit Yuki Demo.wav | 45424220 | .wav |
| FX Unit Yuki Demo.zip | FX Unit Yuki Demo/15 FX Unit Yuki Demo.wav | 12931340 | .wav |
| FX Unit Yuki Demo.zip | FX Unit Yuki Demo/16 FX Unit Yuki Demo.wav | 12931340 | .wav |
| FX Unit Yuki Demo.zip | FX Unit Yuki Demo/17 FX Unit Yuki Demo.wav | 12931340 | .wav |
| FX Unit Yuki Demo.zip | FX Unit Yuki Demo/18 FX Unit Yuki Demo.wav | 12931340 | .wav |
| FX Unit Yuki Demo.zip | FX Unit Yuki Demo/19 FX Unit Yuki Demo.wav | 12931340 | .wav |
| FX Unit Yuki Demo.zip | FX Unit Yuki Demo/20 FX Unit Yuki Demo.wav | 12931340 | .wav |
| FX Unit Yuki Demo.zip | FX Unit Yuki Demo/21 FX Unit Yuki Demo.wav | 12931340 | .wav |
| FX Unit Yuki Demo.zip | FX Unit Yuki Demo/22 FX Unit Yuki Demo.wav | 12931340 | .wav |
| FX Unit Yuki Demo.zip | FX Unit Yuki Demo/23 FX Unit Yuki Demo.wav | 21257420 | .wav |
| FX Unit Yuki Demo.zip | FX Unit Yuki Demo/24 FX Unit Yuki Demo.wav | 19933244 | .wav |
| FX Unit Yuki Demo.zip | FX Unit Yuki Demo/FX Unit Yuki Demo.cue | 1945 | .cue |
| Nantettatte_Engine.zip | Nantettatte Engine/Nantettatte Engine.pce | 262144 | .pce |
| bgs_agbic_v01.zip | bgs_agbic.pce | 131584 | .pce |
| bgs_agbic_v01.zip | read_me.txt | 949 | .txt |
| ninjabutai_demoV1-1.zip | ninja_manualfullEN.pdf | 313608 | .pdf |
| ninjabutai_demoV1-1.zip | ninja_manualfullFR.pdf | 345964 | .pdf |
| ninjabutai_demoV1-1.zip | ninja_manualfullJP.pdf | 491094 | .pdf |
| ninjabutai_demoV1-1.zip | ninjabutai_demoV1-1.pce | 327680 | .pce |
| pc-engine-romset-jp/1943 Kai (Japan).zip | 1943 Kai (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/21 Emon - Mezase Hotel Ou!! (Japan).zip | 21 Emon - Mezase Hotel Ou!! (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/AV Poker - World Gambler (Japan).zip | AV Poker - World Gambler (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Adventure Island (Japan).zip | Adventure Island (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Aero Blasters (Japan).zip | Aero Blasters (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/After Burner II (Japan).zip | After Burner II (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Alien Crush (Japan).zip | Alien Crush (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Ankoku Densetsu (Japan).zip | Ankoku Densetsu (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Aoi Blink (Japan).zip | Aoi Blink (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Appare! Gateball (Japan).zip | Appare! Gateball (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Armed F (Japan).zip | Armed F (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Artist Tool (Japan).zip | Artist Tool (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Atomic Robo-Kid Special (Japan).zip | Atomic Robo-Kid Special (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Ballistix (Japan).zip | Ballistix (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Bari Bari Densetsu (Japan).zip | Bari Bari Densetsu (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Barunba (Japan).zip | Barunba (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Batman (Japan).zip | Batman (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Battle Lode Runner (Japan).zip | Battle Lode Runner (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Be Ball (Japan).zip | Be Ball (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Benkei Gaiden (Japan) (Alt 1).zip | Benkei Gaiden (Japan) (Alt 1).pce | 393216 | .pce |
| pc-engine-romset-jp/Benkei Gaiden (Japan).zip | Benkei Gaiden (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Bikkuriman World (Japan) (Alt 1).zip | Bikkuriman World (Japan) (Alt 1).pce | 262144 | .pce |
| pc-engine-romset-jp/Bikkuriman World (Japan).zip | Bikkuriman World (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Blodia (Japan).zip | Blodia (Japan).pce | 131072 | .pce |
| pc-engine-romset-jp/Bodycon Quest II (Japan).zip | Bodycon Quest II (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Bomberman '93 (Japan) (Special Version).zip | Bomberman '93 (Japan) (Special Version).pce | 524288 | .pce |
| pc-engine-romset-jp/Bomberman '93 (Japan).zip | Bomberman '93 (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Bomberman '94 (Japan).zip | Bomberman '94 (Japan).pce | 1048576 | .pce |
| pc-engine-romset-jp/Bomberman (Japan).zip | Bomberman (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Bomberman - Users Battle (Japan).zip | Bomberman - Users Battle (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Bouken Danshaku Don - The Lost Sunheart (Japan).zip | Bouken Danshaku Don - The Lost Sunheart (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Break In (Japan).zip | Break In (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Bubblegum Crash! - Knight Sabers 2034 (Japan).zip | Bubblegum Crash! - Knight Sabers 2034 (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Bull Fight - Ring no Hasha (Japan).zip | Bull Fight - Ring no Hasha (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Burning Angels (Japan).zip | Burning Angels (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Busou Keiji - Cyber Cross (Japan).zip | Busou Keiji - Cyber Cross (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Cadash (Japan).zip | Cadash (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Champion Wrestler (Japan).zip | Champion Wrestler (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Chibi Maruko-chan - Quiz de Piihyara (Japan).zip | Chibi Maruko-chan - Quiz de Piihyara (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Chikudenya Toubei - Kubikiri Yakata Yori (Japan) (Alt 1).zip | Chikudenya Toubei - Kubikiri Yakata Yori (Japan) (Alt 1).pce | 524288 | .pce |
| pc-engine-romset-jp/Chikudenya Toubei - Kubikiri Yakata Yori (Japan).zip | Chikudenya Toubei - Kubikiri Yakata Yori (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/ChouZetsurinjin - Bravoman (Japan).zip | ChouZetsurinjin - Bravoman (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Circus Lido (Japan).zip | Circus Lido (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/City Hunter (Japan).zip | City Hunter (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Columns (Japan).zip | Columns (Japan).pce | 131072 | .pce |
| pc-engine-romset-jp/Coryoon - Child of Dragon (Japan) (Alt 1).zip | Coryoon - Child of Dragon (Japan) (Alt 1).pce | 524288 | .pce |
| pc-engine-romset-jp/Coryoon - Child of Dragon (Japan).zip | Coryoon - Child of Dragon (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Cross Wiber - Cyber Combat Police (Japan).zip | Cross Wiber - Cyber Combat Police (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Cyber Core (Japan).zip | Cyber Core (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Cyber Dodge (Japan).zip | Cyber Dodge (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Cyber Knight (Japan).zip | Cyber Knight (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Daichi-kun Crisis - Do Natural (Japan).zip | Daichi-kun Crisis - Do Natural (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Daisenpuu (Japan).zip | Daisenpuu (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Darius Alpha (Japan).zip | Darius Alpha (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Darius Plus (Japan).zip | Darius Plus (Japan).pce | 786432 | .pce |
| pc-engine-romset-jp/Dead Moon - Getsu Sekai no Akumu (Japan).zip | Dead Moon - Getsu Sekai no Akumu (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Deep Blue - Kaitei Shinwa (Japan).zip | Deep Blue - Kaitei Shinwa (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Detana!! TwinBee (Japan).zip | Detana!! TwinBee (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Devil Crash - Naxat Pinball (Japan).zip | Devil Crash - Naxat Pinball (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Die Hard (Japan).zip | Die Hard (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Digital Champ (Japan).zip | Digital Champ (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Don Doko Don! (Japan).zip | Don Doko Don! (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Doraemon - Meikyuu Daisakusen (Japan).zip | Doraemon - Meikyuu Daisakusen (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Doraemon - Nobita no Dorabian Night (Japan).zip | Doraemon - Nobita no Dorabian Night (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Double Dungeons - W (Japan).zip | Double Dungeons - W (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Download (Japan) (Alt 1).zip | Download (Japan) (Alt 1).pce | 524288 | .pce |
| pc-engine-romset-jp/Download (Japan).zip | Download (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Dragon Egg! (Japan).zip | Dragon Egg! (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Dragon Saber - After Story of Dragon Spirit (Japan) (Alt 1).zip | Dragon Saber - After Story of Dragon Spirit (Japan) (Alt 1).pce | 524288 | .pce |
| pc-engine-romset-jp/Dragon Saber - After Story of Dragon Spirit (Japan).zip | Dragon Saber - After Story of Dragon Spirit (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Dragon Spirit (Japan).zip | Dragon Spirit (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Drop Rock Hora Hora (Japan) (Alt 1).zip | Drop Rock Hora Hora (Japan) (Alt 1).pce | 262144 | .pce |
| pc-engine-romset-jp/Drop Rock Hora Hora (Japan).zip | Drop Rock Hora Hora (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Druaga no Tou (Japan).zip | Druaga no Tou (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Dungeon Explorer (Japan).zip | Dungeon Explorer (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Energy (Japan).zip | Energy (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Eternal City - Toshi Tensou Keikaku (Japan).zip | Eternal City - Toshi Tensou Keikaku (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/F-1 Dream (Japan).zip | F-1 Dream (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/F-1 Pilot - You're King of Kings (Japan).zip | F-1 Pilot - You're King of Kings (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/F1 Circus '91 - World Championship (Japan).zip | F1 Circus '91 - World Championship (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/F1 Circus '92 - The Speed of Sound (Japan).zip | F1 Circus '92 - The Speed of Sound (Japan).pce | 786432 | .pce |
| pc-engine-romset-jp/F1 Circus (Japan) (Alt 1).zip | F1 Circus (Japan) (Alt 1).pce | 524288 | .pce |
| pc-engine-romset-jp/F1 Circus (Japan).zip | F1 Circus (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/F1 Triple Battle (Japan).zip | F1 Triple Battle (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Fantasy Zone (Japan).zip | Fantasy Zone (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Fighting Run (Japan).zip | Fighting Run (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Final Blaster (Japan).zip | Final Blaster (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Final Lap Twin (Japan).zip | Final Lap Twin (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Final Match Tennis (Japan).zip | Final Match Tennis (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Final Soldier (Japan) (En) (Special Version).zip | Final Soldier (Japan) (En) (Special Version).pce | 524288 | .pce |
| pc-engine-romset-jp/Final Soldier (Japan) (En).zip | Final Soldier (Japan) (En).pce | 524288 | .pce |
| pc-engine-romset-jp/Fire Pro Wrestling - Combination Tag (Japan).zip | Fire Pro Wrestling - Combination Tag (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Fire Pro Wrestling 2 - 2nd Bout (Japan).zip | Fire Pro Wrestling 2 - 2nd Bout (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Fire Pro Wrestling 3 - Legend Bout (Japan).zip | Fire Pro Wrestling 3 - Legend Bout (Japan).pce | 1048576 | .pce |
| pc-engine-romset-jp/Formation Soccer - Human Cup '90 (Japan).zip | Formation Soccer - Human Cup '90 (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Formation Soccer - On J. League (Japan).zip | Formation Soccer - On J. League (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Fushigi no Yume no Alice (Japan).zip | Fushigi no Yume no Alice (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Gai Flame (Japan).zip | Gai Flame (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Gaia no Monshou (Japan).zip | Gaia no Monshou (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Galaga '88 (Japan).zip | Galaga '88 (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Ganbare! Golf Boys (Japan).zip | Ganbare! Golf Boys (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Gekisha Boy (Japan).zip | Gekisha Boy (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Genji Tsuushin Agedama (Japan).zip | Genji Tsuushin Agedama (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Genpei Toumaden (Japan).zip | Genpei Toumaden (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Genpei Toumaden - Kan no Ni (Japan).zip | Genpei Toumaden - Kan no Ni (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Gokuraku! Chuuka Taisen (Japan).zip | Gokuraku! Chuuka Taisen (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Gomola Speed (Japan).zip | Gomola Speed (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Gradius (Japan).zip | Gradius (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Gunhed (Japan).zip | Gunhed (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Gunhed - Hudson Gunhed Taikai (Japan).zip | Gunhed - Hudson Gunhed Taikai (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Hana Taaka Daka! (Japan).zip | Hana Taaka Daka! (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Hanii in the Sky (Japan).zip | Hanii in the Sky (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Hanii on the Road (Japan).zip | Hanii on the Road (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Hatris (Japan).zip | Hatris (Japan).pce | 131072 | .pce |
| pc-engine-romset-jp/Heavy Unit (Japan).zip | Heavy Unit (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Hisou Kihei - Xserd (Japan).zip | Hisou Kihei - Xserd (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Hit the Ice - VHL - The Official Video Hockey League (Japan).zip | Hit the Ice - VHL - The Official Video Hockey League (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Honoo no Toukyuuji - Dodge Danpei (Japan).zip | Honoo no Toukyuuji - Dodge Danpei (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Idol Hanafuda Fan Club (Japan).zip | Idol Hanafuda Fan Club (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Image Fight (Japan).zip | Image Fight (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/J. League Greatest Eleven (Japan).zip | J. League Greatest Eleven (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Jack Nicklaus' Greatest 18 Holes of Major Championship Golf (Japan).zip | Jack Nicklaus' Greatest 18 Holes of Major Championship Golf (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Jackie Chan (Japan).zip | Jackie Chan (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Jaseiken Necromancer (Japan).zip | Jaseiken Necromancer (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Jigoku Meguri (Japan).zip | Jigoku Meguri (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Jinmu Denshou (Japan) (Alt 1).zip | Jinmu Denshou (Japan) (Alt 1).pce | 524288 | .pce |
| pc-engine-romset-jp/Jinmu Denshou (Japan).zip | Jinmu Denshou (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Juuouki (Japan) (Alt 1).zip | Juuouki (Japan) (Alt 1).pce | 524288 | .pce |
| pc-engine-romset-jp/Juuouki (Japan).zip | Juuouki (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Kaizou Choujin Shubibinman (Japan).zip | Kaizou Choujin Shubibinman (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Kaizou Choujin Shubibinman 2 - Aratanaru Teki (Japan).zip | Kaizou Choujin Shubibinman 2 - Aratanaru Teki (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Kato-chan Ken-chan (Japan).zip | Kato-chan Ken-chan (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Kattobi! Takuhai-kun (Japan).zip | Kattobi! Takuhai-kun (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/KickBall (Japan).zip | KickBall (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Kikikai-kai (Japan).zip | Kikikai-kai (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/King of Casino (Japan).zip | King of Casino (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Klax (Japan).zip | Klax (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Knight Rider Special (Japan).zip | Knight Rider Special (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Kore ga Pro Yakyuu '89 (Japan).zip | Kore ga Pro Yakyuu '89 (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Kore ga Pro Yakyuu '90 (Japan).zip | Kore ga Pro Yakyuu '90 (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Kung Fu, The (Japan).zip | Kung Fu, The (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Kyuukyoku Mahjong - Idol Graphics (Japan).zip | Kyuukyoku Mahjong - Idol Graphics (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Kyuukyoku Mahjong II (Japan).zip | Kyuukyoku Mahjong II (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Kyuukyoku Tiger (Japan).zip | Kyuukyoku Tiger (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Lady Sword (Japan) (Alt 1).zip | Lady Sword (Japan) (Alt 1).pce | 1048576 | .pce |
| pc-engine-romset-jp/Lady Sword (Japan).zip | Lady Sword (Japan).pce | 1048576 | .pce |
| pc-engine-romset-jp/Legend of Hero Tonma (Japan).zip | Legend of Hero Tonma (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Lode Runner - Lost Labyrinth (Japan).zip | Lode Runner - Lost Labyrinth (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Maerchen Maze (Japan).zip | Maerchen Maze (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Magical Chase (Japan).zip | Magical Chase (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Mahjong Gakuen - Touma Soushirou Toujou (Japan).zip | Mahjong Gakuen - Touma Soushirou Toujou (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Mahjong Gakuen Mild - Touma Soushirou Toujou (Japan) (Alt 1).zip | Mahjong Gakuen Mild - Touma Soushirou Toujou (Japan) (Alt 1).pce | 524288 | .pce |
| pc-engine-romset-jp/Mahjong Gakuen Mild - Touma Soushirou Toujou (Japan).zip | Mahjong Gakuen Mild - Touma Soushirou Toujou (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Mahjong Gokuu Special (Japan).zip | Mahjong Gokuu Special (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Mahjong Haouden - Kaiser's Quest (Japan).zip | Mahjong Haouden - Kaiser's Quest (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Mahjong Shikaku Retsuden - Mahjong Wars (Japan).zip | Mahjong Shikaku Retsuden - Mahjong Wars (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Maison Ikkoku (Japan).zip | Maison Ikkoku (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Makai Hakkenden Shada (Japan).zip | Makai Hakkenden Shada (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Makai Prince Dorabocchan (Japan).zip | Makai Prince Dorabocchan (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Makyou Densetsu (Japan).zip | Makyou Densetsu (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Maniac Pro Wres - Asu e no Tatakai (Japan).zip | Maniac Pro Wres - Asu e no Tatakai (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Mashin Eiyuu Den Wataru (Japan).zip | Mashin Eiyuu Den Wataru (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Mesopotamia (Japan).zip | Mesopotamia (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Metal Stoker (Japan).zip | Metal Stoker (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Mizubaku Adventure (Japan).zip | Mizubaku Adventure (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Momotarou Densetsu Gaiden - Dai-1-shuu (Japan).zip | Momotarou Densetsu Gaiden - Dai-1-shuu (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Momotarou Densetsu II (Japan).zip | Momotarou Densetsu II (Japan).pce | 786432 | .pce |
| pc-engine-romset-jp/Momotarou Densetsu Turbo (Japan).zip | Momotarou Densetsu Turbo (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Momotarou Katsugeki (Japan).zip | Momotarou Katsugeki (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Monster Pro Wres (Japan).zip | Monster Pro Wres (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Morita Shougi PC (Japan).zip | Morita Shougi PC (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Moto Roader (Japan).zip | Moto Roader (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Moto Roader II (Japan) (Alt 1).zip | Moto Roader II (Japan) (Alt 1).pce | 393216 | .pce |
| pc-engine-romset-jp/Moto Roader II (Japan).zip | Moto Roader II (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Mr. Heli no Daibouken (Japan) (Alt 1).zip | Mr. Heli no Daibouken (Japan) (Alt 1).pce | 524288 | .pce |
| pc-engine-romset-jp/Mr. Heli no Daibouken (Japan).zip | Mr. Heli no Daibouken (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/NHK Taiga Drama - Taiheiki (Japan).zip | NHK Taiga Drama - Taiheiki (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Narazumono Sentou Butai - Bloody Wolf (Japan).zip | Narazumono Sentou Butai - Bloody Wolf (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Naxat Open (Japan).zip | Naxat Open (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Naxat Stadium (Japan).zip | Naxat Stadium (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Nazo no Mascarade (Japan).zip | Nazo no Mascarade (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Necros no Yousai (Japan).zip | Necros no Yousai (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Nectaris (Japan).zip | Nectaris (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Nekketsu Koukou Dodgeball-bu - PC Bangai Hen (Japan).zip | Nekketsu Koukou Dodgeball-bu - PC Bangai Hen (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Nekketsu Koukou Dodgeball-bu - Soccer PC Hen (Japan).zip | Nekketsu Koukou Dodgeball-bu - Soccer PC Hen (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Neutopia (Japan).zip | Neutopia (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Neutopia II (Japan).zip | Neutopia II (Japan).pce | 786432 | .pce |
| pc-engine-romset-jp/New Zealand Story, The (Japan).zip | New Zealand Story, The (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Niko Niko Pun (Japan).zip | Niko Niko Pun (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Ninja Ryuuken Den (Japan) (En,Ja,Zh).zip | Ninja Ryuuken Den (Japan) (En,Ja,Zh).pce | 524288 | .pce |
| pc-engine-romset-jp/Ninja Warriors, The (Japan).zip | Ninja Warriors, The (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Obocchama-kun (Japan).zip | Obocchama-kun (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Operation Wolf (Japan).zip | Operation Wolf (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Ordyne (Japan).zip | Ordyne (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Out Live (Japan).zip | Out Live (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Out Run (Japan).zip | Out Run (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Override (Japan).zip | Override (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/P-47 - The Freedom Fighter (Japan).zip | P-47 - The Freedom Fighter (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/PC Denjin - Punkic Cyborgs (Japan) (Alt 1).zip | PC Denjin - Punkic Cyborgs (Japan) (Alt 1).pce | 524288 | .pce |
| pc-engine-romset-jp/PC Denjin - Punkic Cyborgs (Japan).zip | PC Denjin - Punkic Cyborgs (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/PC Genjin - Pithecanthropus Computerurus (Japan) (Alt 1).zip | PC Genjin - Pithecanthropus Computerurus (Japan) (Alt 1).pce | 393216 | .pce |
| pc-engine-romset-jp/PC Genjin - Pithecanthropus Computerurus (Japan).zip | PC Genjin - Pithecanthropus Computerurus (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/PC Genjin 2 - Pithecanthropus Computerurus (Japan).zip | PC Genjin 2 - Pithecanthropus Computerurus (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/PC Genjin 3 - Pithecanthropus Computerurus (Japan) (Demo).zip | PC Genjin 3 - Pithecanthropus Computerurus (Japan) (Demo).pce | 786432 | .pce |
| pc-engine-romset-jp/PC Genjin 3 - Pithecanthropus Computerurus (Japan).zip | PC Genjin 3 - Pithecanthropus Computerurus (Japan).pce | 1048576 | .pce |
| pc-engine-romset-jp/PC Pachi-Slot Idol Gambler (Japan).zip | PC Pachi-Slot Idol Gambler (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Pac-Land (Japan).zip | Pac-Land (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Pachio-kun - Juuban Shoubu (Japan).zip | Pachio-kun - Juuban Shoubu (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Paranoia (Japan).zip | Paranoia (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Parasol Stars - The Story of Bubble Bobble 3 (Japan).zip | Parasol Stars - The Story of Bubble Bobble 3 (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Parodius Da! - Shinwa kara Owarai e (Japan).zip | Parodius Da! - Shinwa kara Owarai e (Japan).pce | 1048576 | .pce |
| pc-engine-romset-jp/Populous (Japan) (Alt 1).zip | Populous (Japan) (Alt 1).pce | 524288 | .pce |
| pc-engine-romset-jp/Populous (Japan).zip | Populous (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Power Drift (Japan) (Alt 1).zip | Power Drift (Japan) (Alt 1).pce | 524288 | .pce |
| pc-engine-romset-jp/Power Drift (Japan).zip | Power Drift (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Power Eleven (Japan).zip | Power Eleven (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Power Gate (Japan).zip | Power Gate (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Power Golf (Japan).zip | Power Golf (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Power League '93 (Japan).zip | Power League '93 (Japan).pce | 786432 | .pce |
| pc-engine-romset-jp/Power League (Japan) (All Star Version).zip | Power League (Japan) (All Star Version).pce | 262144 | .pce |
| pc-engine-romset-jp/Power League (Japan).zip | Power League (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Power League 4 (Japan).zip | Power League 4 (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Power League 5 (Japan).zip | Power League 5 (Japan).pce | 786432 | .pce |
| pc-engine-romset-jp/Power League II (Japan).zip | Power League II (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Power League III (Japan).zip | Power League III (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Power Sports (Japan).zip | Power Sports (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Power Tennis (Japan).zip | Power Tennis (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Pro Tennis World Court (Japan).zip | Pro Tennis World Court (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Pro Yakyuu World Stadium '91 (Japan).zip | Pro Yakyuu World Stadium '91 (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Pro Yakyuu World Stadium (Japan).zip | Pro Yakyuu World Stadium (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Psycho Chaser (Japan).zip | Psycho Chaser (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Puzzle Boy (Japan).zip | Puzzle Boy (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Puzznic (Japan).zip | Puzznic (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Quiz Toukou Shashin (Japan).zip | Quiz Toukou Shashin (Japan).pce | 1048576 | .pce |
| pc-engine-romset-jp/R-Type Part-1 (Japan).zip | R-Type Part-1 (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/R-Type Part-2 (Japan).zip | R-Type Part-2 (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Rabio Lepus Special (Japan).zip | Rabio Lepus Special (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Racing Damashii (Japan).zip | Racing Damashii (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Raiden (Japan).zip | Raiden (Japan).pce | 786432 | .pce |
| pc-engine-romset-jp/Rastan Saga II (Japan).zip | Rastan Saga II (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Rock-On (Japan).zip | Rock-On (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Ryuukyuu (Japan).zip | Ryuukyuu (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Sadakichi Seven - Hideyoshi no Ougon (Japan).zip | Sadakichi Seven - Hideyoshi no Ougon (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Saigo no Nindou - Ninja Spirit (Japan).zip | Saigo no Nindou - Ninja Spirit (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Salamander (Japan).zip | Salamander (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Sekigahara (Japan).zip | Sekigahara (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Sengoku Mahjong (Japan).zip | Sengoku Mahjong (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Shanghai (Japan).zip | Shanghai (Japan).pce | 131072 | .pce |
| pc-engine-romset-jp/Shinobi (Japan).zip | Shinobi (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Shiryou Sensen - War of the Dead (Japan).zip | Shiryou Sensen - War of the Dead (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Shougi Shodan Icchokusen (Japan).zip | Shougi Shodan Icchokusen (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Shougi Shoshinsha Muyou (Japan).zip | Shougi Shoshinsha Muyou (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/SideArms - Hyper Dyne (Japan).zip | SideArms - Hyper Dyne (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Silent Debuggers (Japan).zip | Silent Debuggers (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Sindibad - Chitei no Daimakyuu (Japan).zip | Sindibad - Chitei no Daimakyuu (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Skweek (Japan).zip | Skweek (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Soldier Blade (Japan).zip | Soldier Blade (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Soldier Blade - Special Version (Japan).zip | Soldier Blade - Special Version (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Son Son II (Japan).zip | Son Son II (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Soukoban World (Japan).zip | Soukoban World (Japan).pce | 131072 | .pce |
| pc-engine-romset-jp/Space Harrier (Japan).zip | Space Harrier (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Space Invaders - Fukkatsu no Hi (Japan).zip | Space Invaders - Fukkatsu no Hi (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Special Criminal Investigation (Japan).zip | Special Criminal Investigation (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Spin Pair (Japan).zip | Spin Pair (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Spiral Wave (Japan).zip | Spiral Wave (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Splatterhouse (Japan).zip | Splatterhouse (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Stratego (Japan).zip | Stratego (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Street Fighter II' - Champion Edition (Japan).zip | Street Fighter II' - Champion Edition (Japan).pce | 2621440 | .pce |
| pc-engine-romset-jp/Strip Fighter II (Japan).zip | Strip Fighter II (Japan).pce | 1048576 | .pce |
| pc-engine-romset-jp/Super Metal Crusher (Japan).zip | Super Metal Crusher (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Super Momotarou Dentetsu (Japan).zip | Super Momotarou Dentetsu (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Super Momotarou Dentetsu II (Japan).zip | Super Momotarou Dentetsu II (Japan).pce | 786432 | .pce |
| pc-engine-romset-jp/Super Star Soldier (Japan).zip | Super Star Soldier (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Super Volleyball (Japan).zip | Super Volleyball (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Susanoou Densetsu (Japan).zip | Susanoou Densetsu (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/TV Sports Basketball (Japan).zip | TV Sports Basketball (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/TV Sports Football (Japan).zip | TV Sports Football (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/TV Sports Hockey (Japan).zip | TV Sports Hockey (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Taito Chase H.Q. (Japan).zip | Taito Chase H.Q. (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Takahashi Meijin no Shin Bouken-jima (Japan).zip | Takahashi Meijin no Shin Bouken-jima (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Takeda Shingen (Japan) (Alt 1).zip | Takeda Shingen (Japan) (Alt 1).pce | 262144 | .pce |
| pc-engine-romset-jp/Takeda Shingen (Japan).zip | Takeda Shingen (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Tatsujin (Japan) (Proto).zip | Tatsujin (Japan) (Proto).pce | 524288 | .pce |
| pc-engine-romset-jp/Tatsujin (Japan).zip | Tatsujin (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Tatsunoko Fighter (Japan).zip | Tatsunoko Fighter (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Ten no Koe Bank (Japan).zip | Ten no Koe Bank (Japan).pce | 131072 | .pce |
| pc-engine-romset-jp/Tenseiryuu - Saint Dragon (Japan).zip | Tenseiryuu - Saint Dragon (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Terra Cresta II - Mandoraa no Gyakushuu (Japan).zip | Terra Cresta II - Mandoraa no Gyakushuu (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Thunder Blade (Japan).zip | Thunder Blade (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Time Cruise II (Japan).zip | Time Cruise II (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Titan (Japan).zip | Titan (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Toilet Kids (Japan).zip | Toilet Kids (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Tora e no Michi (Japan).zip | Tora e no Michi (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Toy Shop Boys (Japan).zip | Toy Shop Boys (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Tricky (Japan).zip | Tricky (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Tsuppari Oozumou - Heisei Ban (Japan).zip | Tsuppari Oozumou - Heisei Ban (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Tsuru Teruhito no Jissen Kabushiki Bai Bai Game (Japan).zip | Tsuru Teruhito no Jissen Kabushiki Bai Bai Game (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/USA Pro Basketball (Japan).zip | USA Pro Basketball (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Valkyrie no Densetsu (Japan).zip | Valkyrie no Densetsu (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Veigues - Tactical Gladiator (Japan).zip | Veigues - Tactical Gladiator (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Victory Run (Japan).zip | Victory Run (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Vigilante (Japan).zip | Vigilante (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Violent Soldier (Japan).zip | Violent Soldier (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Volfied (Japan).zip | Volfied (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/W-Ring - The Double Rings (Japan).zip | W-Ring - The Double Rings (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Wai Wai Mahjong - Yukai na Janyuu-tachi (Japan).zip | Wai Wai Mahjong - Yukai na Janyuu-tachi (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Wallaby!! - Usagi no Kuni no Kangaroo Race (Japan).zip | Wallaby!! - Usagi no Kuni no Kangaroo Race (Japan).pce | 393216 | .pce |
| pc-engine-romset-jp/Winning Shot (Japan).zip | Winning Shot (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Wonder Momo (Japan).zip | Wonder Momo (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/World Beach Volley (Japan).zip | World Beach Volley (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/World Circuit (Japan).zip | World Circuit (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/World Jockey (Japan).zip | World Jockey (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Xevious - Fardraut Saga (Japan).zip | Xevious - Fardraut Saga (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Youkai Douchuuki (Japan).zip | Youkai Douchuuki (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Yuu Yuu Jinsei - Victory Life (Japan).zip | Yuu Yuu Jinsei - Victory Life (Japan).pce | 262144 | .pce |
| pc-engine-romset-jp/Zero 4 Champ (Japan) (v1.5).zip | Zero 4 Champ (Japan) (v1.5).pce | 524288 | .pce |
| pc-engine-romset-jp/Zero 4 Champ (Japan).zip | Zero 4 Champ (Japan).pce | 524288 | .pce |
| pc-engine-romset-jp/Zipang (Japan).zip | Zipang (Japan).pce | 262144 | .pce |
