"""Do the mean and variance of real trade counts predict the queue they create?

For every hour of public Binance trade records: measure the count variance at many window lengths
(the second-order structure), build processes that match it, and send each through the same queue.

    python3 realdata.py download DATA_DIR
    python3 realdata.py run DATA_DIR OUT_CSV [--raw] [--load 0.7]
Needs numpy, scipy, numba. About five minutes a run on a laptop CPU.
"""
import argparse, csv, hashlib, os, urllib.request, zipfile
import numpy as np
from numba import njit
from scipy.optimize import nnls

SYMBOLS, DAYS = ("BTCUSDT", "ETHUSDT"), [f"2026-12-{d}" for d in range(14, 21)]
BASE = "https://data.binance.vision/data/spot/daily/aggTrades"
WINDOWS = np.logspace(-2, np.log10(360), 30)         # seconds
RATESN = np.logspace(-3, 2.5, 9)                     # decay rates for the many-timescale fit, 1/s
SHUFFLE = (0.01, 0.1, 1.0, 10.0, 60.0, 300.0)
GRID = 0.005                                          # time step of the log-normal model, seconds
HOUR, BURN = 3600.0, 300.0


def download(folder):
    os.makedirs(folder, exist_ok=True)
    for s in SYMBOLS:
        for d in DAYS:
            name = f"{s}-aggTrades-{d}.zip"; path = os.path.join(folder, name)
            if not os.path.exists(path):
                urllib.request.urlretrieve(f"{BASE}/{s}/{name}", path)
            want = urllib.request.urlopen(f"{BASE}/{s}/{name}.CHECKSUM").read().split()[0].decode()
            assert hashlib.sha256(open(path, "rb").read()).hexdigest() == want, name


def hours(folder, raw):
    "yield (symbol, day, hour, arrival times in seconds within the hour)"
    for s in SYMBOLS:
        for d in DAYS:
            with zipfile.ZipFile(os.path.join(folder, f"{s}-aggTrades-{d}.zip")) as z:
                stamp = np.loadtxt(z.open(z.namelist()[0]), delimiter=",", usecols=5, dtype=np.int64)
            assert stamp[0] > 10**15, "expected microsecond timestamps"
            stamp = np.sort(stamp) if raw else np.unique(stamp)
            start = stamp[0] - stamp[0] % 86_400_000_000
            sec = (stamp - start) / 1e6
            for h in range(24):
                a, b = np.searchsorted(sec, [h * HOUR, (h + 1) * HOUR])
                yield s, d, h, sec[a:b] - h * HOUR


def fano(t):
    out = []
    for w in WINDOWS:
        n = np.bincount((t / w).astype(np.int64), minlength=int(HOUR / w))[: int(HOUR / w)]
        out.append(n.var() / n.mean())
    return np.array(out)


def g(x):
    return 1 + np.expm1(-x) / x


def shape(k):
    """F(w) measured inside one hour = (1 - w/T) + sum_i c_i shape(k_i, w), exactly in expectation.

    Subtracting the hour's own mean removes (w/T)^2 Var N(T) from the variance of window counts."""
    return g(np.outer(WINDOWS, k)) - (WINDOWS / HOUR)[:, None] * g(np.asarray(k) * HOUR)


def fit(F, rates):
    "nonnegative weights c_i matching the variance curve, relative error"
    G, y = shape(rates) / F[:, None], (F - (1 - WINDOWS / HOUR)) / F
    c, err = nnls(G, y, maxiter=2000)
    return c, err / np.sqrt(len(F))


def fit_one(F):
    return min(((*fit(F, np.array([k])), k) for k in np.logspace(-3, 2.5, 221)), key=lambda x: x[1])


def poisson(rng, m, T=HOUR):
    return np.sort(rng.uniform(0, T, rng.poisson(m * T)))


def on_off(rng, high, up, down, T):
    "events of a source that is silent, or Poisson at rate `high`, switching at the given rates"
    state = rng.random() < up / (up + down); t = 0.0; spans = []
    while t < T:
        d = rng.exponential(1 / (down if state else up))
        if state:
            spans.append((t, min(d, T - t)))
        t += d; state = not state
    if not spans:
        return np.empty(0)
    start, length = np.array(spans).T
    n = rng.poisson(high * length)
    return np.repeat(start, n) + rng.random(n.sum()) * np.repeat(length, n)


def switching(rng, m, c, k):
    "one or several independent two-state sources with mean m and count variance set by (c, k)"
    live = c > 1e-9
    if not live.any():
        return poisson(rng, m)
    c, k = c[live], k[live]; mi = m / len(c); parts = []
    for ci, ki in zip(c, k):
        A = ci * m * ki / 2                           # rate covariance A exp(-k|t|)
        high = mi + A / mi; up = ki * mi / high
        parts.append(on_off(rng, high, up, ki - up, HOUR + BURN))
    t = np.concatenate(parts) - BURN
    return np.sort(t[(t >= 0) & (t < HOUR)])


def hawkes(rng, m, c, k):
    "exponential-kernel Hawkes with the same mean and variance curve, by its family-tree description"
    n = 1 - 1 / np.sqrt(1 + c); b = k / (1 - n)
    gen = rng.uniform(-BURN, HOUR, rng.poisson(m * (1 - n) * (HOUR + BURN))); out = [gen]
    while len(gen):
        parents = np.repeat(gen, rng.poisson(n, len(gen)))
        gen = parents + rng.exponential(1 / b, len(parents)); gen = gen[gen < HOUR]; out.append(gen)
    t = np.concatenate(out)
    return np.sort(t[t >= 0])


def lognormal(rng, m, c, k, paths):
    "rate = exp(Gaussian process) with the same mean and rate covariance: a very different Cox process"
    size = 1 << 21; lag = np.minimum(np.arange(size), size - np.arange(size)) * GRID
    R = sum(ci * m * ki / 2 * np.exp(-ki * lag) for ci, ki in zip(c, k) if ci > 1e-9)
    cov = np.log1p(R / m**2); lam = np.maximum(np.fft.fft(cov).real, 0); var = cov[0]
    n = int(HOUR / GRID); out = []
    while len(out) < paths:
        z = np.fft.fft(np.sqrt(lam / size) * (rng.standard_normal(size) + 1j * rng.standard_normal(size)))
        for G in (z.real[:n], z.imag[-n:]):
            counts = rng.poisson(m * np.exp(G - var / 2) * GRID)
            cell = np.repeat(np.arange(n), counts)
            out.append(np.sort((cell + rng.random(len(cell))) * GRID))
    return out[:paths]


def shuffled(rng, t, w):
    "keep the count in every window of length w, scatter events uniformly inside it"
    return np.sort((np.floor(t / w) + rng.random(len(t))) * w)


@njit(cache=True)
def lindley(t, s):
    w = total = 0.0
    for i in range(1, len(t)):
        w = max(0.0, w + s[i - 1] - (t[i] - t[i - 1])); total += w
    return total / len(t)


def wait(rng, t, load):
    """mean FIFO wait in units of the mean service time: one server, exponential service,
    sized so that this path's own hourly load equals `load`"""
    service = load * HOUR / max(len(t), 1)
    return lindley(t, rng.exponential(service, len(t))) / service


def run(folder, out, raw, load):
    rows = []
    for i, (sym, day, h, t) in enumerate(hours(folder, raw)):
        rng = np.random.default_rng([i, int(load * 100), int(raw)])
        m = len(t) / HOUR; F = fano(t)
        c1, e1, k1 = fit_one(F); c1 = c1[0]; cn, en = fit(F, RATESN)
        makers = {
            "real": lambda: t,
            "poisson": lambda: poisson(rng, m),
            "hawkes": lambda: hawkes(rng, m, c1, k1),
            "switching": lambda: switching(rng, m, np.array([c1]), np.array([k1])),
            "switching_many": lambda: switching(rng, m, cn, RATESN),
            "lognormal_many": None,
            **{f"keep_{w:g}s": (lambda w=w: shuffled(rng, t, w)) for w in SHUFFLE},
        }
        row = dict(symbol=sym, day=day, hour=h, events=len(t), rate=m, fano_1s=np.interp(0, np.log(WINDOWS), F),
                   fit_error_1=e1, fit_error_many=en, branching=1 - 1 / np.sqrt(1 + c1), decay=k1)
        for name, make in makers.items():
            reps = 20 if name == "real" else 8
            sims = lognormal(rng, m, cn, RATESN, reps) if name == "lognormal_many" else [make() for _ in range(reps)]
            row[name] = np.mean([wait(rng, x, load) for x in sims])
            if name in ("hawkes", "switching", "switching_many", "lognormal_many"):     # check the match on what was simulated
                row[name + "_fano_ratio"] = np.median(np.mean([fano(x) for x in sims], 0) / F)
        rows.append(row)
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, list(rows[0])); w.writeheader(); w.writerows(rows)
    cols = ["real", "poisson", "hawkes", "switching", "switching_many", "lognormal_many"] + [f"keep_{w:g}s" for w in SHUFFLE]
    print(f"{len(rows)} hours, load {load}, {'raw records' if raw else 'distinct instants'}")
    for k in ["rate", "fit_error_1", "fit_error_many", "branching", "decay", "hawkes_fano_ratio", "switching_fano_ratio", "switching_many_fano_ratio", "lognormal_many_fano_ratio"]:
        print(f"  median {k:24s}{np.median([r[k] for r in rows]):9.3f}")
    real = np.array([r["real"] for r in rows])
    for c in cols:
        v = np.array([r[c] for r in rows]); q = np.percentile(v / real, [25, 50, 75])
        print(f"  {c:12s} median wait {np.median(v):8.2f}   model/real quartiles {q[0]:.3f} {q[1]:.3f} {q[2]:.3f}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["download", "run"]); ap.add_argument("data"); ap.add_argument("out", nargs="?")
    ap.add_argument("--raw", action="store_true"); ap.add_argument("--load", type=float, default=0.7)
    a = ap.parse_args()
    download(a.data) if a.what == "download" else run(a.data, a.out, a.raw, a.load)
