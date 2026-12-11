from pathlib import Path
from cwtwb.twb_editor import TWBEditor

REAL = Path(__file__).resolve().parent / "hyper"
H = Path(__file__).resolve().parent / "hyper_copy"  # Tableau locks the open files
OUT = Path(__file__).resolve().parent / "kaimo_dashboard.twb"
COLORS = {"referral": "#2E7D5B", "organic": "#59A89C", "merchant_checkout": "#4E79A7",
          "tv": "#9C755F", "instagram_ads": "#E15759"}
PAID = ["instagram_ads", "merchant_checkout", "referral", "tv"]
step = lambda s: print("·", s)

e = TWBEditor("")
# --- channel economics
e.set_hyper_connection(str(H / "kaimo_channel_economics.hyper"), table_name="Extract")
e._datasource.set("caption", "Channel economics")
step(e.add_calculated_field("Result", 'IF [expected_net_yen] >= 0 THEN "Profit" ELSE "Loss" END', datatype="string"))
e.add_worksheet("Net by channel")
step(e.configure_chart("Net by channel", mark_type="Bar", rows=["channel"], columns=["SUM(expected_net_yen)"],
                       color="Result", label="SUM(expected_net_yen)", sort_descending="SUM(expected_net_yen)",
                       color_map={"Profit": "#2E7D5B", "Loss": "#E15759"}))
e.add_worksheet("LTV vs CAC")
step(e.configure_chart("LTV vs CAC", mark_type="Bar", rows=["channel"], columns=["SUM(ltv)"], color="channel",
                       color_map=COLORS, label="SUM(ltv)", sort_descending="SUM(ltv)",
                       tooltip=["SUM(cac)", "SUM(ltv_cac)", "SUM(payback_month)"],
                       filters=[{"column": "channel", "values": PAID}]))
step(e.add_reference_line("LTV vs CAC", axis_field="SUM(ltv)", value_field="SUM(cac)", scope="per-cell",
                          formula="average", label_type="custom", label="CAC", tooltip="CAC = <Value>"))
def money_text(expr):
    return ('IF ' + expr + ' < 0 THEN "−¥" + STR(ROUND(ABS(' + expr + ') / 1000000, 1)) + "M" '
            'ELSE "¥" + STR(ROUND(' + expr + ' / 1000000, 1)) + "M" END')
step(e.add_calculated_field("Spend text", money_text("SUM([spend_yen])"), datatype="string"))
step(e.add_calculated_field("Net paid text", money_text("SUM([expected_net_yen])"), datatype="string"))
step(e.add_calculated_field("New customers text", "STR(ROUND(SUM([new_customers]) / 1000, 1)) + \"K\"", datatype="string"))
RUN = {"fontsize": 26, "bold": True, "fontcolor": "#1f2a37"}
def big(name, expr, title, filters=None):
    e.add_worksheet(name)
    step(e.configure_chart(name, mark_type="Text", label=expr, filters=filters, label_runs=[{"field": expr, **RUN}]))
    e.set_worksheet_title(name, title)
big("KPI Spend", "Spend text", "Acquisition spend, 2025")
big("KPI New customers", "New customers text", "New customers")
big("KPI Net paid", "Net paid text", "Expected net result, paid channels", filters=[{"column": "channel", "values": PAID}])

# --- payback curves
e.add_hyper_datasource("Payback curves", str(H / "kaimo_cum_contribution.hyper"))
step(e.add_calculated_field("Month of life", "[tenure]", datatype="integer", role="dimension", field_type="quantitative"))
step(e.set_datasource_color_palette("channel", COLORS))
e.add_worksheet("Payback curves")
step(e.configure_dual_axis("Payback curves", mark_type_1="Line", mark_type_2="Line",
                           columns=["Month of life"], rows=["SUM(cum_contribution)", "AVG(cac)"],
                           color_1="channel", color_2="channel", show_labels=False,
                           filters=[{"column": "channel", "values": PAID}]))

# --- monthly spend
e.add_hyper_datasource("Monthly channel", str(H / "kaimo_monthly_channel.hyper"))
e.add_worksheet("Spend by month")
step(e.configure_chart("Spend by month", mark_type="Bar", columns=["MONTH(month)"], rows=["SUM(spend_yen)"],
                       color="channel", color_map=COLORS, filters=[{"column": "channel", "values": PAID}]))

# --- transactions: retention heatmap
e.add_hyper_datasource("Transactions", str(H / "kaimo_transactions.hyper"))
step(e.add_calculated_field("Cohort size", "{ FIXED [cohort] : COUNTD([customer_id]) }", datatype="integer"))
step(e.add_calculated_field("Retention", "COUNTD([customer_id]) / MIN([Cohort size])", datatype="real"))
step(e.add_calculated_field("Month of life", "[tenure]", datatype="integer", role="dimension", field_type="ordinal"))
step(e.add_calculated_field("Tenure filter", "[tenure]", datatype="integer", role="dimension", field_type="quantitative"))
e.add_worksheet("Retention heatmap")
step(e.configure_chart("Retention heatmap", mark_type="Heatmap", rows=["MONTH(cohort)"], columns=["Month of life"],
                       color="Retention", label="Retention",
                       filters=[{"column": "acquisition_channel", "values": list(COLORS), "context": True},
                                {"column": "Tenure filter", "type": "quantitative", "min": "1"}]))
step(e.add_calculated_field("GMV text", money_text("SUM([amount])"), datatype="string"))
big("KPI GMV", "GMV text", "GMV, 2025")
e.set_worksheet_title("Retention heatmap", "Share of each sign-up cohort buying N months later")

# --- customers: segments
e.add_hyper_datasource("Customers", str(H / "kaimo_customers.hyper"))
step(e.add_calculated_field("Share of customers", "COUNT([customer_id]) / MIN({ FIXED : COUNT([customer_id]) })", datatype="real"))
step(e.add_calculated_field("Share of GMV", "SUM([gmv]) / MIN({ FIXED : SUM([gmv]) })", datatype="real"))
e.add_worksheet("Segments")
step(e.configure_chart("Segments", mark_type="Bar", rows=["segment"], columns=["Share of customers", "Share of GMV"],
                       sort_descending="Share of GMV"))
e.set_worksheet_title("Segments", "Segments on 31 Dec: share of customers vs share of GMV")

# --- A/B results
e.add_hyper_datasource("AB tests", str(H / "kaimo_ab_results.hyper"))
step(e.add_calculated_field("Effect vs control", "SUM([relative_diff])", datatype="real"))
step(e.add_calculated_field("CI text", '"95% CI " + STR(ROUND(SUM([rel_ci_low]) * 100)) + "% to " + STR(ROUND(SUM([rel_ci_high]) * 100)) + "%"', datatype="string"))
e.add_worksheet("AB tests")
step(e.configure_chart("AB tests", mark_type="Bar", rows=["campaign", "metric"], columns=["Effect vs control"],
                       color="significant", color_map={"yes": "#2E7D5B", "no": "#B0B7C3"},
                       label="CI text", tooltip=["SUM(treatment)", "SUM(control)", "SUM(p_value)"]))
e.set_worksheet_title("AB tests", "A/B tests: effect vs control (green = significant)")

# --- number formats
e.select_datasource("Transactions"); e.set_field_format("Retention", 'p0%')
e.select_datasource("Customers"); e.set_field_format("Share of customers", 'p0%')
e.select_datasource("Customers"); e.set_field_format("Share of GMV", 'p0%')
e.select_datasource("AB tests"); e.set_field_format("Effect vs control", 'p0%')

# --- dashboards
def kpi(ws):
    node = {"type": "worksheet", "name": ws, "show_title": True}
    if ws.startswith("KPI"):
        node["fit"] = "entire"
    return node
d1 = {"type": "container", "direction": "vertical", "children": [
    {"type": "text", "text": "Instagram ads and TV took 61% of the 2025 budget and lost ¥10M", "fixed_size": 50, "font_size": "20", "bold": True},
    {"type": "text", "text": "Kaimo, a fictional BNPL service. Synthetic data, 2025. Contribution = merchant fee + late fees − expected credit loss − incentives.", "fixed_size": 30, "font_size": "11", "font_color": "#555555"},
    {"type": "container", "direction": "horizontal", "fixed_size": 110, "children": [kpi("KPI Spend"), kpi("KPI New customers"), kpi("KPI GMV"), kpi("KPI Net paid")]},
    {"type": "text", "fixed_size": 30, "runs": [{"text": "■ ", "font_color": "#2E7D5B", "font_size": "14"}, {"text": "referral     ", "font_color": "#333333", "font_size": "11"}, {"text": "■ ", "font_color": "#59A89C", "font_size": "14"}, {"text": "organic     ", "font_color": "#333333", "font_size": "11"}, {"text": "■ ", "font_color": "#4E79A7", "font_size": "14"}, {"text": "merchant_checkout     ", "font_color": "#333333", "font_size": "11"}, {"text": "■ ", "font_color": "#9C755F", "font_size": "14"}, {"text": "tv     ", "font_color": "#333333", "font_size": "11"}, {"text": "■ ", "font_color": "#E15759", "font_size": "14"}, {"text": "instagram_ads     ", "font_color": "#333333", "font_size": "11"}]},
    {"type": "container", "direction": "horizontal", "children": [kpi("Net by channel"), kpi("LTV vs CAC")]},
    {"type": "container", "direction": "horizontal", "children": [dict(kpi("Payback curves"), fixed_size=600), kpi("Spend by month")]},
]}
step(e.add_dashboard("Budget 2025", 1200, 900, layout=d1,
                     worksheet_names=["KPI Spend", "KPI New customers", "KPI GMV", "KPI Net paid", "Net by channel", "LTV vs CAC", "Payback curves", "Spend by month"]))
d2 = {"type": "container", "direction": "vertical", "children": [
    {"type": "text", "text": "Retention, not discounts, drives customer value", "fixed_size": 50, "font_size": "20", "bold": True},
    {"type": "text", "text": "Share of each sign-up cohort that made a purchase N months later; lifecycle segments on 31 Dec 2025; A/B test effects with 95% confidence intervals.", "fixed_size": 30, "font_size": "11", "font_color": "#555555"},
    {"type": "container", "direction": "horizontal", "fixed_size": 300, "children": [
        kpi("Retention heatmap"),
        {"type": "filter", "worksheet": "Retention heatmap", "field": "acquisition_channel", "fixed_size": 180, "mode": "checkdropdown"}]},
    {"type": "container", "direction": "horizontal", "children": [dict(kpi("Segments"), fixed_size=470, fit="width"), dict(kpi("AB tests"), fit="width")]},
]}
step(e.add_dashboard("Customers and campaigns", 1200, 1000, layout=d2,
                     worksheet_names=["Retention heatmap", "Segments", "AB tests"]))
for ws in e.list_worksheets():
    e.set_worksheet_hidden(ws, True)
print(e.save(str(OUT)))
OUT.write_text(OUT.read_text().replace(str(H), str(REAL)))
