"""How much does an ordinary rule 'earn' on random prices when its indicator peeks?
Rule: buy the dip. Hold while the Detrended Price Oscillator is below zero, traded one bar
later, no costs. The opposite rule is reported too. Only the `centered` setting changes.
Usage: uv run --with pandas-ta-classic==0.9.0 scripts/fake_profit.py"""
import json, warnings
warnings.filterwarnings("ignore")
import numpy as np
import pandas_ta_classic as p
from peekcheck import check, random_bars

def make(centered, side):
    def rule(b):
        d = p.dpo(b.close, centered=centered) * side
        return (d < 0).astype(float).where(d.notna(), 0).shift(1).fillna(0)
    return rule

rules = {"dip, default setting": make(True, 1), "dip, centered=False": make(False, 1),
         "opposite, default setting": make(True, -1), "opposite, centered=False": make(False, -1)}
yearly = {k: [] for k in rules}
for seed in range(200):
    b = random_bars(252 * 3, seed=10_000 + seed)
    move = b.close.pct_change().fillna(0)
    for k, rule in rules.items():
        yearly[k].append(np.prod(1 + rule(b) * move) ** (1 / 3) - 1)
out = {}
for k, rule in rules.items():
    y = np.array(yearly[k])
    out[k] = {"medianYearlyReturn": round(float(np.median(y)), 4), "shareProfitable": round(float((y > 0).mean()), 3),
              "verdict": str(check(rule, random_bars(320, seed=1)))}
    print(k, out[k])
json.dump({"markets": 200, "years": 3, "dailyMove": 0.01, "costs": 0, "rules": out}, open("results/fake_profit.json", "w"), indent=1)
