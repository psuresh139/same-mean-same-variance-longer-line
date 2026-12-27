"""Draw the figures from the outputs of theory.py and realdata.py.

    python3 figures.py RESULTS_DIR FIG_DIR [DATA_DIR]

RESULTS_DIR holds theory.json and distinct70.csv. With DATA_DIR (the downloaded records) the one-hour figure is drawn too.
"""
import csv, json, os, sys
import numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

runs, out = sys.argv[1:3]; os.makedirs(out, exist_ok=True)
BLUE, ORANGE, INK, SOFT = "#2a78d6", "#eb6834", "#0b0b0b", "#52514e"
plt.rcParams.update({"font.size": 10.5, "text.color": INK, "axes.labelcolor": SOFT, "xtick.color": SOFT, "ytick.color": SOFT,
                     "axes.edgecolor": "#c3c2b7", "figure.facecolor": "#fcfcfb", "axes.facecolor": "#fcfcfb",
                     "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False})

t = json.load(open(f"{runs}/theory.json")); T = t["T"]
fig, (a, b, c) = plt.subplots(1, 3, figsize=(11.5, 3.5), constrained_layout=True)
a.plot(T, t["variance"], color=INK, lw=2); a.set_title("Mean and variance: identical"); a.set_ylabel("variance of the count"); a.set_xlabel("window length")
b.plot(T, np.array(t["quiet_A"]) * 100, "-o", color=BLUE, lw=2, label="A: switching rate")
b.plot(T, np.array(t["quiet_B"]) * 100, "--o", color=ORANGE, lw=2, label="B: self-exciting")
b.set_title("Silences: different"); b.set_ylabel("chance of no arrival (%)"); b.set_xlabel("window length"); b.legend()
w = [t["wait_A"][0], t["wait_B"][0]]
c.bar(["A", "B"], w, color=[BLUE, ORANGE], width=0.55)
for i, v in enumerate(w): c.text(i, v + 0.1, f"{v:.2f}", ha="center")
c.set_ylim(0, 7.5); c.set_title("Mean wait: different"); c.set_ylabel("service times, 70% load")
fig.savefig(f"{out}/two_processes.png", dpi=160)

rows = list(csv.DictReader(open(f"{runs}/distinct70.csv")))
col = lambda k: np.array([float(r[k]) for r in rows])
real = col("real")
models = [("Poisson (evenly random)", "poisson"), ("Hawkes, one timescale", "hawkes"), ("Switching rate, one timescale", "switching"),
          ("Switching rates, nine timescales", "switching_many"), ("Log-normal rate, nine timescales", "lognormal_many")]
keeps = [0.01, 0.1, 1, 10, 60, 300]
fig, (a, b) = plt.subplots(1, 2, figsize=(11.5, 3.9), constrained_layout=True, gridspec_kw={"width_ratios": [1.25, 1]})
for i, (label, k) in enumerate(models):
    q = np.percentile(col(k) / real, [25, 50, 75]) * 100
    a.plot([q[0], q[2]], [i, i], color=BLUE, lw=2); a.plot(q[1], i, "o", color=BLUE, ms=9)
    a.text(q[1], i - 0.22, f"{q[1]:.0f}%", ha="center", va="bottom", fontsize=9.5)
a.set_yticks(range(len(models)), [m[0] for m in models]); a.invert_yaxis(); a.set_ylim(len(models) - 0.5, -0.7)
a.axvline(100, color=SOFT, lw=1, ls="--"); a.set_xlim(0, 115); a.set_xlabel("model wait as % of the real wait (median hour, quartiles)")
a.set_title("Match the variance curve: how much of the wait appears?")
q = np.array([np.percentile(col(f"keep_{w:g}s") / real, [25, 50, 75]) for w in keeps]) * 100
b.fill_between(keeps, q[:, 0], q[:, 2], color=BLUE, alpha=0.15, lw=0); b.plot(keeps, q[:, 1], "-o", color=BLUE, lw=2)
b.set_xscale("log"); b.set_xticks(keeps, ["10 ms", "0.1 s", "1 s", "10 s", "1 min", "5 min"]); b.minorticks_off()
b.axhline(100, color=SOFT, lw=1, ls="--"); b.set_ylim(0, 115); b.set_ylabel("% of the real wait")
b.set_xlabel("counts kept per window; order inside scrambled"); b.set_title("Which timescales create the wait?")
fig.savefig(f"{out}/real_trades.png", dpi=160)

if len(sys.argv) > 3:                                   # one typical hour and the line it builds
    import realdata
    btc = [r for r in rows if r["symbol"] == "BTCUSDT"]
    waits = np.array([float(r["real"]) for r in btc])
    pick = btc[int(np.argsort(waits)[len(waits) // 2])]          # the hour with the median wait
    for sym, day, hour, times in realdata.hours(sys.argv[3], False):
        if (sym, day, hour) == (pick["symbol"], pick["day"], int(pick["hour"])):
            break
    rng = np.random.default_rng(0); n = len(times); service = 0.7 * 3600 / n
    even = np.sort(rng.uniform(0, 3600, n)); work = rng.exponential(service, n)

    def delay(t):
        w = np.zeros(len(t))
        for i in range(1, len(t)):
            w[i] = max(0.0, w[i - 1] + work[i - 1] - (t[i] - t[i - 1]))
        return w

    edges = np.arange(0, 3601, 10); minutes = (edges[:-1] + 5) / 60
    fig, (a, b) = plt.subplots(2, 1, figsize=(11.5, 5.6), sharex=True, constrained_layout=True)
    for t, label, colour in ((times, "real trades", BLUE), (even, "same number, evenly random", ORANGE)):
        a.plot(minutes, np.histogram(t, edges)[0] / 10, color=colour, lw=1.4, label=label)
        b.plot(t / 60, delay(t), color=colour, lw=1.4, label=label)
    a.axhline(n / 3600 / 0.7, color=INK, lw=1, ls="--"); a.text(60, n / 3600 / 0.7, " capacity", va="center", fontsize=9.5)
    a.set_ylabel("arrivals per second"); a.legend(loc="upper left", ncol=2)
    a.set_title(f"One ordinary hour of Bitcoin trades ({day}, {hour:02d}:00 UTC): same total, much longer line (simulated server)", loc="left")
    b.set_ylabel("simulated wait (seconds)"); b.set_xlabel("minute of the hour"); b.set_xlim(0, 60); b.set_ylim(0)
    fig.savefig(f"{out}/one_hour.png", dpi=160)
