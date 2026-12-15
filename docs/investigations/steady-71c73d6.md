# 71c73d6の定常cost再計測とpoll判定の重複削減（#2330）

2026-12-15。[#2280](steady-components.md)と同じ方法で、71c73d6のemu/pceをgitから取り出して測った。前回との違いは**採用済み既定のPOLL0（poll有効）**で測ったこと、profileを第11frameだけでなく**warmup10後の10frame**の差分としたこと。

```sh
python3 tools/steady_components.py --from-git --revision 71c73d6f2fe9d45f8a7cdce88a97bc0fd801f514 \
  --poll-engine 0 --profile-frames 10 --output build/steady-components-71c73d6
```

runtimeはFRAME0/WAIT0/POLL0/RENDER1/ST0。Sigmaは通常build（SHA-256 `7c60d811…a59ad`）。全source/ROM/Sigma/toolのSHA、生値、終端stateは `build/steady-components-71c73d6/report.json` に保存した。各variantの終端CPU stateはfullと一致し、3回とも決定的だった。

## 通常buildの時間（10+60frame、3回の中央値、単位は秒）

| ROM | full | no-audio | no-render | cpu-devices |
| --- | ---: | ---: | ---: | ---: |
| demo | 2.8523 | 1.7669 | 2.1766 | 1.0724 |
| six-waves | 0.9221 | 0.3120 | 0.8687 | 0.2694 |
| freemPong | 2.2229 | 1.9773 | 1.6158 | 1.3774 |

実時間には60frameを約1.0秒以内に処理する必要がある。demoとPongは、音声と描画を両方省いたcpu-devicesでも1.0秒を超える。除外対照の差は排他的な内訳ではない（[#2280](steady-components.md)と同じ注意）。

## profile（warmup10後の10frame、inline無効のVM演算数）

profileは時間ではなく演算数。TOTALは呼出先を含む。

- **demo**: POLL-FRAME-BODYが全体を占め、その中で**POLL-LOCATEのTOTALが44.6%**（113,264 calls）、POLL-STATIC?が26.7%。WAIT-ROM-BYTEは887,942 callsで、SELFだけで27.2%だった。poll区間は1命令ごとに「POLL-STATIC?の末尾でPOLL-LOCATE」と「loop内で再度POLL-LOCATE」を行い、各POLL-LOCATEがPC/PC−3/PC−5の最大3候補×7byteをbank変換付きで読み直していた。区間内の命令はほぼscalar実行（MACHINE-STEP-BODY 48,647 calls、POLL-BULK 9,068 calls）で、命令実行より判定のほうが重い状態だった。
- **six-waves**: WAIT-FRAME-BODY配下で、AUDIO-TICKのTOTALが44.8%。GAIN（92,950 calls、SELF 10.1%）とCH-ADDR/PSG@が上位。WAIT-BRA-GUARD?とWAIT-ROM-BYTEも上位にある。
- **Pong**: BATCH-MACHINE-STEP-BODYが98%（310,162 calls、約31,000命令/frame）。RENDER-LINEのTOTALが28.8%。上位はBUS@、STEP、FRAME-TAIL、IRQ-VECTOR、FETCH、BANKで、1命令あたりの一般的な解釈costが中心。pollとwaitは入っていない。

## 採用した変更: poll区間の位置判定を1回の検証にまとめる

`emu/pce/wait.fs`。retry有効（既定）のpoll区間について、1命令ごとの判定を次のとおり置き換えた。意味は変えていない。

1. `POLL-STATIC?`をPOLL-LOCATE以外の検査 `POLL-STATIC-PRE?` と位置判定に分けた。POLL-STATIC?自体の結果は以前と同じ。
2. 区間内では`POLL-RETRY-OFFSET`を使う。区間の基点baseを再発見できるのはPC=base+0/3/5の時だけ。base位置に有効なpoll codeがあれば、PC/PC−3側の先行候補は成立しない（base+3は$29、base+5は$F0で$ADではない。base+2を基点とするにはbase+5が$29である必要があるが$F0）。このため「POLL-STATIC?→POLL-LOCATE→candidate=base」と同じ結果を、offset判定とbaseの1回の検証で得られる。
3. `POLL-CODE-AT?`は、7byteが同じ8KiB page内にある時だけbank変換を1回にしてhost byteを直接比べる。pageをまたぐ場合は従来のPOLL-CODE?を使う。受け入れ条件は新しい`WAIT-ROM-ADDR`（WAIT-ROM-BYTEと同じ条件でaddressを返す）で判定する。
4. retry無効の経路（POLL-GUARD?）は従来どおり。区間開始時の判定と、区間外のPOLL-ENTRY?も変更していない。

### 検証

- `tests/poll-guard.fs`に同値試験を追加した。旧手順（POLL-STATIC?＋POLL-LOCATE）と新手順の(offset, flag)を、page内offset 0/100/8180/8184〜8191 × 論理page $E000（次pageがI/O）/$2000（次pageがROM）、7byte位置×6値の置換、PC=base−6〜base+8で比較する。status busy、POLL-ENGINE=1、MPR不一致も比較する。15,484 checksで失敗0。意図的に3種の誤り（offset 2を許可、page境界判定を外す、$F9検査を削除）を入れると、それぞれ225/252/150件で失敗することを確認した。
- `make test`は全件成功（log: `build/poll-locate-maketest.log`）。
- 71c73d6との600frame×3回交互比較（`tools/compare_core.py`、AUTO、warmup0）では、3ROMともCPU/master/sample/stack終端とpoll/描画counterが一致した。

| ROM | 71c73d6 秒（中央値） | 変更後 秒 | core比 |
| --- | ---: | ---: | --- |
| demo | 28.190 | 19.827 | 0.3544 → **0.5039** |
| six-waves | 9.284 | 9.296 | 1.0761 → 1.0747（差は範囲内） |
| freemPong | 22.830 | 22.786 | 0.4393 → 0.4401（差は範囲内） |

rawは `build/poll-locate-600-core.json`。途中段階（重複の除去だけ）の比較は `build/poll-dedupe-600-core.json` で、demoは0.3539→0.4255だった。

demoは約30%短縮したが、実時間には届いていない。window/audio付きのgate再測定は、demo/Pongの改善がさらに進んだ段階でまとめて行う。速度gate #2194は未完了のまま。

## 次の候補（計測結果から）

1. **demo**: 判定の残りcost（POLL-STATIC-PRE?の約20項目の検査）と、busy中に1命令ずつscalar実行する区間。変更後coreのprofileを取り直してから決める。
2. **six-waves**: AUDIO-TICK/GAINの経路。cacheなしgain共有は前回、測定範囲が重なり見送った。現在sixはcore 1.07で余裕が小さいため、優先度は下げる。
3. **Pong**: 31,000命令/frameの一般的な解釈cost。1命令あたりの語の連鎖（BATCH-MACHINE-STEP-BODY→STEP-OR-IRQ→IRQ-VECTOR→STEP→FETCH→BUS@→BANK、FRAME-TAIL→FRAME-SPRITE-ACTIVE?）を短くする必要がある。実時間には約2.3倍が必要で、小さな改善の積み重ねだけで届くかは未確定。

## 採用した変更: PSGの1sampleを1回のregister行参照で作る

`emu/pce/psg.fs`。意味は変えていない。

1. `SAMPLE`で、PCM-FULLと容量の再確認の**後**にmaster balance（BALANCE）の左右levelを1回だけ求める。以前は`PSG-GAIN-CACHE`有効時だけこうしていた。SAMPLEの途中でBALANCEは変わらない。
2. 既定（cache無効）の経路で、channelごとのGAINを左右2回呼ぶ代わりに、同じ式 `(31−master)+(31−channel)+(31−AL)`（31で頭打ち）を同じlive表（BALANCE-LEVEL/ATTENUATION）で直接計算する。val0の短絡、`val×gain/32`、左→右の加算順は同じ。公開語GAINは残した。
3. CHANNEL-SAMPLE相当の値を、そのchannelのregister行アドレスから求める（公開語CHANNEL-SAMPLEは残した）。
4. `ADVANCE-WAVE`のWAVE-ON?判定を、register行アドレスからの `R4&192=128`（ch4/5はR7のnoise bit=0）に置き換えた。WAVE-ON?自体は残した。

検証: 独立参照モデルとのaudio 12,746 frames、audio-tick 2,047、mixed 21条件、levels 26,944 frames、gain cache/raw表/callback変更/RESET/THROWの204 frames、CPU駆動の遷移9条件がすべて一致した。`make test`も全件成功し、smokeのPCM SHAは変更前と同じ（log: `build/psg-row-maketest.log`）。

c5c5510との比較（10+60frame、交互5回、AUTO）。全ROMで終端stateは一致した。rawは `build/exp-sample-channel.json`。

| ROM | c5c5510 秒（中央値・範囲） | 変更後 秒 |
| --- | --- | --- |
| demo | 2.016（1.971〜2.040） | 1.938（1.900〜1.962） |
| six-waves | 0.921（0.917〜0.936） | **0.823**（0.819〜0.827） |
| freemPong | 2.222（2.211〜2.254） | 2.199（2.188〜2.217） |

途中段階の結果は `build/exp-sample-gain.json`（2だけ）、`build/exp-sample-wave.json`（2と4）。sixは範囲が分かれて約11%短縮した。demoは約4%、Pongは約1%で、範囲が一部重なる。

## 採用した変更: 走査線にかからないspriteを呼び出し前に除く

`emu/pce/video.fs`。`LEGACY-SPRITE-LINE`は1行ごとに64個すべてのspriteで`DRAW-SPRITE`を呼んでいた（demo/Pongとも153,600 calls/10frame）。DRAW-SPRITEは最初に縦範囲を判定し、範囲外なら副作用なしで戻る。この判定と同じ式の`SPRITE-ROW?`（SATのY・高さbitだけを読む）を呼出し前に置いた。

検証: 新しい `tests/render-overlay.fs`（`make test`に追加）で、SPRITE-ROW?をDRAW-SPRITEの入口条件と、Y 0〜1023×高さ4種×line 0〜262（一部は37刻み）で比較した。1を足す誤りを入れると288件で失敗する。同じtestで、非zero背景とpriority混在のsprite行について、RENDER-FAST 1と画素ごとのloopの出力（index/RGB、mono有無、幅8〜512）も比較している。`make test`は全件成功（log: `build/sprite-row-maketest.log`）。

a4d376aとの比較（10+60frame、交互5回、`build/exp-sprite-row.json`）: demo 1.916→1.867秒、Pong 2.189→2.131秒（いずれも範囲が分かれて約2.6%短縮）、sixは差なし。全ROMで終端stateは一致した。

試して採らなかった変更: sprite行で背景を全画素に書いてからspriteが勝つ画素だけ上書きする合成は、上記に対して差が出なかった（`build/exp-sprite-overlay.json`）ため戻した。
