# 行cache producerとtimed描画の接続準備

#2127は対象frame/行/世代に一致する2bank cacheの選択を追加する段階。ST-ENABLEDは既定0で、自動DEVICE/bus clock接続は行わない。raw DRAW-LINEは従来経路を維持する。

ST-BEGIN(frame line bank)は採用A窓と設定snapshotを作り、明示ST-ADVANCE(ticks)でSFを進め、seal後にbankをreadyにする。timed描画では一致したready bankだけSC-DRAWを使う。無効・stale・変更・DMA重複時は従来sprite loopへ戻る。palette/白黒のcomposeは既存処理のまま。

取消しでは既発生read・openbus・直前所有を巻き戻さない。bank revisionを保存し、外部再capture後に古いREADYを使わない。RESETは既存SF/SC/SD chainを呼んでmanagerをclearし、ST enable設定を保持する。

30分超の残作業をCLIで#2245独立試験と#2246全回帰へ分割した。tests/sprite-timed.fsはstandalone/includeとも50checks成功。96描画fixtureの旧版との全1,879,648bytes・VRAM readtrace一致。全make testはForth2,436,750、host868、guard123、ROM9262、cache1416883、fetch1699、1681chunk case、PCM14793frames、106integration等が成功した。

後続#2128が全bus経路へ明示clockを接続し、#2129がbatch/WAIT期限を接続する。標準timed取得の採用は#2130統合判定後。実機比較は実施しない。
