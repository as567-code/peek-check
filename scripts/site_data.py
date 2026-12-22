"""Collects the numbers the site shows from results/. Usage: python3 scripts/site_data.py"""
import json
rows = json.load(open("results/audit.json"))
libs = []
for name, version in (("pandas-ta-classic", "0.9.0"), ("ta", "0.11.0")):
    ok = [r for r in rows if r["library"] == name and not r["error"]]
    libs.append({"name": name, "version": version, "checked": len({r["indicator"] for r in ok}),
                 "outputs": len(ok), "peeking": sorted({r["indicator"] for r in ok if r["found"]})})
json.dump({"profit": json.load(open("results/fake_profit.json")), "libraries": libs}, open("docs/results.json", "w"), indent=1)
print(libs)
