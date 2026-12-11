"""Export Kaimo data as flat CSV files for Tableau Public.

Run from the repo root:  python3 tableau/export_for_tableau.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

DATA = Path("data")
OUT = Path("tableau")
LAST_MONTH = pd.Period("2025-12", "M")

customers = pd.read_parquet(DATA / "customers.parquet")
merchants = pd.read_parquet(DATA / "merchants.parquet")
transactions = pd.read_parquet(DATA / "transactions.parquet")
repayments = pd.read_parquet(DATA / "repayments.parquet")
spend = pd.read_parquet(DATA / "marketing_spend.parquet")

customers["cohort"] = customers.signup_date.dt.to_period("M")
tx = (transactions.merge(repayments, on="transaction_id")
      .merge(merchants, on="merchant_id")
      .merge(customers, on="customer_id"))
tx["purchase_month"] = tx.purchased_at.dt.to_period("M")
tx["tenure"] = (tx.purchase_month - tx.cohort).apply(lambda p: p.n)

# expected loss and late fees: channel rates from mature purchases (due by 31 Oct), as in notebook 07
mature = tx[tx.due_date <= "2025-10-31"]
by_channel = mature.groupby("acquisition_channel")
loss_rate = mature.amount.where(mature.status == "unpaid", 0).groupby(mature.acquisition_channel).sum() / by_channel.amount.sum()
late_fee_rate = by_channel.late_fee_yen.sum() / by_channel.amount.sum()

tx["fee_revenue"] = tx.amount * tx.merchant_fee_rate
tx["expected_late_fees"] = tx.amount * tx.acquisition_channel.map(late_fee_rate)
tx["expected_loss"] = tx.amount * tx.acquisition_channel.map(loss_rate)
tx["contribution"] = (tx.fee_revenue + tx.expected_late_fees - tx.expected_loss
                      - tx.coupon_discount_yen - tx.cashback_yen)
tx["is_mature"] = tx.due_date <= "2025-10-31"
tx["is_late"] = tx.status.isin(["paid_late", "unpaid"]) & tx.is_mature
tx["is_default"] = tx.status.eq("unpaid") & tx.is_mature

# 1. transactions
cols = ["transaction_id", "customer_id", "purchased_at", "purchase_month", "amount", "category",
        "merchant_fee_rate", "payment_plan", "fee_revenue", "expected_late_fees", "expected_loss",
        "coupon_discount_yen", "cashback_yen", "contribution", "status", "is_mature", "is_late",
        "is_default", "acquisition_channel", "age_band", "region", "device", "cohort",
        "tenure"]
t_out = tx[cols].copy()
t_out["purchased_at"] = t_out.purchased_at.dt.date
for c in ["purchase_month", "cohort"]:
    t_out[c] = t_out[c].dt.to_timestamp().dt.date
money = ["fee_revenue", "expected_late_fees", "expected_loss", "contribution"]
t_out[money] = t_out[money].round(2)
t_out.to_csv(OUT / "kaimo_transactions.csv", index=False)

# 2. customers with lifecycle segment on 31 Dec (notebook 05 rules)
snap = pd.Timestamp("2025-12-31 23:59:59")
per_cust = tx.groupby("customer_id").agg(purchases=("transaction_id", "size"), gmv=("amount", "sum"),
                                         contribution=("contribution", "sum"), last_purchase=("purchased_at", "max"))
n_90 = tx[tx.purchased_at > snap - pd.Timedelta(days=90)].groupby("customer_id").size()
c_out = customers.join(per_cust, on="customer_id")
c_out["purchases_90d"] = c_out.customer_id.map(n_90).fillna(0)
first_purchase = c_out.customer_id.map(tx.groupby("customer_id").purchased_at.min())
recency = (snap - c_out.last_purchase).dt.days
age = (snap - first_purchase).dt.days
c_out["segment"] = np.select(
    [c_out.last_purchase.isna(), age <= 30, (recency <= 30) & (c_out.purchases_90d >= 3), recency <= 30,
     recency <= 60, recency <= 120],
    ["never_bought", "new", "loyal", "active", "at_risk", "lapsing"], "churned")
c_out["signup_date"] = c_out.signup_date.dt.date
c_out["last_purchase"] = c_out.last_purchase.dt.date
c_out["cohort"] = c_out.cohort.dt.to_timestamp().dt.date
c_out.drop(columns="purchases_90d").round(2).to_csv(OUT / "kaimo_customers.csv", index=False)

# 3. monthly spend and sign-ups by channel
new = customers.groupby(["cohort", "acquisition_channel"]).size().rename("new_customers").reset_index()
new.columns = ["month", "channel", "new_customers"]
sp = spend.assign(month=pd.PeriodIndex(spend.month, freq="M"))
monthly = new.merge(sp, on=["month", "channel"], how="left").fillna({"spend_yen": 0})
monthly["month"] = monthly.month.dt.to_timestamp().dt.date
monthly.to_csv(OUT / "kaimo_monthly_channel.csv", index=False)

# 4. cumulative contribution per acquired customer (eligible cohorts only, notebook 07)
size = customers.groupby(["acquisition_channel", "cohort"]).size()
contrib = tx.groupby(["acquisition_channel", "cohort", "tenure"]).contribution.sum()
rows = []
for ch in sorted(customers.acquisition_channel.unique()):
    total = 0
    for m in range(12):
        cohorts = [c for c in size[ch].index if (LAST_MONTH - c).n >= m]
        total += sum(contrib.get((ch, k, m), 0) for k in cohorts) / size[ch].loc[cohorts].sum()
        rows.append((ch, m, round(total, 1)))
curve = pd.DataFrame(rows, columns=["channel", "tenure", "cum_contribution"])

# 5. channel economics
ltv = {"instagram_ads": 582, "merchant_checkout": 1037, "organic": 1491, "referral": 1677, "tv": 875}
econ = pd.DataFrame({"spend_yen": spend.groupby("channel").spend_yen.sum(),
                     "new_customers": customers.groupby("acquisition_channel").size()}).fillna(0)
econ.index.name = "channel"
econ["cac"] = (econ.spend_yen / econ.new_customers).round(0)
econ["ltv"] = pd.Series(ltv)
econ["ltv_cac"] = (econ.ltv / econ.cac).replace(np.inf, np.nan).round(2)
econ["expected_net_yen"] = (econ.new_customers * (econ.ltv - econ.cac)).round(0)
econ["loss_rate"] = loss_rate.round(4)
first_cohorts = customers[customers.cohort <= pd.Period("2025-06", "M")]
active_m6 = tx[(tx.tenure == 6) & (tx.cohort <= pd.Period("2025-06", "M"))]
econ["retention_m6"] = (active_m6.groupby("acquisition_channel").customer_id.nunique()
                        / first_cohorts.groupby("acquisition_channel").size()).round(3)
payback = curve.merge(econ.cac, left_on="channel", right_index=True)
payback = payback[payback.cum_contribution >= payback.cac].groupby("channel").tenure.min()
econ["payback_month"] = payback
econ.reset_index().to_csv(OUT / "kaimo_channel_economics.csv", index=False)
curve.merge(econ[["cac"]], left_on="channel", right_index=True).to_csv(OUT / "kaimo_cum_contribution.csv", index=False)

# 6. A/B test results from notebook 08
ab = pd.DataFrame([
    ("Coupon", "Second purchase within 14 days, %", 40.2, 31.8, 8.4, 5.95, 10.85, 0.001),
    ("Coupon", "Retained, days 60-119, %", 30.51, 30.55, -0.04, -2.4, 2.3, 0.97),
    ("Coupon", "Late rate, first 30 days, %", 5.19, 4.69, 0.50, -0.29, 1.29, 0.21),
    ("Coupon", "Contribution per customer, ¥", 571, 723, -151, -207, -95, 0.001),
    ("Cashback", "October GMV per customer, ¥", 11728, 12145, -417, -2633, 1799, 0.71),
    ("Cashback", "Active in October, %", 82.0, 81.2, 0.8, -3.5, 5.0, 0.72),
    ("Cashback", "Nov-Dec GMV per customer, ¥", 18050, 18491, -441, -4759, 3877, 0.84),
], columns=["campaign", "metric", "treatment", "control", "difference", "ci_low", "ci_high", "p_value"])
ab["relative_diff"] = (ab.difference / ab.control).round(4)
ab["rel_ci_low"] = (ab.ci_low / ab.control).round(4)
ab["rel_ci_high"] = (ab.ci_high / ab.control).round(4)
ab["significant"] = np.where((ab.ci_low > 0) | (ab.ci_high < 0), "yes", "no")
ab.to_csv(OUT / "kaimo_ab_results.csv", index=False)

# 7. 2026 budget scenario from notebook 09 (marginal CAC markup 1.3)
budget = pd.DataFrame([
    ("instagram_ads", 9.19, 1.50, -5.68, -0.93, 6029, 984),
    ("tv", 6.31, 1.00, -4.59, -0.73, 1964, 311),
    ("merchant_checkout", 6.81, 6.81, 1.89, 1.89, 8390, 8392),
    ("referral", 2.95, 4.50, 1.81, 2.19, 2840, 3990),
    ("retention_test", 0.00, 1.00, 0.00, -1.00, 0, 0),
], columns=["line", "spend_2025_m", "spend_2026_m", "net_2025_m", "net_2026_m", "new_2025", "new_2026"])
budget.to_csv(OUT / "kaimo_budget_2026.csv", index=False)

for f in sorted(OUT.glob("*.csv")):
    print(f.name, len(pd.read_csv(f)))
