"""Data loading, SQL engine, and the answer checker."""

import datetime as dt
import decimal
import inspect
import math
import time
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

DATA = Path(__file__).resolve().parent.parent / "data"

# explicit types so DuckDB and pandas agree and nothing depends on sniffing
SCHEMA = {
    "customers": {"customer_id": "INTEGER", "signup_date": "DATE", "state": "VARCHAR", "segment": "VARCHAR"},
    "stores": {"store_id": "INTEGER", "region": "VARCHAR", "store_format": "VARCHAR", "opened_date": "DATE"},
    "payment_methods": {"payment_method_id": "INTEGER", "customer_id": "INTEGER", "method_type": "VARCHAR",
                        "card_country": "VARCHAR", "created_at": "TIMESTAMP"},
    "devices": {"device_id": "VARCHAR", "os": "VARCHAR", "is_emulator": "INTEGER"},
    "transactions": {"txn_id": "INTEGER", "customer_id": "INTEGER", "store_id": "INTEGER",
                     "payment_method_id": "INTEGER", "device_id": "VARCHAR", "channel": "VARCHAR",
                     "txn_ts": "TIMESTAMP", "amount": "DECIMAL(10,2)", "status": "VARCHAR",
                     "decline_reason": "VARCHAR"},
    "chargebacks": {"chargeback_id": "INTEGER", "txn_id": "INTEGER", "reported_date": "DATE",
                    "reason": "VARCHAR", "cb_amount": "DECIMAL(10,2)"},
    "weekly_sales": {"store_id": "INTEGER", "item_id": "INTEGER", "category": "VARCHAR", "week_start": "DATE",
                     "units_sold": "INTEGER", "price": "DECIMAL(10,2)", "on_promo": "INTEGER"},
}
DATE_COLS = {t: [c for c, ty in cols.items() if ty in ("DATE", "TIMESTAMP")] for t, cols in SCHEMA.items()}

_con = None
_frames = None


def con():
    """Shared DuckDB connection with every CSV loaded as a table."""
    global _con
    if _con is None:
        _con = duckdb.connect()
        for t, cols in SCHEMA.items():
            spec = "{" + ", ".join(f"'{c}': '{ty}'" for c, ty in cols.items()) + "}"
            _con.execute(f"CREATE TABLE {t} AS SELECT * FROM read_csv('{(DATA / (t + '.csv')).as_posix()}', "
                         f"header=true, columns={spec})")
    return _con


def sql(query):
    """Run a SQL query against the dataset and return a DataFrame."""
    return con().execute(query).df()


def load(*names):
    """Fresh copies of the tables as pandas DataFrames.

    load() returns a dict of every table; load("transactions") returns one frame;
    load("transactions", "customers") returns a tuple.
    """
    global _frames
    if _frames is None:
        _frames = {}
        for t, cols in SCHEMA.items():
            df = pd.read_csv(DATA / f"{t}.csv", parse_dates=DATE_COLS[t])
            for c, ty in cols.items():
                if ty == "INTEGER":
                    df[c] = df[c].astype("Int64")
            _frames[t] = df
    if not names:
        return {k: v.copy() for k, v in _frames.items()}
    out = tuple(_frames[n].copy() for n in names)
    return out[0] if len(out) == 1 else out


# ------------------------------------------------------------------ checker
REGISTRY = {}


def register(questions):
    for q in questions:
        assert q["id"] not in REGISTRY, q["id"]
        REGISTRY[q["id"]] = q


def _norm_value(v):
    if v is None or v is pd.NA or v is pd.NaT:
        return None
    if isinstance(v, (float, np.floating)) and math.isnan(v):
        return None
    if isinstance(v, (bool, np.bool_)):
        return int(v)
    if isinstance(v, (int, np.integer)):
        return int(v)
    if isinstance(v, (float, np.floating, decimal.Decimal)):
        f = round(float(v), 2)
        return int(f) if f == int(f) else f
    if isinstance(v, (pd.Timestamp, dt.datetime)):
        v = pd.Timestamp(v)
        return v.strftime("%Y-%m-%d") if v == v.normalize() else v.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(v, dt.date):
        return v.isoformat()
    if isinstance(v, (pd.Timedelta, dt.timedelta)):
        return round(pd.Timedelta(v).total_seconds(), 2)
    return str(v)


def _to_frame(x):
    if isinstance(x, pd.Series):
        x = x.reset_index() if x.index.name or any(x.index.names) else x.to_frame()
    if not isinstance(x, pd.DataFrame):
        x = pd.DataFrame({"answer": [x]})
    if not isinstance(x.index, pd.RangeIndex) and any(n is not None for n in x.index.names):
        x = x.reset_index()
    x = x.copy()
    x.columns = [str(c).strip().lower() for c in x.columns]
    return x


def _rows(df):
    return [tuple(_norm_value(v) for v in r) for r in df.itertuples(index=False, name=None)]


def _key(row):
    return tuple((0, "") if v is None else (1, v) if isinstance(v, (int, float)) else (2, str(v)) for v in row)


def _close(a, b):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= 0.011
    return a == b


def _same_rows(r1, r2):
    return all(_close(a, b) for a, b in zip(r1, r2))


def compare(got, expected, ordered=False):
    """Return None if equal, else a short description of the first difference."""
    got, expected = _to_frame(got), _to_frame(expected)
    exp_cols = list(expected.columns)
    missing = [c for c in exp_cols if c not in got.columns]
    extra = [c for c in got.columns if c not in exp_cols]
    if missing or extra:
        msg = []
        if missing:
            msg.append(f"missing column(s) {missing}")
        if extra:
            msg.append(f"unexpected column(s) {extra}")
        return "; ".join(msg) + f". Expected columns: {exp_cols}"
    if got.columns.duplicated().any():
        return "duplicate column names in your result"
    g, e = _rows(got[exp_cols]), _rows(expected)
    if len(g) != len(e):
        return f"row count: yours {len(g)}, expected {len(e)}"
    if not ordered:
        g, e = sorted(g, key=_key), sorted(e, key=_key)
    for i, (a, b) in enumerate(zip(g, e)):
        if not _same_rows(a, b):
            where = f"row {i + 1}" if ordered else "at least one row"
            return f"same row count, but {where} differs. One of yours: {dict(zip(exp_cols, a))}"
    return None


def _blank_sql(q):
    if not isinstance(q, str):
        return False
    body = "\n".join(l for l in q.splitlines() if not l.strip().startswith("--")).strip()
    return body in ("", "...", ";")


def _run(qdef, answer):
    """Evaluate an answer (SQL string or function). Returns (frame or None, error)."""
    if qdef["kind"] == "sql":
        return sql(answer), None
    params = list(inspect.signature(answer).parameters)
    tables = load()
    args = [tables[p] for p in params]
    return answer(*args), None


def reference(qid):
    """Run the reference solution (used by the self-test and notebook builder)."""
    q = REGISTRY[qid]
    return _to_frame(_run(q, q["solution"])[0])


def check(qid, answer, verbose=True):
    """Check an answer. Prints PASS or a hint. Returns True/False (None if blank)."""
    q = REGISTRY[qid]

    def say(msg):
        if verbose:
            print(msg)

    if answer is None or answer is ... or _blank_sql(answer):
        say(f"{qid}: not answered yet")
        return None
    if q["kind"] == "mc":
        if not isinstance(answer, str) or answer.strip().upper() not in q["options"]:
            say(f"{qid}: answer with one letter from {', '.join(q['options'])}")
            return False
        ok = answer.strip().upper() == q["solution"]
        say(f"{qid}: PASS" if ok else f"{qid}: not yet. hint: {q['hint']}")
        return ok
    try:
        got, _ = _run(q, answer)
    except NotImplementedError:
        say(f"{qid}: not answered yet")
        return None
    except Exception as exc:  # show the error, never crash the notebook
        say(f"{qid}: your answer raised {type(exc).__name__}: {str(exc).splitlines()[0][:300]}")
        return False
    if got is None:
        say(f"{qid}: not answered yet (your function returned None)")
        return None
    diff = compare(got, reference(qid), q.get("ordered", False))
    if diff is None:
        say(f"{qid}: PASS")
        return True
    say(f"{qid}: not yet. {diff}")
    if q.get("hint"):
        say(f"hint: {q['hint']}")
    return False


# -------------------------------------------------------------- timed mocks
_clock = {}


def start_clock(minutes):
    _clock["end"] = time.time() + minutes * 60
    _clock["minutes"] = minutes
    print(f"Clock started: {minutes} minutes. Call time_left() any time.")


def time_left():
    if "end" not in _clock:
        print("Clock not started. Run the start-the-clock cell first.")
        return
    s = int(_clock["end"] - time.time())
    if s <= 0:
        print(f"TIME IS UP ({-s // 60} min {-s % 60} s over). Stop and review what you have.")
    else:
        print(f"{s // 60} min {s % 60} s left of {_clock['minutes']}.")


# ------------------------------------------------------- forecasting mock
FORECAST_CUTOFF = pd.Timestamp("2025-11-03")  # test weeks: this Monday onward (8 weeks)


def _store_week_totals():
    ws = load("weekly_sales")
    return ws.groupby(["store_id", "week_start"], as_index=False)["units_sold"].sum().astype({"units_sold": float})


def score_forecast(pred):
    """Score store-week forecasts for the test weeks (week_start >= FORECAST_CUTOFF).

    pred: DataFrame with columns store_id, week_start, forecast.
    Prints MAE and WAPE for your forecast and for a seasonal-naive baseline
    (same store, 52 weeks earlier). Returns a dict of the numbers.
    """
    tot = _store_week_totals()
    actual = tot[tot.week_start >= FORECAST_CUTOFF]
    p = pred[["store_id", "week_start", "forecast"]].copy()
    p["store_id"] = p["store_id"].astype("Int64")
    p["week_start"] = pd.to_datetime(p["week_start"])
    m = actual.merge(p, on=["store_id", "week_start"], how="left")
    if m["forecast"].isna().any():
        print(f"missing forecasts for {int(m['forecast'].isna().sum())} of {len(m)} store-weeks; scoring them as 0")
    m["forecast"] = m["forecast"].astype(float).fillna(0)
    last_year = tot.assign(week_start=tot.week_start + pd.Timedelta(weeks=52)).rename(columns={"units_sold": "snaive"})
    m = m.merge(last_year, on=["store_id", "week_start"], how="left")

    def metrics(col):
        err = (m[col] - m["units_sold"]).abs()
        return round(err.mean(), 1), round(100 * err.sum() / m["units_sold"].sum(), 2)

    yours, base = metrics("forecast"), metrics("snaive")
    print(f"your forecast:   MAE {yours[0]:>8}  WAPE {yours[1]:>6}%")
    print(f"seasonal naive:  MAE {base[0]:>8}  WAPE {base[1]:>6}%")
    return {"mae": yours[0], "wape": yours[1], "baseline_mae": base[0], "baseline_wape": base[1]}
