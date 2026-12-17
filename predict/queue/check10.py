"""Hand-built order books with known answers, for Measurement 10."""
import os, sys
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "speed")]
import sim10 as s
N = [0]
def ok(c, m):
    N[0] += 1
    if not c: raise SystemExit("FAILED: " + m)
S = ("S", 0, [["0.7000", "100"], ["0.6900", "50"]], [["0.2900", "80"]])            # YES bid 70 (100 waiting), YES ask 71
B = lambda ms, k, p, c: ("B", ms, k, p, c); T = lambda ms, y, c, tk: ("T", ms, y, c, tk, "x"); tick = [B(59000, "n", 1000, 1.0)]
def go(ev, d=.25, v="worst"): return s.run([S] + ev, s.cancels([S] + ev), 0, d, v)
base = [B(60000, "y", 7000, 1.0), B(60001, "y", 7000, -1.0)]
# the order is wanted from the snapshot on, but may only rest from 60 s; force a target change after 60 s so it arrives
start = [B(58000, "y", 7000, -100.0), B(60000, "y", 7000, 100.0)]                  # best bid falls to 69, then returns to 70 at 60.000
f, a = go(start + [T(61000, 7000, 100.0, "n"), B(61000, "y", 7000, -100.0)]); ok(a and a[-1] == 100.0 and not f, "joins behind 100; 100 traded is not enough")
f, a = go(start + [T(61000, 7000, 101.0, "n"), B(61000, "y", 7000, -100.0)]); ok(len(f) == 1 and f[0][2] == 7000 and f[0][3] == 100.0, "101 traded fills it")
f, a = go(start + [T(60100, 7000, 500.0, "n")]); ok(not f, "a trade before the order arrives does not fill it")
f, a = go(start + [T(61000, 6900, 1.0, "n")]); ok(len(f) == 1 and f[0][2] == 7000, "a trade through the price fills at the order's own price")
f, a = go(start + [T(61000, 7100, 500.0, "y")]); ok(not f, "buying on the other side does not fill a YES bid")
c = start + [B(61000, "y", 7000, -60.0), B(62000, "y", 7000, -40.0), T(62000, 7000, 41.0, "n")]
ok(len(go(c, v="best")[0]) == 1, "best: 60 cancelled ahead, 41 traded fills"); ok(len(go(c, v="worst")[0]) == 1, "worst: only 40 are left at the price, so 40 at most are ahead")
c = start + [B(60500, "y", 7000, 100.0), B(61000, "y", 7000, -60.0), T(62000, 7000, 60.0, "n"), B(62000, "y", 7000, -60.0)]
ok(len(go(c, v="worst")[0]) == 0 and len(go(c, v="best")[0]) == 1 and len(go(c, v="even")[0]) == 0, "100 join behind, 60 cancel: best 40 ahead, even 70, worst 100")
c2 = start + [B(60500, "y", 7000, 100.0), B(61000, "y", 7000, -60.0), T(62000, 7000, 71.0, "n"), B(62000, "y", 7000, -71.0)]; ok(len(go(c2, v="even")[0]) == 1 and len(go(c2, v="worst")[0]) == 0, "even: 70 ahead, 71 fills")
x = [S] + start + [B(61000, "y", 7000, -30.0), T(61000, 7000, 30.0, "n"), B(62000, "y", 7000, -20.0)]; k = s.cancels(x); ok(k[3] == 0 and k[5] == 20.0, "a decrease next to a trade is the trade, not a cancellation")
c = start + [B(60500, "y", 7000, 100.0), B(61000, "y", 7000, -50.0), B(61000, "y", 7000, -120.0), T(61000, 7000, 50.0, "n"), T(62000, 7000, 30.0, "n"), B(62000, "y", 7000, -30.0)]
ok(len(go(c, v="worst")[0]) == 0 and len(go(c, v="best")[0]) == 1, "a trade whose message comes after its book change is not taken off twice: worst has exactly 30 ahead, best none")
up = start + [B(61000, "y", 7050, 10.0), T(61100, 7000, 500.0, "n")]; ok(len(go(up)[0]) == 1, "the old order is still live until the delay has passed")
up = start + [B(61000, "y", 7050, 10.0), T(61300, 7050, 11.0, "n")]; f, a = go(up); ok(len(f) == 1 and f[0][2] == 7050 and f[0][3] == 10.0, "it moves up with the best bid and joins behind 10")
f, a = go(start + [T(61000, 7000, 101.0, "n"), T(61100, 7000, 900.0, "n"), T(61300, 7000, 900.0, "n")]); ok(len(f) == 2, "after a fill the next order is live only after the delay")
f, a = go(start + [B(839900, "y", 7050, 5.0), T(840200, 7050, 99.0, "n")]); ok(not f, "nothing rests after 840 seconds")
w = [("S", 0, [["0.5500", "9"]], [["0.4400", "9"]]), B(61000, "y", 5600, 1.0), T(62000, 5600, 50.0, "n")]; ok(not s.run(w, s.cancels(w), 0, .25, "best")[1], "no order under 60 cents")
w = [("S", 0, [["0.3000", "9"]], [["0.6900", "20"]]), B(60500, "n", 6950, 5.0), T(61000, 3050, 6.0, "y")]; f, _ = s.run(w, s.cancels(w), 0, .25, "worst"); ok(len(f) == 1 and f[0][1:3] == ("n", 6950), "the NO side works the same way")
bk = s.Book(); bk.snap(*S[2:]); bk.add("y", 7000, -100.0); ok(bk.b["y"] == 6900 and bk.mid() == 7000.0, "the best bid falls back"); bk.add("y", 6900, -60.0); ok(bk.neg == 1, "a size under zero is counted")
import random, sim8
g = random.Random(5); y = 7000; ev = [S]
for i in range(6000):
    y = min(9300, max(5800, y + g.choice((-100, 0, 0, 100)))); sell = g.random() < .5; ev.append(T(60500 + i * 130, y if sell else y + 100, 3.0, "n" if sell else "y"))
for d in (.25, 1.0):
    r = sim8.run_market([e[1] / 1000 for e in ev[1:]], [e[2] for e in ev[1:]], [e[4] == "n" for e in ev[1:]], True, None, None, None)
    for q in ("first", "last"):
        want = [x for x in r if sim8.TESTS[x[0]] == ("M3", d, q)][0]; f = s.study8(ev, 0, d, q == "last"); pr = sum((10000 if k == "y" else 0) - p for _, k, p in f); ok(len(f) == want[2] and abs(pr - want[4]) < 1, f"Study 8's fills rebuilt: {d} {q}")
print(N[0], "checks passed")
