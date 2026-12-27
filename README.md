# Same Mean, Same Variance, Longer Line

**Queues under Cox and Hawkes arrivals, with a test on real trades**

**Knowing how the variance of trade counts grows, at every window length, gets you about 80% of the way to knowing how long work will wait. Knowing it at one timescale gets you about a third.**

![One hour of Bitcoin trades against the same number of evenly random arrivals, with the simulated wait for each](figures/one_hour.png)

*One typical hour of BTCUSDT trades sent through a simulated server sized to be 70% busy on average. The trade times are real; the server, its speed and therefore the waits in seconds are invented.*

Trades arrive in clumps. Desks, exchanges and risk teams often summarise that with the variance of the count, or with a Hawkes "branching ratio" read as the share of trading that triggers itself. The question here is practical: **if you know those numbers, do you know how long work will wait?**

## The short answers

| Question | Answer from this study |
|---|---|
| Is the average rate enough to size a system? | No. Evenly random arrivals give about **2%** of the real wait. In a typical hour, about 8 minutes out of 60 arrive faster than a "70% busy" server can work. |
| Is the variance at one timescale enough? | No. About **36%** of the real wait. |
| Is the variance at every window length enough? | Mostly. About **80%** in the typical hour, with wide scatter from hour to hour. |
| Where does the waiting come from? | From swings lasting seconds to minutes. Shuffling trades within each second changes the wait by about **1%**. |

## Does a fitted Hawkes model show that trading feeds on itself?

Not from timestamps alone. The standard exponential Hawkes process has exactly the same probability law as a process driven by a hidden outside rate, according to a recent preprint that our numerical check agrees with. A branching ratio describes the pattern; it does not show what caused it.

## Who this is for

- **You run a gateway, risk check or data handler.** Average utilisation will mislead you. Look at variability over seconds to minutes, or replay recorded arrivals.
- **You use Hawkes models.** A kernel fitted at millisecond scale says little about a backlog that builds over seconds, and its fit is not evidence of causation.
- **You like queueing theory.** Two processes with identical mean and variance at every window length have provably different mean waits. See Part IV of the paper.

## Four terms

- **Poisson process:** arrivals scattered evenly at random at a fixed average rate.
- **Cox process:** a Poisson process whose rate is itself random, moved by something outside.
- **Hawkes process:** each arrival raises the chance of further arrivals for a while.
- **Variance curve:** how much the count in a window varies, plotted against the window's length.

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
