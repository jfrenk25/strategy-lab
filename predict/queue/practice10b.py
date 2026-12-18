"""Practice markets only: (1) how noisy the place-in-line score is, (2) where the two programs differ."""
import glob, os, random, sys
from multiprocessing import Pool
import sim10 as s, study10 as z, verify10 as v10

def one(p):
    t = os.path.basename(p)[:-3]; o = z.open_s(t)
    if o >= z.A: return None
    ev, _ = s.read(p); can = s.cancels(ev); E = v10.load(p); out = []
    for v in s.VERSIONS:
        a = {x[:3] for x in s.run(ev, can, o * 1000, .25, v)[0]}; b = set(v10.verify(E, o * 1000, .25, v)); d = sorted(a ^ b); out.append((v, len(a), len(b), len(d), [(x[0] - o * 1000, x[1], x[2], "main" if x in a else "second") for x in d[:4]]))
    frac = sum(1 for e in ev if e[0] == "T" and abs(e[3] - round(e[3])) > 1e-9) / max(1, sum(1 for e in ev if e[0] == "T"))
    return dict(t=t, rows=z.score(ev, o, "yes"), diff=out, frac=frac)

if __name__ == "__main__":
    with Pool() as p: ms = [m for m in p.map(one, sorted(glob.glob(os.path.join(sys.argv[1], "**", "*.gz"), recursive=True)), chunksize=1) if m]
    for m in ms: print("DIFF", m["t"], f"part-contract trades {m['frac']:.0%}", m["diff"])
    g = random.Random(1)
    for v in s.VERSIONS:
        B = sorted(z.place([g.choice(ms) for _ in ms], v, .25) for _ in range(4000)); mu = sum(B) / 4000; sd = (sum((x - mu) ** 2 for x in B) / 3999) ** .5
        print("NOISE", v, "place", round(z.place(ms, v, .25), 3), "range", round(B[200], 2), round(B[3800], 2), "se", round(sd, 3), {f"{n} markets": round(sd * (len(ms) / n) ** .5 * 1.61, 3) for n in (90, 180, 270, 640)}, "(se of the edge in cents)")
        print("PERMARKET", v, [round(z.place([m], v, .25), 2) for m in ms])
