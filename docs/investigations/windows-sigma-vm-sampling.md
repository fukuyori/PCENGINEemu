# Windows Sigma VMの実行位置の調査

2026-12-17、ロク。tque #2915（子#2916〜#2918）。レモンが「SigmaのVMで実際に時間を使う処理を調べる」を選択したため着手した。エミュレーター本体、参照Sigmaソース、既定実行ファイルを変更しない。native backendの再開や、最適化の本体実装は含めない。

## #2916 固定バイナリとデバッグ情報

10:30 JST着手、子作業は10:32 JST開始記録、終了予定10:45 JST。固定Sigmaは表示0.15.2、SHA-256 `02685b3ad028dbab0751a9eee9d3d7f24ca58df56c9b46aba4f109414fe1aec7`。参照リポジトリのHEADは0.15.3の `1ebef4a`。版表示やファイル更新日だけでビルド元を決めない。

`llvm-readobj --file-headers --coff-debug-directory`では、固定exeにCodeView/PDBリンクがなく、Reproエントリだけだった。隣のPDBはGUID `F4795973-C1BB-DCA5-4C4C-44205044422E` を持つが対応を確認できないため、固定exeのアドレス解決には使わない。**固定exeのビルド元commitと全オプションは未同定**である。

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
