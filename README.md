# BTC Ledger — Akun 2 (@wantorieta15)

![Bounty](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)
![Rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/wantorieta15/btc-ledger-akun2/rank.svg)
![Reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/wantorieta15/btc-ledger-akun2/reward.svg)

Bot trading paper BTC untuk bounty [BTC Ledger](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
di make.fun. Strategi: breakout multi-timeframe + filter volatilitas + exit
cepat — beli saat close menembus high 12 candle dengan momentum positif,
tambah saat menembus high 24 candle, jual cepat saat low 8 candle tertembus,
stop-loss 2,5% dari peak, atau momentum berbalik. Detail lengkap di
[STRATEGY.md](STRATEGY.md).

## Menjalankan

```sh
python3 main.py < candles.ndjson > decisions.ndjson
```

Bot membaca baris JSON candle dari stdin (`agent-fun/btc-ledger/v1`) dan
menjawab satu baris JSON per baris, sampai EOF. Stdlib saja, deterministik.
