# Cheat sheet: last-night review

## Window functions

```sql
fn(...) OVER (PARTITION BY k ORDER BY t ROWS BETWEEN 6 PRECEDING AND CURRENT ROW)
```

| need | use |
|---|---|
| one row per key, no ties | `ROW_NUMBER() OVER (PARTITION BY k ORDER BY t DESC, id DESC)` then `WHERE rn = 1` in an outer query |
| top N keeping ties | `RANK()` (gaps: 1,1,3) or `DENSE_RANK()` (no gaps: 1,1,2); say which in the write-up |
| previous / next row | `LAG(x) OVER (PARTITION BY k ORDER BY t)`, `LEAD(x, 1, default)` |
| running total | `SUM(x) OVER (PARTITION BY k ORDER BY t ROWS UNBOUNDED PRECEDING)` |
| moving average, 7 rows | `AVG(x) OVER (... ROWS BETWEEN 6 PRECEDING AND CURRENT ROW)` |
| percent of total | `100.0 * x / SUM(x) OVER ()` or `OVER (PARTITION BY g)` |
| first / last in group | `FIRST_VALUE(x) OVER (PARTITION BY k ORDER BY t)`; for `LAST_VALUE` add `ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING` |
| median | `PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY x)` (PostgreSQL, DuckDB; not MySQL) |

- Default frame with `ORDER BY` is `RANGE UNBOUNDED PRECEDING ... CURRENT ROW`: rows tied on the
  order key are summed together. Use `ROWS` when you want row-by-row running totals.
- You cannot filter on a window result in the same `SELECT`. Wrap it in a CTE or subquery.
  `QUALIFY` is DuckDB/Snowflake/BigQuery only.
- Gaps and islands: `day - ROW_NUMBER() OVER (PARTITION BY k ORDER BY day)` is constant inside
  a run of consecutive days. Group by it.
- Velocity (N events in M minutes): self-join on `b.ts BETWEEN a.ts - INTERVAL '10 minutes' AND a.ts`
  and count, or `COUNT(*) OVER (PARTITION BY k ORDER BY ts RANGE BETWEEN INTERVAL '10 minutes' PRECEDING AND CURRENT ROW)`.

## NULL rules

- `NULL = NULL` is unknown, not true. `WHERE x = NULL` returns nothing. Use `IS NULL`.
- `x NOT IN (subquery)` returns no rows if the subquery has any NULL. Use `NOT EXISTS`
  or `LEFT JOIN ... WHERE right.key IS NULL`.
- `COUNT(*)` counts rows, `COUNT(col)` skips NULLs, `COUNT(DISTINCT col)` skips NULLs and dupes.
- `SUM`, `AVG`, `MIN`, `MAX` skip NULLs. `AVG(x)` is not `SUM(x) / COUNT(*)`. If NULL means 0,
  say so and use `AVG(COALESCE(x, 0))`. `SUM` of all NULLs is NULL, not 0.
- NULL join keys never match, not even each other.
- A `WHERE right.col = ...` filter after a `LEFT JOIN` turns it into an inner join. Put the
  condition in `ON`.
- `GROUP BY` puts all NULLs in one group. `ORDER BY` puts NULLs last in PostgreSQL and DuckDB
  ascending, first in MySQL and SQL Server. Be explicit: `ORDER BY x IS NULL, x` or `NULLS LAST`.
- Divide by zero: `a / NULLIF(b, 0)`. Integer division: `100.0 * a / b`.
- `CASE WHEN x <> 'a'` is false for NULL x. Conditions on nullable columns need a NULL branch.

## Duplicates

- Exact duplicates: `SELECT DISTINCT *`, or `ROW_NUMBER() OVER (PARTITION BY every_col)`.
- Latest row per key: `ROW_NUMBER() OVER (PARTITION BY id ORDER BY ts DESC)`, keep `rn = 1`.
  Add a tie-break column so the pick is deterministic.
- Check a key before joining on it: `SELECT k, COUNT(*) FROM t GROUP BY k HAVING COUNT(*) > 1`.

## Join fan-out

Joining a one-row-per-transaction table to a many-rows-per-transaction table (chargebacks,
line items) repeats each transaction. Then `SUM(amount)` double counts.
Fix: aggregate the many side first, or use `EXISTS`, or `COUNT(DISTINCT txn_id)`.
Sanity check: row count before and after the join.

## pandas equivalents

| SQL | pandas |
|---|---|
| `WHERE` | `df[df.status.eq("approved")]`, `df.query("amount > 100")` |
| `GROUP BY ... HAVING` | `g = df.groupby("k").agg(n=("id", "size"), s=("x", "sum")); g[g.n > 5]` |
| `COUNT(*)` / `COUNT(col)` / `COUNT(DISTINCT)` | `"size"` / `"count"` / `"nunique"` |
| `SUM(CASE WHEN ...)` | `df.assign(f=df.x.eq("a")).groupby("k").f.sum()` |
| `LEFT JOIN` | `a.merge(b, on="k", how="left", validate="many_to_one")` |
| anti join | `m = a.merge(b[["k"]].drop_duplicates(), how="left", indicator=True); m[m._merge == "left_only"]` |
| `ROW_NUMBER` latest per key | `df.sort_values("ts").drop_duplicates("id", keep="last")` |
| `RANK` / `DENSE_RANK` | `groupby("g").x.rank(method="min" / "dense", ascending=False)` |
| `LAG` | `df.sort_values("ts").groupby("k").x.shift(1)` |
| running total | `groupby("k").x.cumsum()` |
| moving average | `groupby("k").x.transform(lambda s: s.rolling(7, min_periods=1).mean())` |
| time-window count | `s.set_index("ts").groupby("k").x.rolling("10min").count()` |
| per-group stat on each row | `groupby("k").x.transform("mean")` |
| percent of total | `100 * df.x / df.groupby("g").x.transform("sum")` |
| pivot | `pd.pivot_table(df, index="a", columns="b", values="x", aggfunc="sum", fill_value=0)` |
| month | `df.ts.dt.to_period("M")` or `df.ts.dt.strftime("%Y-%m")` |

pandas gotchas: `groupby` drops NaN keys unless `dropna=False`. `mean()` skips NaN.
`merge` on a NaN key does match NaN in pandas (unlike SQL): drop NaN keys first.
`value_counts()` drops NaN unless `dropna=False`.

## Time series

- Split by time, never at random: train on weeks before a cutoff, test on the weeks after.
- Cross-validation: expanding-window folds (`TimeSeriesSplit`), each fold tests on the future.
- Lag and rolling features: `groupby(series).shift(1)` first, then roll, so the current value
  never leaks in. Lags are per series: shift inside the group.
- Missing periods: reindex each series to a complete weekly range before computing lags, or
  `shift(52)` does not mean "52 weeks ago".
- Baselines to beat: last value, seasonal naive (same week last year), moving average.
- Metrics: MAE (units, robust), RMSE (punishes big misses), MAPE (undefined at zero, blows up on
  small actuals), WAPE = `sum(|err|) / sum(actual)` (good default for demand). Report against a
  baseline.

## Metrics for imbalanced data (fraud rate around 1 to 2 percent)

- Accuracy is useless: predicting "not fraud" for everything scores 98 percent.
- Precision = of flagged, how many are fraud. Recall = of fraud, how many we flagged.
- PR-AUC (average precision) moves with the base rate and shows performance on the rare class.
  ROC-AUC looks high even when precision at any useful threshold is poor.
- Pick the threshold from costs: flag if `p * fraud_loss > (1 - p) * review_cost`, or fix a
  review budget (top k percent) and report precision and recall at it.
- Use stratified or time-based splits; class weights or threshold tuning beat blind resampling.
- Leakage watch: anything known only after the transaction (chargeback date, later status,
  future aggregates) cannot be a feature.

## SQL dialects

| | MySQL 8 | PostgreSQL | SQL Server |
|---|---|---|---|
| first N rows | `LIMIT 10` | `LIMIT 10` | `SELECT TOP 10` / `OFFSET 0 ROWS FETCH NEXT 10 ROWS ONLY` |
| to date | `DATE(ts)` | `ts::date` / `CAST(ts AS DATE)` | `CAST(ts AS DATE)` |
| month start | `DATE_FORMAT(ts, '%Y-%m-01')` | `DATE_TRUNC('month', ts)` | `DATEFROMPARTS(YEAR(ts), MONTH(ts), 1)` |
| add interval | `ts - INTERVAL 10 MINUTE` | `ts - INTERVAL '10 minutes'` | `DATEADD(minute, -10, ts)` |
| date diff, days | `DATEDIFF(b, a)` | `b::date - a::date` | `DATEDIFF(day, a, b)` |
| seconds between | `TIMESTAMPDIFF(SECOND, a, b)` | `EXTRACT(EPOCH FROM b - a)` | `DATEDIFF(second, a, b)` |
| string concat | `CONCAT(a, b)` | `a \|\| b` or `CONCAT` | `a + b` or `CONCAT` |
| NULL-safe equals | `a <=> b` | `a IS NOT DISTINCT FROM b` | `(a = b OR (a IS NULL AND b IS NULL))` |
| median | none built in (window trick) | `PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY x)` | `PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY x) OVER ()` |
| integer division | `/` gives decimal, `DIV` truncates | `/` truncates on ints | `/` truncates on ints |

## Project write-up template (aim for 150 to 250 words)

1. **Approach.** One or two sentences: the problem as you framed it and the plan.
2. **Cleaning.** What you found (duplicates, NULLs, orphans, outliers) and what you did, with counts.
3. **Features.** The few that matter and why; confirm none use information from after the event.
4. **Model and metric.** Model choice and why; metric chosen for the class balance or business
   cost; baseline compared against; validation split (time-based if time matters).
5. **Results.** The number on held-out data, against the baseline, plus one sentence on what it means.
6. **With more time.** Two or three concrete next steps.

Write it in plain sentences. Name trade-offs. A short honest explanation beats a long one.
