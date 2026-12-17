# Windows速度測定のやり直し

2026-12-17、ロク。tque #2909、#2910〜#2913。

利用者から「他のタスクが動いていたため、速度測定はやり直して」と指示されたため、従来のWindows速度値とそれに基づく採否を暫定へ戻した。旧データは削除せず履歴として保持する。画像・state・PCM一致、profile演算数の確認は速度と区別し、その記録を取り消したものではない。

再測定対象は次の順序とする。CPUを使う別の計測・テスト・サブエージェント作業は同時実行しない。

| タスク | 対象 | 現在の状態 |
| --- | --- | --- |
| #2910 | 通常core、音声/描画除外診断 | 利用者の再開指示後に試行Cを直列実施。下記へ結果と負荷レビューを記録 |
| #2911 | sprite行アドレス計算候補 | 試行Cで3ROMを再測定。主対象1.016倍で合格ライン未達 |
| #2912 | ST0/ST1通常速度 | 試行Cで交互各3回を再測定。ST1は約4倍遅い |
| #2913 | 新runの採否と関連記録の更新 | 下記の新値で採否を更新。旧値は履歴として保持 |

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

## 試行C: ST0/ST1通常速度

候補比較の終了後、計数を加えない通常coreでST0→ST1、ST1→ST0、ST0→ST1の順に、warmup120後120 frameを測り直した。

| モデル | 秒（各run） | 中央値秒 | 実時間比中央値 |
| --- | --- | ---: | ---: |
| ST0 | 3.496418 / 3.524360 / 3.483150 | 3.496418 | 0.573677 |
| ST1 | 13.983763 / 13.944362 / 14.499960 | 13.983763 | 0.143439 |

ST0/ST1の観測速度比は0.250034で、ST1は約4倍の時間を要した。各モデル内のCPU/master/sample終端は全runで一致し、同じモデルの既存240 frame観測とも一致する。ST0とST1間のCPU待ち・PCMの差は消えず、同値な計算の高速化としては扱わない。

[性能JSON](../measurements/windows-remeasurement-models.json)、[匿名化負荷ログ](../measurements/windows-remeasurement-models-load.json)を保存した。

## 新測定全体の負荷レビューと採否

| 群 | 全体CPU平均 / 最大 | 単一の計測外process最大 | 半logical core超の最大連続sample数 |
| --- | ---: | ---: | ---: |
| baseline | 9.59% / 15.06% | 1.15% | 0 |
| row | 9.54% / 18.46% | 3.56% | 1 |
| models | 9.20% / 17.61% | 4.36% | 1 |

背景の短いCPU活動とprocess帰属不足は残り、監視flagを隠していない。単一の計測外processが半logical core相当を超えた連続sampleは最大1点であり、同基準を超える継続的な外部計算は観測されなかった。これは停止済みや完全無負荷の証明ではない。こちらの計測・テスト・エージェント作業を並行させず、同じ順序で再取得した値として、負荷記録・限界と一緒に使用する。極小差やその原因については断定しない。

新しい採否は次のとおり。旧速度値を再び確定根拠にしたのではなく、試行Cの値で判定し直した。

- 通常実時間比は約0.57。audio群の基準から必要速度比は1.748780。音声除外診断は0.626536で、PSG分離だけで目標へ届く根拠が得られなかったため、実装へ進まない。除外差を厳密な性能上限とはしない。
- sprite行計算候補は今回1.016295倍。1.10倍の最低合格ラインと実時間到達に届かず不採用。旧値0.24%差を今回の効果として引用しない。
- 既存ST1は0.143439で、1.10倍以上にも実時間比1.0以上にも届かない。既定OFFを維持し、モデル差を速度改善として採用しない。

全再測定を通じてエミュレーター本体・既定設定・Sigma本体は変更していない。終了後の固定sourceとbinary hashも再確認した。ROM・raw画像/PCM・詳細processログはGitに含めず、数値・hash・匿名化負荷ログを記録した。
