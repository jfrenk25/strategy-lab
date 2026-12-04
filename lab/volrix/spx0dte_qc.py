# region imports
from AlgorithmImports import *
# endregion
# Study 17 (lab/LAB_RULES.md): the two best Volrix expiry-day sellers on SPXW options that expire the same day.
# Runs in the QuantConnect cloud (the lab has no option prices). One set of contracts per rule per day.
# Books: A (late strangle), B (midday straddle), AW and BW (their defined-risk versions, reported only).
# Every decision is made at a minute close and its orders are sent on the next minute of data.
# At the end a summary and the per-day ledger are written to the log (plain JSON; free accounts cannot write to the Object Store).
import json, math
import pandas as pd

BOOKS = ("A", "B")                # the free plan allows 10,000 orders per backtest: the two registered rules run alone
SMOKE = False                     # True: the five-day code check declared in the rules


class Volrix0DTE(QCAlgorithm):

    def initialize(self):
        self.set_start_date(2022, 5, 16)
        if SMOKE: self.set_end_date(2022, 5, 20)
        else: self.set_end_date(2026, 12, 1)
        self.set_cash(10_000_000)                                           # P&L is counted per set of contracts, not on this cash
        self.set_brokerage_model(BrokerageName.INTERACTIVE_BROKERS_BROKERAGE, AccountType.MARGIN)
        self.spx = self.add_index("SPX", Resolution.MINUTE).symbol
        opt = self.add_index_option(self.spx, "SPXW", Resolution.MINUTE)
        opt.set_filter(lambda u: u.include_weeklys().strikes(0, 0).expiration(0, 0))
        self.canon = opt.symbol
        self.books, self.ledger, self.day_ok, self.subs = {}, [], False, set()
        self.notes = {"skipped_early_close": 0, "skipped_no_contract": 0, "skipped_strike": 0, "unfilled": 0}
        dr = self.date_rules.every_day(self.spx)
        self.schedule.on(dr, self.time_rules.at(9, 40), self.start_day)
        self.schedule.on(dr, self.time_rules.at(12, 30), lambda: self.open_book("B"))
        self.schedule.on(dr, self.time_rules.at(12, 30), lambda: self.open_book("BW"))
        self.schedule.on(dr, self.time_rules.at(14, 30), lambda: self.open_book("A"))
        self.schedule.on(dr, self.time_rules.at(14, 30), lambda: self.open_book("AW"))
        self.schedule.on(dr, self.time_rules.at(15, 50), lambda: self.time_exit(("B", "BW")))
        self.schedule.on(dr, self.time_rules.at(15, 55), lambda: self.time_exit(("A", "AW")))
        self.schedule.on(dr, self.time_rules.at(15, 59), self.finish_day)

    # ---------------------------------------------------------------- day set-up
    def start_day(self):
        self.books = {}
        close = self.securities[self.spx].exchange.hours.get_next_market_close(self.time, False)
        self.day_ok = close.hour >= 14                                        # exchange clock is Chicago: 15:15 normal close, 12:15 early close
        if not self.day_ok: self.notes["skipped_early_close"] += 1

    def todays(self):
        d = self.time.date()
        lst = [c for c in self.option_chain_provider.get_option_contract_list(self.canon, self.time) if c.id.date.date() == d]
        calls = sorted([c for c in lst if c.id.option_right == OptionRight.CALL], key=lambda c: c.id.strike_price)
        puts = sorted([c for c in lst if c.id.option_right == OptionRight.PUT], key=lambda c: c.id.strike_price)
        return calls, puts

    @staticmethod
    def at_or_above(lst, x):
        for c in lst:
            if c.id.strike_price >= x - 1e-9: return c
        return None

    @staticmethod
    def at_or_below(lst, x):
        for c in reversed(lst):
            if c.id.strike_price <= x + 1e-9: return c
        return None

    def open_book(self, name):
        if name not in BOOKS: return
        if not self.day_ok: return
        s = self.securities[self.spx].price
        if not s or s <= 0: return
        calls, puts = self.todays()
        if not calls or not puts:
            if name in ("A", "B"): self.notes["skipped_no_contract"] += 1
            return
        legs = []                                                            # [symbol, sign, role, side]
        if name in ("A", "AW"):
            c = self.at_or_above(calls, s * 1.0025); p = self.at_or_below(puts, s * 0.9975)
            legs = [[c, -1, "short", "C"], [p, -1, "short", "P"]]
            if name == "AW":
                legs += [[self.at_or_above(calls, (c.id.strike_price if c else 0) + 0.005 * s), 1, "wing", "C"], [self.at_or_below(puts, (p.id.strike_price if p else 0) - 0.005 * s), 1, "wing", "P"]]
        else:
            k = min({c.id.strike_price for c in calls} & {p.id.strike_price for p in puts}, key=lambda x: (abs(x - s), x))
            c = next(x for x in calls if x.id.strike_price == k); p = next(x for x in puts if x.id.strike_price == k)
            legs = [[c, -1, "short", "C"], [p, -1, "short", "P"]]
            if name == "BW":
                legs += [[self.at_or_above(calls, k + 0.0075 * s), 1, "wing", "C"], [self.at_or_below(puts, k - 0.0075 * s), 1, "wing", "P"]]
        if any(l[0] is None for l in legs):
            if name in ("A", "B"): self.notes["skipped_strike"] += 1
            return
        for l in legs:
            if l[0] not in self.subs:
                self.add_index_option_contract(l[0], Resolution.MINUTE); self.subs.add(l[0])
        self.books[name] = dict(name=name, legs=[dict(sym=l[0], sign=l[1], role=l[2], side=l[3], open=False, sale=None, stop=None) for l in legs], state="opening", cash=0.0, fees=0.0, cost=0.0, credit=0.0, stopped=0, to_close=[], spot=s, day=self.time.date(), decided=self.time, armed=False)

    # ---------------------------------------------------------------- minute loop
    def mid(self, sym):
        sec = self.securities[sym]; b, a = sec.bid_price, sec.ask_price
        return (b + a) / 2 if b > 0 and a > 0 else None

    def on_data(self, data):
        for b in list(self.books.values()):
            if b["to_close"] and self.time > b["decided"]:                   # decided on an earlier minute
                legs, b["to_close"] = b["to_close"], []
                for lg in legs:
                    if lg["open"]:
                        self.market_order(lg["sym"], -lg["sign"], tag=b["name"]); lg["open"] = False
                if not any(lg["open"] for lg in b["legs"]): b["state"] = "done"
            if b["state"] == "opening":
                if self.time > b["decided"] and all(self.securities[lg["sym"]].bid_price > 0 and self.securities[lg["sym"]].ask_price > 0 for lg in b["legs"]):
                    for lg in b["legs"]:
                        self.market_order(lg["sym"], lg["sign"], tag=b["name"]); lg["open"] = True
                    b["state"] = "open"
                continue
            if b["state"] != "open": continue
            shorts = [lg for lg in b["legs"] if lg["role"] == "short"]
            if not b["armed"] and all(lg["sale"] for lg in shorts):              # stops start once every short leg has its fill
                b["short_credit"] = sum(lg["sale"] for lg in shorts)
                for lg in shorts: lg["stop"] = 1.8 * lg["sale"]
                b["armed"] = True
            if b["armed"] and not b["to_close"]: self.check_stops(b)

    def check_stops(self, b):
        shorts = [lg for lg in b["legs"] if lg["role"] == "short" and lg["open"]]
        if not shorts: return
        if b["name"] in ("A", "AW"):
            ms = [self.mid(lg["sym"]) for lg in shorts]
            if len(shorts) == 2 and all(m is not None for m in ms) and sum(ms) >= 2.0 * b["short_credit"]:
                b["to_close"] = [lg for lg in b["legs"] if lg["open"]]; b["stopped"] = 1; b["decided"] = self.time
        else:
            for lg in shorts:
                m = self.mid(lg["sym"])
                if m is not None and lg["stop"] is not None and m >= lg["stop"]:
                    grp = [lg] + [w for w in b["legs"] if w["role"] == "wing" and w["side"] == lg["side"] and w["open"]]
                    b["to_close"] += [x for x in grp if x not in b["to_close"]]; b["stopped"] += 1; b["decided"] = self.time
                    for other in b["legs"]:
                        if other["role"] == "short" and other is not lg and other["open"] and other["sale"]:
                            other["stop"] = other["sale"]                      # the stop of the surviving leg moves to cost

    def time_exit(self, names):
        for n in names:
            b = self.books.get(n)
            if b and b["state"] == "open":
                b["to_close"] = [lg for lg in b["legs"] if lg["open"]]; b["decided"] = self.time

    # ---------------------------------------------------------------- fills
    def on_order_event(self, e):
        if e.status not in (OrderStatus.FILLED, OrderStatus.PARTIALLY_FILLED) or e.fill_quantity == 0: return
        tag = self.transactions.get_order_by_id(e.order_id).tag
        b = self.books.get(tag)
        if b is None: return
        q, px = float(e.fill_quantity), float(e.fill_price)
        fee = float(e.order_fee.value.amount) if e.order_fee and e.order_fee.value else 0.0
        m = self.mid(e.symbol)
        b["cash"] += -q * px * 100.0; b["fees"] += fee
        b["cost"] += (abs(px - m) * abs(q) * 100.0 if m is not None else 0.0) + fee
        for lg in b["legs"]:
            if lg["sym"] == e.symbol and lg["sale"] is None and ((lg["sign"] < 0 and q < 0) or (lg["sign"] > 0 and q > 0)):
                lg["sale"] = px
                b["credit"] += -lg["sign"] * px * 100.0
                break

    def finish_day(self):
        for n, b in self.books.items():
            if b["state"] == "opening": continue
            if any(lg["open"] for lg in b["legs"]):
                self.notes["unfilled"] += 1
                for lg in b["legs"]:
                    if lg["open"]: self.market_order(lg["sym"], -lg["sign"], tag=b["name"]); lg["open"] = False
            pnl = b["cash"] - b["fees"]
            self.ledger.append([str(b["day"]), n, round(pnl, 2), round(b["cost"], 2), round(b["credit"], 2), b["stopped"], round(b["spot"], 2)])
        for sym in list(self.subs):
            if not self.portfolio[sym].invested: self.remove_security(sym); self.subs.discard(sym)
        self.books = {}

    # ---------------------------------------------------------------- report
    def stats(self, rows):
        x = [r[2] for r in rows]; n = len(x)
        if n < 3: return dict(n=n)
        mu = sum(x) / n; sd = math.sqrt(sum((v - mu) ** 2 for v in x) / (n - 1))
        g = sum(v for v in x if v > 0); l = -sum(v for v in x if v < 0)
        x2 = [r[2] - r[3] for r in rows]
        days = sorted(r[0] for r in rows); first, last = days[0], days[-1]
        mid_day = str(pd.Timestamp(first) + (pd.Timestamp(last) - pd.Timestamp(first)) / 2)[:10]
        h1 = sum(r[2] for r in rows if r[0] <= mid_day); h2 = sum(r[2] for r in rows if r[0] > mid_day)
        yrs, mon = {}, {}
        for r in rows:
            yrs[r[0][:4]] = round(yrs.get(r[0][:4], 0.0) + r[2], 2); mon[r[0][:7]] = round(mon.get(r[0][:7], 0.0) + r[2], 2)
        cum, peak, dd = 0.0, 0.0, 0.0
        for r in sorted(rows):
            cum += r[2]; peak = max(peak, cum); dd = max(dd, peak - cum)
        worst = min(rows, key=lambda r: r[2])
        return dict(n=n, mean=round(mu, 2), sd=round(sd, 2), t=round(mu / (sd / math.sqrt(n)), 3) if sd > 0 else None, pf=round(g / l, 3) if l > 0 else None, total=round(sum(x), 2), mean_dbl=round(sum(x2) / n, 2), half1=round(h1, 2), half2=round(h2, 2), mid_day=mid_day, years=yrs, months=mon, worst=worst[2], worst_day=worst[0], best=max(x), win=round(sum(1 for v in x if v > 0) / n, 3), maxdd=round(dd, 2), avg_credit=round(sum(r[4] for r in rows) / n, 2), stopped=round(sum(1 for r in rows if r[5]) / n, 3), first=first, last=last)

    def on_end_of_algorithm(self):
        out = {"notes": self.notes, "books": {}}
        for n in ("A", "B", "AW", "BW"):
            out["books"][n] = self.stats([r for r in self.ledger if r[1] == n])
        for n in ("A", "B", "AW", "BW"):
            s = out["books"][n]
            self.debug("RES " + n + " " + json.dumps({k: s.get(k) for k in ("n", "mean", "t", "pf", "mean_dbl", "half1", "half2", "total", "worst", "worst_day", "maxdd", "win", "avg_credit", "stopped")}))
            self.debug("YRS " + n + " " + json.dumps(s.get("years")))
        self.debug("NOTES " + json.dumps(self.notes))
        self.log("SUMMARY " + json.dumps(out, default=str))
        for i in range(0, len(self.ledger), 40):
            self.log("LEDGER " + json.dumps(self.ledger[i:i + 40]))
