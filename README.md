# Chronos — Quantitative Liquidity Risk & Capital Optimization Engine

A C++20 event-driven market and cash-settlement simulator paired with a Python temporal-network stress engine and sample-average CVaR reserve allocator. This is a reproducible synthetic research prototype, not a calibrated market model or a production trading engine.

## Reproduced benchmark

The bundled seed-42 run processes **1,000,000 primary events**, 50 instruments and 100 institutions, with 699,265 delayed settlement obligations processed by a time-ordered priority queue. Ten time windows capture directed payment exposures. All cash plus segregated margin is conserved. The Python experiment evaluates 10,000 held-out scenarios per regime (30,000 total), independently of 128 calibration scenarios per regime.

| Synthetic stress regime | Equal reserves: mean shortage | Exposure proportional | CVaR optimized |
|---|---:|---:|---:|
| 2008-inspired credit freeze | 55,087.64 | 43,546.78 | 43,313.99 |
| 2020-inspired dash for cash | 67,689.63 | 58,891.31 | 58,830.25 |
| 2022-inspired margin shock | 82,527.56 | 75,999.70 | 76,038.87 |

Units are arbitrary synthetic cash units. The simple exposure-proportional policy is competitive with optimization; optimized CVaR95 is almost identical to that baseline. No consistent improvement over the strongest baseline is claimed. See `results/risk_results.csv` for CVaR95, mean, percentile and full-funding probability. The local release build measured approximately 5.25 million primary events/second (includes window snapshot output, excludes final output and Python risk analysis); this is environment-specific, not a latency or hardware-independent performance guarantee.

![Stress policy comparison](results/stress_comparison.png)

## Architecture

```mermaid
flowchart LR
 A[C++20 event generator] --> B[Trade obligations and margin calls]
 B --> C[Time-ordered cash settlement queue]
 C --> D[Institution balances and temporal exposures]
 D --> E[NetworkX directed graph snapshots]
 E --> F[Monte Carlo stress scenarios]
 F --> G[Sample-average CVaR linear program]
 F --> H[Held-out policy evaluation]
 G --> H
```

- Market generator: 50 prices with shared persistent factor plus idiosyncratic returns; 100 participants with deliberately heterogeneous activity. Stylized spread, positions, and incremental gross-position margin requirements.
- Settlement queue: payment obligations become due after 1–64 event ticks. Insufficient cash creates a recorded unpaid amount; no negative balances are permitted. Margin moves between cash and a segregated reserve.
- Temporal graph: aggregate directed obligations per window, with row-normalized weights, used to propagate funding demand shocks along creditors across three successive snapshots.
- Stress scenarios: synthetic credit freeze, common funding shock, and margin shock with distinct severity, common-factor loading, and propagation parameters. Historical labels describe inspiration only; no historical prices or transaction datasets are used.
- Reserve policy: optimize one nonnegative ex-ante allocation per assumed regime, compare with equal and exposure-proportional reserves under the same total budget. Independent calibration and evaluation random seeds.

For scenario s, demand d[s,i] and reserve x[i], define shortage L[s] = sum_i max(d[s,i] - x[i], 0). Minimize mean(L) + CVaR95(L) subject to sum(x) = B and x >= 0. The sparse HiGHS linear program introduces local shortage variables, a VaR threshold, and tail slack variables. CVaR evaluation handles fractional empirical tail mass. No gradients, training leakage or proprietary solvers are required.

## Reproduce

Requires Python 3.10+, a C++20 compiler and CMake 3.16+. From the repository root:

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --config Release
./build/chronos 1000000 42 results
python risk.py --train 128 --test 10000 --seed 123
python -m unittest discover -s tests
python plot_results.py
```

On Windows with Visual Studio's multi-config generator, use `./build/Release/chronos.exe`. Simulator arguments: number of primary events, seed, output directory. The benchmark CSVs can be regenerated without network access. Seeds reproduce the same random streams on the same standard-library implementation; C++ distribution algorithms may vary across platforms. Python optimizer choices can differ slightly across solver versions in degenerate cases.

## Files

- `src/main.cpp`: market, margin and settlement simulator; accounting invariants.
- `risk.py`: temporal graphs, scenario generator, sparse optimization and policy evaluation.
- `tests/test_risk.py`: tail-risk, budget, optimization and determinism checks.
- `plot_results.py`: benchmark visualization.
- `results/`: reproducible simulation summary, exposures, balances, stress and allocation results.
- `.github/workflows/ci.yml`: compile, test and smoke benchmark on GitHub Actions.

## Limitations and next steps

No exchange-order-book replay, queue priority, explicit matching, price impact, fees, asset delivery accounting, retry/default recovery, calibrated margin model, or historical crisis backtest. Trade events create intended positions and payment obligations even when later payments are short; unpaid amounts are recorded, not requeued. Risk scenarios approximate funding requirements rather than replay the simulator under each shock. The allocator is scenario-specific and static ex ante, not a rolling real-time treasury policy. The 128-path training sample is deliberately modest; test optimizer stability across seeds and larger training samples before drawing general conclusions. A proper empirical extension needs synchronized data, calibrated exposure and margin dynamics, out-of-sample regime tests, and latency profiling. The implementation was prepared with AI assistance; review and reproduce it before making personal research claims.
