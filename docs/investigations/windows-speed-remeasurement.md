# Windows速度測定のやり直し

2026-12-17、ロク。tque #2909、#2910〜#2913。

利用者から「他のタスクが動いていたため、速度測定はやり直して」と指示されたため、従来のWindows速度値とそれに基づく採否を暫定へ戻した。旧データは削除せず履歴として保持する。画像・state・PCM一致、profile演算数の確認は速度と区別し、その記録を取り消したものではない。

再測定対象は次の順序とする。CPUを使う別の計測・テスト・サブエージェント作業は同時実行しない。

| タスク | 対象 | 現在の状態 |
| --- | --- | --- |
| #2910 | 通常core、音声/描画除外診断 | 利用者の再開指示後に試行Cを直列実施。下記へ結果と負荷レビューを記録 |
| #2911 | sprite行アドレス計算候補 | 試行Cで3ROMを再測定。主対象1.016倍で合格ライン未達 |
| #2912 | ST0/ST1通常速度 | 未着手 |
| #2913 | 新runの採否と関連記録の更新 | 未着手 |

source、Sigma0.15.2、ROM、入力なし、AUTO、warmup120+測定120 frame、各3回の交互順は変更していない。速度比1.10以上等の合格ラインも下げない。測定用driverと監視だけを追加し、エミュレーター本体や既定設定は変更していない。

## 監視付きの試行

`tools/windows_speed_remeasure.py` で全体CPU時間を1秒ごとに採取する。開始前に3点連続で全体CPU5%以下を要求し、各群のコマンド・開始終了時刻・負荷を記録する。監視は軽量なnative照会だけとし、測定中に重いテストや別の性能測定を走らせない。

最初の試行Aは全体CPUだけを採取。開始前3点は3.22/2.40/1.83%だったが、実行中に最大24.62%、平均9.62%、12.5%超が6/85点あった。原因を全体CPUだけで特定できないため、この試行で採否を確定しなかった。

次の試行BはprocessのCPU時間・親子PIDも採取し、計測process treeと外部処理を分離した。全体最大17.80%、平均8.97%、外部processの合計が最大5.87%、未帰属分が最大11.83%だった。計測外のCLI processのCPU活動も観測したが、個別processは最大でも全体CPU約1.92%。この観測だけで特定processが速度値を歪めたと断定しない。

監視には次の限界がある。

- 全体CPUの増加だけでは、計測そのものと他の処理を区別できない。
- 短命・照会不能processや、sample間に終了したprocessの最後のCPU時間は帰属が不足することがある。未帰属分をそのまま他タスクの負荷としない。
- 全体CPUやprocess CPUだけでは周波数変動・I/O競合の不存在を保証できない。

したがって、試行Bの高負荷レビューflagも自動的に「別タスクが原因」とはしない。一方、他のエージェント/ビルド等が停止済みか確認できない状態で、並行負荷を除いた正式な再測定として採用もしない。試行A/Bは確認用の途中結果として保持し、#2911/#2912へ進まず、測定環境の確認待ちとする。

rawログと結果は `build/windows-quiet-remeasure-20261217/` と `build/windows-quiet-remeasure-20261217b/`。process名やPIDを含む詳細ログはbuild内だけに保持し、Gitへは追加しない。必要な私有資料の受渡しは指定のDropbox/.agentを使う。

再開時は他のCPUを使う作業を止めた状態を確認し、新しい出力先で同じ順序を実行する。原ログを上書きしない。観測の限界を説明せず、負荷ゼロやCPU専有を保証したと記載しない。

```powershell
python3 tools/windows_speed_remeasure.py --stage baseline --sigma 'D:\home\source\zig\forthz\zig-out\bin\sigma.exe' --output build/windows-quiet-remeasure-NEXT
python3 tools/windows_speed_remeasure.py --stage row --sigma 'D:\home\source\zig\forthz\zig-out\bin\sigma.exe' --output build/windows-quiet-remeasure-NEXT
python3 tools/windows_speed_remeasure.py --stage models --sigma 'D:\home\source\zig\forthz\zig-out\bin\sigma.exe' --output build/windows-quiet-remeasure-NEXT
```

各群の前提と結果を確認してから次の群へ進む。`high_load_observed`は追加確認が必要なflagであり、競合processの断定でも自動採否でもない。

## 10:08 JST再開後の試行C: 基準と除外診断

利用者の「すすめて」により再開。こちらの計測・テスト・サブエージェント作業は並行せず、同じ条件を順番に再取得した。

| 群・条件 | 中央値秒 | 実時間比中央値 |
| --- | ---: | ---: |
| audio群 full | 3.507727 | 0.571827 |
| audio群 no-audio | 3.201435 | 0.626536 |
| render群 full | 3.516030 | 0.570477 |
| render群 no-render | 2.116043 | 0.947908 |
| render群 cpu-devices | 1.843145 | 1.088256 |

いずれもwarmup120後120 frame、交互3回。各群のCPU/master終端とモデルごとのsample数が決定的で、stack 0。PSG除外を排他的な費用や厳密上限にしない点は変わらない。新しい通常値からも実時間到達に約1.75倍が必要であり、この段階で本体実装には進まない。

全体CPUは平均9.59%、最大15.06%。計測外processの合計は最大5.00%、個別processの最大は1.15%で、半logical core相当（全体3.125%）を超えた個別processは観測されなかった。未帰属分等で監視review flagは立っているため消さずに残す。全体CPU瞬間値だけで別タスクが原因とはしない。通常の背景負荷やprocess終了間の帰属不足は残り、完全無負荷・専有を保証する測定ではない。

この限界を明記し、利用者の再開指示後に他の自前作業を止めて直列取得した結果として使用する。極小差は改善と判断せず、速度の合格ラインも変更しない。次の候補・モデル比較も同じ方法で再取得する。

原データ: [audio群](../measurements/windows-remeasurement-baseline-audio.json)、[render群](../measurements/windows-remeasurement-baseline-render.json)、[匿名化した負荷ログとレビュー](../measurements/windows-remeasurement-baseline-load.json)。詳細processログ・固定source・driver・ROMはbuild内に保持。

## 試行C: sprite行アドレス計算候補

基準群の終了後、他の計測を並行せず、同じ隔離候補・AUTO/AUTO・warmup120後120 frameで3 ROMを各3回交互比較した。CPU/master/sample/stack終端はROMごとに一致し、既存のexact read列を含むgolden検証と同じ候補である。

| ROM | before中央値秒 | after中央値秒 | 速度比 |
| --- | ---: | ---: | ---: |
| demo | 1.901544 | 1.899661 | 1.000991 |
| six-waves | 0.722316 | 0.722047 | 1.000373 |
| After Burner II | 3.542529 | 3.485729 | 1.016295 |

After Burner IIの観測時間範囲はbefore3.507396〜3.581290秒、after3.483727〜3.500297秒でわずかに分離した。旧測定の0.24%差とは異なり、今回の中央値は約1.63%の速度差だった。ただし、1.10倍の合格ラインにも実時間到達にも届かないため不採用とする。小さな差を全場面の保証へ一般化しない。候補を本体へ適用せず、合格ラインも下げない。

[性能JSON](../measurements/windows-remeasurement-row.json)、[匿名化負荷ログ](../measurements/windows-remeasurement-row-load.json)を保存。監視flagと背景負荷・process帰属の限界は基準群と同じ扱いで残す。
