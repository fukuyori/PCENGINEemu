# タスク機能による改善検討の実施記録

2026-12-17、ロク。計画は [TASK_OPTIMIZATION_PLAN](../TASK_OPTIMIZATION_PLAN.md)。

## 現在の決定と状態

主対象は **WindowsのAfter Burner II、目的は実時間到達**。対象ROM・目的を選択した後、レモンがM5を使用せずWindowsで進めることを指定した。M5の実行手段・使用Sigmaの確認待ちは解消し、今回の測定条件から外した。

#2867は08:18 JST開始、08:23 JSTに終了予定を08:40 JSTへ更新した。今回の作業は対象と基準の固定までで、ここに記載した時点では性能測定・PSG実装は未実施。タスクの完了操作と測定結果の追記はメイン担当が行う。

| 項目 | 固定条件 |
| --- | --- |
| 判定環境 | Windows。M5/Linuxの既存値とは別に判定 |
| 主対象 | After Burner II (Japan) (En) |
| 使用Sigma | `D:\home\source\zig\forthz\zig-out\bin\sigma.exe`、表示0.15.2 |
| Sigma SHA-256 | `02685b3ad028dbab0751a9eee9d3d7f24ca58df56c9b46aba4f109414fe1aec7` |
| 初回の測定対象 | window・音声デバイスを使わない通常core、押下なし |
| 必要速度比 | 同一固定版のWindows実測値rから `max(1.10, 1/r)` |
| 最終実時間比 | 1.0以上 |
| 後続へ進む条件 | 固定費とworker倍率を含む評価で目標に届く根拠があること。効果なし・判断不能なら実装しない |

## 確認済みの資料とデータ

- 対象固定時のローカルHEADとGitHub mainはともに `37bccf464413c52306219864b2acf81da91acf8a`。初回照会はsandboxのproxy接続失敗、許可済みの昇格照会で取得した。
- emu tree `0515c9db4ae988c3da829612647bc1a207e1638a`、tools tree `428118d89eca7b9dc607b9151b1a8f68a661c6a9` は [CANDIDATE](../CANDIDATE.md) の既存検証対象と一致する。Windowsでの動作・性能確認を意味しない。
- `roms/After Burner II (Japan) (En).zip` は手元にあり、内部の.pceは1件、524,288 bytes。ZIPと内容のSHA-256は [基準manifest](../task-optimization-baseline.json) に記録した。内容SHA-256は `53416fb12207212b5206d359b951a41566725c9bd8b9151e08c0e74bc0e36c2f`。
- 同じWindows用SigmaでPCE定義読込み後のTASK-SNAPSHOTと最小BEGIN系タスクを確認済み。locals/DO系の最小入口は-304で拒否された。これは機構確認で、ゲームのWindows動作・実時間性能の確認ではない。
- `roms/` はGit除外。Git管理対象にROM・ZIPはない。

## 最小の早期判定に使うツール

並行担当は測定ツールのソース確認を行った。以下は新たな実行検証の結果ではない。

- `compare_core.py` は初回の通常core基準の候補。同じ現行AUTOのA/A対照は `--baseline-mode auto --mode auto` を明示する。baseline-modeの既定はscalar、warmupの既定は0。source/Sigma/ROM/toolのhashを記録するが、一時sourceとdriverは終了時に削除されるため、固定データの保存を別途確保する。
- 120 frameのwarmup、120 frameの測定、交互3回を初回条件とする。主対象に加えて同ツールが生成するdemo・six-wavesも対照になる。最終600 frameや長時間音声試験を初回測定へ混ぜない。
- Windowsでの既存coreツールの動作は短い確認から始める。Sigma・source・ROMのhashとAUTO設定を固定し、異常時はstdout/stderrを取得して原因を確認する。
- `steady_components.py` の既定revisionは旧版、poll既定はOFF。3 ROM×4条件を実行するため、主対象の最小判定へそのまま使わない。
- `playback_probe.py` にはWindowsのパス区切りと `os.getloadavg()` の問題がソース上にある。Windowsで実行して再現した結果ではない。現段階で修正せず、coreとタスク管理費用の評価で候補に価値が認められた場合だけ後続のwindow/audio測定準備を行う。最終採用時の音声・遅延条件は維持する。

## 未検証と次の作業

- Windowsの現行条件でのAfter Burner IIの実時間比rとPSG負荷は未測定。必要速度比の数値はr取得後に確定する。
- #2867の対象固定を確認した後、#2868で短いcore実行確認と基準測定、削減余地判定へ進む。PSG書換えより先に効果を見極める。
- 各タスク完了時の検証・commit/push・remote確認とtque記録は最新指示により許可済み。サブ担当はtque/Git操作を行わない。タグ・リリースは含めない。

## 過去のM5資料の位置付け

初期の選択肢ではM5のAfter Burner II実時間到達を検討し、M5側での実行手順を準備したが未実行だった。その後のWindows指定により、M5手順は今回の実行手順から外した。既存記録のM5実時間比0.82は過去の参考値であり、Windowsの基準値や必要速度比の計算には使わない。既存初期版のM5合格記録そのものは変更しない。

ROM本体・展開データ・source archiveはGitへ追加しない。私有資料を受け渡す必要が生じた場合は、利用者指定のWindows `C:\Users\n_fuk\Dropbox\.agent`、Linux/macOS `~/Dropbox/.agent` を使用する。
