"""Study 17 verdicts from the numbers QuantConnect printed (results/study17_spx0dte.json).

The checks are the five registered in LAB_RULES.md, section "Study 17". Nothing here is tuned:
it reads the judged run, applies the checks as written and prints the outcome with the cross-checks.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REG_YEARS = ("2022", "2023", "2024", "2025", "2026")


def checks(res, yrs):
    out = []
    out.append(("1. at least 100 days traded", res["n"] >= 100, f"{res['n']} days"))
    out.append(("2. average above zero, t-stat 1.96 or more", res["mean"] > 0 and res["t"] >= 1.96,
                f"average ${res['mean']:.2f}, t {res['t']:.3f}"))
    out.append(("3. profit factor 1.15 or more", res["pf"] >= 1.15, f"PF {res['pf']:.3f}"))
    out.append(("4. average above zero with costs doubled", res["mean_dbl"] > 0, f"${res['mean_dbl']:.2f} a day"))
    up = sum(1 for y in REG_YEARS if yrs.get(y, 0) > 0)
    ok5 = res["half1"] > 0 and res["half2"] > 0 and up >= 3
    out.append(("5. both halves profitable and 3 of 5 years", ok5,
                f"halves ${res['half1']:,.0f} / ${res['half2']:,.0f}, years up {up} of 5"))
    return out


def main():
    d = json.load(open(os.path.join(HERE, "results", "study17_spx0dte.json")))
    run = next(r for r in d["runs"] if r.get("status") == "the judged run")
    problems = []
    total = 0.0
    for book in ("A", "B"):
        res, yrs = run["res"][book], run["years"][book]
        total += res["total"]
        if abs(sum(yrs.values()) - res["total"]) > 0.5:
            problems.append(f"{book}: years add to {sum(yrs.values())}, total says {res['total']}")
        if abs(res["half1"] + res["half2"] - res["total"]) > 0.5:
            problems.append(f"{book}: halves add to {res['half1'] + res['half2']}, total says {res['total']}")
        if abs(res["mean"] * res["n"] - res["total"]) > 0.01 * res["n"]:
            problems.append(f"{book}: mean x days = {res['mean'] * res['n']:.0f}, total says {res['total']}")
        sd = res["mean"] * math.sqrt(res["n"]) / res["t"]
        cost = res["mean"] - res["mean_dbl"]
        rows = checks(res, yrs)
        verdict = "PASS" if all(ok for _, ok, _ in rows) else "FAIL"
        print(f"Rule {book}: {verdict}")
        for name, ok, txt in rows:
            print(f"  {'ok  ' if ok else 'FAIL'} {name}: {txt}")
        print(f"  implied daily sd ${sd:,.0f}; costs (half-spread + fees) ${cost:.2f} a day; gross at mid ${res['mean'] + cost:.2f} a day")
        print(f"  about ${res['mean'] * 252:,.0f} a year; largest fall ${res['maxdd']:,.0f} = {res['maxdd'] / (res['mean'] * 252):.1f} years of average profit")
        print(f"  worst day ${res['worst']:,.0f} on {res['worst_day']}; win rate {res['win']:.1%}; average credit ${res['avg_credit']:,.2f}; days stopped {res['stopped']:.1%}")
    qc = run["qc_portfolio"]["net_profit"]
    if abs(total - qc) > 0.5:
        problems.append(f"books add to {total}, QuantConnect net profit {qc}")
    print(f"Cross-check: A + B = ${total:,.0f}; QuantConnect's own net profit ${qc:,.0f}")
    part = next(r for r in d["runs"] if r["name"] == "Fat Black Horse")
    for book in ("A", "B"):
        for y in ("2022", "2023"):
            if part["years"][book][y] != run["years"][book][y]:
                problems.append(f"{book} {y}: partial run {part['years'][book][y]} vs full run {run['years'][book][y]}")
    print("Cross-check: 2022 and 2023 of A and B match between the partial and the judged run" if not problems else "")
    if problems:
        print("PROBLEMS:", *problems, sep="\n  ")
        sys.exit(1)


if __name__ == "__main__":
    main()
