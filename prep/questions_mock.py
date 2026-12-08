"""Questions for the timed SQL mock. Worked solutions are written out in
solutions/mock_sql_solutions.md; these copies are what check() compares to."""

from .core import register

NBM = "mock_sql_timed"

DEDUP = """WITH tx AS (
    SELECT *
    FROM (SELECT t.*,
                 ROW_NUMBER() OVER (PARTITION BY txn_id ORDER BY txn_ts DESC) AS rn
          FROM transactions t) d
    WHERE rn = 1
)"""

QUESTIONS = [
    dict(
        id="m1", kind="sql", nb=NBM, level="easy", minutes=4,
        title="Active in-store customers by region",
        prompt="For each store `region`, count the distinct customers (non-NULL `customer_id`) with at least one "
               "approved in-store transaction in October to December 2025. Return regions with at least one such "
               "customer.",
        columns=["region", "n_customers"], ordered=False,
        solution="""
SELECT s.region,
       COUNT(DISTINCT t.customer_id) AS n_customers
FROM transactions t
JOIN stores s ON s.store_id = t.store_id
WHERE t.status = 'approved'
  AND t.channel = 'in_store'
  AND t.txn_ts >= '2025-10-01' AND t.txn_ts < '2026-01-01'
GROUP BY s.region
""",
        naive="""
SELECT s.region, COUNT(t.customer_id) AS n_customers
FROM transactions t JOIN stores s ON s.store_id = t.store_id
WHERE t.status = 'approved' AND t.channel = 'in_store'
  AND t.txn_ts >= '2025-10-01' AND t.txn_ts < '2026-01-01'
GROUP BY s.region
""",
        trap="`COUNT(customer_id)` counts transactions, not customers. Use `COUNT(DISTINCT ...)`. A half-open date "
             "range (`>= start AND < next start`) avoids losing the last day's timestamps.",
        hint="Customers, not transactions.",
    ),
    dict(
        id="m2", kind="sql", nb=NBM, level="medium", minutes=6,
        title="Chargeback rate by payment method type",
        prompt="Deduplicate transactions first: keep the latest row per `txn_id` by `txn_ts`. Among approved "
               "deduplicated transactions with a non-NULL `payment_method_id`, compute per `method_type` the number "
               "of transactions and the percent that have at least one chargeback (any reason), rounded to 2 decimals.",
        columns=["method_type", "n_txns", "chargeback_pct"], ordered=False,
        solution=DEDUP + """
SELECT pm.method_type,
       COUNT(*) AS n_txns,
       ROUND(100.0 * SUM(CASE WHEN cb.txn_id IS NOT NULL THEN 1 ELSE 0 END) / COUNT(*), 2) AS chargeback_pct
FROM tx
JOIN payment_methods pm ON pm.payment_method_id = tx.payment_method_id
LEFT JOIN (SELECT DISTINCT txn_id FROM chargebacks) cb ON cb.txn_id = tx.txn_id
WHERE tx.status = 'approved'
GROUP BY pm.method_type
""",
        naive="""
SELECT pm.method_type, COUNT(*) AS n_txns,
       ROUND(100.0 * COUNT(c.chargeback_id) / COUNT(*), 2) AS chargeback_pct
FROM transactions t
JOIN payment_methods pm ON pm.payment_method_id = t.payment_method_id
LEFT JOIN chargebacks c ON c.txn_id = t.txn_id
WHERE t.status = 'approved'
GROUP BY pm.method_type
""",
        trap="Two traps: duplicate transaction rows, and re-filed chargebacks (two rows for one transaction) that "
             "fan out a LEFT JOIN and inflate both counts. Reduce chargebacks to one row per txn_id chargebacks per txn_id.",
        hint="How many chargeback rows can one transaction have?",
    ),
    dict(
        id="m3", kind="sql", nb=NBM, level="medium", minutes=6,
        title="Days from signup to first purchase, by segment",
        prompt="For each customer in `customers` with at least one approved transaction, find the days between "
               "`signup_date` and the date of their first approved transaction. Return the average per `segment` "
               "(show NULL segment as `'unknown'`), rounded to 2 decimals, plus the number of customers. "
               "Each customer counts once.",
        columns=["segment", "n_customers", "avg_days_to_first"], ordered=False,
        solution="""
WITH cust AS (
    SELECT DISTINCT customer_id, signup_date, segment FROM customers
),
first_txn AS (
    SELECT customer_id, MIN(CAST(txn_ts AS DATE)) AS first_date
    FROM transactions
    WHERE status = 'approved'
    GROUP BY customer_id
)
SELECT COALESCE(c.segment, 'unknown') AS segment,
       COUNT(*) AS n_customers,
       ROUND(AVG(f.first_date - c.signup_date), 2) AS avg_days_to_first
FROM cust c
JOIN first_txn f ON f.customer_id = c.customer_id
GROUP BY COALESCE(c.segment, 'unknown')
""",
        naive="""
WITH first_txn AS (
    SELECT customer_id, MIN(CAST(txn_ts AS DATE)) AS first_date
    FROM transactions WHERE status = 'approved' GROUP BY customer_id
)
SELECT COALESCE(c.segment, 'unknown') AS segment, COUNT(*) AS n_customers,
       ROUND(AVG(f.first_date - c.signup_date), 2) AS avg_days_to_first
FROM customers c JOIN first_txn f ON f.customer_id = c.customer_id
GROUP BY COALESCE(c.segment, 'unknown')
""",
        trap="`customers` has exact duplicate rows, so joining it directly counts some customers twice. Dedupe the "
             "dimension table first. Date subtraction is dialect-specific: MySQL uses `DATEDIFF(first_date, signup_date)`.",
        hint="Is customer_id unique in customers?",
    ),
    dict(
        id="m4", kind="sql", nb=NBM, level="medium", minutes=6,
        title="Monthly approved revenue and month-over-month change",
        prompt="Using deduplicated transactions (latest row per `txn_id` by `txn_ts`), compute total approved "
               "`amount` per calendar month of 2025 and the percent change from the previous month, both rounded "
               "to 2 decimals. The first month's change is NULL. Order by month.",
        columns=["month", "revenue", "mom_pct"], ordered=True,
        solution=DEDUP + """,
monthly AS (
    SELECT DATE_TRUNC('month', txn_ts) AS month, SUM(amount) AS revenue
    FROM tx
    WHERE status = 'approved'
    GROUP BY DATE_TRUNC('month', txn_ts)
)
SELECT CAST(month AS DATE) AS month,
       ROUND(revenue, 2) AS revenue,
       ROUND(100.0 * (revenue - LAG(revenue) OVER (ORDER BY month))
             / LAG(revenue) OVER (ORDER BY month), 2) AS mom_pct
FROM monthly
ORDER BY month
""",
        naive="""
WITH monthly AS (
    SELECT DATE_TRUNC('month', txn_ts) AS month, SUM(amount) AS revenue
    FROM transactions WHERE status = 'approved' GROUP BY DATE_TRUNC('month', txn_ts)
)
SELECT CAST(month AS DATE) AS month, ROUND(revenue, 2) AS revenue,
       ROUND(100.0 * (revenue - LAG(revenue) OVER (ORDER BY month)) / LAG(revenue) OVER (ORDER BY month), 2) AS mom_pct
FROM monthly ORDER BY month
""",
        trap="Without dedupe, exact duplicates add revenue twice and near-duplicates count both the original and "
             "the corrected amount. MySQL has no DATE_TRUNC: use `DATE_FORMAT(txn_ts, '%Y-%m-01')`.",
        hint="Check transactions for repeated txn_id values.",
    ),
    dict(
        id="m5", kind="sql", nb=NBM, level="hard", minutes=7,
        title="Repeat declines within 30 minutes",
        prompt="Using deduplicated transactions (latest row per `txn_id`), find customers (non-NULL `customer_id`) "
               "who had 3 or more declined transactions within any 30-minute window (a decline and the declines in "
               "the 30 minutes before it, inclusive). Return each such customer with the largest number of declines "
               "seen in one such window. Order by `max_declines_30m` descending, then `customer_id`.",
        columns=["customer_id", "max_declines_30m"], ordered=True,
        solution=DEDUP + """,
declines AS (
    SELECT customer_id, txn_id, txn_ts FROM tx
    WHERE status = 'declined' AND customer_id IS NOT NULL
),
windows AS (
    SELECT a.customer_id, a.txn_id, COUNT(*) AS n_in_window
    FROM declines a
    JOIN declines b
      ON b.customer_id = a.customer_id
     AND b.txn_ts BETWEEN a.txn_ts - INTERVAL '30 minutes' AND a.txn_ts
    GROUP BY a.customer_id, a.txn_id
)
SELECT customer_id, MAX(n_in_window) AS max_declines_30m
FROM windows
GROUP BY customer_id
HAVING MAX(n_in_window) >= 3
ORDER BY max_declines_30m DESC, customer_id
""",
        naive="""
WITH declines AS (
    SELECT customer_id, txn_id, txn_ts FROM transactions
    WHERE status = 'declined' AND customer_id IS NOT NULL
),
windows AS (
    SELECT a.customer_id, a.txn_id, COUNT(*) AS n_in_window
    FROM declines a JOIN declines b ON b.customer_id = a.customer_id
     AND b.txn_ts BETWEEN a.txn_ts - INTERVAL '30 minutes' AND a.txn_ts
    GROUP BY a.customer_id, a.txn_id
)
SELECT customer_id, MAX(n_in_window) AS max_declines_30m FROM windows
GROUP BY customer_id HAVING MAX(n_in_window) >= 3
ORDER BY max_declines_30m DESC, customer_id
""",
        trap="Some declines were later corrected to approved (a near-duplicate row with a later timestamp); counting "
             "the stale declined row overstates velocity. Exact duplicates also self-match in the join. "
             "MySQL interval syntax: `a.txn_ts - INTERVAL 30 MINUTE`.",
        hint="Is every declined row still declined?",
    ),
    dict(
        id="m6", kind="sql", nb=NBM, level="hard", minutes=8,
        title="Amount spike on a new device",
        prompt="Using deduplicated transactions (latest row per `txn_id`), consider approved online transactions "
               "with a non-NULL `customer_id` and `amount`, in time order per customer. Flag a transaction when "
               "(1) it is the customer's first transaction on that `device_id`, (2) the customer has at least 3 "
               "earlier approved online transactions, and (3) its `amount` is more than 3 times the average amount "
               "of those earlier transactions. Return `txn_id`, `customer_id`, `amount`, and `prior_avg` "
               "(rounded to 2 decimals), ordered by `txn_id`.",
        columns=["txn_id", "customer_id", "amount", "prior_avg"], ordered=True,
        solution=DEDUP + """,
online AS (
    SELECT txn_id, customer_id, device_id, txn_ts, amount,
           ROW_NUMBER() OVER (PARTITION BY customer_id, device_id ORDER BY txn_ts, txn_id) AS device_seq,
           COUNT(*) OVER (PARTITION BY customer_id ORDER BY txn_ts, txn_id
                          ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS n_prior,
           AVG(amount) OVER (PARTITION BY customer_id ORDER BY txn_ts, txn_id
                             ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS prior_avg
    FROM tx
    WHERE status = 'approved' AND channel = 'online'
      AND customer_id IS NOT NULL AND amount IS NOT NULL
)
SELECT txn_id, customer_id, amount, ROUND(prior_avg, 2) AS prior_avg
FROM online
WHERE device_seq = 1 AND n_prior >= 3 AND amount > 3 * prior_avg
ORDER BY txn_id
""",
        naive="""
WITH online AS (
    SELECT txn_id, customer_id, device_id, txn_ts, amount,
           ROW_NUMBER() OVER (PARTITION BY customer_id, device_id ORDER BY txn_ts, txn_id) AS device_seq,
           COUNT(*) OVER (PARTITION BY customer_id ORDER BY txn_ts, txn_id) AS n_prior,
           AVG(amount) OVER (PARTITION BY customer_id ORDER BY txn_ts, txn_id) AS prior_avg
    FROM transactions
    WHERE status = 'approved' AND channel = 'online' AND customer_id IS NOT NULL AND amount IS NOT NULL
)
SELECT txn_id, customer_id, amount, ROUND(prior_avg, 2) AS prior_avg FROM online
WHERE device_seq = 1 AND n_prior >= 3 AND amount > 3 * prior_avg ORDER BY txn_id
""",
        trap="The default window frame includes the current row, so the spike inflates its own baseline. Use "
             "`ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING` to compare against history only.",
        hint="Does your average include the transaction you are testing?",
    ),
]

register(QUESTIONS)
