"""peek-check: does a trading strategy use information it couldn't have had?

A strategy is any function that takes a table of bars and returns, for each bar, the position
held *during* that bar. That position has to be decided before the bar starts. So one rule
covers every kind of peeking:

    Change bar t and everything after it. The position during bar t must stay the same.
"""
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

__all__ = ["check", "Report", "Peek", "random_bars"]


@dataclass
class Peek:
    bar: int           # the position during this bar changed
    ahead: int         # 0: used this bar's own data; 1: used the next bar; and so on
    columns: list[str]  # inputs that matter on their own; empty if only a combination does
    before: float
    after: float


@dataclass
class Report:
    peeks: list[Peek] = field(default_factory=list)
    bars_tested: int = 0
    found: int = 0     # tested bars where the position moved; `peeks` details a sample of them
    error: str | None = None
    unstable: bool = False

    @property
    def clean(self):
        return not self.peeks and not self.error and not self.unstable

    def __str__(self):
        if self.error:
            return f"Could not check: {self.error}"
        if self.unstable:
            return "Could not check: the strategy gives different answers on the same data. Fix its random seed first."
        if not self.peeks:
            return f"No peeking found at {self.bars_tested} tested bars."
        far = max(p.ahead for p in self.peeks)
        cols = sorted({c for p in self.peeks for c in p.columns})
        when = {0: "the same bar it trades", 1: "1 bar in the future"}.get(far, f"at least {far} bars in the future")
        p = self.peeks[0]
        return (f"PEEKING: uses {', '.join(cols) or 'a combination of inputs'} from {when}. "
                f"Example: at bar {p.bar} the position goes from {p.before:g} to {p.after:g} when only later data changes. "
                f"Found at {self.found} of {self.bars_tested} tested bars.")


def random_bars(n=400, seed=0, volatility=0.01):
    """Prices nobody can predict. Any steady profit on these comes from a bug or luck."""
    r = np.random.default_rng(seed)
    close = 100 * np.exp(np.cumsum(r.normal(0, volatility, n)))
    open_ = np.r_[100.0, close[:-1]] * np.exp(r.normal(0, volatility / 5, n))
    spread = np.abs(r.normal(0, volatility / 2, (2, n)))
    return pd.DataFrame({
        "open": open_, "high": np.maximum(open_, close) * np.exp(spread[0]),
        "low": np.minimum(open_, close) * np.exp(-spread[1]), "close": close,
        "volume": np.round(np.exp(r.normal(10, 0.5, n))),
    }, index=pd.date_range("2020-01-01", periods=n, freq="B"))


def _positions(strategy, bars):
    out = strategy(bars.copy())
    out = np.asarray(out, dtype=float).reshape(-1)
    if len(out) != len(bars):
        raise ValueError(f"expected {len(bars)} positions, got {len(out)}")
    return out


def _scramble(bars, start, columns, r):
    """Replaces the given columns from row `start` on with a different, still valid, future."""
    out = bars.copy()
    n = len(bars) - start
    if n <= 0:
        return out
    # Small and large jumps, up and down, so both fine and coarse thresholds get crossed.
    jump = lambda: r.choice([-1, 1]) * np.exp(r.uniform(np.log(0.02), np.log(1.5)))
    path = np.exp(jump() + np.cumsum(r.normal(0, 0.03, n)))
    for c in columns:
        if pd.api.types.is_numeric_dtype(out[c]):
            # Each column also moves on its own; otherwise "close above open" would never change.
            own = np.exp(r.normal(0, 0.02, n)) if len(columns) > 1 else 1.0
            out[c] = out[c].astype(float)
            out.iloc[start:, out.columns.get_loc(c)] = bars[c].to_numpy(float)[start:] * path * own
    prices = [c for c in ("open", "high", "low", "close") if c in columns]
    if len(prices) == 4:
        late = out.index[start:]
        body = out.loc[late, ["open", "close"]]
        out.loc[late, "high"] = np.maximum(out.loc[late, "high"], body.max(axis=1))
        out.loc[late, "low"] = np.minimum(out.loc[late, "low"], body.min(axis=1))
    return out


def _differs(a, b):
    return not (np.isnan(a) and np.isnan(b)) and not np.isclose(a, b, rtol=1e-9, atol=1e-9, equal_nan=True)


def check(strategy, bars, tests=40, tries=3, warmup=None, seed=0, furthest=64, detail=12):
    """Runs the strategy on many altered futures and reports every position that moved.

    Every tested bar gets the yes-or-no check. How far ahead, and through which column, is then
    measured on up to `detail` of the bars that moved, spread across the history."""
    r = np.random.default_rng(seed)
    n = len(bars)
    try:
        base = _positions(strategy, bars)
        if any(_differs(a, b) for a, b in zip(base, _positions(strategy, bars))):
            return Report(unstable=True)
    except Exception as e:  # noqa: BLE001 - the strategy is arbitrary user code
        return Report(error=f"{type(e).__name__}: {e}")
    first = n // 4 if warmup is None else warmup
    # Bars where the strategy trades are the likeliest to give a peek away, so test those first.
    turns = np.flatnonzero(np.diff(np.nan_to_num(base)) != 0) + 1
    turns = turns[turns >= first]
    some = r.choice(turns, min(len(turns), tests // 2), replace=False) if len(turns) else np.array([], int)
    rest = r.choice(np.arange(first, n - 1), min(tests - len(some), n - 1 - first), replace=False)
    report = Report()
    columns = list(bars.columns)

    def moved(t, start, cols, rounds=tries):
        for _ in range(rounds):
            try:
                new = _positions(strategy, _scramble(bars, start, cols, r))
            except Exception:  # noqa: BLE001 - a crash on a different future is not a peek
                continue
            if _differs(base[t], new[t]):
                return new[t]
        return None

    found = []
    for t in np.unique(np.r_[some, rest]).astype(int):
        report.bars_tested += 1
        after = moved(t, t, columns)
        if after is not None:
            found.append((t, after))
    report.found = len(found)
    if len(found) > detail:
        found = [found[i] for i in np.linspace(0, len(found) - 1, detail).astype(int)]
    for t, after in found:
        ahead, step = 0, 1
        while step <= furthest and t + step < n and moved(t, t + step, columns, tries * 2) is not None:
            ahead, step = step, step * 2
        low, high = ahead, min(step, n - t)
        while high - low > 1:
            mid = (low + high) // 2
            if moved(t, t + mid, columns, tries * 2) is not None:
                low = mid
            else:
                high = mid
        guilty = [c for c in columns if moved(t, t, [c], tries * 2) is not None]
        report.peeks.append(Peek(int(t), int(low), guilty, float(base[t]), float(after)))
    return report
