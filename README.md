# Same burstiness, different wait

**What trade-clustering statistics do, and do not, tell you about the line behind them**

Trades arrive in bursts. Desks, exchanges and risk teams often boil that down to a statistic: how variable the count is, or a Hawkes "branching ratio" read as the share of trading that triggers itself. This study asks a practical question about those numbers: **if you know them, do you know how long work will wait?**

![One hour of Bitcoin trades against the same number of evenly scattered arrivals](figures/one_hour.png)

*One typical hour of BTCUSDT trades sent through a simulated server sized to be 70% busy on average. The server and its speed are invented; the trade times are real.*

## The short answers

| Question | Answer from this study |
|---|---|
| Is average load enough to size a system? | No. With no bursts in the model you see about **2%** of the real wait. In a typical hour, about 8 minutes out of 60 arrive faster than a "70% busy" server can work. |
| Is one clustering number enough? | No. A model matched at a single timescale shows about **36%** of the real wait. |
| Is the full variance-against-window curve enough? | Mostly. About **80%** in the typical hour, with wide scatter from hour to hour. |
| Where does the waiting come from? | From swings lasting seconds to minutes. Shuffling trades within each second changes the wait by about **1%**. |
| Does a fitted Hawkes model show that trading feeds on itself? | Not from timestamps alone. The standard exponential version is mathematically identical to one driven by a hidden outside rate. |

**Read the paper: [paper.md](paper.md).** It starts in market terms and then gives the mathematics.

The per-hour results behind every table are in [results/](results/).

This is a small study on two crypto pairs over one week. It claims no new theorem and is not trading or capacity advice.

## Reproduce

CPU only. Tested with Python 3.13 and NumPy 1.26 and 2.5.

```sh
pip install -r requirements.txt
python3 -B theory.py results                                  # about 1 minute
python3 -B realdata.py download data                          # about 220 MB from data.binance.vision
python3 -B realdata.py run data results/distinct70.csv        # about 5 minutes
python3 -B realdata.py run data results/distinct50.csv --load 0.5
python3 -B realdata.py run data results/distinct90.csv --load 0.9
python3 -B realdata.py run data results/raw70.csv --raw
python3 -B figures.py results figures data
```

Trade records are downloaded, checked against Binance's published checksums, and not redistributed here. Simulations are seeded; last digits can differ between library versions.

## License

[MIT](LICENSE)
