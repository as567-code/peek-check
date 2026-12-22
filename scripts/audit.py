"""Checks every indicator in two public libraries for peeking.
Each output is delayed by one bar, as a careful trader would. If it still moves when only later
data changes, the indicator used the future.
Usage: uv run --with ta==0.11.0 --with pandas-ta-classic==0.9.0 scripts/audit.py"""
import inspect, json, sys, time, warnings
from concurrent.futures import ProcessPoolExecutor
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd
from peekcheck import check, random_bars

BARS = random_bars(260, seed=3)

def outputs_ta():
    import ta
    def everything(b):
        return ta.add_all_ta_features(b.copy(), "open", "high", "low", "close", "volume", fillna=False)
    names = [c for c in everything(BARS).columns if c not in BARS.columns]
    return [("ta", n) for n in names]

def outputs_classic():
    import pandas_ta_classic as p
    return [("pandas-ta-classic", n) for n in sorted({x for v in p.Category.values() for x in v})]

def call_classic(name, b):
    import pandas_ta_classic as p
    f = getattr(p, name)
    args = {k: b[k] for k in inspect.signature(f).parameters if k in b.columns}
    if "open_" in inspect.signature(f).parameters:
        args["open_"] = b["open"]
    return f(**args)

def one(job):
    lib, name = job
    rows = []
    try:
        if lib == "ta":
            import ta
            get = lambda b: ta.add_all_ta_features(b.copy(), "open", "high", "low", "close", "volume", fillna=False)[[name]]
        else:
            def get(b):
                out = call_classic(name, b)
                if isinstance(out, tuple):
                    out = out[0]  # some return a second table of projected future values
                if out is None:
                    raise ValueError("no output with default settings")
                return out.to_frame() if isinstance(out, pd.Series) else out
        cols = [c for c in get(BARS).columns if c not in BARS.columns]
        for c in cols:
            r = check(lambda b: get(b)[c].astype(float).shift(1), BARS, tests=12, tries=2, detail=3, warmup=150)
            rows.append({"library": lib, "indicator": name, "output": str(c), "tested": r.bars_tested, "found": r.found,
                         "ahead": max((p.ahead for p in r.peeks), default=None), "error": r.error or ("unstable" if r.unstable else None)})
    except Exception as e:  # noqa: BLE001
        rows.append({"library": lib, "indicator": name, "output": None, "tested": 0, "found": 0, "ahead": None, "error": f"{type(e).__name__}: {e}"[:160]})
    return rows

if __name__ == "__main__":
    t = time.time()
    jobs = outputs_classic() + ([] if "--fast" in sys.argv else outputs_ta())
    with ProcessPoolExecutor(3) as pool:
        rows = [r for part in pool.map(one, jobs, chunksize=4) for r in part]
    json.dump(rows, open("results/audit.json", "w"), indent=1)
    for lib in sorted({r["library"] for r in rows}):
        mine = [r for r in rows if r["library"] == lib]
        ok = [r for r in mine if not r["error"]]
        print(f"{lib}: {len({r['indicator'] for r in ok})} indicators, {len(ok)} outputs checked, {len({r['indicator'] for r in mine if r['error']})} not checked")
        for r in ok:
            if r["found"]:
                print(f"   PEEKS {r['indicator']:14} {r['output']:28} found at {r['found']}/{r['tested']} bars, {r['ahead'] + 1} ahead of the bar it is computed on")
        for r in mine:
            if r["error"]:
                print("   skipped", r["indicator"], r["error"][:90])
    print(f"{time.time() - t:.0f}s")
