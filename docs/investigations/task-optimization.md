# タスク機能による改善検討の実施記録

> 2026-12-17再測定完了: 他タスク並行の申告前の速度値は履歴として保持する。現在の採否は#2909配下の直列再測定による[新しい速度値と負荷レビュー](windows-speed-remeasurement.md)を根拠にする。画像・state・PCM・profile演算数の確認と、速度の採否を区別する。

2026-12-17、ロク。計画は [TASK_OPTIMIZATION_PLAN](../TASK_OPTIMIZATION_PLAN.md)。

## 現在の決定と状態

主対象は **WindowsのAfter Burner II、目的は実時間到達**。対象ROM・目的を選択した後、レモンがM5を使用せずWindowsで進めることを指定した。M5の実行手段・使用Sigmaの確認待ちは解消し、今回の測定条件から外した。

#2867は08:18 JST開始、08:27 JSTまでにWindowsの対象と基準条件を固定して完了した。#2868で下記の基準測定を実施し、PSG分離は目標へ届く根拠不足で見送った。PSG実装は行っていない。タスクの完了操作と測定結果の記録はメイン担当が行う。

| 項目 | 固定条件 |
| --- | --- |
| 判定環境 | Windows。M5/Linuxの既存値とは別に判定 |
| 主対象 | After Burner II (Japan) (En) |
| 使用Sigma | `D:\home\source\zig\forthz\zig-out\bin\sigma.exe`、表示0.15.2 |
| Sigma SHA-256 | `02685b3ad028dbab0751a9eee9d3d7f24ca58df56c9b46aba4f109414fe1aec7` |
| 初回の測定対象 | window・音声デバイスを使わない通常core、押下なし |
| 必要速度比 | 同一固定版のWindows実測値rから `max(1.10, 1/r)` |
| 最終実時間比 | 1.0以上 |
| 後続へ進む条件 | 早期診断で削減余地があり、さらに固定費とworker倍率を含む評価で目標に届く根拠があること。効果なし・判断不能なら実装しない |

## 確認済みの資料とデータ

- 対象固定時のローカルHEADとGitHub mainはともに `37bccf464413c52306219864b2acf81da91acf8a`。初回照会はsandboxのproxy接続失敗、許可済みの昇格照会で取得した。
- emu tree `0515c9db4ae988c3da829612647bc1a207e1638a`、tools tree `428118d89eca7b9dc607b9151b1a8f68a661c6a9` は [CANDIDATE](../CANDIDATE.md) の既存検証対象と一致する。Windowsでの動作・性能確認を意味しない。
- `roms/After Burner II (Japan) (En).zip` は手元にあり、内部の.pceは1件、524,288 bytes。ZIPと内容のSHA-256は [基準manifest](../task-optimization-baseline.json) に記録した。内容SHA-256は `53416fb12207212b5206d359b951a41566725c9bd8b9151e08c0e74bc0e36c2f`。
- 同じWindows用SigmaでPCE定義読込み後のTASK-SNAPSHOTと最小BEGIN系タスクを確認済み。locals/DO系の最小入口は-304で拒否された。これは機構確認で、ゲームのWindows動作・実時間性能の確認ではない。
- `roms/` はGit除外。Git管理対象にROM・ZIPはない。

## 最小の早期判定に使うツール

並行担当は測定ツールのソース確認を行った。以下は新たな実行検証の結果ではない。

- `compare_core.py` は初回の通常core基準の候補。同じ現行AUTOのA/A対照は `--baseline-mode auto --mode auto` を明示する。baseline-modeの既定はscalar、warmupの既定は0。source/Sigma/ROM/toolのhashを記録するが、一時sourceとdriverは終了時に削除されるため、固定データの保存を別途確保する。
- 実際の初回測定は主対象1本に限定する `tools/task_core_probe.py` を使用した。既存 `benchmark.py` のdriver生成を再利用し、固定sourceを保存する。120 frameのwarmup、120 frameの測定、交互3回とし、最終600 frameや長時間音声試験は混ぜない。
- Windowsでの既存coreツールの動作は短い確認から始める。Sigma・source・ROMのhashとAUTO設定を固定し、異常時はstdout/stderrを取得して原因を確認する。
- `steady_components.py` の既定revisionは旧版、poll既定はOFF。3 ROM×4条件を実行するため、主対象の最小判定へそのまま使わない。
- `playback_probe.py` にはWindowsのパス区切りと `os.getloadavg()` の問題がソース上にある。Windowsで実行して再現した結果ではない。現段階で修正せず、coreとタスク管理費用の評価で候補に価値が認められた場合だけ後続のwindow/audio測定準備を行う。最終採用時の音声・遅延条件は維持する。

## #2868 Windowsの基準速度とPSGの削減余地

08:27 JST開始、終了予定08:45 JST。Windows x64 / Ryzen 7 7700、指定Sigma 0.15.2。短い1 frameのfull/no-audio実行確認後、押下なしでwarmup120 frame、続く120 frameを各3回、full→no-audio、no-audio→full、full→no-audioの順に測った。通常AUTOで、window・ホスト音声・ファイル送出を計測区間へ含めない。

| 条件 | 秒（各run） | 秒の中央値 | 実時間比の中央値 |
| --- | --- | ---: | ---: |
| full | 3.518876 / 3.510833 / 3.486607 | 3.510833 | 0.571321 |
| no-audio（診断） | 3.284693 / 3.189640 / 3.206867 | 3.206867 | 0.625475 |

各測定区間は43,079,400 master clocks、約2.006秒分。実時間到達には速度比 `1/0.571321 = 1.750329`、処理時間で約42.9%削減が必要となる。音声除外の中央値差は0.303966秒、約8.66%の時間削減、速度比約1.09479だった。

全6実行のCPU/master終端が一致しstack 0。fullのwarmup込み生成量は各192,640 sample frames、no-audioは0。除外条件の音声が欠けていることを明示し、意味保存やゲーム互換性の成功とは扱わない。押下なしのframe121〜240という観測区間であり、長時間・操作中の全負荷を代表する結果ではない。

**判定: この条件でPSG分離を実装へ進める根拠は得られなかったため、候補を見送る。** no-audio差はPSG単独時間でも厳密な並列化上限でもない。PSG分離が数学的に不可能と証明したわけではないが、約1.75倍を必要とする対象でこの診断結果から書換えを始めない。「根拠不足でも実装して効果を探す」ことはしない。#2869以降のPSG費用測定・設計・実装・統合には着手しない。

このためworkerの倍率k、毎タスク固定費、PSG共通計算核、最終window/audioは未測定・未実装のまま。実施していない工程を成功・完了として記録しない。映像側は#2889で別計画の価値を判断する範囲に限り、PSG見送りから自動的に実装へ移らない。

生値・hashと全終端stateは [測定JSON](../measurements/task-optimization-windows-afterburner.json)。固定source、生成driver、stdout/stderr、実行したtoolのコピーは `build/task-optimization/windows-afterburner-baseline/` に保存した。測定終了後にもbinary・全source・toolのhashが変わっていないことを確認した。ROM・build成果物はGitへ登録していない。

再現コマンド（出力先は新しいディレクトリを指定する）:

```powershell
python3 tools/task_core_probe.py --sigma 'D:\home\source\zig\forthz\zig-out\bin\sigma.exe' --rom 'roms/After Burner II (Japan) (En).zip' --output build/task-optimization/windows-afterburner-baseline --warmup 120 --frames 120 --runs 3 --variants full no-audio
```

各タスク完了時の検証・commit/push・remote確認とtque記録は最新指示により許可済み。サブ担当はtoolの読取りレビューだけを行い、重大な比率計算ミスは確認されなかった。tque/Git操作と測定はメインだけが行った。タグ・リリースは含めない。

## #2889 映像側の別計画の要否

08:30 JST開始、終了予定08:45 JST。T01でのPSG見送り理由確定を着手条件として確認した。同じWindows/Sigma/source/ROM、押下なし、warmup120後120 frameでfull/no-render/cpu-devicesを各3回測定した。順序はfull→no-render→cpu-devices、その逆順、最初と同じ順。

| 条件 | 秒（各run） | 秒の中央値 | 実時間比の中央値 |
| --- | --- | ---: | ---: |
| full | 3.490334 / 3.504591 / 3.524046 | 3.504591 | 0.572339 |
| no-render（診断） | 2.101536 / 2.115187 / 2.114831 | 2.114831 | 0.948451 |
| cpu-devices（音声・描画除外の診断） | 1.837403 / 1.849714 / 1.865445 | 1.849714 | 1.084391 |

全9実行のCPU/master終端は一致、stack 0。各区間のmaster差は43,079,400。fullはwarmup込み192,640 sample frames、no-renderも同数、cpu-devicesは0。元の機械状態全体・画素・PCMの一致を検証したものではない。描画除外はcollision/overflow等も省くため、純粋な画素変換の費用や厳密な性能上限と見なさない。

読取り調査で次の制約を確認した。

- `VR@` のopen-bus更新と読出し順・回数は従来時刻に残す必要がある。
- sprite評価・collision/overflow・STATUS/IRQ、走査線のDMA制御・ラッチ・frame更新を、workerで遅れて実行する構成にはできない。
- 確定済みのplane decode、BG/SP優先合成、色変換は切出し候補だが、時刻付きpalette/mono履歴と公開状態の観測時点を保持する必要がある。

**判定: 今回は映像タスク化の新たな実装計画へ進まない。** 描画全体を除いた対照でも実時間比は約0.95であり、その一部をworkerへ分離し管理・コピーを追加して目標へ届く根拠は得られなかった。音声と描画を両方除いた診断は約1.08だが、これを両者の非同期化で達成できる結果と見なさない。両者を大きく書き換える計画の根拠としては不足している。

これは全ての並列化が不可能であるという証明ではない。既存Sigmaのタスク機構を使い、今回固定した目標と意味保存を満たす具体的候補について、実装へ進める根拠を得られなかったという判断である。PSG・映像のworker用計算核や再生ループの変更、Sigma改造は行っていない。workerの倍率kと毎回のVM固定費も未測定のまま。

生値とhashは [描画診断JSON](../measurements/task-optimization-windows-render-diagnostic.json)。固定source/driver/logは `build/task-optimization/windows-afterburner-render-diagnostic/`、ROM本体はGit対象外。測定後にもbinary/source/tool hashを照合した。再現時は先のコマンドの出力先を新規ディレクトリとし、`--variants full no-render cpu-devices` を指定する。

後続作業の対象は、Windowsの本エミュレーターのForthコードである。CPU・描画・音声の既存の採用/見送り/未検証を整理し、同じ案の繰返しを避ける。Sigma実行系の高速化調査や、精度・生成内容の削減へ対象を広げる方針は設けない。このタスク分離の見送りから、新たな実装へ自動的に進まない。

## 過去のM5資料の位置付け

初期の選択肢ではM5のAfter Burner II実時間到達を検討し、M5側での実行手順を準備したが未実行だった。その後のWindows指定により、M5手順は今回の実行手順から外した。既存記録のM5実時間比0.82は過去の参考値であり、Windowsの基準値や必要速度比の計算には使わない。既存初期版のM5合格記録そのものは変更しない。

ROM本体・展開データ・source archiveはGitへ追加しない。私有資料を受け渡す必要が生じた場合は、利用者指定のWindows `C:\Users\n_fuk\Dropbox\.agent`、Linux/macOS `~/Dropbox/.agent` を使用する。
