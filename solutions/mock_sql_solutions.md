# Solutions: mock_sql_timed

Worked solutions for the timed SQL mock. Read after your timed attempt.

## M1 (easy): Active in-store customers by region

```sql
SELECT s.region,
       COUNT(DISTINCT t.customer_id) AS n_customers
FROM transactions t
JOIN stores s ON s.store_id = t.store_id
WHERE t.status = 'approved'
  AND t.channel = 'in_store'
  AND t.txn_ts >= '2025-10-01' AND t.txn_ts < '2026-01-01'
GROUP BY s.region
```

**The trap:** `COUNT(customer_id)` counts transactions, not customers. Use `COUNT(DISTINCT ...)`. A half-open date range (`>= start AND < next start`) avoids losing the last day's timestamps.

## M2 (medium): Chargeback rate by payment method type

```sql
WITH tx AS (
    SELECT *
    FROM (SELECT t.*,
                 ROW_NUMBER() OVER (PARTITION BY txn_id ORDER BY txn_ts DESC) AS rn
          FROM transactions t) d
    WHERE rn = 1
)
SELECT pm.method_type,
       COUNT(*) AS n_txns,
       ROUND(100.0 * SUM(CASE WHEN cb.txn_id IS NOT NULL THEN 1 ELSE 0 END) / COUNT(*), 2) AS chargeback_pct
FROM tx
JOIN payment_methods pm ON pm.payment_method_id = tx.payment_method_id
LEFT JOIN (SELECT DISTINCT txn_id FROM chargebacks) cb ON cb.txn_id = tx.txn_id
WHERE tx.status = 'approved'
GROUP BY pm.method_type
```

**The trap:** Two traps: duplicate transaction rows, and re-filed chargebacks (two rows for one transaction) that fan out a LEFT JOIN and inflate both counts. Reduce chargebacks to one row per txn_id chargebacks per txn_id.

## M3 (medium): Days from signup to first purchase, by segment

```sql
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
```

**The trap:** `customers` has exact duplicate rows, so joining it directly counts some customers twice. Dedupe the dimension table first. Date subtraction is dialect-specific: MySQL uses `DATEDIFF(first_date, signup_date)`.

## M4 (medium): Monthly approved revenue and month-over-month change

```sql
WITH tx AS (
    SELECT *
    FROM (SELECT t.*,
                 ROW_NUMBER() OVER (PARTITION BY txn_id ORDER BY txn_ts DESC) AS rn
          FROM transactions t) d
    WHERE rn = 1
),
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
```

**The trap:** Without dedupe, exact duplicates add revenue twice and near-duplicates count both the original and the corrected amount. MySQL has no DATE_TRUNC: use `DATE_FORMAT(txn_ts, '%Y-%m-01')`.

## M5 (hard): Repeat declines within 30 minutes

```sql
WITH tx AS (
    SELECT *
    FROM (SELECT t.*,
                 ROW_NUMBER() OVER (PARTITION BY txn_id ORDER BY txn_ts DESC) AS rn
          FROM transactions t) d
    WHERE rn = 1
),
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
```

**The trap:** Some declines were later corrected to approved (a near-duplicate row with a later timestamp); counting the stale declined row overstates velocity. Exact duplicates also self-match in the join. MySQL interval syntax: `a.txn_ts - INTERVAL 30 MINUTE`.

## M6 (hard): Amount spike on a new device

```sql
WITH tx AS (
    SELECT *
    FROM (SELECT t.*,
                 ROW_NUMBER() OVER (PARTITION BY txn_id ORDER BY txn_ts DESC) AS rn
          FROM transactions t) d
    WHERE rn = 1
),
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
```

**The trap:** The default window frame includes the current row, so the spike inflates its own baseline. Use `ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING` to compare against history only.
