# Kaimo: where to spend a BNPL marketing budget

Kaimo is a fictional Japanese buy-now-pay-later service. Customers buy at online shops and pay by the 27th of the next month, or in 3 or 12 instalments. Kaimo earns a fee from the merchant on every purchase and a late fee when a customer pays late. It loses the purchase amount when a customer never pays.

The question from the head of marketing, January 2026: where should the 2026 acquisition budget go, which customers deserve attention, and did the two 2025 campaigns work?

The data is synthetic (24,000 customers, 89,285 purchases in 2025), built to behave like a real BNPL book: channels differ in retention and credit risk, campaigns were randomised, and late payments mature over time.

![Budget 2025 dashboard](tableau/preview_budget_2025.jpg)

Interactive version: [Tableau Public dashboard](https://public.tableau.com/app/profile/yulia.vovk/viz/KaimoBNPLMarketingChannelEconomics/Budget2025)

## Answer

Cut Instagram ads and TV to small test budgets, grow referral in steps, keep merchant checkout flat, and stop broad discounts. On 2025 data this moves the expected net result of paid acquisition from −¥6.6M to about +¥1.4M (assuming extra spend buys customers at 1.3× the average CAC) while spending ¥14.8M instead of ¥25.3M. The price is about 5,500 fewer paid new customers and about ¥100M less 12-month GMV from them, out of ¥594M total GMV.

| Channel | 2025 spend | CAC | 12-month LTV | LTV / CAC | Expected net |
|---|---|---|---|---|---|
| instagram_ads | ¥9.2M | ¥1,524 | ¥582 | 0.38 | −¥5.7M |
| tv | ¥6.3M | ¥3,212 | ¥875 | 0.27 | −¥4.6M |
| merchant_checkout | ¥6.8M | ¥812 | ¥1,037 | 1.28 | +¥1.9M |
| referral | ¥2.9M | ¥1,038 | ¥1,677 | 1.62 | +¥1.8M |
| organic | no spend | | ¥1,491 | | +¥7.1M |

LTV here is contribution, not revenue: merchant fee plus expected late fees, minus expected credit losses, coupons and cashback.

- Instagram customers retain worst (5.7% still active in month 6 against 14.3% for referral) and lose the most to defaults (0.94% of GMV against 0.21%).
- The March–April TV burst cost more than ¥4,000 per customer, and organic sign-ups did not rise with it.
- Instagram and TV took 61% of the 2025 budget.

## Campaigns

| Campaign | Design | Result | Decision |
|---|---|---|---|
| ¥500 second-purchase coupon | New customers Jun–Aug, random 50/50 | +8.4 pp second purchases within 14 days; no change in retention 2–4 months later; −¥151 contribution per customer | Do not scale |
| 1% October cashback | Customers active Jul–Sep, random 90/10 | Effect on spend not detectable: 95% CI −22% to +15%, while break-even needs +48% | Do not repeat |

The cashback test had a design problem worth knowing about. Only customers who came back after 1 October were assigned (a triggered assignment), so the test says nothing about bringing back customers who had already left.

## 2026 plan

| Line | Budget | Rule |
|---|---|---|
| instagram_ads | ¥1.5M | Targeting test; keep only if CAC ≤ ¥582 |
| tv | ¥1.0M | Geo test to measure the halo effect; no national burst |
| merchant_checkout | ¥6.8M | Grow only while marginal CAC ≤ ¥1,000 |
| referral | ¥4.5M | Add in steps; stop if marginal CAC > ¥1,300 |
| retention test | ¥1.0M | Win-back for customers 31–60 days since last purchase, 50/50 control |

## How I got there

| Notebook | Question |
|---|---|
| [01_data_quality](notebooks/01_data_quality.ipynb) | Can the data be trusted? Keys, joins, missing values, ranges |
| [02_gmv_drivers](notebooks/02_gmv_drivers.ipynb) | What drove GMV growth: more customers, more purchases per customer, or bigger baskets |
| [03_cohorts_retention](notebooks/03_cohorts_retention.ipynb) | How fast customers stop buying, by acquisition channel |
| [04_activation](notebooks/04_activation.ipynb) | Which early behaviour separates customers who stay |
| [05_segments](notebooks/05_segments.ipynb) | Lifecycle segments that need different marketing actions |
| [06_credit_risk](notebooks/06_credit_risk.ipynb) | Late and default rates by group, on mature purchases only |
| [07_unit_economics](notebooks/07_unit_economics.ipynb) | LTV against CAC and payback by channel |
| [08_campaign_ab_tests](notebooks/08_campaign_ab_tests.ipynb) | Effect of both campaigns with confidence intervals and break-even |
| [09_budget_2026](notebooks/09_budget_2026.ipynb) | Budget scenario, what it costs in GMV, and guardrail metrics |

A few choices that matter:

- **Mature purchases for risk.** A purchase due in late November and unpaid on 31 December may still be paid. Default rates use only purchases due by 31 October, so every one has at least 60 days to cure.
- **Eligible cohorts for LTV.** Each month of customer life is averaged only over cohorts old enough to have reached it. Beyond 12 months the tail is a geometric series with the observed monthly retention.
- **Channel effect checked against age.** Younger customers are riskier, so a channel with a young audience would look risky for the wrong reason. The age mix turned out almost identical across channels, so age does not explain the gap.
- **Marginal CAC in the scenario.** Extra referral spend will not buy customers at the 2025 average price. The scenario uses a markup on marginal CAC and shows the result at 1.0, 1.3 and 1.6.

## Limitations

- The data is synthetic. The methods carry over to real data; the exact numbers do not.
- LTV covers 12 months plus a modelled tail. A channel whose customers mature slowly could look worse than it is.
- Marginal CAC is an assumption. The 2026 tests (Instagram targeting, TV geo test, stepped referral) are there to replace it with measurements.
- TV halo is not measured. Some organic sign-ups may come from TV; the geo test would show how many.

## How to run

```bash
pip install -r requirements.txt
jupyter notebook notebooks/
```

Notebooks read `data/*.parquet` and run in order, each in under a minute.

The Tableau extracts are rebuilt with `python tableau/export_for_tableau.py` from the repo root. `tableau/kaimo_dashboard.twb` is generated by `tableau/build_workbook.py`.

## Structure

```
data/           7 parquet tables: customers, merchants, transactions, repayments,
                campaigns, campaign_assignments, marketing_spend
notebooks/      01–09, analysis in order
tableau/        export scripts, workbook, dashboard previews
```
