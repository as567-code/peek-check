import numpy as np
import pandas as pd
import pytest
from peekcheck import check, random_bars
from strategies import CLEAN, LEAKY

BARS = random_bars(320, seed=1)

@pytest.mark.parametrize("name", CLEAN)
def test_clean_strategies_pass(name):
    r = check(CLEAN[name], BARS)
    assert r.clean, f"{name}: {r}"

@pytest.mark.parametrize("name", LEAKY)
def test_peeking_is_found_and_measured(name):
    f, ahead = LEAKY[name]
    r = check(f, BARS, tests=60)
    assert r.peeks, f"{name}: {r}"
    seen = max(p.ahead for p in r.peeks)
    assert seen > 20 if ahead is None else seen == ahead, f"{name}: said {seen}, truth {ahead}"

def test_names_the_guilty_column():
    r = check(lambda b: np.sign(b.volume.diff()).fillna(0), BARS)
    assert {c for p in r.peeks for c in p.columns} == {"volume"}

def test_errors_and_randomness_are_not_called_clean():
    assert "ZeroDivisionError" in str(check(lambda b: 1 / 0, BARS))
    assert not check(lambda b: b.close[:5], BARS).clean
    noisy = np.random.default_rng()
    r = check(lambda b: pd.Series(noisy.normal(size=len(b))), BARS)
    assert r.unstable and not r.clean

def test_strategy_cannot_damage_the_input():
    before = BARS.copy()
    def rude(b):
        b["close"] = 0
        return b.close * 0
    check(rude, BARS)
    pd.testing.assert_frame_equal(BARS, before)

def test_readme_example_and_numbers():
    import json, re
    from pathlib import Path
    readme = Path("README.md").read_text()
    space = {}
    code = re.search(r"```python\n(.*?)```", readme, re.S).group(1).replace("print(", "result = str(")
    exec(code, space)
    assert space["result"].startswith("PEEKING: uses close from at least 8 bars in the future."), space["result"]
    site = json.loads(Path("docs/results.json").read_text())
    for lib in site["libraries"]:
        assert f"| {lib['name']} {lib['version']} | {lib['checked']} | {len(lib['peeking'])}" in readme
    dip = site["profit"]["rules"]["dip, default setting"]
    fair = site["profit"]["rules"]["dip, centered=False"]
    assert f"{100 * dip['medianYearlyReturn']:.1f}%" in readme and dip["shareProfitable"] == 1.0
    assert f"{100 * fair['medianYearlyReturn']:.1f}%" in readme and f"money in {round(200 * fair['shareProfitable'])}." in readme
    assert (len(CLEAN), len(LEAKY)) == (16, 16)
