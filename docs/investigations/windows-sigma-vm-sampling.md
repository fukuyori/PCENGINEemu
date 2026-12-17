# 対象外の参考記録：Windows Sigma VMの実行位置の調査

> 位置付けの訂正（2026-12-17、#2921）: 今回の目的はWindows上のエミュレーターのForthコード改善であり、Sigma本体の高速化は求められていない。この調査を改善計画へ取り込んだのは範囲の逸脱だった。以下は実施済みの参考記録であり、現在の計画・継続指示・エミュレーターの改修成果・新しい高速化案の根拠として扱わない。Sigma側の既存検討を重複して行う計画はない。関連する `windows-sigma-vm-*.json` 7件も同じ位置付けとする。数値と再現記録は履歴として保持する。

> 実施当時の結果（#2919）: レモンが「現在のSigmaとソースは同一、フルサイズ構成」と確認したため、生成元情報待ちは解除した。既存cacheに固定exeと完全一致する実行体と対応COFF objectが見つかり、**普段の固定exeそのもの**を3回観測した。19,822 samplesの99.894%を関数へ対応付け、約90.08%が通常VMのrunHot内だった。下記の隔離ビルドの行単位の参考値と、最後の固定版の直接観測を区別する。

2026-12-17、ロク。tque #2915（子#2916〜#2919）の実施記録。当時ロクがSigma側の調査を次の選択肢へ加えて実行したが、現在は冒頭のとおり対象外として訂正する。エミュレーター本体、参照Sigmaソース、既定実行ファイルの変更は行っていない。

## #2916 固定バイナリとデバッグ情報

10:30 JST着手、子作業は10:32 JST開始記録、終了予定10:45 JST。固定Sigmaは表示0.15.2、SHA-256 `02685b3ad028dbab0751a9eee9d3d7f24ca58df56c9b46aba4f109414fe1aec7`。参照リポジトリのHEADは0.15.3の `1ebef4a`。版表示やファイル更新日だけでビルド元を決めない。

`llvm-readobj --file-headers --coff-debug-directory`では、固定exeにCodeView/PDBリンクがなく、Reproエントリだけだった。隣のPDBはGUID `F4795973-C1BB-DCA5-4C4C-44205044422E` を持つが対応を確認できないため、固定exeのアドレス解決には使わない。**この時点では固定exeの生成元を未同定と扱っていた**。後の利用者確認とcache照合は#2919を参照。

既知の0.15.2ソース `3d185534b85b34e702bdf8b1cd3cad17daee04be` をgit archiveでbuild内へ抽出し、Zig 0.17.1、`-Doptimize=fast -Dstrip=false -j1` で、CPU=baselineとCPU=native既定の2種類を隔離ビルドした。native-codeは既定off、fast-loopは既定on。元リポジトリや既定binaryへ出力していない。

exeのCodeView GUIDと新PDBのGUIDはそれぞれ一致した。両ビルドとも固定exeとは実行コードのサイズ/hashが異なるため、アドレスや時間内訳を固定exeへ対応付けない。このsourceを選んだことは、固定exeがこのcommitから作られたという認定ではない。

[版・hash・PEコード・PDB対応・archive検証](../measurements/windows-sigma-vm-provenance.json)。source抽出時にWindows tar.exeが2つのUnicode文書名で失敗したため、その部分抽出先は使用せず、Python tarfileで別の新規ディレクトリへ全抽出した。archiveの通常ファイル全件と抽出後のbytesを照合済み。

## 計測手段とpilot

WPR CPU記録は開始時に `0xc5585011: Failed to enable the policy to profile system performance` で失敗した。開始前と失敗後はともに `WPR is not recording`。管理者昇格や既存の記録の停止は行っていない。

代わりに `tools/windows_ip_sample.ps1` を作成した。自分で起動したSigmaのmain threadだけを短時間Suspendし、x64 CONTEXTのRIPを取得して必ずResumeする。高解像度waitable timerで1〜4 msの待ちを揺らし、Forth driverのwarmup後ready通知からdone通知までだけを記録する。システムのtimer resolution設定は変更しない。`llvm-symbolizer`で、対応するexe/PDBのinline情報を含むソース行へ解決する。

これは**wall時間に基づく実行位置のサンプリング**であり、ETWのCPU時間重み付きstack取得ではない。停止・再開、scheduler、ソース行への最適化後命令の対応による偏りが残る。プロセスCPU時間と観測区間のwall時間も別に記録するが、各サンプルを厳密なCPU時間割合とはしない。Sigmaの `--profile` は付けず、通常inline/fast-loopの動作を調べる。速度向上率の測定には使わない。

初回はready/doneが終了時に一括到着し、サンプル0で停止した。stdoutログとSigmaのfileFlush実装を確認し、driverに `STDOUT FLUSH-FILE THROW` を追加した。またPowerShellのUTF-8診断をPythonの既定CP932で読む問題を修正した。失敗したrunは上書きせずbuildに保持した。

通常Sleepの試験では約64 samples/secと粗かったため、main測定には高解像度timer版を使う。native CPUビルドのwarmup120後120 frameのpilotでは1,414 samplesを全件解決、Suspend/context/Resume失敗0。観測wall3.963833秒、区間process CPU3.828125秒。同じdriverを固定参照exeで通常実行したCPU/master/sample/stack終端と一致した。全PCM・画素・全時刻の状態一致試験ではない。

[pilot結果](../measurements/windows-sigma-vm-pilot.json)。この短いpilotだけで主要ボトルネックや改善効果を確定しない。続く#2917では各ビルドで測定区間を延ばし、反復して傾向を確認する。

## #2917 600フレームの反復観測

10:40 JST開始、終了予定10:50 JST。各ビルドでwarmup120後600 frameを3回ずつ、通常参照control→baseline向け3回→通常参照control→native CPU向け3回の順に直列実行した。Sigmaのprofile/traceは付けていない。

| ビルド | 各回のsamples | 全samples | 解決成功 | 区間process CPU/wall比 |
| --- | --- | ---: | ---: | --- |
| CPU=baseline | 7,029 / 7,042 / 7,097 | 21,168 | 全件 | 0.978〜0.989 |
| CPU=native | 6,564 / 6,550 / 6,590 | 19,704 | 全件 | 0.983〜0.987 |

全6 runでSuspend/context/Resume失敗0。同じ720 frameの固定参照exe通常実行とのCPU/master/sample/stack終端が一致した。CPU/wallは区間内のプロセス全threadのCPU時間を含み、main threadだけの実CPU時間ではない。観測中はCPUを使う他の自前計測・テスト・buildを行っていないが、OS/他アプリの活動や計測による偏りを排除した証明ではない。

以下は最も内側のPDBソース行から重複なく分類した**サンプル比率**。CPU時間の厳密な内訳ではない。

| 分類 | CPU=baseline | CPU=native | 分類に含む場所 |
| --- | ---: | ---: | --- |
| スタックpush/pop | 19.33% | 22.13% | fast_loop/forthのpush、pop |
| 語の呼出し・復帰とコード範囲 | 18.75% | 17.49% | fast_loopのenterColon、leaveColon、copyFrame、eligible、codeAddress/Index |
| メモリアクセス・アドレス登録管理 | 18.81% | 14.45% | memoryAddress、read/writeCell、address_registry、整数read/write |
| 次Op種別の取得 | 7.06% | 6.88% | fast_loopのnext |
| runHot内の混合処理 | 24.57% | 26.83% | 上記helperに分類されないrunHotの行 |
| その他 | 11.49% | 12.22% | 演算、遅い操作への移行、実行経路判定等 |

`runHot`にはOp本体の処理も含まれるため、約25%をそのままdispatchの管理費と呼ばない。push/popには必要な値の読書きも含み、メモリアクセス分類も検査だけの費用ではない。行への対応から、境界検査や一つのifだけが遅いと断定しない。同じ名前でも違うファイルの関数は分類時に区別した。

[baselineの全run](../measurements/windows-sigma-vm-baseline.json)、[native CPUの全run](../measurements/windows-sigma-vm-native.json)、[分類とrun間の範囲](../measurements/windows-sigma-vm-summary.json)。CPU targetで数値は変わるが、スタック・呼出し復帰・メモリアクセスがいずれも観測される傾向は共通している。この結果は各既知ビルドの調査材料であり、固定参照exeの内訳と同一視しない。

### 再現

まず0.15.2の上記commitを新しいbuild内ディレクトリ `source-python` へarchive抽出する。cache/prefixはプロジェクトbuild内の絶対パスへ指定する。

```powershell
# source-python内。baseline向け。native CPU向けは -Dcpu=baseline を外し、prefixを分ける。
$env:ZIG_GLOBAL_CACHE_DIR='<workspace>/build/NEW/global-cache'
zig build -Doptimize=fast -Dstrip=false -Dcpu=baseline -j1 --prefix '<workspace>/build/NEW/symbols' --cache-dir '<workspace>/build/NEW/cache'
```

PE CodeViewとPDB GUIDが対応することを `llvm-readobj --coff-debug-directory` と `llvm-pdbutil dump -summary` で照合してから実行する。既定binaryや以前の出力を上書きしない。

```powershell
# workspace内。同じPCE固定source/ROMを準備した状態。
python3 tools/sigma_vm_sample.py --reference 'D:\home\source\zig\forthz\zig-out\bin\sigma.exe' --symbols-exe build/NEW/symbols/bin/sigma.exe --source build/task-optimization/windows-afterburner-baseline/source --output build/NEW/steady-baseline --frames 600 --runs 3
# native CPUビルドも、--symbols-exeと--outputを分けて上の終了後に実行する。
python3 tools/sigma_vm_sample_summary.py --input build/NEW --output build/NEW/summary
```

集計は `steady-baseline` と `steady-native` のraw logsを使う。processの絶対IP、全inline chainとprivate path、Forth driver、ROMはbuild内に置き、公開するのはhash・相対ソース行・集計値のみとする。構文検査、実際のhelp、pilot、raw再集計一致を確認した。これは計測器の検証であり、Sigma最適化の回帰試験や速度改善の合格ではない。

## #2918 ソース照合と実装前の判断

10:46 JST開始、終了予定10:55 JST。上記のサンプル位置を既知ソースと照合し、参照Sigmaの既存調査も確認した。

| 対象 | 確認済みの処理 | 実装前の判断 |
| --- | --- | --- |
| スタックpush/pop | 深さ/容量の検査だけでなく、値のload/storeも含む。多い位置の一つはfast_loop.zig:31のstackへの格納 | 19〜22%を重複検査の費用とは扱わない。検査削除やTOSのレジスター保持の効果は今回未測定。失敗時の途中状態、callback/再入との同期を保つ案が必要 |
| colon呼出し・復帰 | Runningの保存、localsの回収、CATCH境界、code範囲の復元と適格性確認。copyFrameは既に16 bytesを2つのu64としてコピーする | 大きな構造体の単純コピーが残っていると想定しない。17〜19%全体を消せる根拠はなく、呼出し・復帰の書換えを今回選ばない |
| メモリアクセス | 論理memory内の範囲検査と値のread/write。mayOverlapは登録0でreturnし、登録ありでも常に全件探索ではない | 14〜19%を範囲検査や登録探索だけの費用としない。PCEの登録数や通知実行数は今回計数していない。検査の省略や通知探索の書換えへ進まない |
| localのセル処理 | fast-loopにlocal_cell_fetch/storeの直接処理とlocal_frame_cellsが存在する | セル型localの経路分離を未実装の新案として提案しない |
| dispatch | nextは次Opのkind取得。runHotには算術、branch、locals、call等も混在する | next約7%とrunHot約25%を合算して「dispatchだけで約32%」とはしない。Op融合/先読みの効果は別途実測が必要 |

参照Sigmaの `docs/VM_STACK_CHECK_INVESTIGATION.md`、`VM_MEMORY_ACCESS_INVESTIGATION.md`、`VM_LOCAL_CALL_INVESTIGATION.md`、`VM_ADDITIONAL_MEASURES_SELECTION.md`、`VM_ADJACENT_PAIR_PLAN.md`、`VM_THREE_CANDIDATES_RESULTS.md` を照合した。過去に一部検査の重複が生成コードから消えていた例、失敗時stack順序の制約、専用kernelの命令数減少を全体の改善へ換算できない例、校正未達による未測定・採用保留が記録されている。これらは別workloadの記録であり、今回のPCEの速度結果として使わない。既存の部分試作・採用済み機構を新規候補として数え直さない。

### 得られたことと未確定のこと

- 確認済み: 通常inline/fast-loopで動く既知の0.15.2ビルドでは、スタック・呼出し復帰・メモリアクセスに継続してサンプルが現れる。Forth語のprofile演算数だけでは見えなかったVM側の調査箇所を絞れた。
- この段階で未確定だったこと: 固定参照exe自身の対応ソースと厳密なCPU時間内訳、各処理で削減できる部分、変更後の全体速度、全状態/画像/PCMの意味保存。対応ソースについては後の利用者確認を#2919へ反映した。
- 採否: 今回は最適化を実装しない。既存の固定版測定から実時間到達には約42.8%の処理時間削減（約1.75倍）が必要だが、その効果を裏付ける具体的な意味保存案はまだない。サンプル比率の合計から達成できると見積もらず、最低1.10倍・最終実時間比1.0という条件も下げない。

これはVM改善が不可能という判断ではない。読み取りと計測で確認した範囲を記録し、効果未確認の本体改修へ自動的に進まないという判断である。既定SigmaやPCEに新しい最適化を組み込んでいないため、それらの全回帰・長時間音声試験を実行済みともしていない。

当時は固定参照exeへの対応を詰めるため、レモンへ生成元commitとbuildコマンドを確認した。しかし、レモンから現在のexeとソースは同一・フルサイズ構成と確認を受けた。生成元情報待ちは解除し、機械語の完全一致を利用者の確認待ち条件とする扱いも取り消した。隔離版の結果は保持し、異なるビルドの数値を固定版の正確な内訳には読み替えない。

## #2919 現行ソース確認と固定exeの直接観測

利用者確認後、11:19 JST開始、終了予定11:35 JST。追加の再ビルドを前提とせず、既存の `.zig-cache` を読取りで確認した。1,696個のsigma.exe中、固定版と同じサイズの1個がSHA-256も完全一致した。

そのcache directory `o/902969be4bcb3e7e2d6f47c9f7d31787/` に、同時に生成された `sigma_zcu.obj` が残っていた。objectのSHA-256は `c46ae4b881a318befa46b574b9629b88d7ad09196bb99015cc5a2e7bd6c37f07`。`tools/coff_function_map.py`でCOFFの関数sectionと固定exeの機械語を照合した。再リンク・再ビルドやexeの置換は行っていない。

### 関数位置の照合

link時に埋め込まれるrelocation bytesを除いた全byteが、一意の位置で一致した関数だけを採用する。不一致・多重一致・未対応relocationは採用しない。同じ範囲へfoldされた同一コードのaliasはraw mapに併記し、それ以外の範囲重複はerrorにする。1,559の関数範囲を得た。

`core.fast_loop.runHot`はRVA389,888、サイズ11,452 bytes。relocation116 bytes以外の11,336 bytesが全て一致した。対応付けの検査として、メモリ上のexeコピーだけで入口の非relocation byteを1つ変え、当該関数が一致しなくなることを確認した。実行ファイルやobjectは書き換えていない。

この方法で分かるのは関数範囲である。PDBのような行番号やinlineされたhelperの内訳は得られない。隔離版の行単位集計の比率を、この関数照合から再現したとは主張しない。

### 普段の固定exeでの結果

参照・計測対象の両方に、従来から使っている同じ `forthz/zig-out/bin/sigma.exe` を指定した。warmup120後600 frame、通常controlの後に3回を直列観測した。新しい計測用exeは作成していない。

| run | samples | 関数対応成功 | runHot samples |
| --- | ---: | ---: | ---: |
| 1 | 6,580 | 6,571 | 5,946 |
| 2 | 6,639 | 6,634 | 5,995 |
| 3 | 6,603 | 6,596 | 5,915 |
| 合計 | 19,822 | 19,801（99.894%） | 17,856（90.082%） |

その他は `fastSlowOperation` 4.051%、`address_registry.cellWritten` 2.961%、`copy` 0.787%、`written` 0.671%など。未解決21 samplesは補完せずそのまま残す。全3回でSuspend/context/Resume失敗0、同じ720 frameの通常controlとCPU/master/sample/stack終端一致。process CPU/wall比は約0.977〜0.986だった。

**実行位置が通常VMのfast-loopへ集中していることを、固定版そのもので確認できた。** ただしrunHotは命令の実処理、スタック/locals、メモリアクセス、呼出し復帰、dispatchを含む。90%がdispatchの無駄、あるいは削減可能な費用という結論ではない。厳密なCPU時間重み付き計測ではなく、wall-IPサンプリングである点も変わらない。

[固定版の全run](../measurements/windows-sigma-vm-fixed.json)、[関数照合・負の対照・集計](../measurements/windows-sigma-vm-fixed-summary.json)。raw関数map、各sampleのIP、stdout/stderrはbuild内へ保持した。既存の固定core・Sigma・ROMのhashは測定前後とも一致した。

```powershell
python3 tools/sigma_vm_sample.py --reference 'D:\home\source\zig\forthz\zig-out\bin\sigma.exe' --symbols-exe 'D:\home\source\zig\forthz\zig-out\bin\sigma.exe' --coff-object 'D:\home\source\zig\forthz\.zig-cache\o\902969be4bcb3e7e2d6f47c9f7d31787\sigma_zcu.obj' --source build/task-optimization/windows-afterburner-baseline/source --output build/NEW/fixed-binary --frames 600 --runs 3
```

このcache名は今回見つかった生成物の識別子であり、新checkoutで同じファイルが存在する保証ではない。objectとexeを機械語で照合できなければ、対応付けを推測して埋めない。

### 記録の扱いと継続方針の訂正

#2915〜#2919は計測・記録を実行した履歴として保持する。その完了をエミュレーターの改善達成やSigma高速化計画の承認とは扱わない。ここからVM内のスタック・呼出し復帰・メモリアクセスをさらに検討する方針は取り消す。これらは既存Sigma側の検討と重なるテーマで、今回それを超える新しい具体案や効果の根拠は得られていない。

今回の計画へSigma高速化の調査・実装タスクを加えない。エミュレーター作業中に既存検討にない具体案が見つかった場合だけissue登録するという限定許可があるが、この記録から登録すべき新案はない。
