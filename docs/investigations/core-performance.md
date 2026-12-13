# コア実行ループの性能改善

2026-12-13、#1940（#2041〜#2045）。FORTH/Sigma 0.15.2、Linux x86_64。同一Sigmaバイナリで変更前4fc70f1と変更後のコアをそれぞれ固定し、各60フレーム・3回のUTIME中央値を比較した。起動・ROMロード・描画ウィンドウ・物理音声・ファイル出力は含めない。個別エージェントのmicrobenchと統合測定は分け、統合測定中は他の測定を走らせなかった。

## 変更

- #2041: RUN-FRAMEではフレームループを1回のCATCHで保護する。公開MACHINE-STEPは単独で保護し、転送中IO/PCM・命令後デバイス例外でもCPU-ACTIVEを解除する。
- #2042: CPU VRAM要求の初期遅延・HSYNC・次dot edge前などサービス不能な区間をまとめて進める。サービス候補edgeの仲裁とDMA最終edgeの排他は保持する。
- #2043: AUDIO-TICKで448未満のtickが次サンプルに達しない場合、除算を省略する。大きなtickは従来のサンプル単位処理へ渡し、大数の一括乗算はしない。
- #2044: DRAW-BGをタイル単位で処理し、RENDER-LINEの行base計算とpalette event有無の分岐をループ外へ移す。完全無表示かつevent無しの行を短絡する。

## 同一条件の結果

| ROM | 条件 | 前 秒 | 後 秒 |
| --- | --- | ---: | ---: |
| demo | full | 3.3446 | 3.0507 |
| demo | no-audio | 2.7098 | 2.4687 |
| demo | no-render | 2.4843 | 2.2953 |
| demo | cpu-devices | 1.9112 | 1.8027 |
| six-waves | full | 2.1796 | 1.9128 |
| six-waves | no-audio | 1.6480 | 1.3747 |
| six-waves | no-render | 1.8355 | 1.7500 |
| six-waves | cpu-devices | 1.3236 | 1.2526 |

通常デモのfullは17.94→19.67 fps（速度約1.096倍）、6音デモは27.53→31.37 fps（約1.139倍）。全8条件で変更前後のCPU終了状態と生成sample frame数が一致した。約60 fpsには達しておらず、描画・音声を両方省いた診断条件でも実時間速度を下回る。診断条件は通常実行の代替ではなく、描画を省くとcollision/overflowイベントも省かれるため、時間差は単純加算できない。

5フレームの演算数profileでは通常デモのRENDER-LINE SELFが13,882,150→10,521,188、DRAW-BGが10,428,056→7,026,198に減った。profileは初期化を含み、インライン化を無効にするため、wall timeとは区別する。

## 挙動の検証

`make test`の971,118 Forth checks、868 host audio checks、既存12,746 stereo frames、追加2,047 fragmented stereo framesと巨大tick 3条件、全ROM検証・94 integration checksが成功。既存画面とPCMハッシュは同一。CPU VRAMの旧1master進行との12,288状態比較を含む。

`python3 tests/render.py --baseline build/perf-before/source`では96ケースの1,879,648 bytes（画素・RGB・状態・VRAM読出しアドレス列）が完全一致した。標準実行は確認済みgolden SHAを使い、baselineは不要。これは現デジタルモデルの保存を検証するもので、実機精度の証明ではない。

## 再現

`python3 tools/benchmark.py --frames 60 --runs 3 --profile-frames 5 --output build/benchmark.json`。以前の測定器に欠けていたvram.fsの読込みを追加し、前後とも同じ修正版で測定した。固定ソース・全ソースSHA・生の実行時間・Sigma SHA・終了状態はbuild/perf-{before,after}/report.jsonとsource/に保存した。build/は追跡対象外。

ホスト出力経路の速度・PCM供給不足は[再生計測](playback-timing.md)で別途測定する。
