"""pandas questions for notebooks 04-05. Each reference solution is a function
whose parameter names are table names; check() passes fresh copies of those
tables. Fields as in questions_sql.py; `naive` is a wrong function.
"""

import numpy as np  # noqa: F401
import pandas as pd  # noqa: F401

from .core import register

NB4 = "04_pandas_core"
NB5 = "05_pandas_timeseries_forecasting"


def p01(transactions):
    return (transactions[transactions["status"] == "declined"]
            .groupby("decline_reason", as_index=False)
            .agg(n_declines=("txn_id", "size"))
            .sort_values(["n_declines", "decline_reason"], ascending=[False, True])
            .reset_index(drop=True))


def p01_naive(transactions):
    return (transactions.groupby("decline_reason", dropna=False, as_index=False)
            .agg(n_declines=("txn_id", "size"))
            .sort_values(["n_declines", "decline_reason"], ascending=[False, True]))


# ------------------------------------------------------------ NB4: pandas core
def p02(customers):
    seg = customers.drop_duplicates()["segment"].fillna("unknown")
    return (seg.value_counts().rename_axis("segment").reset_index(name="n_customers")
            .sort_values(["n_customers", "segment"], ascending=[False, True]).reset_index(drop=True))


def p02_naive(customers):
    seg = customers["segment"].fillna("unknown")
    return (seg.value_counts().rename_axis("segment").reset_index(name="n_customers")
            .sort_values(["n_customers", "segment"], ascending=[False, True]).reset_index(drop=True))


def p03(transactions, customers):
    t = transactions.dropna(subset=["customer_id"])
    m = t.merge(customers[["customer_id"]].drop_duplicates(), on="customer_id", how="left", indicator=True)
    orphans = m[m["_merge"] == "left_only"]
    return pd.DataFrame({"n_rows": [len(orphans)], "n_customer_ids": [orphans["customer_id"].nunique()]})


def p03_naive(transactions, customers):
    m = transactions.merge(customers[["customer_id"]].drop_duplicates(), on="customer_id", how="left", indicator=True)
    orphans = m[m["_merge"] == "left_only"]
    return pd.DataFrame({"n_rows": [len(orphans)], "n_customer_ids": [orphans["customer_id"].nunique()]})


def p04(chargebacks):
    first = chargebacks.sort_values(["reported_date", "chargeback_id"]).drop_duplicates("txn_id", keep="first")
    return (first.assign(reason=first["reason"].fillna("unknown"))
            .groupby("reason", as_index=False)
            .agg(n_chargebacks=("txn_id", "size"), total_cb_amount=("cb_amount", "sum"))
            .round(2).sort_values(["total_cb_amount", "reason"], ascending=[False, True]).reset_index(drop=True))


def p04_naive(chargebacks):
    return (chargebacks.assign(reason=chargebacks["reason"].fillna("unknown"))
            .groupby("reason", as_index=False)
            .agg(n_chargebacks=("txn_id", "size"), total_cb_amount=("cb_amount", "sum"))
            .round(2).sort_values(["total_cb_amount", "reason"], ascending=[False, True]).reset_index(drop=True))


def p05(transactions):
    latest = transactions.sort_values(["txn_ts", "txn_id"]).drop_duplicates("txn_id", keep="last")
    return (latest[latest["status"] == "approved"]
            .groupby("channel", as_index=False)
            .agg(n_txns=("txn_id", "size"), total_amount=("amount", "sum"))
            .round(2).sort_values("channel").reset_index(drop=True))


def p05_naive(transactions):
    d = transactions.drop_duplicates()
    return (d[d["status"] == "approved"]
            .groupby("channel", as_index=False)
            .agg(n_txns=("txn_id", "size"), total_amount=("amount", "sum"))
            .round(2).sort_values("channel").reset_index(drop=True))


def p06(transactions, chargebacks):
    latest = (transactions.sort_values(["txn_ts", "txn_id"]).drop_duplicates("txn_id", keep="last")
              .query("status == 'approved'"))
    cb = chargebacks.drop_duplicates("txn_id")[["txn_id"]].assign(has_cb=1)
    m = latest.merge(cb, on="txn_id", how="left", validate="one_to_one")
    out = m.groupby("channel", as_index=False).agg(n_approved=("txn_id", "size"), n_chargebacks=("has_cb", "count"))
    out["cb_rate_pct"] = (100 * out["n_chargebacks"] / out["n_approved"]).round(2)
    return out


def p06_naive(transactions, chargebacks):
    m = transactions[transactions["status"] == "approved"].merge(chargebacks, on="txn_id", how="left")
    out = m.groupby("channel", as_index=False).agg(n_approved=("txn_id", "size"), n_chargebacks=("chargeback_id", "count"))
    out["cb_rate_pct"] = (100 * out["n_chargebacks"] / out["n_approved"]).round(2)
    return out


def p07(transactions):
    t = (transactions.sort_values(["txn_ts", "txn_id"]).drop_duplicates("txn_id", keep="last")
         .query("status == 'approved'").dropna(subset=["customer_id", "amount"]))
    t = t.assign(cust_avg=t.groupby("customer_id")["amount"].transform("mean"),
                 n=t.groupby("customer_id")["amount"].transform("size"))
    t = t[t["n"] >= 5].assign(ratio=lambda d: d["amount"] / d["cust_avg"])
    top = t.sort_values(["ratio", "txn_id"], ascending=[False, True]).head(10)
    return top[["txn_id", "customer_id", "amount", "cust_avg", "ratio"]].round(2).reset_index(drop=True)


def p07_naive(transactions):
    t = (transactions.sort_values(["txn_ts", "txn_id"]).drop_duplicates("txn_id", keep="last")
         .query("status == 'approved'").dropna(subset=["customer_id"]).fillna({"amount": 0}))
    t = t.assign(cust_avg=t.groupby("customer_id")["amount"].transform("mean"),
                 n=t.groupby("customer_id")["amount"].transform("size"))
    t = t[t["n"] >= 5].assign(ratio=lambda d: d["amount"] / d["cust_avg"])
    top = t.sort_values(["ratio", "txn_id"], ascending=[False, True]).head(10)
    return top[["txn_id", "customer_id", "amount", "cust_avg", "ratio"]].round(2).reset_index(drop=True)


def p08(transactions):
    t = (transactions.sort_values(["txn_ts", "txn_id"]).drop_duplicates("txn_id", keep="last")
         .query("status == 'approved' and channel == 'in_store'").dropna(subset=["amount"]))
    g = t.groupby(["store_id", "amount"], as_index=False).agg(n_txns=("txn_id", "size"))
    g["freq_rank"] = g.groupby("store_id")["n_txns"].rank(method="dense", ascending=False).astype(int)
    return g[g["freq_rank"] <= 2].sort_values(["store_id", "freq_rank", "amount"]).reset_index(drop=True)


def p08_naive(transactions):
    t = (transactions.sort_values(["txn_ts", "txn_id"]).drop_duplicates("txn_id", keep="last")
         .query("status == 'approved' and channel == 'in_store'").dropna(subset=["amount"]))
    g = t.groupby(["store_id", "amount"], as_index=False).agg(n_txns=("txn_id", "size"))
    g["freq_rank"] = g.groupby("store_id")["n_txns"].rank(method="first", ascending=False).astype(int)
    return g[g["freq_rank"] <= 2].sort_values(["store_id", "freq_rank", "amount"]).reset_index(drop=True)


def p09(transactions):
    t = (transactions.sort_values(["txn_ts", "txn_id"]).drop_duplicates("txn_id", keep="last")
         .query("status == 'approved'").dropna(subset=["customer_id", "amount"]))
    t = t.assign(cum_spend=t.groupby("customer_id")["amount"].cumsum())
    first = t[t["cum_spend"] > 500].drop_duplicates("customer_id", keep="first")
    return (first.sort_values(["txn_ts", "txn_id"]).head(15)
            [["customer_id", "txn_id", "txn_ts", "cum_spend"]].round({"cum_spend": 2}).reset_index(drop=True))


def p09_naive(transactions):
    t = transactions.query("status == 'approved'").dropna(subset=["customer_id", "amount"])
    t = t.assign(cum_spend=t.groupby("customer_id")["amount"].cumsum())
    first = t[t["cum_spend"] > 500].drop_duplicates("customer_id", keep="first")
    return (first.sort_values(["txn_ts", "txn_id"]).head(15)
            [["customer_id", "txn_id", "txn_ts", "cum_spend"]].round({"cum_spend": 2}).reset_index(drop=True))


def p10(transactions):
    t = (transactions.sort_values(["txn_ts", "txn_id"]).drop_duplicates("txn_id", keep="last")
         .dropna(subset=["customer_id"]))
    t = t.assign(gap_min=t.groupby("customer_id")["txn_ts"].diff().dt.total_seconds() / 60)
    out = (t.groupby("customer_id").agg(n_txns=("txn_id", "size"), median_gap_min=("gap_min", "median"))
           .query("n_txns >= 5").reset_index())
    return (out.sort_values(["median_gap_min", "customer_id"]).head(10)
            [["customer_id", "n_txns", "median_gap_min"]].round(2).reset_index(drop=True))


def p10_naive(transactions):
    t = transactions.sort_values("txn_ts").dropna(subset=["customer_id"])
    t = t.assign(gap_min=t.groupby("customer_id")["txn_ts"].diff().dt.total_seconds() / 60)
    out = (t.groupby("customer_id").agg(n_txns=("txn_id", "size"), median_gap_min=("gap_min", "median"))
           .query("n_txns >= 5").reset_index())
    return (out.sort_values(["median_gap_min", "customer_id"]).head(10)
            [["customer_id", "n_txns", "median_gap_min"]].round(2).reset_index(drop=True))


def p11(transactions):
    t = (transactions.sort_values(["txn_ts", "txn_id"]).drop_duplicates("txn_id", keep="last")
         .query("status == 'approved'"))
    out = t.pivot_table(index=t["txn_ts"].dt.to_period("M").astype(str).rename("month"),
                        columns="channel", values="amount", aggfunc="sum", fill_value=0)
    return out.round(2).reset_index().rename_axis(columns=None)


def p11_naive(transactions):
    t = transactions.query("status == 'approved'")
    out = t.pivot_table(index=t["txn_ts"].dt.to_period("M").astype(str).rename("month"),
                        columns="channel", values="amount", aggfunc="sum", fill_value=0)
    return out.round(2).reset_index().rename_axis(columns=None)


def p12(transactions, customers):
    t = (transactions.sort_values(["txn_ts", "txn_id"]).drop_duplicates("txn_id", keep="last")
         .query("status == 'approved'"))
    m = t.merge(customers.drop_duplicates("customer_id")[["customer_id", "segment"]], on="customer_id", how="left")
    m["segment"] = m["segment"].fillna("unknown")
    return (m.groupby("segment", as_index=False)
            .agg(n_txns=("txn_id", "size"), n_null_amount=("amount", lambda s: s.isna().sum()),
                 avg_amount=("amount", "mean"))
            .round(2).sort_values("segment").reset_index(drop=True))


def p12_naive(transactions, customers):
    t = (transactions.sort_values(["txn_ts", "txn_id"]).drop_duplicates("txn_id", keep="last")
         .query("status == 'approved'")).assign(amount=lambda d: d["amount"].fillna(0))
    m = t.merge(customers.drop_duplicates("customer_id")[["customer_id", "segment"]], on="customer_id", how="left")
    m["segment"] = m["segment"].fillna("unknown")
    return (m.groupby("segment", as_index=False)
            .agg(n_txns=("txn_id", "size"), n_null_amount=("amount", lambda s: s.isna().sum()),
                 avg_amount=("amount", "mean"))
            .round(2).sort_values("segment").reset_index(drop=True))


def p13(transactions, customers):
    c = customers.drop_duplicates("customer_id")
    first = (transactions.query("status == 'approved'").groupby("customer_id", as_index=False)
             .agg(first_ts=("txn_ts", "min")))
    m = c.merge(first, on="customer_id")
    m["days_to_first"] = (m["first_ts"] - m["signup_date"]).dt.days
    return (m.groupby(m["signup_date"].dt.year.rename("signup_year"))
            .agg(n_customers=("customer_id", "size"), median_days_to_first=("days_to_first", "median"))
            .reset_index())


def p13_naive(transactions, customers):
    first = (transactions.query("status == 'approved'").groupby("customer_id", as_index=False)
             .agg(first_ts=("txn_ts", "min")))
    m = customers.merge(first, on="customer_id")
    m["days_to_first"] = (m["first_ts"] - m["signup_date"]).dt.days
    return (m.groupby(m["signup_date"].dt.year.rename("signup_year"))
            .agg(n_customers=("customer_id", "size"), median_days_to_first=("days_to_first", "median"))
            .reset_index())


def p14(transactions):
    t = (transactions.sort_values(["txn_ts", "txn_id"]).drop_duplicates("txn_id", keep="last")
         .dropna(subset=["customer_id"]).sort_values(["customer_id", "txn_ts"]).reset_index(drop=True))
    t["txns_in_10min"] = t.groupby("customer_id").rolling("10min", on="txn_ts")["txn_id"].count().to_numpy()
    out = t[t["txns_in_10min"] >= 4]
    return (out.sort_values(["txn_ts", "txn_id"]).head(20)
            [["txn_id", "customer_id", "txn_ts", "txns_in_10min"]].reset_index(drop=True))


def p14_naive(transactions):
    t = transactions.dropna(subset=["customer_id"]).sort_values(["customer_id", "txn_ts"]).reset_index(drop=True)
    t["txns_in_10min"] = t.groupby("customer_id").rolling("10min", on="txn_ts")["txn_id"].count().to_numpy()
    out = t[t["txns_in_10min"] >= 4]
    return (out.sort_values(["txn_ts", "txn_id"]).head(20)
            [["txn_id", "customer_id", "txn_ts", "txns_in_10min"]].reset_index(drop=True))


def p15(customers):
    pct = customers.drop_duplicates()["state"].fillna("unknown").value_counts(normalize=True) * 100
    out = pct.round(2).rename_axis("state").reset_index(name="pct")
    return out.sort_values(["pct", "state"], ascending=[False, True]).head(5).reset_index(drop=True)


def p15_naive(customers):
    pct = customers.drop_duplicates()["state"].value_counts(normalize=True) * 100
    out = pct.round(2).rename_axis("state").reset_index(name="pct")
    return out.sort_values(["pct", "state"], ascending=[False, True]).head(5).reset_index(drop=True)


# ------------------------------------------------- NB5: time series, forecasting
def _grid(ws, col="units_sold"):
    """Complete store x item x week grid for one measure (missing weeks become NaN)."""
    keys = ["store_id", "item_id"]
    full = pd.MultiIndex.from_product(
        [ws[k].unique() for k in keys] + [pd.date_range(ws["week_start"].min(), ws["week_start"].max(), freq="W-MON")],
        names=keys + ["week_start"])
    return ws.set_index(keys + ["week_start"])[col].astype("float64").reindex(full)


def p16(weekly_sales):
    n_weeks = weekly_sales["week_start"].nunique()
    n_items = weekly_sales["item_id"].nunique()
    seen = weekly_sales.groupby("store_id").size()
    out = (n_weeks * n_items - seen).rename("n_missing").reset_index()
    return out[out["n_missing"] > 0].sort_values(["n_missing", "store_id"], ascending=[False, True]).reset_index(drop=True)


def p16_naive(weekly_sales):
    out = (weekly_sales["units_sold"].isna().groupby(weekly_sales["store_id"]).sum()
           .rename("n_missing").reset_index())
    return out[out["n_missing"] > 0].sort_values(["n_missing", "store_id"], ascending=[False, True]).reset_index(drop=True)


def p17(weekly_sales):
    g = _grid(weekly_sales)
    filled = g.groupby(level=["store_id", "item_id"]).ffill()
    aug = filled.loc[103].loc[(slice(None), slice("2024-08-05", "2024-08-26"))]
    return aug.groupby("item_id").sum().rename("units_filled").reset_index()


def p17_naive(weekly_sales):
    g = _grid(weekly_sales).fillna(0)
    aug = g.loc[103].loc[(slice(None), slice("2024-08-05", "2024-08-26"))]
    return aug.groupby("item_id").sum().rename("units_filled").reset_index()


def p18(weekly_sales):
    g = _grid(weekly_sales).rename("units").to_frame()
    g["lag_1"] = g.groupby(level=["store_id", "item_id"])["units"].shift(1)
    g = g.dropna()
    return (g[g["units"] > g["lag_1"]].groupby(level="store_id").size()
            .rename("n_increases").reset_index())


def p18_naive(weekly_sales):
    g = weekly_sales.sort_values(["store_id", "item_id", "week_start"]).dropna(subset=["units_sold"]).copy()
    g["lag_1"] = g["units_sold"].shift(1)
    g = g.dropna(subset=["lag_1"])
    return (g[g["units_sold"] > g["lag_1"]].groupby("store_id").size().rename("n_increases").reset_index())


def p19(weekly_sales):
    g = _grid(weekly_sales).rename("units").to_frame()
    g["fc"] = g.groupby(level=["store_id", "item_id"])["units"].transform(lambda s: s.shift(1).rolling(4).mean())
    g = g.dropna().reset_index()
    g = g[g["week_start"] >= "2025-01-01"].merge(weekly_sales[["store_id", "item_id", "week_start", "category"]],
                                                  on=["store_id", "item_id", "week_start"])
    g["abs_err"] = (g["units"] - g["fc"]).abs()
    return g.groupby("category", as_index=False).agg(mae=("abs_err", "mean")).round(2)


def p19_naive(weekly_sales):
    g = _grid(weekly_sales).rename("units").to_frame()
    g["fc"] = g.groupby(level=["store_id", "item_id"])["units"].transform(lambda s: s.rolling(4).mean())
    g = g.dropna().reset_index()
    g = g[g["week_start"] >= "2025-01-01"].merge(weekly_sales[["store_id", "item_id", "week_start", "category"]],
                                                  on=["store_id", "item_id", "week_start"])
    g["abs_err"] = (g["units"] - g["fc"]).abs()
    return g.groupby("category", as_index=False).agg(mae=("abs_err", "mean")).round(2)


def p20(weekly_sales):
    cut = weekly_sales["week_start"].max() - pd.Timedelta(weeks=11)  # first test week
    train, test = weekly_sales[weekly_sales["week_start"] < cut], weekly_sales[weekly_sales["week_start"] >= cut]
    last = (train.dropna(subset=["units_sold"]).sort_values("week_start")
            .groupby(["store_id", "item_id"])["units_sold"].last().rename("fc").reset_index())
    m = test.dropna(subset=["units_sold"]).merge(last, on=["store_id", "item_id"])
    m["abs_err"] = (m["units_sold"] - m["fc"]).abs()
    return m.groupby("store_id", as_index=False).agg(mae=("abs_err", "mean")).round(2)


def p20_naive(weekly_sales):
    cut = weekly_sales["week_start"].max() - pd.Timedelta(weeks=11)
    test = weekly_sales[weekly_sales["week_start"] >= cut]
    last = (weekly_sales.dropna(subset=["units_sold"]).sort_values("week_start")
            .groupby(["store_id", "item_id"])["units_sold"].last().rename("fc").reset_index())
    m = test.dropna(subset=["units_sold"]).merge(last, on=["store_id", "item_id"])
    m["abs_err"] = (m["units_sold"] - m["fc"]).abs()
    return m.groupby("store_id", as_index=False).agg(mae=("abs_err", "mean")).round(2)


def p21(weekly_sales):
    g = _grid(weekly_sales).rename("units").to_frame()
    g["fc"] = g.groupby(level=["store_id", "item_id"])["units"].shift(52)
    g = g.dropna().reset_index()
    g = g[g["week_start"] >= g["week_start"].max() - pd.Timedelta(weeks=11)]
    cat = weekly_sales.drop_duplicates(["store_id", "item_id"])[["store_id", "item_id", "category"]]
    g = g.merge(cat, on=["store_id", "item_id"])
    g["abs_err"] = (g["units"] - g["fc"]).abs()
    out = g.groupby("category").agg(mae=("abs_err", "mean"), err=("abs_err", "sum"), actual=("units", "sum"))
    out["wape_pct"] = 100 * out["err"] / out["actual"]
    return out[["mae", "wape_pct"]].round(2).reset_index()


def p21_naive(weekly_sales):
    g = weekly_sales.sort_values(["store_id", "item_id", "week_start"]).copy()
    g["units"] = g["units_sold"].astype("float64")
    g["fc"] = g.groupby(["store_id", "item_id"])["units"].shift(52)
    g = g.dropna(subset=["units", "fc"])
    g = g[g["week_start"] >= g["week_start"].max() - pd.Timedelta(weeks=11)]
    g["abs_err"] = (g["units"] - g["fc"]).abs()
    out = g.groupby("category").agg(mae=("abs_err", "mean"), err=("abs_err", "sum"), actual=("units", "sum"))
    out["wape_pct"] = 100 * out["err"] / out["actual"]
    return out[["mae", "wape_pct"]].round(2).reset_index()


def p22(transactions):
    t = transactions.sort_values(["txn_ts", "txn_id"]).drop_duplicates("txn_id", keep="last")
    daily = t[t["status"] == "declined"].set_index("txn_ts").resample("D")["txn_id"].count().rename("actual")
    d = daily.to_frame().assign(fc=daily.shift(7)).loc["2025-12-01":]
    err = (d["actual"] - d["fc"]).abs()
    nz = d["actual"] > 0
    return pd.DataFrame({"mae": [err.mean()], "rmse": [((d["actual"] - d["fc"]) ** 2).mean() ** 0.5],
                         "mape_pct": [100 * (err[nz] / d.loc[nz, "actual"]).mean()],
                         "wape_pct": [100 * err.sum() / d["actual"].sum()]}).round(2)


def p22_naive(transactions):
    t = transactions.sort_values(["txn_ts", "txn_id"]).drop_duplicates("txn_id", keep="last")
    daily = t[t["status"] == "declined"].groupby(t["txn_ts"].dt.normalize())["txn_id"].count().rename("actual")
    d = daily.to_frame().assign(fc=daily.shift(7)).loc["2025-12-01":]
    err = (d["actual"] - d["fc"]).abs()
    nz = d["actual"] > 0
    return pd.DataFrame({"mae": [err.mean()], "rmse": [((d["actual"] - d["fc"]) ** 2).mean() ** 0.5],
                         "mape_pct": [100 * (err[nz] / d.loc[nz, "actual"]).mean()],
                         "wape_pct": [100 * err.sum() / d["actual"].sum()]}).round(2)


def p23(weekly_sales):
    tot = weekly_sales.groupby(["week_start", "store_id"])["units_sold"].sum().unstack("store_id")
    tot = tot.reindex(pd.date_range(tot.index.min(), tot.index.max(), freq="W-MON"))
    cur, prior = tot.loc["2025-01-01":], tot.shift(52).loc["2025-01-01":]
    both = cur.notna() & prior.notna()
    out = pd.DataFrame({"units_2025": cur.where(both).sum(), "units_prior_year": prior.where(both).sum()})
    out["yoy_pct"] = 100 * (out["units_2025"] / out["units_prior_year"] - 1)
    return out.round(2).reset_index()


def p23_naive(weekly_sales):
    tot = weekly_sales.groupby(["store_id", "week_start"])["units_sold"].sum().rename("units").reset_index()
    tot["prior"] = tot.groupby("store_id")["units"].shift(52)
    cur = tot[tot["week_start"] >= "2025-01-01"].dropna()
    out = cur.groupby("store_id").agg(units_2025=("units", "sum"), units_prior_year=("prior", "sum"))
    out["yoy_pct"] = 100 * (out["units_2025"] / out["units_prior_year"] - 1)
    return out.round(2).reset_index()


def p24(weekly_sales):
    ws = weekly_sales[weekly_sales["category"] == "toys"]
    ws = ws.assign(woy=ws["week_start"].dt.isocalendar().week.astype(int))
    prof = ws.groupby("woy")["units_sold"].mean()
    out = (prof / ws["units_sold"].mean()).round(2).rename("seasonal_index").reset_index()
    return out.sort_values(["seasonal_index", "woy"], ascending=[False, True]).head(5).reset_index(drop=True)


def p24_naive(weekly_sales):
    ws = weekly_sales[weekly_sales["category"] == "toys"]
    ws = ws.assign(woy=ws["week_start"].dt.isocalendar().week.astype(int))
    prof = ws.groupby("woy")["units_sold"].sum()
    out = (prof / prof.mean()).round(2).rename("seasonal_index").reset_index()
    return out.sort_values(["seasonal_index", "woy"], ascending=[False, True]).head(5).reset_index(drop=True)


def p25(weekly_sales):
    s = weekly_sales.pivot_table(index=["category", "store_id", "item_id"], columns="on_promo",
                                 values="units_sold", aggfunc="mean")
    s["lift_pct"] = 100 * (s[1] / s[0] - 1)
    return s.groupby("category", as_index=False)["lift_pct"].mean().round(2).rename(columns={"lift_pct": "avg_lift_pct"})


def p25_naive(weekly_sales):
    s = weekly_sales.pivot_table(index="category", columns="on_promo", values="units_sold", aggfunc="mean")
    return (100 * (s[1] / s[0] - 1)).round(2).rename("avg_lift_pct").reset_index()


QUESTIONS = [
    dict(
        id="p01", kind="pandas", nb=NB4, level="easy", minutes=3,
        title="Declines by reason",
        prompt="Count declined transaction rows per `decline_reason`. Sort by `n_declines` descending, "
               "then `decline_reason` ascending.",
        columns=["decline_reason", "n_declines"], ordered=True,
        solution=p01, naive=p01_naive,
        trap="`groupby` drops NULL keys by default, but `dropna=False` without the status filter adds a NULL "
             "group for approved rows. Filter first.",
        hint="Only declined rows have a decline_reason.",
    ),
]

LATEST = ("First deduplicate: keep only the latest row per `txn_id` (largest `txn_ts`). "
          "The export has exact duplicates and later corrected rows.")

QUESTIONS += [
    dict(
        id="p02", kind="pandas", nb=NB4, level="easy", minutes=4,
        title="Customers per segment",
        prompt="`customers` contains exact duplicate rows. Count distinct customer rows per `segment`, showing a "
               "NULL segment as `'unknown'`. Sort by `n_customers` descending, then `segment` ascending.",
        columns=["segment", "n_customers"], ordered=True, solution=p02, naive=p02_naive,
        trap="Eight customers appear twice. Counting before `drop_duplicates()` inflates the counts.",
        hint="Dedupe first, then fillna, then value_counts.",
    ),
    dict(
        id="p03", kind="pandas", nb=NB4, level="medium", minutes=7,
        title="Orphan transactions (anti-join)",
        prompt="Find transactions whose non-NULL `customer_id` has no row in `customers` (orphans). Guest checkouts "
               "(NULL `customer_id`) are not orphans. Return one row: `n_rows` (transaction rows, no dedupe) and "
               "`n_customer_ids` (distinct orphan ids).",
        columns=["n_rows", "n_customer_ids"], ordered=True, solution=p03, naive=p03_naive,
        trap="A left merge with `indicator=True` marks guest rows `left_only` too, because NULL never matches. "
             "Drop NULL keys first. Dedupe the right side so the merge does not fan out.",
        hint="merge(..., how='left', indicator=True), then filter `_merge == 'left_only'`.",
    ),
    dict(
        id="p04", kind="pandas", nb=NB4, level="medium", minutes=7,
        title="Chargebacks by reason, de-duplicated",
        prompt="Some chargebacks were re-filed: the same `txn_id` appears twice. Keep only the first filing per "
               "`txn_id` (earliest `reported_date`, then lowest `chargeback_id`). Per `reason` (NULL shown as "
               "`'unknown'`) return `n_chargebacks` and `total_cb_amount` (sum of `cb_amount`, 2 decimals). "
               "Sort by `total_cb_amount` descending, then `reason`.",
        columns=["reason", "n_chargebacks", "total_cb_amount"], ordered=True, solution=p04, naive=p04_naive,
        trap="Re-filed rows double count both the number and the dollars. A NULL reason silently disappears from "
             "`groupby` unless you fill it first.",
        hint="sort_values, then drop_duplicates('txn_id').",
    ),
    dict(
        id="p05", kind="pandas", nb=NB4, level="medium", minutes=8,
        title="Latest row per transaction",
        prompt=LATEST + " Then keep status `'approved'` and return per `channel` the number of transactions "
               "`n_txns` and `total_amount` (sum of `amount`, NULL skipped, 2 decimals). Sort by `channel`.",
        columns=["channel", "n_txns", "total_amount"], ordered=True, solution=p05, naive=p05_naive,
        trap="`drop_duplicates()` only removes exact copies. Near-duplicates share a `txn_id` but have a later "
             "`txn_ts` and a corrected status or amount, so you must sort and dedupe on `txn_id`.",
        hint="sort_values(['txn_ts','txn_id']).drop_duplicates('txn_id', keep='last')",
    ),
    dict(
        id="p06", kind="pandas", nb=NB4, level="hard", minutes=10,
        title="Chargeback rate by channel",
        prompt=LATEST + " Keep approved rows. Left-join the chargebacks (one row per `txn_id`: dedupe `chargebacks` "
               "first). Per `channel` return `n_approved`, `n_chargebacks` (approved transactions that have a "
               "chargeback) and `cb_rate_pct` = 100 * n_chargebacks / n_approved, 2 decimals. Use "
               "`validate='one_to_one'` on the merge to prove there is no fan-out.",
        columns=["channel", "n_approved", "n_chargebacks", "cb_rate_pct"], ordered=False, solution=p06, naive=p06_naive,
        trap="Raw `transactions` has duplicate txn_ids and raw `chargebacks` has re-filed txns. Joining them as-is "
             "multiplies rows and the rate is wrong in both numerator and denominator.",
        hint="Dedupe both sides, then merge with validate='one_to_one'.",
    ),
    dict(
        id="p07", kind="pandas", nb=NB4, level="medium", minutes=9,
        title="Amount vs customer average (transform)",
        prompt=LATEST + " Keep approved rows with non-NULL `customer_id` and non-NULL `amount`. Add the customer's "
               "average amount `cust_avg` (over these rows) and keep customers with at least 5 such rows. "
               "`ratio` = amount / cust_avg. Return the 10 rows with the highest ratio: `txn_id`, `customer_id`, "
               "`amount`, `cust_avg`, `ratio` (2 decimals). Sort by unrounded `ratio` descending, then `txn_id`.",
        columns=["txn_id", "customer_id", "amount", "cust_avg", "ratio"], ordered=True, solution=p07, naive=p07_naive,
        trap="`mean` skips NULL amounts, which is correct. Filling NULL with 0 first drags every customer average "
             "down and inflates every ratio.",
        hint="groupby('customer_id')['amount'].transform('mean')",
    ),
    dict(
        id="p08", kind="pandas", nb=NB4, level="medium", minutes=9,
        title="Most common in-store price points (dense rank)",
        prompt=LATEST + " Keep approved in-store rows with non-NULL `amount`. For each `store_id` count rows per "
               "`amount` (`n_txns`), then rank amounts within the store by `n_txns` descending with "
               "`method='dense'` (`freq_rank`). Return amounts with `freq_rank` 1 or 2, including ties. "
               "Columns: `store_id`, `amount`, `n_txns`, `freq_rank`. Sort by `store_id`, `freq_rank`, `amount`.",
        columns=["store_id", "amount", "n_txns", "freq_rank"], ordered=True, solution=p08, naive=p08_naive,
        trap="With `method='first'` tied counts get arbitrary distinct ranks and a tied amount is dropped. "
             "Dense gives tied amounts the same rank and no gap after them.",
        hint="groupby(...)['n_txns'].rank(method='dense', ascending=False)",
    ),
    dict(
        id="p09", kind="pandas", nb=NB4, level="hard", minutes=11,
        title="When did a customer cross 500 in spend? (cumsum per group)",
        prompt=LATEST + " Keep approved rows with non-NULL `customer_id` and `amount`. In time order "
               "(`txn_ts`, then `txn_id`) compute each customer's running spend `cum_spend`. For each customer "
               "take the first transaction where `cum_spend` exceeds 500. Return the 15 earliest such "
               "transactions by `txn_ts` then `txn_id`: `customer_id`, `txn_id`, `txn_ts`, `cum_spend` (2 decimals).",
        columns=["customer_id", "txn_id", "txn_ts", "cum_spend"], ordered=True, solution=p09, naive=p09_naive,
        trap="Duplicate and near-duplicate rows are counted twice in the cumulative sum, so customers cross the "
             "threshold early. Sort before `cumsum`.",
        hint="groupby('customer_id')['amount'].cumsum(), then drop_duplicates('customer_id').",
    ),
    dict(
        id="p10", kind="pandas", nb=NB4, level="hard", minutes=10,
        title="Fastest repeat shoppers (diff per customer)",
        prompt=LATEST + " Keep all statuses, drop NULL `customer_id`. Per customer compute the gap in minutes "
               "between consecutive transactions (`diff` within the customer). For customers with at least 5 "
               "transactions return `n_txns` and `median_gap_min` (2 decimals). Show the 10 smallest medians, "
               "sorted by `median_gap_min`, then `customer_id`.",
        columns=["customer_id", "n_txns", "median_gap_min"], ordered=True, solution=p10, naive=p10_naive,
        trap="Without deduping, a duplicated row creates a 0-minute gap. Without `groupby` before `diff`, the "
             "first row of a customer is compared with the previous customer's last row.",
        hint="groupby('customer_id')['txn_ts'].diff().dt.total_seconds() / 60",
    ),
    dict(
        id="p11", kind="pandas", nb=NB4, level="medium", minutes=8,
        title="Monthly approved amount by channel (pivot_table)",
        prompt=LATEST + " Keep approved rows. Build a table with one row per calendar month (text `YYYY-MM` in the "
               "column `month`) and one column per channel (`in_store`, `online`) holding the sum of `amount` "
               "(2 decimals; 0 if none). Sort by `month`.",
        columns=["month", "in_store", "online"], ordered=True, solution=p11, naive=p11_naive,
        trap="Near-duplicate rows carry a corrected amount, so summing the raw export double counts them. "
             "`pivot_table` leaves a column-axis name and a month index you should flatten.",
        hint="dt.to_period('M').astype(str), pivot_table(fill_value=0), reset_index().",
    ),
    dict(
        id="p12", kind="pandas", nb=NB4, level="medium", minutes=9,
        title="Average amount by segment with NULLs",
        prompt=LATEST + " Keep approved rows. Left-join each row to `customers` (deduped by `customer_id`) to get "
               "`segment`; unmatched customers, guests and NULL segments all become `'unknown'`. Per segment return "
               "`n_txns` (all rows), `n_null_amount` (rows with NULL `amount`) and `avg_amount` (mean over "
               "non-NULL amounts, 2 decimals). Sort by `segment`.",
        columns=["segment", "n_txns", "n_null_amount", "avg_amount"], ordered=True, solution=p12, naive=p12_naive,
        trap="`mean` skips NULL, which is what you want. `fillna(0)` before averaging treats uncaptured payments as "
             "free and lowers the average.",
        hint="merge how='left', fillna('unknown') on segment, agg with a lambda for the NULL count.",
    ),
    dict(
        id="p13", kind="pandas", nb=NB4, level="medium", minutes=9,
        title="Days from signup to first purchase",
        prompt="Dedupe `customers` by `customer_id`. For each customer find the earliest approved transaction "
               "timestamp (customers without one are left out) and the whole days between `signup_date` and "
               "that timestamp. Per signup year return `n_customers` and `median_days_to_first`. "
               "Sort by `signup_year`.",
        columns=["signup_year", "n_customers", "median_days_to_first"], ordered=True, solution=p13, naive=p13_naive,
        trap="Duplicate customer rows fan out the merge and double their weight in counts and medians.",
        hint="(first_ts - signup_date).dt.days; group by signup_date.dt.year.",
    ),
    dict(
        id="p14", kind="pandas", nb=NB4, level="hard", minutes=14,
        title="Velocity: transactions in the last 10 minutes",
        prompt=LATEST + " Drop NULL `customer_id`, keep all statuses. For each row count that customer's "
               "transactions in the window (`txn_ts` - 10 minutes, `txn_ts`], including the row itself "
               "(`txns_in_10min`, use `rolling('10min')`). Keep rows with `txns_in_10min` >= 4 and return the "
               "first 20 by `txn_ts`, then `txn_id`: `txn_id`, `customer_id`, `txn_ts`, `txns_in_10min`.",
        columns=["txn_id", "customer_id", "txn_ts", "txns_in_10min"], ordered=True, solution=p14, naive=p14_naive,
        trap="Rolling by time needs data sorted by time within each customer. Duplicate rows a few seconds apart "
             "fake a burst of activity.",
        hint="sort by customer_id, txn_ts; groupby().rolling('10min', on='txn_ts').",
    ),
    dict(
        id="p15", kind="pandas", nb=NB4, level="easy", minutes=5,
        title="Customer share by state",
        prompt="Drop exact duplicate rows in `customers`. Return the 5 largest states by share of customer rows as "
               "a percentage (`pct`, 2 decimals), with NULL state counted as `'unknown'` and included in the "
               "denominator. Sort by `pct` descending, then `state`.",
        columns=["state", "pct"], ordered=True, solution=p15, naive=p15_naive,
        trap="`value_counts(normalize=True)` drops NULL by default, so the shares are computed over the wrong "
             "total and every percentage is slightly high.",
        hint="fillna('unknown') or dropna=False.",
    ),
    # ------------------------------------------------------------------ NB5
    dict(
        id="p16", kind="pandas", nb=NB5, level="easy", minutes=6,
        title="Missing store-item weeks",
        prompt="Every store-item should have one row for every week in the data (104 Mondays, 2024-01-01 to "
               "2025-12-22) and each store carries the same 15 items. Per `store_id` count missing store-item "
               "weeks (`n_missing`, rows that do not exist, not NULL `units_sold`). Keep stores with at least one. "
               "Sort by `n_missing` descending, then `store_id`.",
        columns=["store_id", "n_missing"], ordered=True, solution=p16, naive=p16_naive,
        trap="A missing week is an absent row, not a NULL cell. `isna()` only finds the 25 NULL `units_sold` values.",
        hint="Expected rows = weeks x items; subtract the rows you have.",
    ),
    dict(
        id="p17", kind="pandas", nb=NB5, level="hard", minutes=12,
        title="Fill the closure weeks",
        prompt="Reindex `weekly_sales` to a complete store x item x week grid (all Mondays 2024-01-01 to "
               "2025-12-22). Fill every missing or NULL `units_sold` with the last earlier observed value of the "
               "same store-item (forward fill within the series). For store 103 return per `item_id` the sum "
               "of the filled values for weeks 2024-08-05 to 2024-08-26 as `units_filled`.",
        columns=["item_id", "units_filled"], ordered=False, solution=p17, naive=p17_naive,
        trap="Forward fill must stay inside each store-item (`groupby().ffill()`), otherwise values leak across "
             "series. Filling a closure with 0 invents a demand drop.",
        hint="MultiIndex.from_product + reindex, then groupby(level=[...]).ffill().",
    ),
    dict(
        id="p18", kind="pandas", nb=NB5, level="hard", minutes=11,
        title="Lag-1 feature without leakage",
        prompt="Build the complete store x item x week grid. Add `lag_1` = previous calendar week's `units_sold` "
               "for the same store-item (use `groupby().shift(1)` on the grid). Among rows where both `units_sold` "
               "and `lag_1` are non-NULL, count per `store_id` the weeks where `units_sold` > `lag_1`: `n_increases`.",
        columns=["store_id", "n_increases"], ordered=False, solution=p18, naive=p18_naive,
        trap="`shift(1)` on the raw rows takes the previous row, not the previous week. After a missing week it "
             "compares across the gap, and without `groupby` the first week of one series gets the last week of "
             "another.",
        hint="Reindex first so one row = one week, then shift within each series.",
    ),
    dict(
        id="p19", kind="pandas", nb=NB5, level="hard", minutes=13,
        title="Trailing 4-week mean forecast",
        prompt="On the complete grid, forecast each store-item week as the mean of the previous 4 calendar weeks "
               "(`shift(1)` then `rolling(4)`, default `min_periods`, so any NULL in the window gives no "
               "forecast). For weeks from 2025-01-01 where both forecast and `units_sold` exist, return the MAE "
               "(mean absolute error, 2 decimals) per `category`.",
        columns=["category", "mae"], ordered=False, solution=p19, naive=p19_naive,
        trap="A rolling mean without `shift(1)` includes the week you are predicting. That is leakage and the "
             "error looks much too good.",
        hint="s.shift(1).rolling(4).mean() inside groupby().transform.",
    ),
    dict(
        id="p20", kind="pandas", nb=NB5, level="medium", minutes=10,
        title="Time split and last-value baseline",
        prompt="Use a time split: the last 12 weeks (2025-10-06 to 2025-12-22) are the test set, everything "
               "earlier is training. For each store-item the naive forecast for every test week is the last "
               "non-NULL `units_sold` in the training data. Evaluate on test rows with non-NULL `units_sold` and "
               "return `mae` (2 decimals) per `store_id`.",
        columns=["store_id", "mae"], ordered=False, solution=p20, naive=p20_naive,
        trap="Taking 'last value' from the whole table uses test-period data as the forecast. Split by date "
             "first, then derive the forecast from training rows only.",
        hint="Filter week_start < cutoff before groupby().last().",
    ),
    dict(
        id="p21", kind="pandas", nb=NB5, level="hard", minutes=13,
        title="Seasonal naive baseline: MAE and WAPE",
        prompt="Seasonal-naive forecast: the value from exactly 52 weeks earlier in the same store-item, using the "
               "complete grid. Evaluate on the last 12 weeks (2025-10-06 to 2025-12-22), rows where forecast and "
               "actual are both non-NULL. Per `category` return `mae` and `wape_pct` = 100 * sum(abs error) / "
               "sum(actual), both 2 decimals.",
        columns=["category", "mae", "wape_pct"], ordered=False, solution=p21, naive=p21_naive,
        trap="`shift(52)` on rows only equals 52 weeks when no week is missing. Store 103's closure and the "
             "scattered gaps misalign it. Reindex to the grid first.",
        hint="groupby(level=[store, item]).shift(52) on the reindexed series.",
    ),
    dict(
        id="p22", kind="pandas", nb=NB5, level="hard", minutes=14,
        title="Daily declines: MAE, RMSE, MAPE, WAPE",
        prompt=LATEST + " Count declined transactions per calendar day with `resample('D')` so days with zero "
               "declines exist. Forecast each day with the count 7 days earlier. For 2025-12-01 to 2025-12-31 "
               "return one row with `mae`, `rmse`, `mape_pct` (mean of 100 * abs error / actual over days with "
               "actual > 0 only) and `wape_pct` = 100 * sum(abs error) / sum(actual). All 2 decimals.",
        columns=["mae", "rmse", "mape_pct", "wape_pct"], ordered=True, solution=p22, naive=p22_naive,
        trap="`groupby(date)` leaves out zero-count days, so `shift(7)` points at the wrong day. MAPE divides "
             "by actual and is undefined on zero days, so WAPE is the safer metric for small counts.",
        hint="resample('D')['txn_id'].count() gives zeros for empty days.",
    ),
    dict(
        id="p23", kind="pandas", nb=NB5, level="medium", minutes=11,
        title="Store-week totals and year-over-year growth",
        prompt="Sum `units_sold` (NULL skipped) per store and week, then reindex each store to every Monday so "
               "closed weeks are NULL. Compare each 2025 week (from 2025-01-06) with the same week 52 weeks "
               "earlier. Using only weeks where both totals exist, return per `store_id`: `units_2025`, "
               "`units_prior_year` and `yoy_pct` = 100 * (units_2025 / units_prior_year - 1), 2 decimals.",
        columns=["store_id", "units_2025", "units_prior_year", "yoy_pct"], ordered=False, solution=p23, naive=p23_naive,
        trap="Store 103 has no rows for 3 weeks. A plain `shift(52)` on its rows lines 2025 up with the wrong "
             "2024 weeks. Reindex before shifting and drop pairs with a missing side.",
        hint="unstack store_id into columns, reindex the week index, shift(52).",
    ),
    dict(
        id="p24", kind="pandas", nb=NB5, level="medium", minutes=9,
        title="Week-of-year seasonality profile",
        prompt="For category `toys` compute the mean `units_sold` per ISO week number (`dt.isocalendar().week`), "
               "then `seasonal_index` = that mean / the overall mean of `units_sold` for toys (2 decimals). "
               "Return the 5 highest weeks: `woy`, `seasonal_index`. Sort by `seasonal_index` descending, "
               "then `woy`.",
        columns=["woy", "seasonal_index"], ordered=True, solution=p24, naive=p24_naive,
        trap="Some ISO weeks appear in the data more often than others (2024-12-30 is week 1 of 2025). "
             "Summing instead of averaging gives those weeks extra weight.",
        hint="mean per woy divided by overall mean, not sum.",
    ),
    dict(
        id="p25", kind="pandas", nb=NB5, level="medium", minutes=10,
        title="Promo lift within each series",
        prompt="For each store-item compute mean `units_sold` in promo weeks (`on_promo` = 1) and in non-promo "
               "weeks, and `lift_pct` = 100 * (promo / non-promo - 1). Then average `lift_pct` over the "
               "store-items of each `category` and return `category`, `avg_lift_pct` (2 decimals).",
        columns=["category", "avg_lift_pct"], ordered=False, solution=p25, naive=p25_naive,
        trap="Comparing pooled promo and non-promo averages mixes items with different base volume. "
             "Compute lift within each series, then average.",
        hint="pivot_table with on_promo as columns, per store-item.",
    ),
]

register(QUESTIONS)
