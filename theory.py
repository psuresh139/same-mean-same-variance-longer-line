"""Two arrival processes with the same mean and count variance, and different queues.

    python3 theory.py OUT_DIR        (numpy, scipy, numba; about a minute)

Time is in units of the mean service time; arrival rate 0.7.
  A: rate switches between 0 and 1.45 (a two-state Cox process).
  B: exponential Hawkes process, mu 0.35, each event adds 0.5 exp(-t) to the rate.
B is also a Cox process, with the hidden rate given by Petrillo (arXiv:2612.26908, Prop. 2.1).
"""
import json, os, sys
import numpy as np
from numba import njit
from scipy.integrate import quad, solve_ivp
from scipy.linalg import expm

trapezoid = getattr(np, "trapezoid", None) or np.trapz       # renamed in NumPy 2

M, MU, K, BETA = 0.7, 0.35, 0.5, 1.0                 # mean rate; Hawkes background, jump, decay
HIGH, DECAY = 1.45, BETA - K                          # A: high rate and relaxation rate
UP = DECAY * M / HIGH; DOWN = DECAY - UP

Psi = lambda v: BETA / K * (1 + K * v) * np.log1p(K * v) - K * v
Phi = lambda v: BETA * MU / K * np.log1p(K * v)


def cox_hidden(T, s):
    "E[s^N(0,T]] for B's hidden-rate description"
    sol = solve_ivp(lambda t, y: [(1 - s) - Psi(y[0]), Phi(y[0])], (0, T), [0, 0], rtol=1e-12, atol=1e-14)
    v, integral = sol.y[:, -1]
    return np.exp(-integral - quad(lambda z: Phi(z) / Psi(z), 1e-14, v, epsabs=1e-14)[0])


def cluster(T, s, h=0.002, U=40.0):
    "the same quantity from B's family-tree (self-exciting) description, computed independently"
    n, dec = int(round(T / h)), np.exp(-BETA * h)
    g = np.empty(n + 1); g[0] = s; C = 0.0
    for i in range(1, n + 1):
        x = g[i - 1]
        for _ in range(40):
            Ci = C * dec + 0.5 * h * K * ((1 - g[i - 1]) * dec + (1 - x)); x = s * np.exp(-Ci)
        C, g[i] = Ci, x
    H = np.empty(int(round(U / h)) + 1); H[0] = np.exp(-C); E = 0.0
    for j in range(1, len(H)):
        x, base = H[j - 1], C * np.exp(-BETA * j * h)
        for _ in range(30):
            Ej = E * dec + 0.5 * h * K * ((1 - H[j - 1]) * dec + (1 - x)); x = np.exp(-Ej - base)
        E, H[j] = Ej, x
    return np.exp(-MU * (trapezoid(1 - g, dx=h) + trapezoid(1 - H, dx=h)))


def two_state(T, s):
    "E[s^N(0,T]] for A"
    Q = np.array([[-UP, UP], [DOWN, -DOWN]]); start = np.array([DOWN, UP]) / DECAY
    return start @ expm((Q - (1 - s) * np.diag([0, HIGH])) * T) @ np.ones(2)


def variance(T):
    "variance of the number of arrivals in a window: identical for A and B"
    A = M * (HIGH - M)
    return M * T + 2 * A * (DECAY * T + np.expm1(-DECAY * T)) / DECAY**2


@njit(cache=True)
def arrivals_a(n, high, up, down, seed):
    np.random.seed(seed); out = np.empty(n); t = 0.0; on = np.random.random() < up / (up + down); i = 0
    while i < n:
        if on:
            flip = np.random.exponential(1 / down); gap = np.random.exponential(1 / high)
            while gap < flip and i < n:
                t += gap; flip -= gap; out[i] = t; i += 1; gap = np.random.exponential(1 / high)
            t += flip
        else:
            t += np.random.exponential(1 / up)
        on = not on
    return out


@njit(cache=True)
def arrivals_b(n, mu, k, beta, seed):
    np.random.seed(seed); out = np.empty(n); t = 0.0; extra = 0.0; i = 0
    while i < n:                                      # Ogata thinning: the rate only falls between events
        top = mu + extra; gap = np.random.exponential(1 / top); t += gap; extra *= np.exp(-beta * gap)
        if np.random.random() * top <= mu + extra:
            out[i] = t; i += 1; extra += k
    return out


@njit(cache=True)
def queue(t, seed, skip):
    "mean wait and share of arrivals who find the server idle"
    np.random.seed(seed); w = total = 0.0; idle = 0; prev = np.random.exponential(1.0)
    for i in range(1, len(t)):
        w = max(0.0, w + prev - (t[i] - t[i - 1])); prev = np.random.exponential(1.0)
        if i >= skip:
            total += w; idle += w == 0
    return total / (len(t) - skip), idle / (len(t) - skip)


if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    res = {"T": [], "cluster_vs_hidden_max_abs_difference": 0.0}
    for T in (0.5, 1, 2, 3, 5, 7, 10):
        for s in (0.0, 0.5):
            a, b = cluster(T, s), cox_hidden(T, s)
            res["cluster_vs_hidden_max_abs_difference"] = max(res["cluster_vs_hidden_max_abs_difference"], abs(a - b))
        res["T"].append(T)
    res["quiet_A"] = [two_state(T, 0) for T in res["T"]]; res["quiet_B"] = [cox_hidden(T, 0) for T in res["T"]]
    res["variance"] = [variance(T) for T in res["T"]]
    n, reps = 2_000_000, 200
    a = np.array([queue(arrivals_a(n, HIGH, UP, DOWN, r), 10_000 + r, 20_000) for r in range(reps)])
    b = np.array([queue(arrivals_b(n, MU, K, BETA, 20_000 + r), 10_000 + r, 20_000) for r in range(reps)])
    for name, x in (("A", a), ("B", b)):
        res[f"wait_{name}"] = [x[:, 0].mean(), 1.96 * x[:, 0].std(ddof=1) / reps**0.5]
        res[f"idle_{name}"] = x[:, 1].mean()
    res["wait_A_exact"] = (13 + 601**0.5) / 6
    res["gap_lower_bound"] = (25 - 601**0.5) / 6
    json.dump(res, open(os.path.join(out, "theory.json"), "w"), indent=1)
    for k_, v in res.items():
        print(k_, np.round(v, 5) if isinstance(v, list) else v)
