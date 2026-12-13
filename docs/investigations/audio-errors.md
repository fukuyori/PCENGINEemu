# 音声 API の異常終了と再試行

2026-12-13、Linux / Sigma 0.15.2 / private Xvfb で確認した。所有していた PCM を実際の `PCM-CLOSE` で閉じ、その ID を PCE 側に残すと、旧 `HOST-CLOSE` は終端エラー `-521` でも ID を保持し、以後の `PCE-PLAY` が繰り返し `-4707` になる。`-521` の場合は保持を解除し、エラー自体は呼び出し元へ返すよう修正した。

加えて `PCM-CLOSE` の THROW を局所的に捕捉し、window を閉じた後で同じエラーを再送出する。`PCE-PLAY` の実行エラー優先順位と、その後の `CLOSE-WAVE` 呼び出しは維持する。busy / cancel / 不明なエラーでは ID を保持する。

## API 契約と修正範囲

参照した Sigma ソースはローカル checkout `d35b101c96d513b19a6fb4e5390d4216af8b8c9d`。実行バイナリは別途 SHA-256 を記録しており、ソース commit と同一ビルドとは断定しない。

- [PCM 公開プリミティブ](https://github.com/fukuyori/ForthSigma/blob/d35b101c96d513b19a6fb4e5390d4216af8b8c9d/src/core/words_pcm.zig): `owned()` が ID / State 所有権 / session を検証し、無効 ID の WRITE・WAIT・CLOSE は `-521`。停止中・closing 中の WRITE / WAIT は `-534`。すでに所有する PCM がある状態の OPEN は `0 -528`。
- [PCM-CLOSE のリファレンス](https://github.com/fukuyori/ForthSigma/blob/d35b101c96d513b19a6fb4e5390d4216af8b8c9d/docs/WORD_REFERENCE.md#L1034): 1000 ms の consumer acknowledgment 待ち。timeout `-528` と interruption `-516` は closing ID を保持して再試行する契約。
- [PCM streams](https://github.com/fukuyori/ForthSigma/blob/d35b101c96d513b19a6fb4e5390d4216af8b8c9d/docs/GRAPHICS_AND_SOUND.md#pcm-streams): 無効数値やメモリ、host / scope 復旧失敗では ior の返却だけでなく THROW があり得る。実装の `waitFor()` にも scope の begin / end や clock のエラー伝播がある。
- [native audio host](https://github.com/fukuyori/ForthSigma/blob/d35b101c96d513b19a6fb4e5390d4216af8b8c9d/src/host_audio.zig): 音声デバイスを開けなくても時間に従って無音消費する。この状態と、PCM API 自体の unavailable は同一ではない。

変更は `play.fs` の `HOST-CLOSE` と、その内部で PCM の返却 ior を THROW にそろえる `HOST-PCM-DISPOSE` のみ。`0` または `-521` で `AUDIO-HANDLE` を 0 にし、`-528` / `-516` / その他の非 0 は保持する。`-521` を成功として握りつぶすことはしない。未知のエラーから所有権の失効を推測しない。

## 再現手順

通常の `make test` に Xvfb や音声機器を必須にしていない。任意の integration test を次のように実行する。

```sh
sigma tests/host-audio.fs
python3 tests/audio-errors.py --output build/audio-errors-final
```

`xvfb-run`、Python 3、graphics / audio 有効の Sigma が必要。`--sigma /path/to/sigma` でバイナリを指定できる。Python は private display で再起動し、`tools/demo.py` から独自 ROM を生成する。第三者 ROM、ネットワーク、システム音声設定の変更は不要。

`build/audio-errors-final/` に ROM、Forth driver、実行ログ、WAV、`report.json` を保存する。失敗時は非 0 終了する。native PCM を開けず PCE が muted fallback に入った場合も合格にしない。

旧不具合は、現在の `play.fs` のコピーで「成功時だけ ID を消す」という旧判定のみを復元して再現する。コピーは build 内に置き、共有ソースは変更しない。

1. 実 `PCM-OPEN` で所有 ID を得る。
2. 同じ ID を `AUDIO-HANDLE` に残したまま、実 `PCM-CLOSE` を成功させる。
3. `HOST-CLOSE` は実 API の `-521` を返し、旧判定では ID が残る。
4. `PCE-PLAY` を連続 2 回呼び、どちらも `-4707` になることを確認する。
5. 明示的にローカル保持を消すと再び実 `PCM-OPEN` が成功する。

これは失効した ID の注入であり、物理機器の抜き差しを再現したものではない。

## 実測と mock の区別

| 条件 | 使用経路 | 結果 |
| --- | --- | --- |
| 正常 OPEN / 64 frames WRITE / 空き WAIT / CLOSE | 実 native PCM | 成功 |
| 所有中の二重 OPEN | 実 native PCM | handle 0 / ior `-528` |
| STOP 後の WRITE / WAIT | 実 native PCM | 返却値 0 / ior `-534` |
| CLOSE 済 ID の WRITE / WAIT / CLOSE | 実 native PCM | `-521` |
| stale ID を持つ `HOST-CLOSE` と再度の close | 実 native PCM | 初回 `-521`、保持解除、再度は 0 |
| SEND-SOUND 中の WRITE エラー | defer wrapper が実 CLOSE し、実 WRITE に stale ID を渡す | 実 `-521`、WAV / window / 保持を解放 |
| SEND-SOUND 中の WAIT エラー | WRITE は 0 frame の mock、WAIT wrapper は実 CLOSE 後に実 WAIT | 実 `-521`、同じ後始末を確認 |
| 実行と close の異なるエラー | WRITE wrapper は実 CLOSE 後に mock `-4711`、cleanup の実 CLOSE は `-521` | 実行側 `-4711` が優先、WAV / window を解放 |
| close の未知 ior | 実 CLOSE 後に mock `-4712` を返す | window / WAV は解放、ID は保持。続く実 `-521` で保持解除 |
| close が THROW | 実 CLOSE 後に mock `-265 THROW` | 同じ THROW を返し、window / WAV は解放。続く実 `-521` で保持解除 |
| close の timeout / cancel | unit mock の `-528` / `-516` | ID を保持し、次の成功時に解除 |
| close のその他の非 0 | unit mock の `-534` / THROW `-265` | ID を保持 |

native host integration は **88 checks / 0 failures**、通常の `host-audio.fs` は **868 checks / 0 failures**。前表の wrapper / mock も integration のチェック数に含む。integration は Forth stack depth 0、`AUDIO-HANDLE` / `WAV-FD` / `OPENED` / `WINDOW-OPEN?` と、同一プロセスでの正常 `PCE-PLAY` 再起動 2 回を確認した。

WAV 7 個はいずれも 3240 bytes（44 bytes ヘッダー + 799 stereo frames）。Python 側で RIFF size と data size が実際のファイル長に一致し、data が非空であることを検査する。WRITE / WAIT が失敗する前に WAV へ記録した分も、後処理でヘッダーが確定する。

最終実行時の識別情報:

- `play.fs` SHA-256: `d4f91fc6642080c435d2a14d89726567157e84e8f50b08251ac8967211c0b8b4`
- Sigma binary SHA-256: `7c60d811d1fb7eb5de04801ec93ebe2c81f2eb3b4f7f07d66eb97b43a75c59ad`
- 実 API 呼び出し後の `AUDIO?`: `-1`。host は音声デバイスを利用可能と報告した。聴感上の発音は判定していない。

## 未確認の障害

物理機器の unplug / replug、consumer の実停止による close timeout、実 Ctrl+C による close cancellation、host thread / scope restoration の実障害は誘発していない。後者は mock と契約に基づいて後始末を検証した。

今回の環境では正常な PCM OPEN と所有中の busy は確認したが、実 host-unavailable の OPEN 失敗は確認していない。Sigma はデバイス未接続でも無音消費へ移る設計であり、システム音声設定を変えて失敗を作ることはしていない。物理的な音声障害全般への互換性合格を意味しない。
