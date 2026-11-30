"""Long-history test: one run of each watched idea on ten futures, June 2010 to April 2021, years no idea has seen.

Run from the repo root:
    python lab/longhistory.py --dryrun    # same code on shuffled prices, to check the mechanics; nothing is written
    python lab/longhistory.py             # the one real run; refuses to run a second time

The rules are in LAB_RULES.md under "Long-history test". They were written and pushed before any idea ran on these bars.
Data: lab/data_fut/<MARKET>_fut_1h_long_adj.csv.gz, built by tools/import_databento.py (prices ratio-adjusted at rolls).
"""
import sys, os, json, datetime
from statistics import NormalDist
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lab, screen

MARKETS = ["NAS100", "SPX500", "USA30", "XAUUSD", "USOIL", "EURUSD", "GBPUSD", "AUDUSD", "USDJPY", "USDCAD"]
INVERTED = ("USDJPY", "USDCAD")                       # the futures are quoted the other way round
FIRST, LAST = "2010-06-07", "2021-04-21"              # trades entered from June 7, 2010 to April 20, 2021
T = dict(trades=150, pf=1.15, markets=5, random_pct=95.0, ideas=44, registered_by="2026-11-29")
VOLUME_TRIGGERS = ("a158_corr", "a158_vsumd", "alpha007", "alpha052", "cmf_extreme", "gtja118_open_reach")
OUT = os.path.join(HERE, "longhistory")
RESULTS = os.path.join(OUT, "results.json")
WATCH = os.path.join(HERE, "forward", "watchlist.json")


def load_frames(shuffle):
    frames, rng = {}, np.random.default_rng(5)
    for m in MARKETS:
        df = pd.read_csv(os.path.join(HERE, "data_fut", f"{m}_fut_1h_long_adj.csv.gz"), parse_dates=["time"]).set_index("time")
        df = df[["open", "high", "low", "close", "volume"]]
        if m in INVERTED:
            df = df.assign(open=1 / df["open"], high=1 / df["low"], low=1 / df["high"], close=1 / df["close"])
        df = df[(df.index >= pd.Timestamp(FIRST, tz="UTC")) & (df.index < pd.Timestamp(LAST, tz="UTC"))]
        if shuffle:
            df = lab.permute(df, rng)
        idx = df.index                                   # blocks and ATR exactly as lab.load_market builds them
        block = np.where((idx.month > 4) | ((idx.month == 4) & (idx.day >= 21)), idx.year, idx.year - 1).astype(np.int64)
        pc = df["close"].shift(1)
        tr = pd.concat([df["high"] - df["low"], (df["high"] - pc).abs(), (df["low"] - pc).abs()], axis=1).max(axis=1)
        frames[m] = (df, block, (tr.rolling(14, min_periods=14).mean() / df["close"]).fillna(0.01).to_numpy())
    return frames


def main():
    dry = "--dryrun" in sys.argv
    if os.path.exists(RESULTS) and not dry:
        print("The long-history test has already been run. It runs once. See lab/longhistory/results.json."); return
    screen.load_registry()
    watch = json.load(open(WATCH))
    ideas = [w for w in watch if w["registered"] <= T["registered_by"]]
    assert len(ideas) == T["ideas"], f"expected {T['ideas']} watched ideas, found {len(ideas)}"
    data = screen.load(load_frames(shuffle=dry))
    assert list(data) == MARKETS
    need_t = NormalDist().inv_cdf(1 - 0.05 / T["ideas"])
    everything = lambda b: np.ones(len(b), dtype=bool)
    years = sorted({int(b) for m in data for b in np.unique(data[m]["block"])})
    today = datetime.date.today().isoformat(); results = []
    for w in ideas:
        runs = screen.run_spec(w["spec"], data, markets=MARKETS)
        st = screen.window_stats(runs, data, everything, random_baseline=True)
        nm = st["markets_profitable"]
        checks = {
            f"trades >= {T['trades']}": bool(st["trades"] >= T["trades"]),
            f"profit factor >= {T['pf']}": bool(st["pf"] >= T["pf"]),
            "profit factor > 1 at double costs": bool(st["dbl_pf"] > 1.0),
            f"profitable in at least {T['markets']} of the 10 markets": bool(nm[0] >= T["markets"]),
            "beats 95% of random entries": bool(st["beats_random"] >= T["random_pct"]),
            f"t-stat >= {need_t:.2f}": bool(st["t"] >= need_t),
        }
        by_year = {}
        for y in years:                                   # reported only
            sy = screen.window_stats(runs, data, lambda b, y=y: b == y)
            by_year[str(y)] = dict(trades=sy["trades"], pf=sy["pf"], totalR=sy["totalR"])
        verdict = "PASS" if all(checks.values()) else "FAIL"
        trig = w["spec"]["trigger"].replace("plugin:", "")
        results.append(dict(id=w["id"], name=w["name"], verdict=verdict, uses_volume=trig in VOLUME_TRIGGERS or trig == "vol_spike",
                            stats=st, checks=checks, by_year=by_year))
        print(f"{verdict:4s} {w['name']:58s} trades {st['trades']:5d}  PF {st['pf']:.2f}  {st['totalR']:+8.1f}R  t {st['t']:+.2f}/{need_t:.2f}  "
              f"double-cost PF {st['dbl_pf']:.2f}  beats random {st['beats_random']:.0f}%  markets {nm[0]}/{nm[1]}")
    if dry:
        print("dry run on shuffled prices: nothing written"); return
    os.makedirs(OUT, exist_ok=True)
    json.dump(dict(date=today, markets=MARKETS, first=FIRST, last_exclusive=LAST, need_t=need_t, results=results), open(RESULTS, "w"), indent=1, default=float)
    by_id = {r["id"]: r["verdict"] for r in results}
    for w in watch:
        if w["id"] in by_id:
            w["long_history"] = by_id[w["id"]]
    json.dump(watch, open(WATCH, "w"), indent=1)
    passed = [r for r in results if r["verdict"] == "PASS"]
    with open(os.path.join(HERE, "JOURNAL.md"), "a") as j:
        j.write(f"\n### {today} · long-history test · {len(results)} watched ideas · {len(passed)} passed\n"
                f"- Markets: futures for {', '.join(MARKETS)}. Hourly bars, trades entered {FIRST} to 2021-04-20, prices ratio-adjusted at rolls. "
                f"One run per idea. Needed t-stat {need_t:.2f}. Rules: \"Long-history test\" in `LAB_RULES.md`.\n")
        for r in results:
            s = r["stats"]; fails = [c for c, v in r["checks"].items() if not v]
            j.write(f"- `{r['name']}` · {r['verdict']}{' (uses volume)' if r['uses_volume'] else ''}: {s['trades']} trades, profit factor {s['pf']:.2f}, {s['totalR']:+.1f}R, t-stat {s['t']:.2f}, "
                    f"markets {s['markets_profitable'][0]} of {s['markets_profitable'][1]}, double-cost profit factor {s['dbl_pf']:.2f}, beats {s['beats_random']:.0f}% of random entries"
                    + (f". Failed: {'; '.join(fails)}" if fails else "") + "\n")
    print(f"{len(passed)} of {len(results)} passed. Written to lab/longhistory/results.json and the journal.")


if __name__ == "__main__":
    main()
