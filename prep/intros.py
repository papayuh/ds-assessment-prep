"""Header text and setup cell for each generated notebook."""

SQL_SETUP = '''from prep import sql, check

# every table is already loaded into DuckDB; try:
sql("SELECT * FROM transactions LIMIT 5")'''

PANDAS_SETUP = '''import pandas as pd
import numpy as np
from prep import load, check

# each function receives fresh DataFrames named after its parameters
transactions, customers = load("transactions", "customers")
transactions.head()'''

HOW = """**How to use:** write your answer in the code cell, run it, and `check` prints `PASS` or a hint
(row count off, column mismatch, an example wrong row). It never shows the solution. The
collapsed *Solution and the trap* block under each question has the answer and the edge case
it tests. Open it only after an honest attempt."""

INTROS = {
    "01_sql_joins_aggregations": dict(
        header=f"""# 01. SQL: joins and aggregations

Inner, left and anti joins, join fan-out, GROUP BY with HAVING, conditional aggregation,
COUNT variants, self-joins and CTEs, on a synthetic retail fraud-and-risk dataset.
SQL runs in DuckDB; write portable SQL (it should also run on PostgreSQL and MySQL 8).

{HOW}

**Tables:**""",
        tables=["customers", "transactions", "chargebacks", "payment_methods", "devices", "stores"],
        setup=SQL_SETUP,
    ),
}

INTROS["02_sql_window_functions"] = dict(
    header=f"""# 02. SQL: window functions

ROW_NUMBER, RANK, DENSE_RANK, LAG/LEAD, running totals, window frames, percent of total,
first/last value, gaps and islands, streaks, velocity rules, month-over-month change,
cohort retention and percentiles. Portable SQL only (no QUALIFY).

{HOW}

**Tables:**""",
    tables=["customers", "transactions", "chargebacks", "payment_methods", "devices", "stores"],
    setup=SQL_SETUP,
)

INTROS["03_sql_nulls_duplicates_edge_cases"] = dict(
    header=f"""# 03. SQL: NULLs, duplicates and edge cases

The questions most people get wrong on a timed screen: NOT IN with NULLs, COUNT variants,
AVG over NULLs, NULLs in join keys and ORDER BY, divide by zero, exact and near duplicates,
latest row per key, ties.

{HOW}

**Tables:**""",
    tables=["customers", "transactions", "chargebacks", "payment_methods", "devices", "stores"],
    setup=SQL_SETUP,
)

INTROS["04_pandas_core"] = dict(
    header=f"""# 04. pandas core

groupby, merge, rolling and expanding windows, rank, dedupe, NULL handling, pivot and dates.
Each answer is a function that takes the tables it names as parameters and returns a DataFrame.

{HOW}

**Tables:**""",
    tables=["customers", "transactions", "chargebacks", "payment_methods", "devices", "stores"],
    setup=PANDAS_SETUP,
)

INTROS["05_pandas_timeseries_forecasting"] = dict(
    header=f"""# 05. pandas: time series and forecasting

resample, lag features, time-based splits, a seasonal-naive baseline and forecast error
metrics, mostly on the store-item weekly sales table.

{HOW}

**Tables:**""",
    tables=["weekly_sales", "stores", "transactions"],
    setup=PANDAS_SETUP.replace('transactions, customers = load("transactions", "customers")\ntransactions.head()',
                               'weekly_sales = load("weekly_sales")\nweekly_sales.head()'),
)

INTROS["06_stats_ml_multiple_choice"] = dict(
    header="""# 06. Stats and ML: multiple choice

25 questions on hypothesis tests, p-values, error types, base rates, metrics for imbalanced
data, thresholds and costs, leakage, validation for time series, bias and variance,
regularization, sampling, stationarity and forecast metrics.

Type one letter in each cell and run it. Aim for about one minute per question. The
collapsed block under each question explains the answer.""",
    setup="from prep import check",
)

INTROS["mock_sql_timed"] = dict(
    header="""# Timed mock: SQL (35 minutes, 6 questions)

Rules: restart the kernel, keep the solutions closed, run the next cell to start the clock,
and stop when `time_left()` says time is up. No notes. `check` still tells you PASS or not,
as a test platform's sample cases would. Budget about 5 minutes per question and skip
anything that stalls you; come back if time remains.

Deduplicated transactions, where a question asks for them, means the latest row per
`txn_id` by `txn_ts`.

Worked solutions: `solutions/mock_sql_solutions.md`.

**Tables:**""",
    tables=["customers", "transactions", "chargebacks", "payment_methods", "devices", "stores"],
    setup='''from prep import sql, check, start_clock, time_left

start_clock(35)''',
    inline_solutions=False,
    footer="""## Done

Run `time_left()`, note how many passed, then read `solutions/mock_sql_solutions.md`.
For each miss, write one line on what you would do differently.""",
)
