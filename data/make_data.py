"""Generate the synthetic retail fraud-and-risk dataset.

Deterministic: same seed, same CSVs. Run from the repo root:

    python data/make_data.py

Edge cases are planted on purpose (see README "The dataset"):
NULLs in join keys and measures, exact duplicate rows, near-duplicate
transactions (same txn_id, later timestamp), customers with no transactions,
transactions whose customer is missing from customers.csv, duplicate customer
rows, tied amounts, duplicate chargeback rows, and missing weeks in sales.
"""

from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
OUT = Path(__file__).resolve().parent
rng = np.random.default_rng(SEED)

N_CUSTOMERS = 3000
YEAR_START = pd.Timestamp("2025-01-01")
YEAR_END = pd.Timestamp("2026-01-01")
STATES = ["TX", "CA", "FL", "NY", "IL", "GA", "OH", "AZ", "WA", "NC"]
PRICE_POINTS = np.array([4.99, 9.99, 14.99, 19.99, 24.99, 29.99, 49.99, 99.99])


def ts_str(ts):
    return ts.strftime("%Y-%m-%d %H:%M:%S")


# ---------------------------------------------------------------- stores
stores = pd.DataFrame({
    "store_id": np.arange(101, 113),
    "region": ["South", "South", "South", "West", "West", "West",
               "Midwest", "Midwest", "Northeast", "Northeast", "South", "West"],
    "store_format": ["supercenter", "neighborhood", "supercenter", "supercenter",
                     "neighborhood", "supercenter", "supercenter", "neighborhood",
                     "supercenter", "neighborhood", "neighborhood", "supercenter"],
    "opened_date": pd.to_datetime(["2010-03-01", "2015-06-15", "2008-11-01", "2012-04-20",
                                   "2019-09-09", "2011-01-10", "2009-07-07", "2018-02-14",
                                   "2013-05-05", "2020-10-01", "2023-03-15", "2016-08-08"]),
})
customer_home_store = {}

# ------------------------------------------------------------- customers
cust_ids = np.arange(1, N_CUSTOMERS + 1)
signup_offsets = rng.integers(0, (pd.Timestamp("2025-11-30") - pd.Timestamp("2023-01-01")).days, N_CUSTOMERS)
signup = pd.Timestamp("2023-01-01") + pd.to_timedelta(signup_offsets, unit="D")
state = rng.choice(STATES, N_CUSTOMERS, p=[.2, .18, .14, .1, .08, .08, .07, .06, .05, .04]).astype(object)
state[rng.random(N_CUSTOMERS) < 0.02] = None
segment = rng.choice(["standard", "plus", "new"], N_CUSTOMERS, p=[.6, .25, .15]).astype(object)
segment[rng.random(N_CUSTOMERS) < 0.03] = None
customers = pd.DataFrame({
    "customer_id": cust_ids,
    "signup_date": signup,
    "state": state,
    "segment": segment,
})
for cid in cust_ids:
    customer_home_store[cid] = int(rng.choice(stores.store_id))

# -------------------------------------------------- payment methods, devices
pm_rows, dev_rows = [], []
cust_pms, cust_devs = {}, {}
pm_id = 1
dev_id = 1
for cid, sd in zip(cust_ids, signup):
    pms = []
    for _ in range(rng.choice([1, 1, 1, 2, 2, 3])):
        mtype = rng.choice(["credit_card", "debit_card", "digital_wallet", "gift_card"], p=[.45, .35, .15, .05])
        country = "US" if rng.random() < 0.97 else rng.choice(["CA", "MX", "GB", "NG", "BR"])
        created = sd + pd.Timedelta(days=int(rng.integers(0, 60)))
        pm_rows.append((pm_id, cid, mtype, country, created))
        pms.append(pm_id)
        pm_id += 1
    cust_pms[cid] = pms
    devs = []
    for _ in range(rng.choice([0, 1, 1, 2])):
        os_ = rng.choice(["ios", "android", "web"], p=[.45, .35, .2])
        dev_rows.append((f"D{dev_id:05d}", os_, 0))
        devs.append(f"D{dev_id:05d}")
        dev_id += 1
    cust_devs[cid] = devs


def new_pm(cid, when, mtype):
    global pm_id
    pm_rows.append((pm_id, cid, mtype, "US" if rng.random() < 0.6 else rng.choice(["NG", "BR", "GB"]), when))
    pm_id += 1
    return pm_id - 1


def new_device(emulator):
    global dev_id
    did = f"D{dev_id:05d}"
    dev_rows.append((did, rng.choice(["android", "web"]), int(emulator)))
    dev_id += 1
    return did


# ---------------------------------------------------------- transactions
rows = []  # dicts, txn_id assigned later in time order
is_fraud = []
active = rng.random(N_CUSTOMERS) >= 0.10  # ~10% never transact
spend_scale = {cid: float(rng.lognormal(3.3, 0.6)) for cid in cust_ids}

for cid, sd, act in zip(cust_ids, signup, active):
    if not act:
        continue
    start = max(sd, YEAR_START)
    span = (YEAR_END - start).total_seconds()
    if span < 86400 * 3:
        continue
    n = int(min(rng.negative_binomial(2, 0.2) + 1, 60))
    secs = np.sort(rng.uniform(0, span, n))
    for s in secs:
        ts = start + pd.Timedelta(seconds=float(s))
        # shift to daytime hours most of the time
        ts = ts.normalize() + pd.Timedelta(hours=int(rng.choice(np.arange(7, 23))),
                                           minutes=int(rng.integers(0, 60)), seconds=int(rng.integers(0, 60)))
        online = bool(cust_devs[cid]) and rng.random() < 0.45
        if online:
            amount = round(float(rng.lognormal(np.log(spend_scale[cid]), 0.5)), 2)
        else:
            amount = float(rng.choice(PRICE_POINTS)) if rng.random() < 0.35 else round(float(rng.lognormal(np.log(spend_scale[cid]), 0.5)), 2)
        cash = (not online) and rng.random() < 0.15
        rows.append({
            "customer_id": cid,
            "store_id": None if online else (customer_home_store[cid] if rng.random() < 0.85 else int(rng.choice(stores.store_id))),
            "payment_method_id": None if cash else int(rng.choice(cust_pms[cid])),
            "device_id": str(rng.choice(cust_devs[cid])) if online else None,
            "channel": "online" if online else "in_store",
            "txn_ts": ts,
            "amount": amount,
            "status": "declined" if rng.random() < 0.03 else "approved",
        })
        is_fraud.append(False)

# account-takeover bursts: new device, often emulator, new or gift-card payment,
# amounts several times the customer's normal, several attempts within minutes
active_ids = cust_ids[active]
for cid in rng.choice(active_ids, 110, replace=False):
    t0 = YEAR_START + pd.Timedelta(seconds=float(rng.uniform(0, (YEAR_END - YEAR_START).total_seconds() - 86400 * 70)))
    if t0 < pd.Timestamp(signup[cid - 1]):
        t0 = pd.Timestamp(signup[cid - 1]) + pd.Timedelta(days=5)
    t0 = t0.normalize() + pd.Timedelta(hours=int(rng.choice([0, 1, 2, 3, 4, 23])), minutes=int(rng.integers(0, 60)))
    dev = new_device(emulator=rng.random() < 0.6)
    pm = new_pm(cid, t0 - pd.Timedelta(minutes=int(rng.integers(1, 30))), rng.choice(["gift_card", "credit_card", "digital_wallet"], p=[.5, .35, .15]))
    k = int(rng.integers(3, 9))
    offs = np.sort(rng.uniform(0, 25 * 60, k))
    for j, o in enumerate(offs):
        rows.append({
            "customer_id": int(cid),
            "store_id": None,
            "payment_method_id": pm,
            "device_id": dev,
            "channel": "online",
            "txn_ts": t0 + pd.Timedelta(seconds=float(o)),
            "amount": round(float(spend_scale[cid] * rng.uniform(3, 10)), 2),
            "status": "declined" if (j < 2 and rng.random() < 0.7) or rng.random() < 0.25 else "approved",
        })
        is_fraud.append(True)

# scattered single fraud that looks ordinary
normal_idx = [i for i, f in enumerate(is_fraud) if not f]
for i in rng.choice(normal_idx, 40, replace=False):
    is_fraud[i] = True

tx = pd.DataFrame(rows)
tx["is_fraud"] = is_fraud
tx = tx.sort_values("txn_ts", kind="stable").reset_index(drop=True)
tx.insert(0, "txn_id", np.arange(1_000_001, 1_000_001 + len(tx)))

decl = tx.status == "declined"
reasons_normal = rng.choice(["insufficient_funds", "do_not_honor", "invalid_cvv"], len(tx), p=[.5, .3, .2])
reasons_fraud = rng.choice(["suspected_fraud", "invalid_cvv", "do_not_honor"], len(tx), p=[.6, .3, .1])
tx["decline_reason"] = np.where(decl, np.where(tx.is_fraud, reasons_fraud, reasons_normal), None)

# guest checkouts (NULL customer) and orphans (customer missing from customers.csv)
idx = rng.choice(tx.index[~tx.is_fraud], 90, replace=False)
tx.loc[idx[:50], "customer_id"] = None
tx.loc[idx[50:], "customer_id"] = rng.integers(9001, 9031, 40)
# NULL amounts (failed to capture)
tx.loc[rng.choice(tx.index[~tx.is_fraud], 160, replace=False), "amount"] = np.nan
tx["customer_id"] = tx["customer_id"].astype("Int64")
tx["store_id"] = tx["store_id"].astype("Int64")
tx["payment_method_id"] = tx["payment_method_id"].astype("Int64")

# ----------------------------------------------------------- chargebacks
cb_rows = []
fraud_appr = tx[tx.is_fraud & (tx.status == "approved")]
for _, r in fraud_appr.iterrows():
    if rng.random() < 0.85:
        cb_rows.append([r.txn_id, r.txn_ts.normalize() + pd.Timedelta(days=int(rng.integers(5, 60))), "fraud", r.amount])
normal_appr = tx[~tx.is_fraud & (tx.status == "approved") & tx.amount.notna()]
for _, r in normal_appr.sample(frac=0.006, random_state=SEED).iterrows():
    cb_rows.append([r.txn_id, r.txn_ts.normalize() + pd.Timedelta(days=int(rng.integers(5, 90))),
                    rng.choice(["item_not_received", "duplicate_charge", "not_as_described"]),
                    round(float(r.amount) * rng.choice([1, 1, 0.5]), 2)])
cb = pd.DataFrame(cb_rows, columns=["txn_id", "reported_date", "reason", "cb_amount"])
cb.loc[rng.choice(cb.index, 12, replace=False), "reason"] = None
# re-filed chargebacks: a second row for the same txn (fan-out trap)
refiled = cb.sample(25, random_state=SEED + 1).copy()
refiled["reported_date"] = refiled["reported_date"] + pd.Timedelta(days=14)
cb = pd.concat([cb, refiled]).sort_values(["reported_date", "txn_id"], kind="stable").reset_index(drop=True)
cb.insert(0, "chargeback_id", np.arange(1, len(cb) + 1))

# ----------------------------------- plant duplicates in transactions export
clean_tx = tx.copy()
exact = tx.loc[rng.choice(tx.index, 120, replace=False)]
near = tx.loc[rng.choice(tx.index[tx.status == "declined"], 60, replace=False)].copy()
near["txn_ts"] = near["txn_ts"] + pd.to_timedelta(rng.integers(5, 180, len(near)), unit="s")
near["status"] = "approved"  # later row = corrected status
near["decline_reason"] = None
near2 = tx.loc[rng.choice(tx.index[tx.status == "approved"], 40, replace=False)].copy()
near2["txn_ts"] = near2["txn_ts"] + pd.to_timedelta(rng.integers(5, 180, len(near2)), unit="s")
near2["amount"] = (near2["amount"] * 1.1).round(2)  # later row = corrected amount
tx = pd.concat([tx, exact, near, near2]).sort_values(["txn_ts", "txn_id"], kind="stable").reset_index(drop=True)

# ---------------------------------------------------------- customers dupes
customers = pd.concat([customers, customers.sample(8, random_state=SEED)]).sort_values("customer_id", kind="stable")

payment_methods = pd.DataFrame(pm_rows, columns=["payment_method_id", "customer_id", "method_type", "card_country", "created_at"])
devices = pd.DataFrame(dev_rows, columns=["device_id", "os", "is_emulator"]).astype({"is_emulator": "Int64"})
devices.loc[rng.choice(devices.index, 30, replace=False), "is_emulator"] = pd.NA

# ----------------------------------------------------------- weekly sales
weeks = pd.date_range("2024-01-01", periods=104, freq="W-MON")
sales_rows = []
sales_stores = stores.store_id.values[:8]
items = np.arange(1, 16)
item_cat = {i: ["grocery", "household", "electronics", "toys", "apparel"][(i - 1) % 5] for i in items}
item_price = {i: float(rng.choice([2.49, 3.99, 5.49, 12.99, 24.99, 39.99])) for i in items}
for s in sales_stores:
    s_scale = rng.uniform(0.6, 1.6)
    for i in items:
        base = rng.uniform(15, 120) * s_scale
        trend = rng.uniform(-0.002, 0.004)
        for w_i, w in enumerate(weeks):
            woy = w.isocalendar().week
            season = 1 + 0.25 * np.sin(2 * np.pi * (woy - 10) / 52)
            if item_cat[i] in ("toys", "electronics") and woy >= 46:
                season *= 1.8 + 0.1 * (woy - 46)
            promo = rng.random() < 0.08
            mu = base * season * (1 + trend * w_i) * (1.5 if promo else 1.0)
            sales_rows.append([int(s), int(i), item_cat[i], w, int(rng.poisson(mu)),
                               round(item_price[i] * (0.8 if promo else 1.0), 2), int(promo)])
sales = pd.DataFrame(sales_rows, columns=["store_id", "item_id", "category", "week_start", "units_sold", "price", "on_promo"])
drop = rng.random(len(sales)) < 0.015  # scattered missing weeks
closure = (sales.store_id == sales_stores[2]) & sales.week_start.between("2024-08-05", "2024-08-19")  # 3-week closure
sales = sales[~drop & ~closure].reset_index(drop=True)
sales["units_sold"] = sales["units_sold"].astype("Int64")
sales.loc[rng.choice(sales.index, 25, replace=False), "units_sold"] = pd.NA

# ------------------------------------------------------------------ write
tx_out = tx.drop(columns=["is_fraud"])
for df, cols in [(tx_out, ["txn_ts"]), (cb, ["reported_date"]), (customers, ["signup_date"]),
                 (payment_methods, ["created_at"]), (stores, ["opened_date"]), (sales, ["week_start"])]:
    for c in cols:
        df[c] = pd.to_datetime(df[c])
tx_out["txn_ts"] = tx_out["txn_ts"].dt.strftime("%Y-%m-%d %H:%M:%S")
payment_methods["created_at"] = payment_methods["created_at"].dt.strftime("%Y-%m-%d %H:%M:%S")
for df, c in [(cb, "reported_date"), (customers, "signup_date"), (stores, "opened_date"), (sales, "week_start")]:
    df[c] = df[c].dt.strftime("%Y-%m-%d")

tx_out.to_csv(OUT / "transactions.csv", index=False, float_format="%.2f")
cb.to_csv(OUT / "chargebacks.csv", index=False, float_format="%.2f")
customers.to_csv(OUT / "customers.csv", index=False)
payment_methods.to_csv(OUT / "payment_methods.csv", index=False)
devices.to_csv(OUT / "devices.csv", index=False)
stores.to_csv(OUT / "stores.csv", index=False)
sales.to_csv(OUT / "weekly_sales.csv", index=False, float_format="%.2f")

if __name__ == "__main__":
    for f in sorted(OUT.glob("*.csv")):
        print(f"{f.name:22s} {sum(1 for _ in open(f)) - 1:7d} rows  {f.stat().st_size / 1e6:5.2f} MB")
