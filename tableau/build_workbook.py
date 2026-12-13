from pathlib import Path
from lxml import etree
from cwtwb.twb_editor import TWBEditor

REAL = Path(__file__).resolve().parent / "hyper"
H = Path(__file__).resolve().parent / "hyper_copy"  # Tableau locks the open files
OUT = Path(__file__).resolve().parent / "kaimo_dashboard.twb"

INK, MUTED, BG, CARD = "#1F2933", "#6B7280", "#F2F3EF", "#FFFFFF"
GOOD, BAD, NEUTRAL = "#2F7D5B", "#C8504A", "#C5CBD3"
COLORS = {"Referral": "#2F7D5B", "Organic": "#8DBFA5", "Merchant checkout": "#3F6E9E",
          "TV": "#B88A5A", "Instagram ads": "#C8504A"}
PAID = ["Instagram ads", "Merchant checkout", "Referral", "TV"]
CHANNEL = ('CASE {f} WHEN "instagram_ads" THEN "Instagram ads" WHEN "merchant_checkout" THEN "Merchant checkout" '
           'WHEN "tv" THEN "TV" WHEN "referral" THEN "Referral" WHEN "organic" THEN "Organic" END')
CLEAN = dict(hide_gridlines=True, hide_borders=True, hide_row_field_labels=True, hide_col_field_labels=True,
             hide_sort_controls=True, hide_band_color=True)
step = lambda s: print("·", s)


def money_text(expr):
    return ('IF ' + expr + ' < 0 THEN "−¥" + STR(ROUND(ABS(' + expr + ') / 1000000, 1)) + "M" '
            'ELSE "¥" + STR(ROUND(' + expr + ' / 1000000, 1)) + "M" END')


def channel_field(source="[channel]"):
    step(e.add_calculated_field("Channel", CHANNEL.format(f=source), datatype="string"))
    step(e.set_datasource_color_palette("Channel", COLORS))


e = TWBEditor("")

# --- channel economics
e.set_hyper_connection(str(H / "kaimo_channel_economics.hyper"), table_name="Extract")
e._datasource.set("caption", "Channel economics")
channel_field()
step(e.add_calculated_field("Result", 'IF [expected_net_yen] >= 0 THEN "Profit" ELSE "Loss" END', datatype="string"))
step(e.add_calculated_field("Net result, ¥M", "[expected_net_yen] / 1000000", datatype="real"))
step(e.add_calculated_field("Net label", money_text("SUM([expected_net_yen])"), datatype="string"))
e.add_worksheet("Net by channel")
step(e.configure_chart("Net by channel", mark_type="Bar", rows=["Channel"], columns=["SUM(Net result, ¥M)"],
                       color="Result", label="Net label", sort_descending="SUM(Net result, ¥M)",
                       color_map={"Profit": GOOD, "Loss": BAD}))
step(e.configure_worksheet_style("Net by channel", hide_axes=True, **CLEAN))
e.set_worksheet_title("Net by channel", "Expected net result by channel, 2025")

step(e.add_calculated_field("Pays back", 'IF [ltv] >= [cac] THEN "LTV above CAC" ELSE "LTV below CAC" END', datatype="string"))
def yen(expr):  # values here stay below ¥10,000
    return ('IF ' + expr + ' >= 1000 THEN STR(INT(' + expr + ' / 1000)) + "," + RIGHT("00" + STR(INT(' + expr + ') % 1000), 3) '
            'ELSE STR(INT(' + expr + ')) END')


step(e.add_calculated_field("LTV label", '"LTV ¥" + ' + yen("SUM([ltv])") + ' + "   vs   CAC ¥" + ' + yen("ROUND(SUM([cac]))"), datatype="string"))
e.add_worksheet("LTV vs CAC")
step(e.configure_chart("LTV vs CAC", mark_type="Bar", rows=["Channel"], columns=["SUM(ltv_cac)"], color="Pays back",
                       color_map={"LTV above CAC": GOOD, "LTV below CAC": BAD}, label="LTV label",
                       sort_descending="SUM(ltv_cac)", filters=[{"column": "Channel", "values": PAID}]))
step(e.configure_worksheet_style("LTV vs CAC", hide_axes=True, **CLEAN))
e.set_worksheet_title("LTV vs CAC", "Customer value per ¥1 of acquisition cost")

step(e.add_calculated_field("Spend text", money_text("SUM([spend_yen])"), datatype="string"))
step(e.add_calculated_field("Net paid text", money_text("SUM([expected_net_yen])"), datatype="string"))
step(e.add_calculated_field("New customers text", "STR(ROUND(SUM([new_customers]) / 1000, 1)) + \"K\"", datatype="string"))
RUN = {"fontsize": 24, "bold": True, "fontcolor": INK, "fontname": "Tableau Semibold"}


def big(name, expr, title, filters=None, color=INK):
    e.add_worksheet(name)
    step(e.configure_chart(name, mark_type="Text", label=expr, filters=filters,
                           label_runs=[{"field": expr, **RUN, "fontcolor": color}]))
    e.set_worksheet_title(name, title)


big("KPI Spend", "Spend text", "Acquisition spend")
big("KPI New customers", "New customers text", "New customers")
big("KPI Net paid", "Net paid text", "Net result, paid channels", filters=[{"column": "Channel", "values": PAID}], color=BAD)

# --- payback curves: contribution as a multiple of CAC, break-even at 1
e.add_hyper_datasource("Payback curves", str(H / "kaimo_cum_contribution.hyper"))
channel_field()
step(e.add_calculated_field("Months since sign-up", "[tenure]", datatype="integer", role="dimension", field_type="quantitative"))
step(e.add_calculated_field("Contribution ÷ CAC", "SUM([cum_contribution]) / AVG([cac])", datatype="real"))
step(e.add_calculated_field("Break-even", "1", datatype="real"))
e.add_worksheet("Payback curves")
step(e.configure_chart("Payback curves", mark_type="Line", columns=["Months since sign-up"], rows=["Contribution ÷ CAC"],
                       color="Channel", filters=[{"column": "Channel", "values": PAID}],
                       axis_fixed_range={"min": 0, "max": 11}))
step(e.add_reference_line("Payback curves", axis_field="Contribution ÷ CAC", value_field="SUM(Break-even)",
                          scope="per-table", formula="average", label_type="custom", label="Break-even",
                          tooltip="Contribution has paid back the acquisition cost"))
step(e.configure_worksheet_style("Payback curves", hide_borders=True, hide_sort_controls=True, hide_band_color=True,
                                 gridline_style={"cols": {"line-visibility": "off"}}))
e.set_worksheet_title("Payback curves", "Cumulative contribution as a multiple of CAC")

# --- monthly spend
e.add_hyper_datasource("Monthly channel", str(H / "kaimo_monthly_channel.hyper"))
channel_field()
step(e.add_calculated_field("Spend, ¥M", "[spend_yen] / 1000000", datatype="real"))
e.add_worksheet("Spend by month")
step(e.configure_chart("Spend by month", mark_type="Bar", columns=["MONTH(month)"], rows=["SUM(Spend, ¥M)"],
                       color="Channel", filters=[{"column": "Channel", "values": PAID}]))
step(e.configure_worksheet_style("Spend by month", **CLEAN))
e.set_worksheet_title("Spend by month", "Paid acquisition spend by month, ¥M")

# --- transactions: retention heatmap
e.add_hyper_datasource("Transactions", str(H / "kaimo_transactions.hyper"))
channel_field("[acquisition_channel]")
step(e.add_calculated_field("Cohort size", "{ FIXED [cohort] : COUNTD([customer_id]) }", datatype="integer"))
step(e.add_calculated_field("Retention", "COUNTD([customer_id]) / MIN([Cohort size])", datatype="real"))
step(e.add_calculated_field("Month of life", "[tenure]", datatype="integer", role="dimension", field_type="ordinal"))
step(e.add_calculated_field("Tenure filter", "[tenure]", datatype="integer", role="dimension", field_type="quantitative"))
e.add_worksheet("Retention heatmap")
step(e.configure_chart("Retention heatmap", mark_type="Heatmap", rows=["MONTH(cohort)"], columns=["Month of life"],
                       color="Retention", label="Retention", label_runs=[{"field": "Retention", "fontcolor": INK, "fontsize": 9}],
                       filters=[{"column": "Channel", "values": list(COLORS), "context": True},
                                {"column": "Tenure filter", "type": "quantitative", "min": "1"}]))
step(e.configure_worksheet_style("Retention heatmap", hide_borders=True, hide_sort_controls=True,
                                 hide_row_field_labels=True, hide_band_color=True))
step(e.add_calculated_field("GMV text", money_text("SUM([amount])"), datatype="string"))
big("KPI GMV", "GMV text", "GMV")
e.set_worksheet_title("Retention heatmap", "Share of each monthly sign-up cohort buying N months later")

# --- customers: segments
e.add_hyper_datasource("Customers", str(H / "kaimo_customers.hyper"))
step(e.add_calculated_field("Share of customers", "COUNT([customer_id]) / MIN({ FIXED : COUNT([customer_id]) })", datatype="real"))
step(e.add_calculated_field("Share of GMV", "SUM([gmv]) / MIN({ FIXED : SUM([gmv]) })", datatype="real"))
step(e.add_calculated_field("Segment", 'UPPER(LEFT([segment], 1)) + REPLACE(MID([segment], 2), "_", " ")', datatype="string"))
e.add_worksheet("Segments")
step(e.configure_chart("Segments", mark_type="Bar", rows=["Segment"], columns=["Share of customers", "Share of GMV"],
                       label="Share of GMV", sort_descending="Share of GMV",
                       filters=[{"column": "Segment", "values": ["Churned", "Loyal", "Lapsing", "At risk", "New", "Active"]}]))
step(e.configure_worksheet_style("Segments", **CLEAN))
e.set_worksheet_title("Segments", "Lifecycle segments on 31 Dec: share of customers (left) and of GMV (right)")

# --- A/B results
e.add_hyper_datasource("AB tests", str(H / "kaimo_ab_results.hyper"))
step(e.add_calculated_field("Effect vs control", "SUM([relative_diff])", datatype="real"))
step(e.add_calculated_field("Result", 'IF [significant] = "yes" THEN "Significant" ELSE "Not significant" END', datatype="string"))
step(e.add_calculated_field("Metric", 'REPLACE(REPLACE([metric], " per customer", "/customer"), ", %", "")', datatype="string"))
step(e.add_calculated_field("CI text", '"95% CI " + STR(ROUND(SUM([rel_ci_low]) * 100)) + "% to " + STR(ROUND(SUM([rel_ci_high]) * 100)) + "%"', datatype="string"))
e.add_worksheet("AB tests")
step(e.configure_chart("AB tests", mark_type="Bar", rows=["campaign", "Metric"], columns=["Effect vs control"],
                       color="Result", color_map={"Significant": GOOD, "Not significant": NEUTRAL},
                       label="CI text", tooltip=["SUM(treatment)", "SUM(control)", "SUM(p_value)"]))
step(e.configure_worksheet_style("AB tests", **CLEAN))
e.set_worksheet_title("AB tests", "A/B tests: relative effect vs control, with 95% CI")

# --- number formats
e.select_datasource("Transactions"); e.set_field_format("Retention", 'p0%')
e.select_datasource("Customers"); e.set_field_format("Share of customers", 'p0%')
e.select_datasource("Customers"); e.set_field_format("Share of GMV", 'p0%')
e.select_datasource("AB tests"); e.set_field_format("Effect vs control", 'p0%')
e.select_datasource("Payback curves"); e.set_field_format("Contribution ÷ CAC", '0.0"×"')

# --- dashboards
CARD_STYLE = {"background-color": CARD, "margin": "6", "padding": "14"}


def card(ws, **extra):
    node = {"type": "worksheet", "name": ws, "show_title": True, "style": CARD_STYLE, "corner_radius": 10}
    if ws.startswith("KPI"):
        node["fit"] = "entire"
    node.update(extra)
    return node


def text(t, size, color=INK, bold=False, h=None):
    node = {"type": "text", "text": t, "font_size": str(size), "font_color": color, "bold": bold,
            "style": {"background-color": BG, "margin": "0", "padding": "4"}}
    if h:
        node["fixed_size"] = h
    return node


def legend(h=28):
    runs = []
    for name, col in COLORS.items():
        runs += [{"text": "●  ", "font_color": col, "font_size": "12"},
                 {"text": name + "        ", "font_color": MUTED, "font_size": "10"}]
    return {"type": "text", "fixed_size": h, "runs": runs, "style": {"background-color": BG, "padding": "4"}}


def row(children, h=None):
    node = {"type": "container", "direction": "horizontal", "children": children,
            "style": {"background-color": BG}}
    if h:
        node["fixed_size"] = h
    return node


def nav(current):
    buttons = []
    for name in ("Budget 2025", "Customers and campaigns"):
        if name == current:
            buttons.append({"type": "text", "text": name, "font_size": "10", "font_color": CARD, "bold": True,
                            "fixed_size": 190, "style": {"background-color": INK, "margin": "4", "padding": "6"}})
        else:
            buttons.append({"type": "navigation_button", "target_dashboard": name, "caption": name, "fixed_size": 190,
                            "bold": False, "font_color": INK, "background_color": "#E4E7E1", "style": {"margin": "4"}})
    return row([text("", 10)] + buttons, h=38)


SUB = "Kaimo, a fictional BNPL service · synthetic data, 2025 · contribution = merchant fee + late fees − expected credit loss − incentives"
def budget_layout(with_nav):
    return {"type": "container", "direction": "vertical", "style": {"background-color": BG, "padding": "18"}, "children": [
    *([nav("Budget 2025")] if with_nav else []),
    text("Instagram ads and TV took 61% of the 2025 budget and lost ¥10M", 20, bold=True, h=44),
    text(SUB, 10, MUTED, h=28),
    row([card("KPI Spend"), card("KPI New customers"), card("KPI GMV"), card("KPI Net paid")], h=118),
    legend(),
    row([card("Net by channel"), card("LTV vs CAC")], h=200),
    row([card("Payback curves", fixed_size=560), card("Spend by month", fit="entire")]),
    ]}


BUDGET_SHEETS = ["KPI Spend", "KPI New customers", "KPI GMV", "KPI Net paid", "Net by channel",
                 "LTV vs CAC", "Payback curves", "Spend by month"]
step(e.add_dashboard("Budget 2025", 1200, 900, layout=budget_layout(False), worksheet_names=BUDGET_SHEETS))
d2 = {"type": "container", "direction": "vertical", "style": {"background-color": BG, "padding": "18"}, "children": [
    nav("Customers and campaigns"),
    text("Retention, not discounts, drives customer value", 20, bold=True, h=44),
    text("Kaimo, a fictional BNPL service · synthetic data, 2025 · cohorts by sign-up month · A/B effects with 95% confidence intervals", 10, MUTED, h=28),
    row([text("", 10), {"type": "filter", "worksheet": "Retention heatmap", "field": "Channel", "fixed_size": 230,
                          "mode": "checkdropdown", "style": {"background-color": BG, "margin": "0", "padding": "2"}}], h=52),
    row([card("Retention heatmap", fit="entire")], h=340),
    row([card("Segments", fixed_size=440, fit="entire"), card("AB tests", fit="entire")], h=300),
]}
step(e.add_dashboard("Customers and campaigns", 1200, 840, layout=d2,
                     worksheet_names=["Retention heatmap", "Segments", "AB tests"]))
# the buttons need both dashboards to exist, so the first one is built again
step(e.add_dashboard("Budget 2025", 1200, 940, layout=budget_layout(True), worksheet_names=BUDGET_SHEETS))
for ws in e.list_worksheets():
    e.set_worksheet_hidden(ws, True)
print(e.save(str(OUT)))

# workbook-wide typography; cwtwb has no API for it
tree = etree.parse(str(OUT))
root = tree.getroot()
style = etree.Element("style")
rules = {
    "all": {"font-family": "Tableau Book", "color": INK},
    "worksheet": {"font-family": "Tableau Book", "font-size": "9", "color": MUTED},
    "title": {"font-family": "Tableau Semibold", "font-size": "11", "color": INK},
    "tooltip": {"font-family": "Tableau Book", "font-size": "9"},
}
for element, formats in rules.items():
    rule = etree.SubElement(style, "style-rule", element=element)
    for attr, value in formats.items():
        etree.SubElement(rule, "format", attr=attr, value=value)
anchor = root.find("datasources")
anchor.addprevious(style)

heat = next(w for w in root.iter("worksheet") if w.get("name") == "Retention heatmap")
ds_name, field = heat.find(".//encodings/color").get("column").split("].[")
ds = next(d for d in root.find("datasources") if "[" + d.get("name") == ds_name)
rule = ds.find("style/style-rule[@element='mark']")
enc = etree.SubElement(rule, "encoding", attr="color", field="[" + field, type="custom-interpolated")
pal = etree.SubElement(enc, "color-palette", custom="true", name="", type="ordered-sequential")
for c in ("#F1F7F3", "#86BE9E"):
    etree.SubElement(pal, "color").text = c
# rebuilding a dashboard gives it a new window id, so point every button at the current one
window_ids = {w.get("name"): w.find("simple-id").get("uuid") for w in root.find("windows") if w.find("simple-id") is not None}
for button in root.iter("button"):
    target = button.find("button-visual-state/caption").text
    button.set("action", f'tabdoc:goto-sheet window-id="{window_ids[target]}"')

for parent in (root.find("dashboards"), root.find("windows")):
    first = next(el for el in parent if el.get("name") == "Budget 2025")
    parent.remove(first)
    idx = next(i for i, el in enumerate(parent) if el.tag in ("dashboard", "window") and el.get("name") == "Customers and campaigns")
    parent.insert(idx, first)
tree.write(str(OUT), xml_declaration=True, encoding="utf-8")
OUT.write_text(OUT.read_text().replace(str(H), str(REAL)))
