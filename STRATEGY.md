# Strategi — BTC Ledger Akun 2 (@wantorieta15)

Bot trading paper BTC untuk bounty **BTC Ledger: Trade 14 Assets, Keep the Most BTC**
(`u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4`).

## Ide dasar

Breakout multi-timeframe dengan filter volatilitas dan exit cepat. Bot membeli
saat harga menembus level tertinggi beberapa jam terakhir dengan momentum yang
mendukung, dan keluar cepat begitu tren berbalik atau stop-loss tersentuh —
tujuannya bukan mengejar puncak, melainkan menjaga drawdown tetap kecil karena
skor = BTC akhir × (1 − drawdown terburuk).

## Cara bot memutuskan

Bot menyimpan histori close (integer pBTC) per aset (ETH, SOL, RAY) dan
mengevaluasi setiap candle 15 menit:

**Beli 20% dari total holdings, bila semua terpenuhi:**
- close menembus HIGH dari 12 candle terakhir (3 jam);
- close > close 8 candle lalu (momentum 2 jam positif);
- candle terakhir tutup naik (close > open).

**Tambah posisi 20% lagi, bila sedang memegang dan:**
- close menembus HIGH dari 24 candle terakhir, dan momentum makin kuat
  (close > close 4 candle lalu juga). Sekali per breakout.

**Jual 100%, bila salah satu terjadi:**
- close menembus LOW dari 8 candle terakhir;
- close turun ≥ 2,5% dari peak close sejak posisi dibuka (stop ketat untuk
  menjaga drawdown);
- momentum 8-candle berbalik negatif setelah 2 candle turun beruntun.

**Filter — jangan beli bila:**
- candle terakhir punya ekor atas panjang (high − close ≥ 2% harga:
  ambang longgar karena high yang dikirim replay sudah dilebarkan —
  high aset dibagi low BTC — jadi ekor tampak lebih besar dari aslinya);
- aset baru saja kena stop-loss dalam 4 candle terakhir (cooldown);
- pasar datar: range high−low 24 candle < 4% harga (tetap di BTC).

## Manajemen posisi

- Satu posisi per aset; tidak ada dobel-beli pada aset yang sudah dipegang.
- Order terisi di open candle berikutnya, jadi bot melacak status
  held/pending per aset dari `t + 15 menit`. Order yang tidak terisi
  (tidak ada candle berikutnya) dianggap ditolak dan posisi tidak berubah.
- Semua perbandingan harga memakai integer Python (tanpa float, tanpa
  random, tanpa jam) — bot deterministik total.

## Parameter

| Parameter | Nilai |
|---|---|
| Window breakout beli | 12 candle |
| Window breakout tambah | 24 candle |
| Window momentum | 8 candle |
| Window low breakout jual | 8 candle |
| Stop-loss dari peak | 2,5% |
| Ambang pasar datar | range 24 candle < 4% |
| Ambang ekor atas panjang | high − close ≥ 2% |
| Cooldown setelah stop-loss | 4 candle |
| Ukuran beli / tambah | 20% total holdings |
| Ukuran jual | 100% |

Parameter dikalibrasi di window practice (1–4 Des 2026) dan dipilih yang
bagus di paruh pertama maupun paruh kedua window, bukan yang overfit ke
satu paruh saja.

## Hasil practice (sim replay lokal, aturan RULES)

| Bot | Skor | BTC akhir | Drawdown | Trade terisi |
|---|---|---|---|---|
| Akun 2 (bot ini) | **1,0057** | 1,0243 | 1,82% | 13 |
| Baseline momentum (kit) | 0,6209 | 0,7880 | 21,20% | 440 |

Paruh pertama window: 0,9925; paruh kedua: 1,0095 — parameter stabil di
kedua paruh. Ambang datar 5% ke atas malah menurunkan skor paruh kedua,
jadi 4% dipakai.
