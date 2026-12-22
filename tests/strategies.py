"""Strategies with known answers. Each returns the position held during each bar.
LEAKY holds (function, bars ahead it peeks, or None when it uses the whole history)."""
import numpy as np
import pandas as pd

ma = lambda s, n: s.rolling(n).mean()
sign = lambda s: np.sign(s).fillna(0)

def rsi(c, n=14):
    d = c.diff()
    up, down = d.clip(lower=0).rolling(n).mean(), (-d.clip(upper=0)).rolling(n).mean()
    return 100 - 100 / (1 + up / down)

def macd(c):
    m = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    return m - m.ewm(span=9, adjust=False).mean()

def breakout_state(b, lag):
    hi, lo, pos, out = b.high.rolling(20).max().shift(lag), b.low.rolling(10).min().shift(lag), 0, []
    ref = b.close.shift(lag - 1)
    for p, h, l in zip(ref, hi, lo):
        pos = 1 if p > h else 0 if p < l else pos
        out.append(pos)
    return pd.Series(out, b.index)

CLEAN = {
    "moving average cross": lambda b: sign(ma(b.close, 10) - ma(b.close, 30)).shift(1),
    "momentum": lambda b: sign(b.close.pct_change(20)).shift(1),
    "rsi reversal": lambda b: ((rsi(b.close) < 30) * 1.0 - (rsi(b.close) > 70)).shift(1),
    "macd": lambda b: sign(macd(b.close)).shift(1),
    "expanding z-score": lambda b: -sign((b.close - b.close.expanding().mean()) / b.close.expanding().std()).shift(1),
    "rolling z-score": lambda b: -sign((b.close - ma(b.close, 20)) / b.close.rolling(20).std()).shift(1),
    "bollinger": lambda b: ((b.close < ma(b.close, 20) - 2 * b.close.rolling(20).std()) * 1.0).shift(1),
    "volume filter": lambda b: (sign(b.close.diff(5)) * (b.volume > ma(b.volume, 20))).shift(1),
    "gap at the open, traded next bar": lambda b: sign(b.open / b.close.shift(1) - 1).shift(1),
    "breakout with memory": lambda b: breakout_state(b, 2).fillna(0),
    "weekly trend, last finished week": lambda b: sign(b.close.resample("W-FRI").last().pct_change()).shift(1).reindex(b.index, method="ffill").shift(1),
    "ewm volatility target": lambda b: (0.01 / b.close.pct_change().ewm(span=20, adjust=False).std()).clip(upper=2).shift(1),
    "buy and hold": lambda b: pd.Series(1.0, b.index),
    "month start": lambda b: pd.Series((b.index.day <= 5) * 1.0, b.index),
    "percentile of the past": lambda b: (b.close.rolling(60).rank(pct=True) > 0.8).shift(1) * 1.0,
    "two bars late": lambda b: sign(b.close.diff()).shift(2),
}

LEAKY = {
    "trades the bar it just measured": (lambda b: sign(ma(b.close, 10) - ma(b.close, 30)), 0),
    "same-bar rsi": (lambda b: (rsi(b.close) < 30) * 1.0, 0),
    "knows today's direction": (lambda b: sign(b.close - b.open), 0),
    "buys the low of the bar": (lambda b: (b.low < b.close.shift(1) * 0.99) * 1.0, 0),
    "shift in the wrong direction": (lambda b: sign(b.close.diff()).shift(-1), 1),
    "label used as a signal": (lambda b: sign(b.close.shift(-5) / b.close - 1), 5),
    "centered average": (lambda b: sign(b.close - b.close.rolling(11, center=True).mean()).shift(1), 4),
    "z-score over all history": (lambda b: -sign((b.close - b.close.mean()) / b.close.std()).shift(1), None),
    "min-max scaling over all history": (lambda b: (((b.close - b.close.min()) / (b.close.max() - b.close.min())) < 0.3).shift(1) * 1.0, None),
    "median split over all history": (lambda b: (b.volume > b.volume.median()).shift(1) * 1.0, None),
    "filled backwards": (lambda b: sign(b.close.diff().where(b.index.day_of_week == 4).bfill()), 4),
    "weekly bar before the week ends": (lambda b: sign(b.close.resample("W-FRI").last().pct_change()).reindex(b.index, method="bfill"), 4),
    "best parameter from all history": (lambda b: max((sign(b.close.pct_change(n)).shift(1) for n in (5, 10, 20, 40)), key=lambda p: (p * b.close.pct_change()).sum()), None),
    "swing low known too early": (lambda b: (b.low == b.low.rolling(7, center=True).min()).shift(1) * 1.0, 2),
    "one rare leak": (lambda b: sign(b.close.diff(10)).shift(1).where(b.volume.shift(1) < b.volume.shift(1).rolling(100).quantile(0.97), sign(b.close.diff().shift(-1))), 1),
    "breakout on the same bar": (lambda b: breakout_state(b, 1), 0),
}
