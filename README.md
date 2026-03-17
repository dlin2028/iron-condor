# Iron Condor Options Trading Algorithm

An algorithmic options trading strategy built on [QuantConnect LEAN](https://github.com/QuantConnect/Lean) that trades SPY (S&P 500 ETF) using an **Iron Condor** strategy. The algorithm dynamically manages positions based on implied volatility and price thresholds, rebuilding individual spread legs when the underlying price moves too far in one direction.

---

## Table of Contents

- [Strategy Overview](#strategy-overview)
- [How It Works](#how-it-works)
- [File Structure](#file-structure)
- [Prerequisites](#prerequisites)
- [Configuration](#configuration)
- [Running a Backtest](#running-a-backtest)
- [Key Parameters](#key-parameters)

---

## Strategy Overview

An **Iron Condor** is a neutral options strategy that profits when the underlying asset stays within a bounded price range. It is constructed from four options contracts:

| Leg | Type | Position |
|-----|------|----------|
| Long Put | OTM put at lower strike | Buy |
| Short Put | OTM put slightly above long put | Sell |
| Short Call | OTM call at upper strike | Sell |
| Long Call | OTM call slightly above short call | Buy |

The maximum profit is collected when SPY expires between the two short strikes. The long options cap the maximum loss.

---

## How It Works

### Entry

A new Iron Condor is entered when the previous position has expired (past the expiry date). The algorithm:

1. Finds the nearest available expiration date within 3 weeks.
2. Calculates put and call strikes using a volatility-scaled standard deviation (`jasonstd`) of 1.5σ from the current price.
3. If the current SPY price is more than 7% below its all-time high, a special **"ten percent" mode** shifts the call spread higher to account for mean-reversion potential.
4. Sizes the position based on `trading_money` (tracked separately from portfolio cash).

### Position Management (Thresholds)

The `jasonthreshold` class monitors price movement after entry:

- **Destroy Right (call spread):** Triggered when the current price rises above `threshold_max` (1σ above entry price) *and* the projected price exceeds `threshold_max_2` (1.5σ above entry price). The call spread is liquidated immediately.
- **Destroy Left (put spread):** Triggered when the current price falls below `threshold_min` (1σ below entry price) *and* the projected price falls below `threshold_min_2` (1.5σ below entry price). The put spread is liquidated immediately.

### Rebuilding

After a leg is destroyed, the algorithm schedules a rebuild on the following trading day (4 hours after market open), provided the market has not moved more than 1% from the open. The rebuilt leg reuses the same expiration date with freshly calculated strikes.

### Implied Volatility Estimation

The algorithm maintains a rolling 20-day queue of implied volatility (IV) estimates calculated via the **Black-Scholes-Merton (BSM)** bisection method (`formulas.py`). The IV is computed by averaging the IVs of four ATM options interpolated from two nearby expiration dates. The working volatility used for strike selection is `max(queue_iv, 0.12)`, ensuring a floor of 12%.

---

## File Structure

```
iron-condor/
├── main.py              # Main QCAlgorithm class (Ironshit); entry, exit, and lifecycle logic
├── formulas.py          # BSM pricing, implied vol bisection, strike calculation helpers
├── threshold.py         # Abstract base class defining the threshold interface
├── jasonthreshold.py    # Concrete threshold implementation using 1σ / 1.5σ bands
└── research.ipynb       # QuantConnect research notebook for exploratory data analysis
```

### `main.py`

Contains the `Ironshit` class (subclass of `QCAlgorithm`). Key methods:

- `Initialize` – sets up the algorithm, schedules end-of-day and midnight events, warms up the IV queue.
- `EnterIronCondor` – constructs and submits the full Iron Condor order.
- `FindIronCondorLeft` / `FindIronCondorRight` – locate the correct option contracts for each spread leg.
- `DestroyIronCondorLeft` / `DestroyIronCondorRight` – liquidate one spread leg.
- `RebuildIronCondorLeft` / `RebuildIronCondorRight` – reconstruct a destroyed leg the next trading day.
- `update_queue` – calculates and enqueues a fresh IV estimate each day.
- `OnData` – main event handler; checks thresholds and triggers entry/exit.

### `formulas.py`

- `bsm_price` – Black-Scholes-Merton European option pricing.
- `implied_vol` – Bisection-method IV solver.
- `get_iv` – Averages IV across four nearby ATM options.
- `jasonstd` – Annualised standard deviation in dollar terms: `price × vol × √(days/252)`.
- `getCallSpread` / `getPutSpread` – Compute short/long strikes for each spread leg.

### `threshold.py`

Abstract base class (`threshold`) that defines the interface all threshold implementations must follow:
`OnEnterIronCondor`, `OnDestroyIronCondorLeft`, `OnDestroyIronCondorRight`, `OnRebuildIronCondorLeft`, `OnRebuildIronCondorRight`, `GetThresholdLeft`, `GetThresholdRight`, `EndOfDayUpdate`, `OnDataUpdate`.

### `jasonthreshold.py`

Concrete implementation of `threshold`. Sets `threshold_min` / `threshold_max` at ±1σ and `threshold_min_2` / `threshold_max_2` at ±1.5σ from entry price. Triggers a destroy when the price breaches *both* bands simultaneously.

---

## Prerequisites

- [QuantConnect LEAN CLI](https://www.lean.io/docs/v2/lean-cli/getting-started/installation) installed and configured.
- Docker (required by LEAN CLI for local backtesting).
- Python 3.8+.

Install the LEAN CLI:

```bash
pip install lean
lean login
```

---

## Configuration

Edit the parameters in `main.py → Initialize` to customise the backtest:

| Parameter | Default | Description |
|-----------|---------|-------------|
| `SetStartDate` | 2016-01-01 | Backtest start date |
| `SetEndDate` | 2017-01-13 | Backtest end date |
| `SetCash` | $1,000,000 | Starting portfolio cash |
| `trading_money` | $10,000 | Capital allocated per Iron Condor |
| `days_to_expiry` | 30 | Target days to expiry when entering |
| `turtle` | 0.5 | Position sizing multiplier |
| `five` | 5 | Divisor in quantity calculation |

Strike width between short and long legs is controlled by `strike_delta = 5` in `formulas.py`.

---

## Running a Backtest

1. Initialise a LEAN project (if not already done):

   ```bash
   lean project-create iron-condor --language python
   ```

2. Copy the algorithm files into the project directory.

3. Pull the required data (SPY equity + options):

   ```bash
   lean data download --dataset "US Equity Security Master" --ticker SPY
   lean data download --dataset "US Equity Option Universe" --ticker SPY
   ```

4. Run the backtest:

   ```bash
   lean backtest iron-condor
   ```

5. Results (equity curve, charts, order fills) are saved to `iron-condor/backtests/`.

The algorithm also plots a **Summary** chart (underlying price, condor entry/exit events, threshold bands) and a **JasonSHit** chart (trading P&L and rolling IV queue) visible in the LEAN backtest report.

---

## Key Parameters

| Symbol | Formula | Meaning |
|--------|---------|---------|
| `jasonstd(S, T, σ)` | `S × σ × √(T/252)` | Dollar 1-std-dev move over T trading days |
| `outside_std` | `1.5` | Multiplier for short strike placement |
| `strike_delta` | `5` | Points between short and long strike |
| `volatility_const` | `0.12` | Minimum IV floor (12%) |