# Same Mean, Same Variance, Longer Line

**Queues under Cox and Hawkes arrivals, with a test on real trades**

## In brief

Anything that processes market events one at a time, such as a gateway, a risk check, a matching step or a data handler, builds a line when events arrive faster than it can work. Trades cluster, so lines form far more often than the average rate suggests.

We asked how much of that line can be predicted from how the mean and variance of trade counts behave, using a week of public Bitcoin and Ether trades and a little queueing theory.

- **The mean says almost nothing.** Evenly random arrivals at the same average rate give about 2% of the real wait.
- **One number is not enough.** Matching clustering at one timescale gives about a third.
- **The whole curve gets close, not all the way.** Matching how variability grows from 10 milliseconds to 6 minutes gives about 80% in a typical hour.
- **Slow swings matter, fast ones hardly do.** The order of trades within a second changes almost nothing.
- **Clustering is not evidence of causation.** A common model of self-triggering trades cannot be told apart, from timestamps, from one where outside conditions move the pace.

![One hour of Bitcoin trades](figures/one_hour.png)

*A typical hour. Blue: real trade times. Orange: the same number of arrivals scattered evenly at random. Both go to one simulated server sized to be 70% busy on average; its service times are invented.*

## Part I. The market question

### Trades come in clusters

That markets have a clock of their own is an old idea. [Clark (1973)](https://doi.org/10.2307/1913889) modelled price changes as running on a random "trading clock", and [Engle and Russell (1998)](https://doi.org/10.2307/2999632) built a model for the irregular time between transactions. Two families of models describe the clustering:

| | **Outside rate** (Cox process) | **Self-triggering** (Hawkes process) |
|---|---|---|
| Story | The pace changes for outside reasons, such as news or a large order being worked. Trades follow the pace. | Each trade makes further trades more likely for a while. |
| Typical reading | Activity is *driven*. | Activity is *reflexive*: the market reacts to itself. |

### The reflexivity debate

The Hawkes "branching ratio" estimates the share of events caused by earlier events. Using E-mini S&P 500 futures, [Filimonov and Sornette (2012)](https://arxiv.org/abs/1201.3572) reported that the share attributable to outside information fell from about 70% in 1998 to under 30% since 2007. [Hardiman, Bercot and Bouchaud (2013)](https://arxiv.org/abs/1302.1405) studied the same contract and found the ratio close to one in every period, so that reflexivity had not risen; what had shrunk was the timescale. [Filimonov and Sornette (2015)](https://arxiv.org/abs/1308.6756) replied that shifts in regime can push the estimate to near one even when nothing triggers anything. [Bacry, Mastromatteo and Muzy (2015)](https://arxiv.org/abs/1502.04592) survey the wider use of Hawkes models in finance.

So there are two open-looking questions: *which story is true*, and *does it matter for anything you operate?* This note is mostly about the second, and has one sharp thing to say about the first.

## Part II. What real trades show

### Setup

- **Data.** Binance spot aggregate trades, BTCUSDT and ETHUSDT, 14 to 20 December 2026: 336 hours, typically 5 distinct instants per second. Records with the same microsecond count as one arrival, because one large order creates several.
- **The line.** Each hour goes through one server, first come first served, with random service times sized so the hour's load is 70%. This stresses the arrival pattern. It does not measure any exchange's delays.
- **The models.** For each hour we measure the *variance curve*: how much the trade count varies relative to its average, for windows from 10 ms to 6 minutes. We build artificial arrival streams with the same curve and send them through the same server.

### Finding 1: the curve helps, if you use all of it

![Share of the real wait reproduced by each model](figures/real_trades.png)

| Model wait as a share of the real wait (median hour) | 50% load | 70% load | 90% load |
|---|---:|---:|---:|
| Evenly random (Poisson) | 2% | 2% | 2% |
| Hawkes, one timescale | 50% | 35% | 31% |
| Switching rate, one timescale | 49% | 36% | 33% |
| Switching rates, nine timescales | 74% | 82% | 90% |
| Log-normal rate, nine timescales | 76% | 80% | 85% |

A single exponential timescale misses the variance curve by about 45%, and its line is about a third as long as the real one at 70% load. Two very different nine-timescale constructions, on-off switches and a smoothly varying log-normal pace, fit the curve to within about 5% and agree with each other on average. At 70% load, resampling whole symbol-days gives 95% intervals of 80 to 87% and 77 to 81%.

"On average" matters. For the switching model the middle half of hours runs from about 60% to 100%, and in three hours out of four the real line is longer. In about half of hours the two constructions differ by more than 20%. **The variance curve narrows the answer. It does not fix it.**

### Finding 2: the slow swings do the damage

Keep the number of trades in every window, scatter them evenly inside it, and replay:

| Share of the real wait that remains | 50% load | 70% load | 90% load |
|---|---:|---:|---:|
| Counts kept per 1 second | 96% | 99% | 100% |
| per 10 seconds | 81% | 94% | 99% |
| per 1 minute | 46% | 81% | 94% |
| per 5 minutes | 6% | 41% | 81% |

The order of trades inside a second barely matters. The busier the server, the slower the swings that decide the outcome.

This bears on the reflexivity debate. When we fit a one-timescale Hawkes model to each hour, its triggering typically dies out in about **0.03 seconds**. Whatever it captures at that speed, this kind of line hardly notices.

### Finding 3: the same picture without merging records

Counting every record separately doubles the arrival rate and lengthens the waits, but the pattern holds: 31% with one timescale, 83% and 76% with nine, and 99% when only the order within each second is scrambled.

## Part III. What to take to the desk

1. **Do not size from average utilisation.** At "70% busy", about one minute in eight is over capacity in a typical hour.
2. **Look at variability at the timescale of your backlog**, seconds to minutes here, not at the microstructure timescale.
3. **Treat a single branching ratio or clustering score as a description, not a capacity input.**
4. **Replay recorded arrivals when the answer matters.** It needs no model of the clustering, and at these loads timestamps good to one second came close.
5. **Do not read causation into a fit.** Part IV shows why.

## Part IV. The mathematics

### Two processes with one spectrum

Time is measured in mean service times. One server, unlimited room, first come first served, exponential service with mean 1, arrival rate m = 0.7.

- **A, switching rate.** A hidden two-state Markov chain sets the arrival rate to 0 or H = 1.45. It moves up at rate u = 7/29 and down at rate 1/2 − u.
- **B, self-exciting.** A Hawkes process with intensity $\lambda_t = 0.35 + \sum_{t_i \lt t} 0.5\,e^{-(t-t_i)}$.

Both have mean rate 0.7 and rate covariance $A e^{-|t|/2}$ with A = 0.525. So the number of arrivals in a window of length T has the same variance for both, for every T:

$$\mathrm{Var}\,N(T) = mT + \frac{2A}{k^2}\left(kT - 1 + e^{-kT}\right), \qquad k = \tfrac12 .$$

![Identical variance, different silences, different waits](figures/two_processes.png)

### Why the waits differ

Let V be unfinished work, X the arrival intensity (for A, the hidden rate) and $x_0 = E[X \mid V = 0]$ its mean while the server is idle. In a stationary system every expected rate of change is zero. Applying this to V shows that the server is idle a fraction 1 − m of the time. Applying it to V², X and VX then gives

$$W = \frac{m}{1-m} + \frac{A}{mk(1-m)} - \frac{m - x_0}{mk} = \frac{22}{3} - \frac{0.7 - x_0}{0.35},$$

where W is the mean wait per arrival. In both cases the same constant A appears, by different routes: for A it is the variance of X, while for B it is the variance of X (0.175) plus a term 0.5 m (0.35) that arises because V and X jump together.

Everything the variance curve determines has gone into the constants. **The one remaining unknown is x₀: how fast work is arriving while the server rests.**

- **B.** The intensity never drops below its background 0.35. So $x_0 \ge 0.35$ and $W_B \ge 19/3 \approx 6.333$.
- **A.** The two-state generator can be solved exactly. With $d = (19+\sqrt{601})/40$, the idle probability of the high state is u/d, so $x_0 = Hu/d$ and $W_A = (13+\sqrt{601})/6 \approx 6.2526$.

Hence $W_B - W_A \ge (25-\sqrt{601})/6 \approx 0.081$. Simulation (200 runs of 2 million arrivals each) gives $W_A = 6.252 \pm 0.006$, matching the formula, and $W_B = 6.572 \pm 0.008$: a gap of 0.32, about 5%.

### The self-exciting process is also an outside-rate process

A December 2026 preprint by [Petrillo](https://arxiv.org/abs/2612.26908), not yet peer reviewed, shows that a stationary linear Hawkes process is a Cox process exactly when its kernel is zero or exponential, and constructs the hidden rate. We checked the construction for process B: the probability generating function of interval counts, computed once from the Hawkes family-tree description and once from the hidden-rate description, agrees to within $10^{-7}$ for windows up to 10 service times.

So A and B are *both* hidden-rate processes, and the gap between them comes from their probability laws, not from "feedback against outside influence". And no amount of timestamp data can show that an exponential Hawkes process is self-exciting. Calling it reflexive needs information beyond the times.

### Numerical methods

- **Variance curve.** For window w in an hour of length T we use the count variance divided by its mean, F(w). Subtracting the hour's own average removes $(w/T)^2\,\mathrm{Var}\,N(T)$, so for a rate covariance $\sum_i A_i e^{-k_i|t|}$,

$$E\,F(w) \approx \left(1-\tfrac{w}{T}\right) + \sum_i \frac{2A_i}{mk_i}\left[g(k_i w) - \tfrac{w}{T}\,g(k_i T)\right], \qquad g(x) = 1 - \frac{1-e^{-x}}{x}.$$

  It is linear in the weights, which are fitted by non-negative least squares on relative error.
- **Generators.** Hawkes by its family tree; switching rates as independent on-off sources; the log-normal rate by circulant embedding on a 5 ms grid. Each generator was checked against this formula and matches it, typically within 0.3%.
- **Queue.** Lindley's recursion. Model figures are averages over 8 simulated hours per real hour; each path's load is set from its own arrival count.

## Limits

- The theoretical gap is small, about 5%, for one parameter choice and load.
- Two crypto pairs, one venue, one week. Nothing is claimed about equities, futures or other venues.
- Models are fitted to the same hour they are judged on, which favours them.
- Service times are random and invented. A real system has several stages, batching and priorities.
- Real hours trend; the fit treats each as a stretch of a stationary process. Fitting only to windows up to 60 seconds left the nine-timescale results about the same (83% and 84%) but lowered the one-timescale result from about 35% to 25%: a single fitted timescale depends on the range you show it.

## What is not new

Hawkes showed in [1971](https://doi.org/10.1093/biomet/58.1.83) that a self-exciting and a doubly stochastic process can share second-order statistics. [Jung and Lee (2026)](https://arxiv.org/abs/2610.19428) develop the identification problem, with an application to crypto transactions. Fitting switching-rate models to traffic statistics to predict queues goes back at least to [Heffes and Lucantoni (1986)](https://doi.org/10.1109/JSAC.1986.1146393), and shuffling recorded arrivals to find which timescales drive a queue follows [Erramilli, Narayan and Willinger (1996)](https://doi.org/10.1109/90.491008), who did it for network packets. What this note offers is those ideas put side by side on recent trade data.
