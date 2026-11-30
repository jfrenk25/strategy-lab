"""Study 15: the overnight hold on the gold future, June 2010 to April 2021. One rule, one run.

    python lab/intraday/gold_overnight.py             # the one real run; refuses to run a second time

Rules: LAB_RULES.md, "Study 15". Everything is computed with study 14's functions (zenom_style.py), whose checks on
made-up prices cover the clock prices, the nights and the night-against-day comparison.
"""
import sys, os, json, datetime
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, ".."))
import zenom_style as z
import costs

RESULTS = os.path.join(HERE, "gold_overnight_results.json")
M = "XAUUSD"


def main():
    if os.path.exists(RESULTS):
        sys.exit("Study 15 has already run. Its results are in " + RESULTS)
    cp = z.window(z.clock_prices(z.load(M))).dropna(subset=["p16"])
    on, _ = z.overnight({M: cp})
    on = on.dropna(subset=["gross"])
    st = z.stats(on["net"], on["gross"], on["net2"])
    both = on[["gross", "day_session"]].dropna()
    nd_stat, nd_share = z.night_vs_day(both["gross"].to_numpy(), both["day_session"].to_numpy())
    N = z.NEED
    ch = {f"at least {N['trades']} nights": st["trades"] >= N["trades"],
          f"average above zero with t-stat >= {N['t']}": st["avg_pct"] > 0 and st["t"] >= N["t"],
          f"profit factor >= {N['pf']}": st["pf"] >= N["pf"],
          "average above zero at double cost": st["avg_pct_double_cost"] > 0,
          "night pays more per unit of risk than the day part (95% of resamples)": nd_share >= N["beat"]}
    on10, _ = z.overnight({M: cp}, "p10")
    on10 = on10.dropna(subset=["gross"])
    out = dict(study=15, period=f"{z.FIRST} to {z.LAST} (exclusive)", stats=st,
               night_vs_day=dict(share_of_resamples_night_better_pct=nd_share, night_mean_over_variance=nd_stat[0], day_mean_over_variance=nd_stat[1],
                                 avg_day_part_pct=float(both["day_session"].mean() * 100)),
               checks=ch, verdict="PASS" if all(ch.values()) else "REJECT", years=z.by_year(on.index, on["net"], on["gross"], on["net2"]),
               exit_at_1000_reported_only=z.stats(on10["net"], on10["gross"], on10["net2"]),
               gold_change_pct=float((cp["p16"].iloc[-1] / cp["p16"].iloc[0] - 1) * 100), run_on=str(datetime.date.today()))
    json.dump(out, open(RESULTS, "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
