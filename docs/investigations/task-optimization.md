# タスク機能による改善検討の実施記録

2026-12-17、ロク。計画は [TASK_OPTIMIZATION_PLAN](../TASK_OPTIMIZATION_PLAN.md)。

## #2867 T01 対象環境・ROM・必要速度比と現行版の固定

08:18 JST開始。08:23 JSTに終了予定を08:40 JSTへ更新。利用者の回答「1」により、主対象をM5のAfter Burner II、目的を実時間到達に確定した。今回M5で測定する実行手段と使用Sigmaの確認待ちで未完了。性能測定・PSG実装は行っていない。参照元・ROM・共有先は利用者が指定した許可範囲だけを調査した。

確認済み:

- ローカルHEADとGitHub mainはともに `37bccf464413c52306219864b2acf81da91acf8a`。初回照会はsandboxのproxy接続失敗、許可済みの昇格照会で取得した。
- emu tree `0515c9db4ae988c3da829612647bc1a207e1638a`、tools tree `428118d89eca7b9dc607b9151b1a8f68a661c6a9` は [CANDIDATE](../CANDIDATE.md) の既存M5検証対象と一致する。今回M5で実行したという意味ではない。
- `roms/After Burner II (Japan) (En).zip` が手元にあり、内部の.pceは1件、524,288 bytes。展開保存はせず、ZIPと内容のSHA-256を [基準manifest](../task-optimization-baseline.json) へ記録した。
- 指定参照リポジトリのWindows用Sigmaは表示0.15.2。binary SHA-256はmanifestに記録した。これは機構確認用であり、M5で測定する実行ファイルとして固定したものではない。
- `roms/` はGit除外。Git管理対象にROM・ZIPはない。

未確認:

- 今回のM5測定を実行できる接続・担当と、M5側の現行Sigma binary/hash。
- 現行条件でのAfter Burner IIの実時間比とPSGの負荷。既存記録の0.82は参考値であり、新しい測定値ではない。
- 必要な実速度比。主対象・目的は利用者の回答「1」でM5のAfter Burner IIの実時間到達に確定済み。参考0.82が再現するなら必要速度比は約1.22だが、現行実測前に固定値として採用しない。

対象判断時の選択肢（利用者は1を選択済み）:

1. M5のAfter Burner IIで実時間到達を目標にする（推奨）。既存の音声供給不足に直結する改善を判定する。基準速度rを取り、必要速度比をmax(1.10,1/r)、実時間比1.0以上とする。M5での測定手段が必要。
2. M5のsix-wavesでcore生成能力を1.10倍以上にする。音声負荷のある条件で余裕を増やすが、既に実時間で動くROMの改善となる。M5での測定手段が必要。
3. Windowsでの性能改善を独立した目標にする。手元環境を使えるが、M5の目標とは別であり、Windowsでの動作基準から確認する。主対象と目標を変更する利用者判断が必要。

## 並行調査の結果

サブ担当は測定ツールの読取りのみを担当し、変更・測定・tque操作は行っていない。以下はソース確認であり、新たな実行検証ではない。

- `compare_core.py` は早期core基準の候補。同じ現行AUTOを比較するには `--baseline-mode auto --mode auto` を指定する。baseline-modeの既定はscalar、warmupの既定は0。source/Sigma/ROM/toolのhashを記録するが、一時sourceとdriverは終了時に削除されるため、固定データの保存を別途確保する。
- `steady_components.py` の既定revisionは旧版、poll既定はOFF。3 ROM×4条件を実行するため、主対象1本の最小判定へそのまま使わない。
- `playback_probe.py` はM5で `--native-display` を指定する。既定ではxvfb-runを要求する。
- 同probeにはWindowsのパス区切りと `os.getloadavg()` の問題がソース上にある。Windowsで実行して再現した結果ではない。現段階で修正には着手しない。

## 次の着手条件

#2867は、残るM5での実行方法と使用Sigmaを確認してから完了する。Windows値でM5の基準を代用せず、#2868以降の性能測定とPSG書換えは待つ。最新の指示により、各タスク完了時の検証・commit/push・remote確認とtque記録は許可されている。タグ・リリースは含めない。

## M5側での基準測定の準備手順（未実行）

M5側の同リポジトリで実行する。Sigmaは既存検証と同じ0.15.2を指定し、使用binaryのversion/hashを再確認する。ソースのemu/toolsツリーが基準manifestと一致すること、ROMの内容hashが `53416fb12207212b5206d359b951a41566725c9bd8b9151e08c0e74bc0e36c2f` であることを測定前に照合する。変更・不一致があれば測定せず条件を見直す。

以下は既存ツールで通常AUTOのA/A対照を取る手順。主対象に加え自作demo・six-wavesも同じrunで計測される。新規ツールやエミュレーター変更は不要。120 frameのwarmupと120 frameの測定を交互3回行い、CPU/clock/sample終端と範囲を照合する。最終の600 frame・連続音声試験はこの初回測定へ混ぜない。

```sh
sigma --version
shasum -a 256 "$(command -v sigma)"
mkdir -p build/task-optimization/m5-baseline
git archive --format=tar --output=build/task-optimization/m5-baseline/source.tar HEAD emu tools
python3 -m zipfile -e 'roms/After Burner II (Japan) (En).zip' build/task-optimization/private
shasum -a 256 'build/task-optimization/private/After Burner II (Japan) (En).pce'
python3 tools/compare_core.py --sigma "$(command -v sigma)" \
  --baseline . --candidate . --baseline-mode auto --mode auto \
  --warmup 120 --frames 120 --runs 3 \
  --rom 'build/task-optimization/private/After Burner II (Japan) (En).pce' \
  --output build/task-optimization/m5-baseline/core.json
```

`core.json`は実際の測定区間のmaster clock差から実時間比rを求めるために使う。入力は押下なしで固定。開始/終了画面や操作によって別負荷になる場合は同じ条件として扱わない。必要速度比は `max(1.10, 1/r)`、最終実時間比は1.0以上とする。

ROM本体・展開データ・source.tarはGitへ追加しない。私有の測定資料を渡す場合は双方の `Dropbox/.agent/PCENGINEemu/` を使う。結果の受渡し対象は原則core.jsonとログとし、実行手段が確定してから共有先へ準備する。
