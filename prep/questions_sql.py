"""SQL questions for notebooks 01-03. Reference solutions are portable SQL
(PostgreSQL / MySQL 8 / DuckDB): no QUALIFY, no DuckDB-only functions.

Fields: id, kind, nb, level, minutes, title, prompt, ordered, solution, trap,
hint, naive (a plausible wrong answer the self-test proves fails).
"""

from .core import register

NB1 = "01_sql_joins_aggregations"
NB2 = "02_sql_window_functions"
NB3 = "03_sql_nulls_duplicates_edge_cases"

LATEST = """latest AS (
  SELECT txn_id, customer_id, store_id, payment_method_id, device_id, channel, txn_ts, amount, status, decline_reason
  FROM (SELECT t.*, ROW_NUMBER() OVER (PARTITION BY txn_id ORDER BY txn_ts DESC) AS rn FROM transactions t) x
  WHERE rn = 1
)"""

DEDUPE = ("Dedupe transactions first: keep one row per `txn_id`, the row with the latest `txn_ts` "
          "(exact duplicates collapse and corrected re-sends replace the earlier row).")

QUESTIONS = [
    dict(
        id="q01", kind="sql", nb=NB1, level="easy", minutes=3,
        title="Approved spend by channel",
        prompt="For each `channel`, return the number of approved transaction rows and their total `amount`, "
               "rounded to 2 decimals. Treat the table as-is (no dedupe yet).",
        columns=["channel", "n_txns", "total_amount"],
        ordered=False,
        solution="""
SELECT channel,
       COUNT(*)              AS n_txns,
       ROUND(SUM(amount), 2) AS total_amount
FROM transactions
WHERE status = 'approved'
GROUP BY channel
""",
        trap="Warm-up. `SUM` skips NULL amounts, `COUNT(*)` does not, so `n_txns` counts rows with a NULL amount too.",
        hint="Filter on status before grouping.",
        naive="""
SELECT channel, COUNT(*) AS n_txns, ROUND(SUM(amount), 2) AS total_amount
FROM transactions GROUP BY channel
""",
    ),    dict(
        id="q02", kind="sql", nb=NB1, level="easy", minutes=3,
        title="Customers per segment",
        prompt="`customers.csv` contains exact duplicate rows. For each `segment`, return the number of distinct "
               "customers. Customers with a NULL segment form their own group labelled `unknown`.",
        columns=["segment", "n_customers"],
        ordered=False,
        solution="""
SELECT COALESCE(segment, 'unknown')  AS segment,
       COUNT(DISTINCT customer_id)   AS n_customers
FROM customers
GROUP BY COALESCE(segment, 'unknown')
""",
        trap="`COUNT(*)` counts the 8 duplicated customer rows twice. A NULL segment is its own group unless you label it.",
        hint="Count something that is unique per customer, not rows.",
        naive="""
SELECT COALESCE(segment, 'unknown') AS segment, COUNT(*) AS n_customers
FROM customers GROUP BY COALESCE(segment, 'unknown')
""",
    ),
    dict(
        id="q03", kind="sql", nb=NB1, level="easy", minutes=4,
        title="Chargebacks by reason",
        prompt="For each chargeback `reason` (NULL reason labelled `unknown`), return `n_filings` (rows in "
               "`chargebacks`) and `n_txns` (distinct transactions charged back). Some transactions were re-filed, "
               "so the two numbers differ.",
        columns=["reason", "n_filings", "n_txns"],
        ordered=False,
        solution="""
SELECT COALESCE(reason, 'unknown')  AS reason,
       COUNT(*)                     AS n_filings,
       COUNT(DISTINCT txn_id)       AS n_txns
FROM chargebacks
GROUP BY COALESCE(reason, 'unknown')
""",
        trap="25 chargebacks were re-filed, so there are two rows per txn_id. Counting rows overstates the number of "
             "charged-back transactions.",
        hint="One transaction can have more than one chargeback row.",
        naive="""
SELECT COALESCE(reason, 'unknown') AS reason, COUNT(*) AS n_filings, COUNT(*) AS n_txns
FROM chargebacks GROUP BY COALESCE(reason, 'unknown')
""",
    ),
    dict(
        id="q04", kind="sql", nb=NB1, level="medium", minutes=7,
        title="Chargeback dollars by channel without fan-out",
        prompt=DEDUPE + " Then, for each `channel`, return the number of charged-back transactions (`n_txns`) and "
               "the total chargeback dollars (`cb_dollars`, rounded to 2 decimals). Count each transaction's "
               "chargeback once: re-filed rows carry the same `cb_amount`, so take one amount per `txn_id`. "
               "Ignore transactions with no chargeback.",
        columns=["channel", "n_txns", "cb_dollars"],
        ordered=False,
        solution=f"""
WITH {LATEST},
cb AS (
  SELECT txn_id, MAX(cb_amount) AS cb_amount
  FROM chargebacks
  GROUP BY txn_id
)
SELECT l.channel,
       COUNT(*)                     AS n_txns,
       ROUND(SUM(cb.cb_amount), 2)  AS cb_dollars
FROM latest l
JOIN cb ON cb.txn_id = l.txn_id
GROUP BY l.channel
""",
        trap="Joining transactions to raw chargebacks fans out: re-filed rows double count both the txn and the "
             "dollars, and duplicated transaction rows do the same. Collapse each side to one row per txn_id "
             "before joining.",
        hint="Make both sides unique on txn_id before you join.",
        naive="""
SELECT t.channel, COUNT(*) AS n_txns, ROUND(SUM(c.cb_amount), 2) AS cb_dollars
FROM transactions t JOIN chargebacks c ON c.txn_id = t.txn_id
GROUP BY t.channel
""",
    ),
    dict(
        id="q05", kind="sql", nb=NB1, level="hard", minutes=12,
        title="Chargeback rate by customer segment",
        prompt=DEDUPE + " Also dedupe `customers` (it has exact duplicate rows). Use only transactions with "
               "`status = 'approved'` whose customer exists in `customers` (inner join; guests and unknown "
               "customers drop out). For each `segment` (NULL labelled `unknown`) return `n_approved_txns`, "
               "`n_chargebacks` (approved transactions that have at least one chargeback row) and `cb_rate_pct` = "
               "100 * n_chargebacks / n_approved_txns, rounded to 2 decimals.",
        columns=["segment", "n_approved_txns", "n_chargebacks", "cb_rate_pct"],
        ordered=False,
        solution=f"""
WITH {LATEST},
cust AS (SELECT DISTINCT customer_id, segment FROM customers),
cb   AS (SELECT DISTINCT txn_id FROM chargebacks)
SELECT COALESCE(c.segment, 'unknown')                    AS segment,
       COUNT(*)                                          AS n_approved_txns,
       COUNT(cb.txn_id)                                  AS n_chargebacks,
       ROUND(100.0 * COUNT(cb.txn_id) / COUNT(*), 2)     AS cb_rate_pct
FROM latest l
JOIN cust c ON c.customer_id = l.customer_id
LEFT JOIN cb ON cb.txn_id = l.txn_id
WHERE l.status = 'approved'
GROUP BY COALESCE(c.segment, 'unknown')
""",
        trap="Three fan-outs at once: duplicate customer rows, duplicate transaction rows and re-filed chargebacks. "
             "Each must be collapsed to one row per key before the joins, or the rate is distorted.",
        hint="Build three unique-per-key CTEs, then join them.",
        naive="""
SELECT COALESCE(c.segment, 'unknown') AS segment,
       COUNT(*) AS n_approved_txns,
       COUNT(cb.txn_id) AS n_chargebacks,
       ROUND(100.0 * COUNT(cb.txn_id) / COUNT(*), 2) AS cb_rate_pct
FROM transactions t
JOIN customers c ON c.customer_id = t.customer_id
LEFT JOIN chargebacks cb ON cb.txn_id = t.txn_id
WHERE t.status = 'approved'
GROUP BY COALESCE(c.segment, 'unknown')
""",
    ),
    dict(
        id="q06", kind="sql", nb=NB1, level="medium", minutes=5,
        title="Customers who never transacted (anti join)",
        prompt="Using `customers` (dedupe it) and `transactions` as-is, count the customers that have no row in "
               "`transactions` at all, per `segment` (NULL labelled `unknown`). Return `segment` and `n_customers`.",
        columns=["segment", "n_customers"],
        ordered=False,
        solution="""
SELECT COALESCE(c.segment, 'unknown')  AS segment,
       COUNT(DISTINCT c.customer_id)   AS n_customers
FROM customers c
LEFT JOIN transactions t ON t.customer_id = c.customer_id
WHERE t.txn_id IS NULL
GROUP BY COALESCE(c.segment, 'unknown')
""",
        trap="Anti join: LEFT JOIN then keep the unmatched rows. `NOT IN (SELECT customer_id FROM transactions)` "
             "returns nothing because transactions.customer_id contains NULLs.",
        hint="Keep the rows where the right side did not match.",
        naive="""
SELECT COALESCE(segment, 'unknown') AS segment, COUNT(DISTINCT customer_id) AS n_customers
FROM customers
WHERE customer_id NOT IN (SELECT customer_id FROM transactions)
GROUP BY COALESCE(segment, 'unknown')
""",
    ),
    dict(
        id="q07", kind="sql", nb=NB1, level="medium", minutes=6,
        title="Decline rate by store with HAVING",
        prompt="Use `transactions` as-is. For in-store rows only (`store_id` is not NULL), per `store_id` return "
               "`n_rows`, `n_declined` (rows with status `declined`) and `decline_rate_pct` = 100 * n_declined / "
               "n_rows, rounded to 2 decimals. Keep only stores with at least 1300 rows.",
        columns=["store_id", "n_rows", "n_declined", "decline_rate_pct"],
        ordered=False,
        solution="""
SELECT store_id,
       COUNT(*)                                                      AS n_rows,
       SUM(CASE WHEN status = 'declined' THEN 1 ELSE 0 END)          AS n_declined,
       ROUND(100.0 * SUM(CASE WHEN status = 'declined' THEN 1 ELSE 0 END) / COUNT(*), 2) AS decline_rate_pct
FROM transactions
WHERE store_id IS NOT NULL
GROUP BY store_id
HAVING COUNT(*) >= 1300
""",
        trap="Conditional aggregation with SUM(CASE ...) keeps all rows in the denominator. Filtering to declined "
             "in WHERE makes the rate 100%. Online rows have a NULL store and form a big NULL group that passes "
             "HAVING unless you exclude it.",
        hint="Put the status test inside the aggregate, and the size test in HAVING.",
        naive="""
SELECT store_id, COUNT(*) AS n_rows,
       SUM(CASE WHEN status = 'declined' THEN 1 ELSE 0 END) AS n_declined,
       ROUND(100.0 * SUM(CASE WHEN status = 'declined' THEN 1 ELSE 0 END) / COUNT(*), 2) AS decline_rate_pct
FROM transactions
GROUP BY store_id
HAVING COUNT(*) >= 1300
""",
    ),
    dict(
        id="q08", kind="sql", nb=NB1, level="medium", minutes=6,
        title="Distinct customers per region and store format",
        prompt="Join `transactions` (as-is, approved rows only) to `stores`. For each `region` and `store_format` "
               "return `n_rows` (approved rows) and `n_customers` (distinct non-NULL `customer_id`).",
        columns=["region", "store_format", "n_rows", "n_customers"],
        ordered=False,
        solution="""
SELECT s.region, s.store_format,
       COUNT(*)                     AS n_rows,
       COUNT(DISTINCT t.customer_id) AS n_customers
FROM transactions t
JOIN stores s ON s.store_id = t.store_id
WHERE t.status = 'approved'
GROUP BY s.region, s.store_format
""",
        trap="`COUNT(customer_id)` ignores NULLs but still counts repeat visits; only COUNT(DISTINCT ...) gives "
             "customers. The inner join also silently drops online rows (NULL store_id).",
        hint="Rows and customers are different counts.",
        naive="""
SELECT s.region, s.store_format, COUNT(*) AS n_rows, COUNT(t.customer_id) AS n_customers
FROM transactions t JOIN stores s ON s.store_id = t.store_id
WHERE t.status = 'approved'
GROUP BY s.region, s.store_format
""",
    ),
    dict(
        id="q09", kind="sql", nb=NB1, level="medium", minutes=7,
        title="Gift card added after a credit card (self-join)",
        prompt="Find customers who have a `gift_card` payment method created strictly later than one of their own "
               "`credit_card` methods (self-join `payment_methods`). Return each `customer_id` once.",
        columns=["customer_id"],
        ordered=False,
        solution="""
SELECT DISTINCT g.customer_id
FROM payment_methods g
JOIN payment_methods c
  ON c.customer_id = g.customer_id
 AND c.method_type = 'credit_card'
WHERE g.method_type = 'gift_card'
  AND g.created_at > c.created_at
""",
        trap="A self-join pairs every gift card with every earlier credit card, so customers with several cards "
             "appear several times. Return DISTINCT customers.",
        hint="Alias the same table twice and join on customer_id.",
        naive="""
SELECT g.customer_id
FROM payment_methods g
JOIN payment_methods c ON c.customer_id = g.customer_id AND c.method_type = 'credit_card'
WHERE g.method_type = 'gift_card' AND g.created_at > c.created_at
""",
    ),
    dict(
        id="q10", kind="sql", nb=NB1, level="hard", minutes=12,
        title="Foreign cards on emulator devices",
        prompt=DEDUPE + " Keep approved online transactions. Join to `payment_methods` and `devices`. For each "
               "`card_country` other than `US`, return `n_txns`, `n_emulator` (transactions on a device with "
               "`is_emulator = 1`), `n_unknown` (device `is_emulator` is NULL) and `total_amount` (sum of amount, "
               "rounded to 2 decimals).",
        columns=["card_country", "n_txns", "n_emulator", "n_unknown", "total_amount"],
        ordered=False,
        solution=f"""
WITH {LATEST}
SELECT pm.card_country,
       COUNT(*)                                                 AS n_txns,
       SUM(CASE WHEN d.is_emulator = 1 THEN 1 ELSE 0 END)       AS n_emulator,
       SUM(CASE WHEN d.is_emulator IS NULL THEN 1 ELSE 0 END)   AS n_unknown,
       ROUND(SUM(l.amount), 2)                                  AS total_amount
FROM latest l
JOIN payment_methods pm ON pm.payment_method_id = l.payment_method_id
JOIN devices d          ON d.device_id = l.device_id
WHERE l.status = 'approved'
  AND l.channel = 'online'
  AND pm.card_country <> 'US'
GROUP BY pm.card_country
""",
        trap="`COUNT(is_emulator)` counts every non-NULL flag (0 and 1), not the emulators. Use SUM(CASE ...). "
             "Duplicate transaction rows would also inflate every number.",
        hint="Count the flag = 1 case explicitly.",
        naive=f"""
WITH {LATEST}
SELECT pm.card_country, COUNT(*) AS n_txns, COUNT(d.is_emulator) AS n_emulator,
       SUM(CASE WHEN d.is_emulator IS NULL THEN 1 ELSE 0 END) AS n_unknown,
       ROUND(SUM(l.amount), 2) AS total_amount
FROM latest l
JOIN payment_methods pm ON pm.payment_method_id = l.payment_method_id
JOIN devices d ON d.device_id = l.device_id
WHERE l.status = 'approved' AND l.channel = 'online' AND pm.card_country <> 'US'
GROUP BY pm.card_country
""",
    ),
    dict(
        id="q11", kind="sql", nb=NB1, level="medium", minutes=8,
        title="Share of customers with an approved purchase, by segment",
        prompt="Dedupe `customers`. For each `segment` (NULL labelled `unknown`) return `n_customers`, "
               "`n_with_approved` (customers with at least one approved row in `transactions`, as-is) and "
               "`pct_with_approved` = 100 * n_with_approved / n_customers, rounded to 2 decimals. Customers with no "
               "transactions must still be counted in `n_customers`.",
        columns=["segment", "n_customers", "n_with_approved", "pct_with_approved"],
        ordered=False,
        solution="""
WITH cust AS (SELECT DISTINCT customer_id, segment FROM customers)
SELECT COALESCE(c.segment, 'unknown')                       AS segment,
       COUNT(DISTINCT c.customer_id)                        AS n_customers,
       COUNT(DISTINCT t.customer_id)                        AS n_with_approved,
       ROUND(100.0 * COUNT(DISTINCT t.customer_id) / COUNT(DISTINCT c.customer_id), 2) AS pct_with_approved
FROM cust c
LEFT JOIN transactions t
  ON t.customer_id = c.customer_id AND t.status = 'approved'
GROUP BY COALESCE(c.segment, 'unknown')
""",
        trap="Put the status test in the ON clause of a LEFT JOIN. In WHERE it removes the unmatched customers "
             "and turns the left join into an inner join.",
        hint="Where does the filter on the right table belong in a left join?",
        naive="""
WITH cust AS (SELECT DISTINCT customer_id, segment FROM customers)
SELECT COALESCE(c.segment, 'unknown') AS segment,
       COUNT(DISTINCT c.customer_id) AS n_customers,
       COUNT(DISTINCT t.customer_id) AS n_with_approved,
       ROUND(100.0 * COUNT(DISTINCT t.customer_id) / COUNT(DISTINCT c.customer_id), 2) AS pct_with_approved
FROM cust c LEFT JOIN transactions t ON t.customer_id = c.customer_id
WHERE t.status = 'approved'
GROUP BY COALESCE(c.segment, 'unknown')
""",
    ),
    dict(
        id="q12", kind="sql", nb=NB2, level="easy", minutes=5,
        title="Most recent approved transaction per customer",
        prompt="Use `transactions` as-is. For customers with `customer_id` from 1 to 200, return the most recent "
               "approved transaction of each customer: `customer_id`, `txn_id`, `amount`. Only approved rows are "
               "candidates. Break timestamp ties with the larger `txn_id`. One row per customer.",
        columns=["customer_id", "txn_id", "amount"],
        ordered=False,
        solution="""
SELECT customer_id, txn_id, amount
FROM (
  SELECT customer_id, txn_id, amount,
         ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY txn_ts DESC, txn_id DESC) AS rn
  FROM transactions
  WHERE status = 'approved' AND customer_id BETWEEN 1 AND 200
) x
WHERE rn = 1
""",
        trap="Filter to approved before ranking. Ranking all rows and then filtering to approved loses customers "
             "whose latest row was declined.",
        hint="WHERE runs before the window function; a filter on the outer query runs after it.",
        naive="""
SELECT customer_id, txn_id, amount
FROM (
  SELECT customer_id, txn_id, amount, status,
         ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY txn_ts DESC, txn_id DESC) AS rn
  FROM transactions WHERE customer_id BETWEEN 1 AND 200
) x
WHERE rn = 1 AND status = 'approved'
""",
    ),
    dict(
        id="q13", kind="sql", nb=NB2, level="medium", minutes=8,
        title="Top 3 customers per store, ties included",
        prompt="Use approved in-store rows of `transactions` as-is with non-NULL `customer_id`. Count rows per "
               "(`store_id`, `customer_id`) as `n_txns`. For each store return the customers whose `n_txns` rank "
               "within the top 3 using RANK (customers tied on `n_txns` share a rank, so a store can return more "
               "than 3). Return `store_id`, `customer_id`, `n_txns`, `rnk`.",
        columns=["store_id", "customer_id", "n_txns", "rnk"],
        ordered=False,
        solution="""
WITH c AS (
  SELECT store_id, customer_id, COUNT(*) AS n_txns
  FROM transactions
  WHERE channel = 'in_store' AND status = 'approved'
    AND store_id IS NOT NULL AND customer_id IS NOT NULL
  GROUP BY store_id, customer_id
),
r AS (
  SELECT c.*, RANK() OVER (PARTITION BY store_id ORDER BY n_txns DESC) AS rnk
  FROM c
)
SELECT store_id, customer_id, n_txns, rnk
FROM r
WHERE rnk <= 3
""",
        trap="ROW_NUMBER cuts the list at exactly 3 and breaks ties arbitrarily. RANK keeps every tied customer; "
             "DENSE_RANK would go further because it does not skip rank numbers after a tie.",
        hint="Which ranking function gives tied rows the same number?",
        naive="""
WITH c AS (
  SELECT store_id, customer_id, COUNT(*) AS n_txns
  FROM transactions
  WHERE channel = 'in_store' AND status = 'approved'
    AND store_id IS NOT NULL AND customer_id IS NOT NULL
  GROUP BY store_id, customer_id
),
r AS (
  SELECT c.*, ROW_NUMBER() OVER (PARTITION BY store_id ORDER BY n_txns DESC, customer_id) AS rnk
  FROM c
)
SELECT store_id, customer_id, n_txns, rnk FROM r WHERE rnk <= 3
""",
    ),
    dict(
        id="q14", kind="sql", nb=NB2, level="medium", minutes=8,
        title="Monthly approved spend after dedupe",
        prompt=DEDUPE + " Then for approved rows return one row per calendar month: `month` (first day of the "
               "month as a date), `n_txns`, `total_amount` (sum, rounded to 2 decimals).",
        columns=["month", "n_txns", "total_amount"],
        ordered=False,
        solution=f"""
WITH {LATEST}
SELECT CAST(DATE_TRUNC('month', txn_ts) AS DATE) AS month,
       COUNT(*)                                  AS n_txns,
       ROUND(SUM(amount), 2)                     AS total_amount
FROM latest
WHERE status = 'approved'
GROUP BY CAST(DATE_TRUNC('month', txn_ts) AS DATE)
""",
        trap="`SELECT DISTINCT *` only removes exact duplicates. Near-duplicates (same txn_id, later timestamp, "
             "corrected status or amount) need ROW_NUMBER ... ORDER BY txn_ts DESC. MySQL has no DATE_TRUNC: use "
             "DATE_FORMAT(txn_ts, '%Y-%m-01').",
        hint="Rank versions of each txn_id by timestamp, keep the newest, then aggregate.",
        naive="""
SELECT CAST(DATE_TRUNC('month', txn_ts) AS DATE) AS month, COUNT(*) AS n_txns, ROUND(SUM(amount), 2) AS total_amount
FROM (SELECT DISTINCT * FROM transactions) t
WHERE status = 'approved'
GROUP BY CAST(DATE_TRUNC('month', txn_ts) AS DATE)
""",
    ),
    dict(
        id="q15", kind="sql", nb=NB2, level="hard", minutes=15,
        title="Amount spike vs the customer's own history",
        prompt=DEDUPE + " Keep approved rows with a non-NULL `customer_id`. Order each customer's rows by "
               "`txn_ts`, then `txn_id`. Flag a transaction when the customer has at least 3 earlier rows with a "
               "non-NULL amount and its `amount` is more than 5 times the average amount of all earlier rows "
               "(the current row is not part of its own history). Return `txn_id`, `customer_id`, `amount`, "
               "`prior_avg` (rounded to 2 decimals).",
        columns=["txn_id", "customer_id", "amount", "prior_avg"],
        ordered=False,
        solution=f"""
WITH {LATEST},
h AS (
  SELECT txn_id, customer_id, amount,
         AVG(amount)   OVER (PARTITION BY customer_id ORDER BY txn_ts, txn_id
                             ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS prior_avg,
         COUNT(amount) OVER (PARTITION BY customer_id ORDER BY txn_ts, txn_id
                             ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS prior_n
  FROM latest
  WHERE status = 'approved' AND customer_id IS NOT NULL
)
SELECT txn_id, customer_id, amount, ROUND(prior_avg, 2) AS prior_avg
FROM h
WHERE prior_n >= 3 AND amount > 5 * prior_avg
""",
        trap="The default frame includes the current row, so the spike dilutes its own baseline. End the frame at "
             "`1 PRECEDING`. COUNT(amount) skips NULL amounts, so the 3-row minimum counts usable history only.",
        hint="The frame should stop one row before the current row.",
        naive=f"""
WITH {LATEST},
h AS (
  SELECT txn_id, customer_id, amount,
         AVG(amount)   OVER (PARTITION BY customer_id ORDER BY txn_ts, txn_id
                             ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS prior_avg,
         COUNT(amount) OVER (PARTITION BY customer_id ORDER BY txn_ts, txn_id
                             ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS prior_n
  FROM latest
  WHERE status = 'approved' AND customer_id IS NOT NULL
)
SELECT txn_id, customer_id, amount, ROUND(prior_avg, 2) AS prior_avg
FROM h WHERE prior_n >= 3 AND amount > 5 * prior_avg
""",
    ),
    dict(
        id="q16", kind="sql", nb=NB2, level="hard", minutes=15,
        title="Signup cohort retention, month 1",
        prompt="Dedupe `customers`. Take customers who signed up from 2025-01-01 through 2025-06-30 and group them "
               "into cohorts by signup month. A customer is retained in month 1 if they have at least one "
               "approved row in `transactions` (as-is) in the calendar month right after their signup month. "
               "Return `cohort_month` (first day of the signup month, as a date), `cohort_size` (all customers in "
               "the cohort, active or not), `retained_m1` (distinct retained customers) and `retention_pct` = "
               "100 * retained_m1 / cohort_size, rounded to 2 decimals.",
        columns=["cohort_month", "cohort_size", "retained_m1", "retention_pct"],
        ordered=False,
        solution="""
WITH cohort AS (
  SELECT DISTINCT customer_id, CAST(DATE_TRUNC('month', signup_date) AS DATE) AS cohort_month
  FROM customers
  WHERE signup_date >= DATE '2025-01-01' AND signup_date <= DATE '2025-06-30'
),
act AS (
  SELECT DISTINCT customer_id, CAST(DATE_TRUNC('month', txn_ts) AS DATE) AS act_month
  FROM transactions
  WHERE status = 'approved' AND customer_id IS NOT NULL
)
SELECT c.cohort_month,
       COUNT(DISTINCT c.customer_id) AS cohort_size,
       COUNT(DISTINCT a.customer_id) AS retained_m1,
       ROUND(100.0 * COUNT(DISTINCT a.customer_id) / COUNT(DISTINCT c.customer_id), 2) AS retention_pct
FROM cohort c
LEFT JOIN act a
  ON a.customer_id = c.customer_id
 AND (EXTRACT(YEAR FROM a.act_month) - EXTRACT(YEAR FROM c.cohort_month)) * 12
     + EXTRACT(MONTH FROM a.act_month) - EXTRACT(MONTH FROM c.cohort_month) = 1
GROUP BY c.cohort_month
""",
        trap="Counting transactions instead of distinct customers can push retention above 100%. The month-offset "
             "test must sit in the LEFT JOIN condition so inactive customers stay in the cohort size.",
        hint="Compute months-since-signup from year and month parts, and count distinct customers.",
        naive="""
WITH cohort AS (
  SELECT DISTINCT customer_id, CAST(DATE_TRUNC('month', signup_date) AS DATE) AS cohort_month
  FROM customers WHERE signup_date >= DATE '2025-01-01' AND signup_date <= DATE '2025-06-30'
)
SELECT c.cohort_month, COUNT(DISTINCT c.customer_id) AS cohort_size, COUNT(t.txn_id) AS retained_m1,
       ROUND(100.0 * COUNT(t.txn_id) / COUNT(DISTINCT c.customer_id), 2) AS retention_pct
FROM cohort c
LEFT JOIN transactions t
  ON t.customer_id = c.customer_id AND t.status = 'approved'
 AND (EXTRACT(YEAR FROM t.txn_ts) - EXTRACT(YEAR FROM c.cohort_month)) * 12
     + EXTRACT(MONTH FROM t.txn_ts) - EXTRACT(MONTH FROM c.cohort_month) = 1
GROUP BY c.cohort_month
""",
    ),
    dict(
        id="q17", kind="sql", nb=NB2, level="medium", minutes=8,
        title="Running total: ROWS vs the default RANGE frame",
        prompt="Use approved rows of `transactions` as-is for `customer_id` in (348, 2071, 2708, 2874), including "
               "exact duplicate rows (each row counts once toward the total). For every row return `customer_id`, "
               "`txn_id`, `txn_ts`, `amount` and `running_amount`: the running sum of `amount` over that "
               "customer's rows ordered by `txn_ts`, one row at a time. Order the output by `customer_id`, "
               "`txn_ts`, `txn_id`, `running_amount`.",
        columns=["customer_id", "txn_id", "txn_ts", "amount", "running_amount"],
        ordered=True,
        solution="""
SELECT customer_id, txn_id, txn_ts, amount,
       ROUND(SUM(amount) OVER (PARTITION BY customer_id ORDER BY txn_ts, txn_id
                               ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW), 2) AS running_amount
FROM transactions
WHERE status = 'approved' AND customer_id IN (348, 2071, 2708, 2874)
ORDER BY customer_id, txn_ts, txn_id, running_amount
""",
        trap="With only ORDER BY in the OVER clause the default frame is RANGE ... CURRENT ROW, which treats rows "
             "with the same timestamp as one peer group. Exact duplicate rows then get the same (too high) running "
             "total. Spell out ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW.",
        hint="Write the frame explicitly.",
        naive="""
SELECT customer_id, txn_id, txn_ts, amount,
       ROUND(SUM(amount) OVER (PARTITION BY customer_id ORDER BY txn_ts), 2) AS running_amount
FROM transactions
WHERE status = 'approved' AND customer_id IN (348, 2071, 2708, 2874)
ORDER BY customer_id, txn_ts, txn_id, running_amount
""",
    ),
    dict(
        id="q18", kind="sql", nb=NB2, level="medium", minutes=8,
        title="7-day moving average of daily spend",
        prompt=DEDUPE + " For approved rows, total the `amount` per calendar day, then add the trailing 7-day "
               "moving average (the day and the 6 days before it; every day has data). Return `day` (date), "
               "`daily_amount` and `ma_7d`, both rounded to 2 decimals, for days from 2025-12-25 to 2025-12-31.",
        columns=["day", "daily_amount", "ma_7d"],
        ordered=False,
        solution=f"""
WITH {LATEST},
d AS (
  SELECT CAST(txn_ts AS DATE) AS day, SUM(amount) AS daily
  FROM latest
  WHERE status = 'approved'
  GROUP BY CAST(txn_ts AS DATE)
),
m AS (
  SELECT day, daily,
         AVG(daily) OVER (ORDER BY day ROWS BETWEEN 6 PRECEDING AND CURRENT ROW) AS ma
  FROM d
)
SELECT day, ROUND(daily, 2) AS daily_amount, ROUND(ma, 2) AS ma_7d
FROM m
WHERE day >= DATE '2025-12-25'
""",
        trap="Aggregate to one row per day first, then window over days. Off-by-one in the frame (7 PRECEDING) "
             "averages 8 days. A window directly over raw transactions averages individual rows, not days.",
        hint="6 PRECEDING plus the current row is 7 days.",
        naive=f"""
WITH {LATEST},
d AS (
  SELECT CAST(txn_ts AS DATE) AS day, SUM(amount) AS daily
  FROM latest WHERE status = 'approved' GROUP BY CAST(txn_ts AS DATE)
),
m AS (
  SELECT day, daily, AVG(daily) OVER (ORDER BY day ROWS BETWEEN 7 PRECEDING AND CURRENT ROW) AS ma FROM d
)
SELECT day, ROUND(daily, 2) AS daily_amount, ROUND(ma, 2) AS ma_7d FROM m WHERE day >= DATE '2025-12-25'
""",
    ),
    dict(
        id="q19", kind="sql", nb=NB2, level="medium", minutes=8,
        title="Store share of its region's spend",
        prompt=DEDUPE + " For approved in-store rows, total `amount` per store. Join `stores` and return "
               "`store_id`, `region`, `store_amount` (rounded to 2 decimals) and `pct_of_region` = the store's "
               "amount as a percentage of the total for all stores in the same region, rounded to 2 decimals.",
        columns=["store_id", "region", "store_amount", "pct_of_region"],
        ordered=False,
        solution=f"""
WITH {LATEST},
s AS (
  SELECT st.store_id, st.region, SUM(l.amount) AS amt
  FROM latest l
  JOIN stores st ON st.store_id = l.store_id
  WHERE l.status = 'approved' AND l.channel = 'in_store'
  GROUP BY st.store_id, st.region
)
SELECT store_id, region,
       ROUND(amt, 2) AS store_amount,
       ROUND(100.0 * amt / SUM(amt) OVER (PARTITION BY region), 2) AS pct_of_region
FROM s
""",
        trap="`SUM(amt) OVER ()` gives share of the grand total. The partition decides the denominator: add "
             "PARTITION BY region. Window functions run after GROUP BY, so aggregate first, then window.",
        hint="What should the window partition on to get the regional total?",
        naive=f"""
WITH {LATEST},
s AS (
  SELECT st.store_id, st.region, SUM(l.amount) AS amt
  FROM latest l JOIN stores st ON st.store_id = l.store_id
  WHERE l.status = 'approved' AND l.channel = 'in_store'
  GROUP BY st.store_id, st.region
)
SELECT store_id, region, ROUND(amt, 2) AS store_amount,
       ROUND(100.0 * amt / SUM(amt) OVER (), 2) AS pct_of_region
FROM s
""",
    ),
    dict(
        id="q20", kind="sql", nb=NB2, level="hard", minutes=12,
        title="First-seen device vs latest device",
        prompt=DEDUPE + " Keep online rows (any status) with a non-NULL `customer_id` and `customer_id` up to "
               "1000. Order each customer's rows by `txn_ts`, then `txn_id`. Return one row per customer whose "
               "first device (`first_device`) differs from the device on their last row (`last_device`): "
               "`customer_id`, `first_device`, `last_device`.",
        columns=["customer_id", "first_device", "last_device"],
        ordered=False,
        solution=f"""
WITH {LATEST},
o AS (
  SELECT customer_id, device_id,
         FIRST_VALUE(device_id) OVER (PARTITION BY customer_id ORDER BY txn_ts, txn_id
                                      ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) AS first_device,
         LAST_VALUE(device_id)  OVER (PARTITION BY customer_id ORDER BY txn_ts, txn_id
                                      ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) AS last_device
  FROM latest
  WHERE channel = 'online' AND customer_id IS NOT NULL AND customer_id <= 1000
)
SELECT DISTINCT customer_id, first_device, last_device
FROM o
WHERE first_device <> last_device
""",
        trap="LAST_VALUE with the default frame ends at the current row, so it just returns the current row's "
             "device. Extend the frame to UNBOUNDED FOLLOWING (or use FIRST_VALUE with DESC ordering).",
        hint="Check what the default frame does for LAST_VALUE.",
        naive=f"""
WITH {LATEST},
o AS (
  SELECT customer_id, device_id,
         FIRST_VALUE(device_id) OVER (PARTITION BY customer_id ORDER BY txn_ts, txn_id) AS first_device,
         LAST_VALUE(device_id)  OVER (PARTITION BY customer_id ORDER BY txn_ts, txn_id) AS last_device
  FROM latest
  WHERE channel = 'online' AND customer_id IS NOT NULL AND customer_id <= 1000
)
SELECT DISTINCT customer_id, first_device, last_device FROM o WHERE first_device <> last_device
""",
    ),
    dict(
        id="q21", kind="sql", nb=NB2, level="medium", minutes=10,
        title="Velocity rule: 3 online transactions in 20 minutes",
        prompt=DEDUPE + " Keep online rows (any status) with a non-NULL `customer_id`. Order each customer's rows "
               "by `txn_ts`, then `txn_id`. A row is flagged when it is the third (or later) transaction in a "
               "window of 20 minutes: its timestamp is at most 20 minutes after the timestamp two rows earlier "
               "for the same customer. Return per customer `customer_id`, `n_flagged` (flagged rows) and "
               "`first_flag_ts` (earliest flagged `txn_ts`).",
        columns=["customer_id", "n_flagged", "first_flag_ts"],
        ordered=False,
        solution=f"""
WITH {LATEST},
o AS (
  SELECT customer_id, txn_ts,
         LAG(txn_ts, 2) OVER (PARTITION BY customer_id ORDER BY txn_ts, txn_id) AS ts_two_back
  FROM latest
  WHERE channel = 'online' AND customer_id IS NOT NULL
)
SELECT customer_id, COUNT(*) AS n_flagged, MIN(txn_ts) AS first_flag_ts
FROM o
WHERE ts_two_back IS NOT NULL
  AND txn_ts - ts_two_back <= INTERVAL '20 minutes'
GROUP BY customer_id
""",
        trap="'N in M minutes' means compare against the row N-1 positions back: LAG(txn_ts, 2) for three "
             "transactions. LAG(txn_ts, 1) only tests two. Timestamp subtraction syntax is dialect specific: "
             "MySQL would use TIMESTAMPDIFF(MINUTE, ts_two_back, txn_ts) <= 20.",
        hint="Which earlier row must be within 20 minutes if three rows fit in the window?",
        naive=f"""
WITH {LATEST},
o AS (
  SELECT customer_id, txn_ts,
         LAG(txn_ts, 1) OVER (PARTITION BY customer_id ORDER BY txn_ts, txn_id) AS ts_two_back
  FROM latest
  WHERE channel = 'online' AND customer_id IS NOT NULL
)
SELECT customer_id, COUNT(*) AS n_flagged, MIN(txn_ts) AS first_flag_ts
FROM o WHERE ts_two_back IS NOT NULL AND txn_ts - ts_two_back <= INTERVAL '20 minutes'
GROUP BY customer_id
""",
    ),
    dict(
        id="q22", kind="sql", nb=NB2, level="hard", minutes=18,
        title="Fraud bursts as islands",
        prompt=DEDUPE + " Keep online rows (any status) with a non-NULL `customer_id`. Order each customer's rows "
               "by `txn_ts`, then `txn_id`. Start a new burst whenever the gap to the customer's previous row is "
               "more than 30 minutes (the first row starts a burst). Return the bursts with at least 4 "
               "transactions: `customer_id`, `burst_start` (earliest `txn_ts`), `n_txns`, `total_amount` "
               "(sum of amount, rounded to 2 decimals).",
        columns=["customer_id", "burst_start", "n_txns", "total_amount"],
        ordered=False,
        solution=f"""
WITH {LATEST},
o AS (
  SELECT customer_id, txn_id, txn_ts, amount,
         LAG(txn_ts) OVER (PARTITION BY customer_id ORDER BY txn_ts, txn_id) AS prev_ts
  FROM latest
  WHERE channel = 'online' AND customer_id IS NOT NULL
),
f AS (
  SELECT customer_id, txn_id, txn_ts, amount,
         CASE WHEN prev_ts IS NULL OR txn_ts - prev_ts > INTERVAL '30 minutes' THEN 1 ELSE 0 END AS is_start
  FROM o
),
g AS (
  SELECT customer_id, txn_ts, amount,
         SUM(is_start) OVER (PARTITION BY customer_id ORDER BY txn_ts, txn_id
                             ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS burst_no
  FROM f
)
SELECT customer_id,
       MIN(txn_ts)             AS burst_start,
       COUNT(*)                AS n_txns,
       ROUND(SUM(amount), 2)   AS total_amount
FROM g
GROUP BY customer_id, burst_no
HAVING COUNT(*) >= 4
""",
        trap="Gaps and islands: flag the start of each island with LAG, then a running SUM of the flags numbers "
             "the islands. Grouping by customer and calendar day splits bursts that cross midnight and merges "
             "unrelated purchases from the same day.",
        hint="Flag burst starts, then take a running sum of the flags.",
        naive=f"""
WITH {LATEST}
SELECT customer_id, MIN(txn_ts) AS burst_start, COUNT(*) AS n_txns, ROUND(SUM(amount), 2) AS total_amount
FROM latest
WHERE channel = 'online' AND customer_id IS NOT NULL
GROUP BY customer_id, CAST(txn_ts AS DATE)
HAVING COUNT(*) >= 4
""",
    ),
    dict(
        id="q23", kind="sql", nb=NB2, level="hard", minutes=15,
        title="Consecutive-day purchase streaks",
        prompt=DEDUPE + " Keep approved rows with a non-NULL `customer_id`. A customer's streak is a run of "
               "consecutive calendar days that each have at least one such row. Return every streak of at least "
               "3 days: `customer_id`, `streak_start`, `streak_end` (dates) and `streak_days`.",
        columns=["customer_id", "streak_start", "streak_end", "streak_days"],
        ordered=False,
        solution=f"""
WITH {LATEST},
dd AS (
  SELECT DISTINCT customer_id, CAST(txn_ts AS DATE) AS d
  FROM latest
  WHERE status = 'approved' AND customer_id IS NOT NULL
),
r AS (
  SELECT customer_id, d,
         d - CAST(ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY d) AS INTEGER) AS grp
  FROM dd
)
SELECT customer_id, MIN(d) AS streak_start, MAX(d) AS streak_end, COUNT(*) AS streak_days
FROM r
GROUP BY customer_id, grp
HAVING COUNT(*) >= 3
""",
        trap="Reduce to distinct days first, otherwise two purchases on one day count as two streak days. "
             "Date minus ROW_NUMBER is constant within a streak. `date - integer` works in PostgreSQL and DuckDB; "
             "MySQL needs DATE_SUB(d, INTERVAL rn DAY).",
        hint="Within a streak, date minus row number stays the same.",
        naive=f"""
WITH {LATEST},
r AS (
  SELECT customer_id, CAST(txn_ts AS DATE) AS d,
         CAST(txn_ts AS DATE) - CAST(ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY txn_ts, txn_id) AS INTEGER) AS grp
  FROM latest WHERE status = 'approved' AND customer_id IS NOT NULL
)
SELECT customer_id, MIN(d) AS streak_start, MAX(d) AS streak_end, COUNT(*) AS streak_days
FROM r GROUP BY customer_id, grp HAVING COUNT(*) >= 3
""",
    ),
    dict(
        id="q24", kind="sql", nb=NB2, level="medium", minutes=10,
        title="Month-over-month change in approved spend",
        prompt=DEDUPE + " For approved rows, total `amount` per calendar month. Return `month` (first day, as a "
               "date), `approved_amount` (rounded to 2 decimals) and `mom_change_pct` = 100 * (this month - "
               "previous month) / previous month, rounded to 2 decimals. The first month has no previous month, so "
               "its change is NULL.",
        columns=["month", "approved_amount", "mom_change_pct"],
        ordered=False,
        solution=f"""
WITH {LATEST},
m AS (
  SELECT CAST(DATE_TRUNC('month', txn_ts) AS DATE) AS month, SUM(amount) AS amt
  FROM latest
  WHERE status = 'approved'
  GROUP BY CAST(DATE_TRUNC('month', txn_ts) AS DATE)
)
SELECT month,
       ROUND(amt, 2) AS approved_amount,
       ROUND(100.0 * (amt - LAG(amt) OVER (ORDER BY month))
             / NULLIF(LAG(amt) OVER (ORDER BY month), 0), 2) AS mom_change_pct
FROM m
""",
        trap="The base of a percent change is the previous period, not the current one. LAG gives NULL for the "
             "first month; NULLIF guards the division.",
        hint="LAG(amt) is the previous month's total.",
        naive=f"""
WITH {LATEST},
m AS (
  SELECT CAST(DATE_TRUNC('month', txn_ts) AS DATE) AS month, SUM(amount) AS amt
  FROM latest WHERE status = 'approved' GROUP BY CAST(DATE_TRUNC('month', txn_ts) AS DATE)
)
SELECT month, ROUND(amt, 2) AS approved_amount,
       ROUND(100.0 * (amt - LAG(amt) OVER (ORDER BY month)) / NULLIF(amt, 0), 2) AS mom_change_pct
FROM m
""",
    ),
    dict(
        id="q25", kind="sql", nb=NB3, level="medium", minutes=6,
        title="Payment methods never used (NOT IN trap)",
        prompt="Count the payment methods that were never used in any row of `transactions` (as-is), per "
               "`method_type`. Return `method_type` and `n_unused`. Note that cash purchases have a NULL "
               "`payment_method_id`.",
        columns=["method_type", "n_unused"],
        ordered=False,
        solution="""
SELECT pm.method_type, COUNT(*) AS n_unused
FROM payment_methods pm
WHERE NOT EXISTS (
  SELECT 1 FROM transactions t WHERE t.payment_method_id = pm.payment_method_id
)
GROUP BY pm.method_type
""",
        trap="`x NOT IN (subquery)` is UNKNOWN for every row if the subquery returns a single NULL, so it returns "
             "nothing. Use NOT EXISTS, a LEFT JOIN ... IS NULL, or filter the NULLs out of the subquery.",
        hint="What does `5 NOT IN (1, 2, NULL)` evaluate to?",
        naive="""
SELECT method_type, COUNT(*) AS n_unused
FROM payment_methods
WHERE payment_method_id NOT IN (SELECT payment_method_id FROM transactions)
GROUP BY method_type
""",
    ),
    dict(
        id="q26", kind="sql", nb=NB3, level="easy", minutes=4,
        title="COUNT(*) vs COUNT(col) vs COUNT(DISTINCT col)",
        prompt="Use `transactions` as-is. For each `channel` return `n_rows` (all rows), `n_with_customer` "
               "(rows with a non-NULL `customer_id`), `n_customers` (distinct non-NULL customers) and "
               "`n_with_amount` (rows with a non-NULL `amount`).",
        columns=["channel", "n_rows", "n_with_customer", "n_customers", "n_with_amount"],
        ordered=False,
        solution="""
SELECT channel,
       COUNT(*)                    AS n_rows,
       COUNT(customer_id)          AS n_with_customer,
       COUNT(DISTINCT customer_id) AS n_customers,
       COUNT(amount)               AS n_with_amount
FROM transactions
GROUP BY channel
""",
        trap="COUNT(*) counts rows, COUNT(col) counts non-NULL values, COUNT(DISTINCT col) counts unique non-NULL "
             "values. Guest checkouts have NULL customer_id and failed captures have NULL amount.",
        hint="Only COUNT(*) counts NULLs.",
        naive="""
SELECT channel, COUNT(*) AS n_rows, COUNT(*) AS n_with_customer,
       COUNT(DISTINCT customer_id) AS n_customers, COUNT(*) AS n_with_amount
FROM transactions GROUP BY channel
""",
    ),
    dict(
        id="q27", kind="sql", nb=NB3, level="easy", minutes=5,
        title="AVG over NULL amounts",
        prompt="For approved rows of `transactions` (as-is), per `channel` return `avg_amount` (average of the "
               "non-NULL amounts), `avg_null_as_zero` (average where a NULL amount counts as 0) and "
               "`n_null_amount` (rows with a NULL amount). Round averages to 2 decimals.",
        columns=["channel", "avg_amount", "avg_null_as_zero", "n_null_amount"],
        ordered=False,
        solution="""
SELECT channel,
       ROUND(AVG(amount), 2)                    AS avg_amount,
       ROUND(AVG(COALESCE(amount, 0)), 2)       AS avg_null_as_zero,
       SUM(CASE WHEN amount IS NULL THEN 1 ELSE 0 END) AS n_null_amount
FROM transactions
WHERE status = 'approved'
GROUP BY channel
""",
        trap="AVG and SUM skip NULLs, so AVG(amount) is not SUM(amount)/COUNT(*). To treat NULL as zero, "
             "COALESCE inside the aggregate.",
        hint="The NULL rows are dropped from the denominator unless you change them first.",
        naive="""
SELECT channel, ROUND(AVG(amount), 2) AS avg_amount, ROUND(AVG(amount), 2) AS avg_null_as_zero,
       SUM(CASE WHEN amount IS NULL THEN 1 ELSE 0 END) AS n_null_amount
FROM transactions WHERE status = 'approved' GROUP BY channel
""",
    ),
    dict(
        id="q28", kind="sql", nb=NB3, level="medium", minutes=9,
        title="Guest, orphan and matched transactions",
        prompt="Classify every row of `transactions` (as-is) as `guest` (NULL `customer_id`), `orphan` "
               "(customer_id set but not present in `customers`) or `matched`. `customers` has exact duplicate "
               "rows, so it must not multiply transaction rows. Return `category`, `n_rows` and `total_amount` "
               "(sum of amount, rounded to 2 decimals).",
        columns=["category", "n_rows", "total_amount"],
        ordered=False,
        solution="""
WITH cust AS (SELECT DISTINCT customer_id FROM customers)
SELECT CASE WHEN t.customer_id IS NULL THEN 'guest'
            WHEN c.customer_id IS NULL THEN 'orphan'
            ELSE 'matched' END       AS category,
       COUNT(*)                      AS n_rows,
       ROUND(SUM(t.amount), 2)       AS total_amount
FROM transactions t
LEFT JOIN cust c ON c.customer_id = t.customer_id
GROUP BY CASE WHEN t.customer_id IS NULL THEN 'guest'
              WHEN c.customer_id IS NULL THEN 'orphan'
              ELSE 'matched' END
""",
        trap="NULL never equals NULL, so guest rows never match in a join and look identical to orphans unless you "
             "test the transaction side first. Joining the raw customers table also duplicates the matched rows.",
        hint="Check t.customer_id for NULL before testing whether the join found a match.",
        naive="""
SELECT CASE WHEN c.customer_id IS NULL THEN 'orphan' ELSE 'matched' END AS category,
       COUNT(*) AS n_rows, ROUND(SUM(t.amount), 2) AS total_amount
FROM transactions t LEFT JOIN customers c ON c.customer_id = t.customer_id
GROUP BY CASE WHEN c.customer_id IS NULL THEN 'orphan' ELSE 'matched' END
""",
    ),
    dict(
        id="q29", kind="sql", nb=NB3, level="medium", minutes=7,
        title="NULLs first in ORDER BY",
        prompt="From approved in-store rows of `transactions` (as-is) return `txn_id`, `amount` for 20 rows, "
               "ordered so that rows with a NULL `amount` come first (by `txn_id` ascending), followed by the "
               "rows with the lowest amounts (by `amount` ascending, then `txn_id` ascending). Return exactly "
               "the first 20 rows of that ordering.",
        columns=["txn_id", "amount"],
        ordered=True,
        solution="""
SELECT txn_id, amount
FROM transactions
WHERE status = 'approved' AND channel = 'in_store'
ORDER BY CASE WHEN amount IS NULL THEN 0 ELSE 1 END, amount, txn_id
LIMIT 20
""",
        trap="Where NULLs sort differs by engine (PostgreSQL treats NULL as largest, MySQL as smallest, DuckDB "
             "defaults to last). Do not rely on the default; sort on `amount IS NULL` explicitly. "
             "SQL Server would need TOP instead of LIMIT.",
        hint="Add a first sort key that is 0 for NULL and 1 otherwise.",
        naive="""
SELECT txn_id, amount
FROM transactions
WHERE status = 'approved' AND channel = 'in_store'
ORDER BY amount, txn_id
LIMIT 20
""",
    ),
    dict(
        id="q30", kind="sql", nb=NB3, level="medium", minutes=9,
        title="Decline-to-approve ratio and divide by zero",
        prompt="Use online rows of `transactions` as-is with `customer_id` from 1 to 1500. For each customer with "
               "at least 1 `declined` row return `customer_id`, `n_declined`, `n_approved` and `decline_ratio` = "
               "n_declined / n_approved, rounded to 2 decimals. If the customer has no approved rows the ratio "
               "is NULL (keep the customer).",
        columns=["customer_id", "n_declined", "n_approved", "decline_ratio"],
        ordered=False,
        solution="""
SELECT customer_id,
       SUM(CASE WHEN status = 'declined' THEN 1 ELSE 0 END) AS n_declined,
       SUM(CASE WHEN status = 'approved' THEN 1 ELSE 0 END) AS n_approved,
       ROUND(1.0 * SUM(CASE WHEN status = 'declined' THEN 1 ELSE 0 END)
             / NULLIF(SUM(CASE WHEN status = 'approved' THEN 1 ELSE 0 END), 0), 2) AS decline_ratio
FROM transactions
WHERE channel = 'online' AND customer_id BETWEEN 1 AND 1500
GROUP BY customer_id
HAVING SUM(CASE WHEN status = 'declined' THEN 1 ELSE 0 END) >= 1
""",
        trap="NULLIF(denominator, 0) turns a divide-by-zero into NULL instead of an error (PostgreSQL, MySQL in "
             "strict mode) and keeps the row. Filtering the zero denominators out with WHERE silently drops the "
             "worst customers.",
        hint="NULLIF(x, 0) returns NULL when x is 0.",
        naive="""
SELECT customer_id,
       SUM(CASE WHEN status = 'declined' THEN 1 ELSE 0 END) AS n_declined,
       SUM(CASE WHEN status = 'approved' THEN 1 ELSE 0 END) AS n_approved,
       ROUND(1.0 * SUM(CASE WHEN status = 'declined' THEN 1 ELSE 0 END)
             / SUM(CASE WHEN status = 'approved' THEN 1 ELSE 0 END), 2) AS decline_ratio
FROM transactions
WHERE channel = 'online' AND customer_id BETWEEN 1 AND 1500
GROUP BY customer_id
HAVING SUM(CASE WHEN status = 'declined' THEN 1 ELSE 0 END) >= 1
   AND SUM(CASE WHEN status = 'approved' THEN 1 ELSE 0 END) > 0
""",
    ),
    dict(
        id="q31", kind="sql", nb=NB3, level="medium", minutes=8,
        title="Exact duplicate rows vs near duplicates",
        prompt="Find transactions that appear as exact duplicates: two or more rows identical in every column "
               "(NULLs count as equal). Return `txn_id` and `n_copies` (rows in the identical group). Rows that "
               "share only a `txn_id` but differ in timestamp, status or amount do not count.",
        columns=["txn_id", "n_copies"],
        ordered=False,
        solution="""
SELECT txn_id, COUNT(*) AS n_copies
FROM transactions
GROUP BY txn_id, customer_id, store_id, payment_method_id, device_id, channel,
         txn_ts, amount, status, decline_reason
HAVING COUNT(*) > 1
""",
        trap="Grouping by txn_id alone also catches the near-duplicates (corrected re-sends). Group by every "
             "column; GROUP BY treats NULLs as equal, while a self-join on `=` would miss rows with NULL columns.",
        hint="Group by all columns, not just the id.",
        naive="""
SELECT txn_id, COUNT(*) AS n_copies
FROM transactions
GROUP BY txn_id
HAVING COUNT(*) > 1
""",
    ),
    dict(
        id="q32", kind="sql", nb=NB3, level="hard", minutes=12,
        title="Declined first, approved on re-send",
        prompt="Some transactions were first recorded as `declined` and later re-sent as `approved` with the same "
               "`txn_id` and a later `txn_ts`. Ignoring exact duplicates, find every `txn_id` whose earliest "
               "row is declined and whose latest row is approved. Return `txn_id`, `customer_id`, `first_ts`, "
               "`latest_ts`, `latest_amount`.",
        columns=["txn_id", "customer_id", "first_ts", "latest_ts", "latest_amount"],
        ordered=False,
        solution="""
WITH ranked AS (
  SELECT txn_id, customer_id, txn_ts, amount, status,
         ROW_NUMBER() OVER (PARTITION BY txn_id ORDER BY txn_ts ASC)  AS rn_first,
         ROW_NUMBER() OVER (PARTITION BY txn_id ORDER BY txn_ts DESC) AS rn_last
  FROM transactions
),
f AS (SELECT * FROM ranked WHERE rn_first = 1),
l AS (SELECT * FROM ranked WHERE rn_last = 1)
SELECT f.txn_id, l.customer_id, f.txn_ts AS first_ts, l.txn_ts AS latest_ts, l.amount AS latest_amount
FROM f
JOIN l ON l.txn_id = f.txn_id
WHERE f.status = 'declined' AND l.status = 'approved'
""",
        trap="Latest-row-per-key and earliest-row-per-key in one query: two ROW_NUMBERs with opposite ordering, "
             "joined on the key. Exact duplicates rank arbitrarily but are identical, so it does not matter which "
             "copy wins.",
        hint="Number the rows once ascending and once descending.",
        naive=None,
    ),
    dict(
        id="q33", kind="sql", nb=NB3, level="hard", minutes=10,
        title="Median in-store amount per store",
        prompt="For approved in-store rows of `transactions` (as-is, NULL amounts ignored), return per `store_id` "
               "the `median_amount` (continuous median), `avg_amount` and `n_rows` (rows with an amount). Round "
               "to 2 decimals.",
        columns=["store_id", "median_amount", "avg_amount", "n_rows"],
        ordered=False,
        solution="""
SELECT store_id,
       ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY amount), 2) AS median_amount,
       ROUND(AVG(amount), 2)                                         AS avg_amount,
       COUNT(amount)                                                 AS n_rows
FROM transactions
WHERE status = 'approved' AND channel = 'in_store' AND amount IS NOT NULL AND store_id IS NOT NULL
GROUP BY store_id
""",
        trap="Amounts are right-skewed, so the mean sits above the median. PERCENTILE_CONT ignores NULLs in the "
             "ORDER BY column. MySQL 8 has no PERCENTILE_CONT: use ROW_NUMBER/COUNT windows and average the one or "
             "two middle rows.",
        hint="Use the ordered-set aggregate for the 50th percentile.",
        naive="""
SELECT store_id, ROUND(AVG(amount), 2) AS median_amount, ROUND(AVG(amount), 2) AS avg_amount, COUNT(amount) AS n_rows
FROM transactions
WHERE status = 'approved' AND channel = 'in_store' AND amount IS NOT NULL AND store_id IS NOT NULL
GROUP BY store_id
""",
    ),
    dict(
        id="q34", kind="sql", nb=NB3, level="medium", minutes=8,
        title="Emulator, real and unknown devices",
        prompt="Dedupe transactions first: keep one row per `txn_id`, the row with the latest `txn_ts`. For "
               "approved online rows, join `devices` and label each row `emulator` (`is_emulator = 1`), `real` "
               "(`is_emulator = 0`) or `unknown` (`is_emulator` is NULL). Return `device_status`, `n_txns` and "
               "`total_amount` (sum of amount, rounded to 2 decimals).",
        columns=["device_status", "n_txns", "total_amount"],
        ordered=False,
        solution=f"""
WITH {LATEST}
SELECT CASE WHEN d.is_emulator = 1 THEN 'emulator'
            WHEN d.is_emulator = 0 THEN 'real'
            ELSE 'unknown' END     AS device_status,
       COUNT(*)                    AS n_txns,
       ROUND(SUM(l.amount), 2)     AS total_amount
FROM latest l
JOIN devices d ON d.device_id = l.device_id
WHERE l.status = 'approved' AND l.channel = 'online'
GROUP BY CASE WHEN d.is_emulator = 1 THEN 'emulator'
              WHEN d.is_emulator = 0 THEN 'real'
              ELSE 'unknown' END
""",
        trap="`is_emulator <> 1` is UNKNOWN for NULL, so unknown devices fall out of both `= 1` and `<> 1` "
             "filters. A CASE with `ELSE 'real'` mislabels them as real.",
        hint="Give NULL its own branch.",
        naive=f"""
WITH {LATEST}
SELECT CASE WHEN d.is_emulator = 1 THEN 'emulator' ELSE 'real' END AS device_status,
       COUNT(*) AS n_txns, ROUND(SUM(l.amount), 2) AS total_amount
FROM latest l JOIN devices d ON d.device_id = l.device_id
WHERE l.status = 'approved' AND l.channel = 'online'
GROUP BY CASE WHEN d.is_emulator = 1 THEN 'emulator' ELSE 'real' END
""",
    ),
    dict(
        id="q35", kind="sql", nb=NB3, level="hard", minutes=15,
        title="First transaction declined, by segment",
        prompt=DEDUPE + " Dedupe `customers` too and inner join it (rows with a NULL or unknown customer drop "
               "out). Using the deduped rows, order each customer's rows by `txn_ts`, then `txn_id`; the first "
               "row is their first transaction. For each `segment` (NULL labelled `unknown`) return "
               "`n_customers` (customers with at least one transaction), `n_first_declined` and "
               "`pct_first_declined` = 100 * n_first_declined / n_customers, rounded to 2 decimals.",
        columns=["segment", "n_customers", "n_first_declined", "pct_first_declined"],
        ordered=False,
        solution=f"""
WITH {LATEST},
cust AS (SELECT DISTINCT customer_id, segment FROM customers),
f AS (
  SELECT l.customer_id, l.status,
         ROW_NUMBER() OVER (PARTITION BY l.customer_id ORDER BY l.txn_ts, l.txn_id) AS rn
  FROM latest l
  JOIN cust c ON c.customer_id = l.customer_id
)
SELECT COALESCE(c.segment, 'unknown')                                           AS segment,
       COUNT(*)                                                                 AS n_customers,
       SUM(CASE WHEN f.status = 'declined' THEN 1 ELSE 0 END)                   AS n_first_declined,
       ROUND(100.0 * SUM(CASE WHEN f.status = 'declined' THEN 1 ELSE 0 END) / COUNT(*), 2) AS pct_first_declined
FROM f
JOIN cust c ON c.customer_id = f.customer_id
WHERE f.rn = 1
GROUP BY COALESCE(c.segment, 'unknown')
""",
        trap="A declined first attempt that was later corrected to approved only looks declined if you skip the "
             "latest-row dedupe. Duplicate customer rows also double count customers and shift their ranks.",
        hint="Dedupe both tables before ranking.",
        naive="""
SELECT COALESCE(c.segment, 'unknown') AS segment, COUNT(*) AS n_customers,
       SUM(CASE WHEN f.status = 'declined' THEN 1 ELSE 0 END) AS n_first_declined,
       ROUND(100.0 * SUM(CASE WHEN f.status = 'declined' THEN 1 ELSE 0 END) / COUNT(*), 2) AS pct_first_declined
FROM (
  SELECT customer_id, status,
         ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY txn_ts, txn_id) AS rn
  FROM transactions WHERE customer_id IS NOT NULL
) f
JOIN customers c ON c.customer_id = f.customer_id
WHERE f.rn = 1
GROUP BY COALESCE(c.segment, 'unknown')
""",
    ),
]

register(QUESTIONS)
