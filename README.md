# peek-check

Is this backtest using tomorrow's prices? Rewrite the future many times. If today's position changes, the
strategy was peeking.

**[Try it in the browser](https://as567-code.github.io/peek-check/)**, on random prices, with code you can edit.

```python
from peekcheck import check, random_bars

def strategy(bars):                       # bars: open, high, low, close, volume
    trend = bars.close.rolling(20, center=True).mean()
    return (bars.close < trend).shift(1)  # position held during each bar

print(check(strategy, random_bars()))
# PEEKING: uses close from at least 8 bars in the future. ...
```

One rule covers every kind of peeking: change a bar and everything after it, and the position during that bar must
stay the same. When it changes, peek-check measures how far ahead the strategy sees and through which column.

## What it found

I ran it on every indicator that works with default settings in two public libraries.

| Library | Indicators checked | Use future prices by default |
|---|---|---|
| pandas-ta-classic 0.9.0 | 211 | 3 (`dpo`, `ichimoku`, `tos_stdevall`) |
| ta 0.11.0 | 86 | 0 |

The library's own documentation describes all three as using later prices, so this isn't a bug report. It is easy to
miss, though. A "buy the dip" rule on the default `dpo` returned a median of 50.6% a year on 200 random markets and made
money in all of them. With `centered=False`, the same rule returned 1.1% and made money in 110.

It also finds all 16 leaky strategies in the test set, measures how far ahead each one looks, and passes all
16 clean ones. I wrote those strategies along with the tool, so the library check is the more independent test.

## What it can't do

- It samples bars, so a leak that almost never triggers can be missed. "No peeking found" isn't proof.
- It can't see problems in the data itself, such as a stock list without the companies that failed.
- It says nothing about whether an honest strategy is any good. Nothing here is investment advice.

[freqtrade](https://www.freqtrade.io/en/stable/lookahead-analysis/) has a similar check for its own strategies. This
one works on any function that turns bars into positions.

## Rerun it

Needs [uv](https://docs.astral.sh/uv/), and Node 22 or later for the browser version.

```bash
uv run pytest
```

```bash
node --test test-js/*.mjs
```

```bash
uv run --with ta==0.11.0 --with pandas-ta-classic==0.9.0 scripts/audit.py
```

```bash
uv run --with pandas-ta-classic==0.9.0 scripts/fake_profit.py
```

Built with Claude Code. Independent project, not affiliated with any company or library. MIT license.
