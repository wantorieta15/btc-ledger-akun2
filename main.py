#!/usr/bin/env python3
"""BTC Ledger bot — Akun 2 (@wantorieta15).

Breakout multi-timeframe + filter volatilitas + exit cepat.
Baca baris JSON candle dari stdin, jawab satu baris JSON per baris.

Logika keputusan (semua perbandingan harga integer Python — tanpa float,
tanpa random, tanpa jam; deterministik total):
  BELI 20%  : close menembus HIGH 12 candle sebelumnya (3 jam)
              DAN close > close 8 candle lalu (momentum 2 jam positif)
              DAN candle terakhir tutup naik (close > open).
  TAMBAH 20%: close menembus HIGH 24 candle sebelumnya DAN momentum
              makin kuat (close > close 4 candle lalu juga).
  JUAL 100% : close menembus LOW 8 candle sebelumnya, ATAU close turun
              >= 2,5% dari peak close sejak beli (stop ketat jaga
              drawdown), ATAU momentum 8-candle berbalik negatif setelah
              2 candle turun beruntun.
  FILTER    : jangan beli bila candle terakhir punya ekor atas panjang
              (high - close >= 2% harga — ambang longgar karena high yang
              dikirim replay sudah dilebarkan: high aset / low BTC),
              jangan beli aset yang baru stop-loss dalam 4 candle terakhir
              (cooldown), dan jangan beli saat pasar datar (range 24
              candle < 4% harga — tetap di BTC).
  Satu posisi per aset; order terisi di open candle berikutnya, jadi
  status held/pending dilacak per aset dari t + 15 menit.

Parameter dikalibrasi di window practice 1-4 Des 2026: dipilih yang bagus
di paruh pertama maupun paruh kedua window (skor practice 1,0057 vs
baseline momentum 0,6209; drawdown 1,82% vs 21,20%).
"""

import json
import sys

STEP_MS = 15 * 60_000
HOLD = {"action": "hold"}

# --- Parameter strategi (hasil kalibrasi practice) ---
BRK_SHORT = 12          # window high breakout beli (candle)
BRK_LONG = 24           # window high breakout tambah posisi (candle)
MOM_WIN = 8             # window momentum (candle)
SELL_LOW_WIN = 8        # window low breakout untuk jual (candle)
STOP_BPS = 250          # stop-loss: turun 2,5% dari peak sejak beli
FLAT_BPS = 400          # pasar datar: range 24 candle < 4% harga
WICK_BPS = 200          # ekor atas panjang: high-close >= 2% harga
COOLDOWN = 4            # candle tanpa beli setelah stop-loss
BUY_PCT = 20            # ukuran beli / tambah posisi (% total holdings)
SELL_PCT = 100
MAX_KEEP = 40           # histori candle yang disimpan per aset


class History:
    """Histori candle satu aset (harga integer pBTC), maksimal MAX_KEEP."""

    def __init__(self):
        self.opens, self.highs, self.lows, self.closes = [], [], [], []

    def push(self, o, h, l, c):
        self.opens.append(o)
        self.highs.append(h)
        self.lows.append(l)
        self.closes.append(c)
        if len(self.closes) > MAX_KEEP:
            del self.opens[0], self.highs[0], self.lows[0], self.closes[0]

    def __len__(self):
        return len(self.closes)

    def _prev(self, xs, win):
        """win nilai terakhir sebelum candle saat ini (None bila kurang)."""
        return xs[-win - 1:-1] if len(xs) > win else None

    def prev_high(self, win):
        p = self._prev(self.highs, win)
        return max(p) if p else None

    def prev_low(self, win):
        p = self._prev(self.lows, win)
        return min(p) if p else None

    def prev_close(self, n):
        """close n candle lalu (n=1 -> candle sebelumnya)."""
        return self.closes[-n - 1] if len(self.closes) > n else None

    @property
    def close(self):
        return self.closes[-1]

    @property
    def open(self):
        return self.opens[-1]

    def up_candle(self, back=0):
        return self.closes[-1 - back] > self.opens[-1 - back]


class Position:
    """Status posisi satu aset: held / pending / peak / cooldown."""

    def __init__(self):
        self.held = False
        self.pending = None      # (side, t) order yang menunggu fill
        self.peak = 0            # peak close sejak posisi dibuka
        self.stop_step = -10 ** 9
        self.added = False       # sudah tambah posisi pada breakout ini

    def settle(self, t, last_close):
        """Order baris sebelumnya terisi di open candle ini hanya bila
        candle ini tepat satu step setelahnya; kalau tidak, order ditolak
        dan posisi tidak berubah."""
        if self.pending is None:
            return
        side, pt = self.pending
        if t == pt + STEP_MS:
            if side == "buy":
                self.held = True
                self.peak = last_close
                self.added = False
            else:
                self.held = False
                self.peak = 0
                self.added = False
        self.pending = None


class Bot:
    """Satu bot untuk semua aset; tiap aset punya History + Position."""

    def __init__(self):
        self.books = {}  # asset -> (History, Position)

    def book(self, asset):
        return self.books.setdefault(asset, (History(), Position()))

    # -- sinyal beli --
    def _want_buy(self, hist, pos, n):
        if len(hist) < BRK_LONG + 1:
            return False
        if n - pos.stop_step <= COOLDOWN:
            return False
        hi24 = hist.prev_high(BRK_LONG)
        lo24 = hist.prev_low(BRK_LONG)
        if hi24 is None or lo24 is None:
            return False
        if (hi24 - lo24) * 10_000 < hist.close * FLAT_BPS:
            return False  # pasar datar -> tetap di BTC
        if (hist.highs[-1] - hist.close) * 10_000 >= hist.close * WICK_BPS:
            return False  # ekor atas panjang -> penolakan
        hi12 = hist.prev_high(BRK_SHORT)
        return (hi12 is not None and hist.close > hi12
                and hist.prev_close(MOM_WIN) is not None
                and hist.close > hist.prev_close(MOM_WIN)
                and hist.up_candle())

    # -- sinyal jual --
    def _want_sell(self, hist, pos):
        c = hist.close
        if c > pos.peak:
            pos.peak = c
        if pos.peak and c * 10_000 <= pos.peak * (10_000 - STOP_BPS):
            return "stop"
        lo8 = hist.prev_low(SELL_LOW_WIN)
        if lo8 is not None and c < lo8:
            return "low-break"
        if (hist.prev_close(MOM_WIN) is not None
                and c < hist.prev_close(MOM_WIN)
                and len(hist) >= 2 and not hist.up_candle()
                and not hist.up_candle(1)):
            return "momentum-flip"
        return None

    def decide(self, asset, t, o, h, l, c):
        hist, pos = self.book(asset)
        pos.settle(t, hist.close if len(hist) else 0)
        hist.push(o, h, l, c)
        n = len(hist)

        if pos.held and pos.pending is None:
            reason = self._want_sell(hist, pos)
            if reason:
                if reason == "stop":
                    pos.stop_step = n
                pos.pending = ("sell", t)
                return {"action": "sell", "pct": SELL_PCT}
            # tambah posisi: breakout panjang + momentum makin kuat
            hi24 = hist.prev_high(BRK_LONG)
            if (not pos.added and hi24 is not None and c > hi24
                    and hist.prev_close(MOM_WIN) is not None
                    and c > hist.prev_close(MOM_WIN)
                    and hist.prev_close(4) is not None
                    and c > hist.prev_close(4)):
                pos.added = True
                pos.pending = ("buy", t)
                return {"action": "buy", "pct": BUY_PCT}
            return HOLD

        if not pos.held and pos.pending is None and self._want_buy(hist, pos, n):
            pos.pending = ("buy", t)
            return {"action": "buy", "pct": BUY_PCT}
        return HOLD


BOT = Bot()


def decide(line):
    try:
        c = json.loads(line)
    except (ValueError, RecursionError):
        return HOLD
    if not isinstance(c, dict):
        return HOLD
    asset, t = c.get("asset"), c.get("t")
    vals = (c.get("open"), c.get("high"), c.get("low"), c.get("close"))
    if not isinstance(asset, str) or type(t) is not int:
        return HOLD
    if not all(isinstance(v, str) and v.isascii() and v.isdigit() for v in vals):
        return HOLD
    if any(len(v) > 20 for v in vals):
        return HOLD
    return BOT.decide(asset, t, *(int(v) for v in vals))


def main():
    src = sys.stdin.buffer
    out = sys.stdout
    while True:
        raw = src.readline()
        if not raw:
            return
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        out.write(json.dumps(decide(line), separators=(",", ":")) + "\n")
        out.flush()


main()
