"""Generate the Power BI project (PBIP): an import-mode star schema (model.bim), DAX measures, a custom theme,
a background image and a 4-page PBIR report with page navigation. Open dashboards/powerbi/RetailSalesAnalytics.pbip in Power BI Desktop and
click Refresh to load data/processed/powerbi/*.csv.
"""
import json
from pathlib import Path
import uuid

from scripts.config import POWERBI_DIR, ROOT

OUT = ROOT / "dashboards" / "powerbi"
NAME = "RetailSalesAnalytics"
GBP = "\u00a3#,0"
GBP2 = "\u00a3#,0.00"
PCT = "0.0%"

TABLES = {
    "fact_sales": [("invoice", "string"), ("date", "dateTime"), ("hour", "int64"), ("stock_code", "string"),
                   ("customer_key", "string"), ("country", "string"), ("line_type", "string"),
                   ("quantity", "int64"), ("unit_price", "double"), ("line_revenue", "double"),
                   ("is_bulk_outlier", "boolean")],
    "dim_date": [("date", "dateTime"), ("year", "int64"), ("quarter", "string"), ("month_no", "int64"),
                 ("month_name", "string"), ("month_start", "dateTime"), ("year_month", "string"),
                 ("weekday_no", "int64"), ("weekday", "string"), ("period", "string")],
    "dim_product": [("stock_code", "string"), ("product_name", "string"), ("product_type", "string"),
                    ("abc_class", "string"), ("price_band", "string"), ("price_band_no", "int64"), ("avg_unit_price", "double")],
    "dim_customer": [("customer_key", "string"), ("home_country", "string"), ("first_order_month", "dateTime"),
                     ("orders", "int64"), ("decile", "int64"), ("value_segment", "string"), ("buyer_type", "string")],
    "dim_geography": [("country", "string"), ("region", "string")],
}
M_TYPES = {"string": "type text", "dateTime": "type date", "int64": "Int64.Type", "double": "type number",
           "boolean": "type logical"}

SALE = 'fact_sales[line_type] = "sale"'
MEASURES = [
    ("Gross Sales", f"CALCULATE ( SUM ( fact_sales[line_revenue] ), {SALE} )", GBP, "Sales"),
    ("Returns", 'CALCULATE ( -SUM ( fact_sales[line_revenue] ), fact_sales[line_type] = "return" )', GBP, "Sales"),
    ("Net Sales", "[Gross Sales] - [Returns]", GBP, "Sales"),
    ("Return Rate", "DIVIDE ( [Returns], [Gross Sales] )", "0.00%", "Sales"),
    ("Orders", f"CALCULATE ( DISTINCTCOUNT ( fact_sales[invoice] ), {SALE} )", "#,0", "Sales"),
    ("Avg Order Value", "DIVIDE ( [Gross Sales], [Orders] )", GBP2, "Sales"),
    ("Units Sold", f"CALCULATE ( SUM ( fact_sales[quantity] ), {SALE} )", "#,0", "Sales"),
    ("Net Sales LY", "CALCULATE ( [Net Sales], SAMEPERIODLASTYEAR ( dim_date[date] ) )", GBP, "Time intelligence"),
    ("Net Sales YoY %", "DIVIDE ( [Net Sales] - [Net Sales LY], [Net Sales LY] )", PCT, "Time intelligence"),
    ("Net Sales YTD", "TOTALYTD ( [Net Sales], dim_date[date] )", GBP, "Time intelligence"),
    ("Net Sales 3M Rolling Avg",
     "VAR d = DATESINPERIOD ( dim_date[date], MAX ( dim_date[date] ), -3, MONTH ) RETURN CALCULATE ( [Net Sales], d ) / 3",
     GBP, "Time intelligence"),
    ("Share of Net Sales", "DIVIDE ( [Net Sales], CALCULATE ( [Net Sales], ALLSELECTED () ) )", PCT, "Sales"),
    ("Customers",
     f'CALCULATE ( DISTINCTCOUNT ( fact_sales[customer_key] ), {SALE}, fact_sales[customer_key] <> "GUEST" )',
     "#,0", "Customers"),
    ("Repeat Customers",
     'COUNTROWS ( FILTER ( VALUES ( fact_sales[customer_key] ), fact_sales[customer_key] <> "GUEST" && [Orders] > 1 ) )',
     "#,0", "Customers"),
    ("Repeat Customer Rate", "DIVIDE ( [Repeat Customers], [Customers] )", PCT, "Customers"),
    ("Sales per Customer",
     'DIVIDE ( CALCULATE ( [Net Sales], fact_sales[customer_key] <> "GUEST" ), [Customers] )', GBP2, "Customers"),
    ("Guest Sales Share",
     'DIVIDE ( CALCULATE ( [Net Sales], fact_sales[customer_key] = "GUEST" ), [Net Sales] )', PCT, "Customers"),
    ("Registered Net Sales", 'CALCULATE ( [Net Sales], KEEPFILTERS ( dim_customer[customer_key] <> "GUEST" ) )', GBP, "Customers"),
    ("Customers at Stage",
     'VAR n = SELECTEDVALUE ( loyalty_stage[min_orders] ) RETURN COUNTROWS ( FILTER ( VALUES ( fact_sales[customer_key] ), '
     'fact_sales[customer_key] <> "GUEST" && [Orders] >= n ) )', "#,0", "Customers"),
    ("Selected Metric",
     'SWITCH ( SELECTEDVALUE ( metric[metric], "Sales" ), "Sales", [Net Sales], "Orders", [Orders], '
     '"Units", [Units Sold], "Customers", [Customers] )', "#,0", "Interactive"),
    ("Selected Metric Title", 'SWITCH ( SELECTEDVALUE ( metric[metric], "Sales" ), "Sales", "Net sales", "Units", "Units sold", '
     'SELECTEDVALUE ( metric[metric] ) ) & " by month and year"', "", "Interactive"),
    ("Products Sold", f"CALCULATE ( DISTINCTCOUNT ( fact_sales[stock_code] ), {SALE} )", "#,0", "Products"),
    ("Product Rank", "IF ( HASONEVALUE ( dim_product[product_name] ), RANKX ( ALLSELECTED ( dim_product[product_name] ), [Net Sales] ) )",
     "0", "Products"),
    ("Units Written Off",
     'CALCULATE ( -SUM ( fact_sales[quantity] ), fact_sales[line_type] = "stock_adjustment", fact_sales[is_bulk_outlier] = FALSE () )',
     "#,0", "Inventory"),
]


# disconnected helper tables: a metric switcher and customer-loyalty funnel stages
CALC_TABLES = [
    ("metric", [("metric", "string"), ("metric_no", "int64")],
     'DATATABLE ( "metric", STRING, "metric_no", INTEGER, { { "Sales", 1 }, { "Orders", 2 }, { "Units", 3 }, { "Customers", 4 } } )',
     "metric_no"),
    ("loyalty_stage", [("stage", "string"), ("min_orders", "int64")],
     'DATATABLE ( "stage", STRING, "min_orders", INTEGER, { { "1+ orders", 1 }, { "2+ orders", 2 }, { "5+ orders", 5 }, '
     '{ "10+ orders", 10 }, { "25+ orders", 25 } } )', "min_orders"),
]


def m_expr(table: str, cols) -> str:
    types = ", ".join(f'{{"{c}", {M_TYPES[t]}}}' for c, t in cols)
    return "\n".join([
        "let",
        f'    Source = Csv.Document(File.Contents(DataFolder & "\\{table}.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),',
        "    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),",
        f'    Typed = Table.TransformColumnTypes(Promoted, {{{types}}}, "en-US")',
        "in",
        "    Typed"])


def column(name: str, dtype: str, table: str) -> dict:
    col = {"name": name, "dataType": dtype, "sourceColumn": name,
           "summarizeBy": "sum" if dtype in ("double",) and name in ("line_revenue",) else "none"}
    if dtype == "dateTime":
        col["formatString"] = "yyyy-mm-dd" if name == "date" else "mmm yyyy"
    if table == "dim_date" and name == "date":
        col["isKey"] = True
    sort_by = {("dim_date", "month_name"): "month_no", ("dim_date", "weekday"): "weekday_no",
               ("dim_product", "price_band"): "price_band_no"}
    if (table, name) in sort_by:
        col["sortByColumn"] = sort_by[(table, name)]
    if table == "dim_geography" and name == "country":
        col["dataCategory"] = "Country"
    return col


def model() -> dict:
    tables = []
    for t, cols in TABLES.items():
        tbl = {"name": t, "columns": [column(c, d, t) for c, d in cols],
               "partitions": [{"name": t, "mode": "import", "source": {"type": "m", "expression": m_expr(t, cols)}}]}
        if t == "dim_date":
            tbl["dataCategory"] = "Time"
        if t == "fact_sales":
            tbl["measures"] = [{"name": n, "expression": e, "formatString": f, "displayFolder": folder}
                               for n, e, f, folder in MEASURES]
        tables.append(tbl)
    for name, cols, expr, sort in CALC_TABLES:
        tcols = [{"name": c, "dataType": d, "type": "calculatedTableColumn", "isNameInferred": True,
                  "isDataTypeInferred": True, "sourceColumn": f"[{c}]", "summarizeBy": "none"} for c, d in cols]
        tcols[0]["sortByColumn"] = sort
        tables.append({"name": name, "columns": tcols,
                       "partitions": [{"name": name, "mode": "import", "source": {"type": "calculated", "expression": expr}}]})
    rels = [("fact_sales", "date", "dim_date", "date"), ("fact_sales", "stock_code", "dim_product", "stock_code"),
            ("fact_sales", "customer_key", "dim_customer", "customer_key"),
            ("fact_sales", "country", "dim_geography", "country")]
    data_folder = str(POWERBI_DIR).replace("\\", "\\\\")
    return {
        "compatibilityLevel": 1567,
        "model": {
            "culture": "en-US",
            "dataAccessOptions": {"legacyRedirects": True, "returnErrorValuesAsNull": True},
            "defaultPowerBIDataSourceVersion": "powerBI_V3",
            "sourceQueryCulture": "en-US",
            "tables": tables,
            "relationships": [{"name": str(uuid.uuid5(uuid.NAMESPACE_URL, f"{a}.{b}")), "fromTable": a, "fromColumn": b,
                               "toTable": c, "toColumn": d} for a, b, c, d in rels],
            "expressions": [{"name": "DataFolder", "kind": "m",
                             "expression": f'"{data_folder}" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]'}],
            "annotations": [{"name": "PBI_QueryOrder", "value": json.dumps(["DataFolder", *TABLES])},
                            {"name": "__PBI_TimeIntelligenceEnabled", "value": "0"}],
        },
    }


# ---------------- report (PBIR folder format) ----------------
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition"
_z = iter(range(1000, 1000000, 1000))
DESC = 2

# look: navy header band and side rail (background image), white rounded cards, one blue accent.
# Palette checked with the dataviz validator (light surface, CVD and contrast pass).
NAVY, BLUE, ORANGE, TEAL = "#14213D", "#2B5C9B", "#E8743B", "#14A098"
INK, MUTED, ALERT, RAIL_BTN = "#1B2A41", "#6B7A90", "#B03A2E", "#24426E"
BG_IMAGE = "retail_bg.png"
THEME_NAME = "RetailNavy"
PAGES = [("page1_overview", "Overview"), ("page2_sales", "Sales"), ("page3_products", "Products"),
         ("page4_customers", "Customers")]
RAIL_LABELS = {"page1_overview": "Home", "page4_customers": "Clients"}  # short enough for the 68px rail buttons


def field(ref: str) -> tuple[dict, str, str]:
    """'Measure:Net Sales' or 'dim_date.month_start' -> (field expression, queryRef, nativeQueryRef)."""
    if ref.startswith("Measure:"):
        prop = ref.split(":", 1)[1]
        return ({"Measure": {"Expression": {"SourceRef": {"Entity": "fact_sales"}}, "Property": prop}},
                f"fact_sales.{prop}", prop)
    table, prop = ref.split(".", 1)
    return {"Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": prop}}, ref, prop


def lit(v) -> dict:
    return {"expr": {"Literal": {"Value": v}}}


def q(text: str) -> dict:
    return lit("'" + text.replace("'", "''") + "'")


def color(hex_: str) -> dict:
    return {"solid": {"color": lit(f"'{hex_}'")}}


def props(**kw) -> list[dict]:
    return [{"properties": kw}]


OFF = lit("false")
ON = lit("true")
NO_CHROME = {"background": props(show=OFF), "border": props(show=OFF), "dropShadow": props(show=OFF),
             "title": props(show=OFF), "visualHeader": props(show=OFF)}


def container(vtype: str, x, y, w, h, vis_extra: dict) -> dict:
    z = next(_z)
    return {"$schema": f"{SCHEMA}/visualContainer/2.0.0/schema.json", "name": uuid.uuid4().hex[:20],
            "position": {"x": x, "y": y, "z": z, "height": h, "width": w, "tabOrder": z},
            "visual": {"visualType": vtype, **vis_extra, "drillFilterOtherVisuals": True}}


def visual(vtype: str, x, y, w, h, roles: dict[str, list[str]], title=None, subtitle=None,
           sort: tuple[str, int] | None = None, objects: dict | None = None, vco: dict | None = None,
           labels: bool | dict = False) -> dict:
    query_state = {}
    for role, refs in roles.items():
        projs = []
        for r in refs:
            f, qref, native = field(r)
            projs.append({"field": f, "queryRef": qref, "nativeQueryRef": native})
        query_state[role] = {"projections": projs}
    extra = {"query": {"queryState": query_state}}
    if sort:
        extra["query"]["sortDefinition"] = {"sort": [{"field": field(sort[0])[0],
                                                      "direction": "Descending" if sort[1] == DESC else "Ascending"}],
                                            "isDefaultSort": False}
    objects = dict(objects or {})
    if labels:
        objects["labels"] = props(show=ON, **(labels if isinstance(labels, dict) else {}))
    if objects:
        extra["objects"] = objects
    vco = dict(vco or {})
    if title is not None:
        text = title if isinstance(title, dict) else q(title)
        vco["title"] = props(show=ON, text=text)
    if subtitle:
        vco["subTitle"] = props(show=ON, text=q(subtitle), fontColor=color(ALERT))
    if vco:
        extra["visualContainerObjects"] = vco
    return container(vtype, x, y, w, h, extra)


def card(x, y, measure: str, w, h=86) -> dict:
    return visual("card", x, y, w, h, {"Values": [f"Measure:{measure}"]},
                  objects={"categoryLabels": props(show=ON)})


def header_title(page: str) -> dict:
    runs = [{"value": "RETAIL SALES ANALYTICS", "textStyle": {"fontSize": "15pt", "fontWeight": "bold", "color": "#FFFFFF"}},
            {"value": f"   |   {page}", "textStyle": {"fontSize": "15pt", "color": "#C9D6EA"}}]
    return container("textbox", 88, 10, 470, 42,
                     {"objects": {"general": props(paragraphs=[{"textRuns": runs}])}, "visualContainerObjects": NO_CHROME})


def button(x, y, w, h, label: str, link: dict | None, active=False, font=9) -> dict:
    # Power BI reads each part's on/off switch from an entry without a selector, and the styling from the
    # "default" button-state entry; a show flag inside the state entry is ignored.
    sel = {"id": "default"}

    def part(show: bool, **style):
        entries = [{"properties": {"show": ON if show else OFF}}]
        if style:
            entries.append({"properties": style, "selector": sel})
        return entries

    objects = {
        "text": part(True, text=q(label), fontColor=color(NAVY if active else "#FFFFFF"),
                     fontSize=lit(f"{font}D"), bold=ON),
        "icon": part(False),
        "fill": part(True, fillColor=color("#FFFFFF" if active else RAIL_BTN), transparency=lit("0D")),
        "outline": part(False),
        "shape": [{"properties": {"roundEdge": lit("8L")}, "selector": sel}],
    }
    vco = dict(NO_CHROME)
    if link:
        vco["visualLink"] = props(show=ON, **link)
    return container("actionButton", x, y, w, h, {"objects": objects, "visualContainerObjects": vco})


def header_slicer(x, ref: str, title: str) -> dict:
    v = visual("slicer", x, 3, 150, 54, {"Values": [ref]},
               objects={"data": props(mode=q("Dropdown")), "header": props(show=ON, text=q(title))},
               vco={"title": props(show=OFF), "dropShadow": props(show=OFF)})
    v["visual"]["syncGroup"] = {"groupName": ref, "fieldChanges": True, "filterChanges": True}
    return v


def tile_slicer(x, y, w, ref: str) -> dict:
    return visual("slicer", x, y, w, 34, {"Values": [ref]},
                  objects={"data": props(mode=q("Basic")), "general": props(orientation=lit("1D")),
                           "selection": props(singleSelect=ON, strictSingleSelect=OFF),
                           "header": props(show=OFF), "items": props(textSize=lit("9D"))},
                  vco=NO_CHROME)


def data_bars(measure: str) -> dict:
    bars = {"positiveColor": color("#9DB8DE"), "negativeColor": color(ORANGE), "axisColor": color("#9AA5B4"),
            "reverseDirection": OFF, "hideText": OFF}
    return {"columnFormatting": [{"properties": {"dataBars": bars}, "selector": {"metadata": f"fact_sales.{measure}"}}]}


# layout grid (1280 x 720 canvas; the background image draws the header band, rail and body panel)
X0, W = 94, 1170
KPI_Y, A_Y, A_H, B_Y, B_H = 68, 164, 268, 442, 266


def chrome(page_id: str, page_title: str) -> list[dict]:
    out = [header_title(page_title),
           header_slicer(600, "dim_date.period", "Period"), header_slicer(760, "dim_geography.region", "Region"),
           header_slicer(920, "dim_geography.country", "Country"),
           button(1084, 14, 180, 34, "\u21ba  Reset all filters", {"type": q("ClearAllSlicers")}, font=10)]
    for i, (pid, label) in enumerate(PAGES):
        active = pid == page_id
        link = None if active else {"type": q("PageNavigation"), "navigationSection": q(pid)}
        out.append(button(5, 92 + i * 58, 68, 46, RAIL_LABELS.get(pid, label), link, active=active, font=7))
    return out


def kpi_row(measures: list[str]) -> list[dict]:
    w = (W - 10 * (len(measures) - 1)) // len(measures)
    return [card(X0 + i * (w + 10), KPI_Y, m, w) for i, m in enumerate(measures)]


def pages() -> list[tuple[str, str, list[dict]]]:
    overview = [
        *kpi_row(["Net Sales", "Orders", "Avg Order Value", "Customers", "Return Rate", "Repeat Customer Rate"]),
        visual("lineClusteredColumnComboChart", X0, A_Y, 640, A_H,
               {"Category": ["dim_date.month_start"], "Y": ["Measure:Net Sales"], "Y2": ["Measure:Net Sales LY"]},
               title="Net sales by month vs same month last year",
               subtitle="Sep to Nov brings 37.5% of a year's sales. Dec 2011 is partial: the data ends on 9 Dec.",
               objects={"valueAxis": props(secShow=OFF)}),
        visual("clusteredBarChart", 744, A_Y, 520, A_H, {"Category": ["dim_geography.region"], "Y": ["Measure:Net Sales"]},
               title="Net sales by region", subtitle="The UK is 85.4% of net sales.",
               sort=("Measure:Net Sales", DESC), labels=True),
        visual("clusteredColumnChart", X0, B_Y, 380, B_H, {"Category": ["fact_sales.hour"], "Y": ["Measure:Orders"]},
               title="Orders by hour of day", subtitle="78% of orders arrive between 10:00 and 16:00.",
               objects={"categoryAxis": props(axisType=q("Categorical"))}),
        visual("clusteredColumnChart", 484, B_Y, 380, B_H, {"Category": ["dim_product.price_band"], "Y": ["Measure:Net Sales"]},
               title="Net sales by price band", subtitle="Items priced \u00a32-5 earn the most.",
               sort=("dim_product.price_band", 1), labels=True),
        visual("clusteredColumnChart", 874, B_Y, 390, B_H, {"Category": ["dim_product.abc_class"], "Y": ["Measure:Net Sales"]},
               title="Net sales by ABC product class", subtitle="1,037 products (22%) make 80% of sales.",
               sort=("dim_product.abc_class", 1), labels=True),
    ]
    sales = [
        *kpi_row(["Gross Sales", "Returns", "Net Sales", "Orders", "Units Sold", "Avg Order Value"]),
        visual("clusteredColumnChart", X0, A_Y, 760, A_H,
               {"Category": ["dim_date.month_name"], "Series": ["dim_date.year"], "Y": ["Measure:Selected Metric"]},
               title={"expr": {"Measure": {"Expression": {"SourceRef": {"Entity": "fact_sales"}},
                                           "Property": "Selected Metric Title"}}},
               subtitle="November peaks in both full years."),
        tile_slicer(380, A_Y + 4, 466, "metric.metric"),
        visual("clusteredBarChart", 864, A_Y, 400, A_H, {"Category": ["dim_geography.country"], "Y": ["Measure:Net Sales"]},
               title="Net sales by country", subtitle="Outside the UK, EIRE, the Netherlands and Germany lead.",
               sort=("Measure:Net Sales", DESC), labels={"labelPrecision": lit("1L")}),
        visual("tableEx", X0, B_Y, 760, B_H, {"Values": ["dim_geography.country", "Measure:Net Sales", "Measure:Share of Net Sales",
                                                        "Measure:Orders", "Measure:Avg Order Value", "Measure:Return Rate"]},
               title="Country scorecard", subtitle="Dutch orders average \u00a32,545, over 5x the UK's \u00a3464.",
               sort=("Measure:Net Sales", DESC), objects=data_bars("Net Sales")),
        visual("clusteredColumnChart", 864, B_Y, 400, B_H, {"Category": ["dim_date.weekday"], "Y": ["Measure:Orders"]},
               title="Orders by weekday", subtitle="Thursday is busiest; there are almost no Saturday orders.",
               labels=True),
    ]
    products = [
        *kpi_row(["Products Sold", "Net Sales", "Units Sold", "Returns", "Return Rate", "Units Written Off"]),
        visual("clusteredBarChart", X0, A_Y, 560, B_Y + B_H - A_Y, {"Category": ["dim_product.product_name"], "Y": ["Measure:Net Sales"]},
               title="Products ranked by net sales", subtitle="REGENCY CAKESTAND 3 TIER sells the most. Filter by ABC class.",
               sort=("Measure:Net Sales", DESC), labels=True),
        tile_slicer(404, A_Y + 4, 244, "dim_product.abc_class"),
        visual("clusteredColumnChart", 664, A_Y, 600, A_H, {"Category": ["dim_product.price_band"], "Y": ["Measure:Net Sales"]},
               title="Net sales by price band", subtitle="Items priced \u00a32-5 earn the most.",
               sort=("dim_product.price_band", 1), labels=True),
        visual("tableEx", 664, B_Y, 600, B_H, {"Values": ["dim_product.product_name", "Measure:Gross Sales", "Measure:Returns",
                                                         "Measure:Return Rate", "Measure:Units Sold"]},
               title="Returns by product (value lost)", subtitle="The top two were bulk orders cancelled almost in full.",
               sort=("Measure:Returns", DESC), objects=data_bars("Returns")),
    ]
    customers = [
        *kpi_row(["Customers", "Repeat Customers", "Repeat Customer Rate", "Sales per Customer", "Guest Sales Share",
                  "Avg Order Value"]),
        visual("funnel", X0, A_Y, 560, A_H, {"Category": ["loyalty_stage.stage"], "Y": ["Measure:Customers at Stage"]},
               title="Customer loyalty funnel (registered customers by orders placed)",
               subtitle="72.4% of customers order again.", sort=("loyalty_stage.stage", 1),
               labels={"labelDisplayUnits": lit("1D")}),
        visual("clusteredColumnChart", 664, A_Y, 600, A_H, {"Category": ["dim_customer.value_segment"],
                                                           "Y": ["Measure:Registered Net Sales"]},
               title="Net sales by customer value segment",
               subtitle="The top 10% of customers bring 63.3% of customer sales.",
               sort=("Measure:Registered Net Sales", DESC), labels=True),
        visual("clusteredColumnChart", X0, B_Y, 560, B_H, {"Category": ["dim_customer.decile"], "Y": ["Measure:Registered Net Sales"]},
               title="Net sales by customer decile (1 = top 10%)",
               subtitle="The bottom half of customers bring only 6.4%.",
               sort=("dim_customer.decile", 1), objects={"categoryAxis": props(axisType=q("Categorical"))}),
        visual("tableEx", 664, B_Y, 600, B_H, {"Values": ["dim_customer.customer_key", "dim_customer.home_country",
                                                         "Measure:Registered Net Sales", "Measure:Orders", "Measure:Avg Order Value"]},
               title="Top customers", subtitle="Customer 18102 alone spent \u00a3578K.",
               sort=("Measure:Registered Net Sales", DESC), objects=data_bars("Registered Net Sales")),
    ]
    bodies = [overview, sales, products, customers]
    return [(pid, title, chrome(pid, title) + body) for (pid, title), body in zip(PAGES, bodies)]


def theme() -> dict:
    solid = lambda c: {"solid": {"color": c}}  # noqa: E731
    return {
        "name": THEME_NAME,
        "dataColors": [BLUE, ORANGE, TEAL, "#7FA3D1", "#F2B38C", "#6CC4BB", INK, "#9AA5B4"],
        "foreground": INK, "foregroundNeutralSecondary": MUTED, "background": "#FFFFFF",
        "backgroundLight": "#F3F6FA", "tableAccent": BLUE,
        "textClasses": {"callout": {"fontSize": 22, "fontFace": "Segoe UI Semibold", "color": INK},
                        "title": {"fontSize": 11, "fontFace": "Segoe UI Semibold", "color": INK},
                        "header": {"fontSize": 10, "fontFace": "Segoe UI Semibold", "color": INK},
                        "label": {"fontSize": 9, "fontFace": "Segoe UI", "color": "#4A5568"}},
        "visualStyles": {
            "*": {"*": {
                "background": [{"show": True, "color": solid("#FFFFFF"), "transparency": 0}],
                "border": [{"show": True, "color": solid("#E3E8EF"), "radius": 12}],
                "dropShadow": [{"show": True, "color": solid("#0F1B2D"), "position": "Outer", "preset": "Custom",
                                "shadowSpread": 0, "shadowBlur": 10, "angle": 90, "shadowDistance": 2, "transparency": 86}],
                "title": [{"show": True, "fontColor": solid(INK), "fontSize": 11, "bold": True}],
                "subTitle": [{"fontColor": solid(ALERT), "fontSize": 9}],
                "padding": [{"top": 8, "bottom": 8, "left": 10, "right": 10}],
                "categoryAxis": [{"gridlineShow": False, "showAxisTitle": False}],
                "valueAxis": [{"gridlineStyle": "dotted", "showAxisTitle": False}],
            }},
            "card": {"*": {"labels": [{"color": solid(INK), "fontSize": 22}],
                           "categoryLabels": [{"show": True, "color": solid(MUTED), "fontSize": 10}]}},
            "slicer": {"*": {"header": [{"fontColor": solid(MUTED), "textSize": 8}],
                             "items": [{"fontColor": solid(INK), "textSize": 10}]}},
        },
    }


def background_png(path: Path) -> None:
    """Draw the page background at 2x: navy header band, side rail and a light rounded body panel."""
    from PIL import Image, ImageDraw, ImageFilter, ImageFont

    s, wd, ht = 2, 1280, 720
    img = Image.new("RGB", (wd * s, ht * s), "#E9EEF4")
    d = ImageDraw.Draw(img)
    top, bottom = (15, 30, 54), (52, 89, 140)
    band = 190 * s
    for y in range(band):
        t = y / band
        d.line([(0, y), (wd * s, y)], fill=tuple(round(a + (b - a) * t) for a, b in zip(top, bottom)))
    for y in range(ht * s):
        t = y / (ht * s)
        d.line([(0, y), (78 * s, y)], fill=tuple(round(a + (b - a) * t) for a, b in zip((12, 24, 44), (29, 53, 87))))
    shadow = Image.new("L", img.size, 0)
    ImageDraw.Draw(shadow).rounded_rectangle([84 * s, 64 * s, 1272 * s, 716 * s], 18 * s, fill=90)
    shadow = shadow.filter(ImageFilter.GaussianBlur(10 * s))
    img.paste(Image.new("RGB", img.size, (10, 20, 40)), (0, 0), shadow)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([84 * s, 60 * s, 1272 * s, 714 * s], 18 * s, fill="#EEF2F7")
    d.rounded_rectangle([17 * s, 16 * s, 61 * s, 60 * s], 10 * s, fill="#FFFFFF")
    try:
        font = ImageFont.truetype("segoeuib.ttf", 17 * s)
    except OSError:
        font = ImageFont.load_default()
    d.text((39 * s, 38 * s), "RS", font=font, fill=NAVY, anchor="mm")
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, optimize=True)


REF_THEME = "CY24SU10"


def write_report(rp: Path) -> None:
    """Write the report in PBIR format (definition/ folder), as Power BI Desktop 2.147 saves it."""
    import shutil
    if rp.exists():
        shutil.rmtree(rp)
    d = rp / "definition"
    write(rp / "definition.pbir", {"$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json",
                                   "version": "4.0", "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}})
    write(rp / ".platform", platform("Report"))
    write(d / "version.json", {"$schema": f"{SCHEMA}/versionMetadata/1.0.0/schema.json", "version": "2.0.0"})
    version = {"visual": "1.8.95", "report": "2.0.95", "page": "1.3.95"}
    write(d / "report.json", {
        "$schema": f"{SCHEMA}/report/3.0.0/schema.json",
        "themeCollection": {"baseTheme": {"name": REF_THEME, "reportVersionAtImport": version, "type": "SharedResources"},
                            "customTheme": {"name": f"{THEME_NAME}.json", "reportVersionAtImport": version,
                                            "type": "RegisteredResources"}},
        "resourcePackages": [
            {"name": "SharedResources", "type": "SharedResources",
             "items": [{"name": REF_THEME, "path": f"BaseThemes/{REF_THEME}.json", "type": "BaseTheme"}]},
            {"name": "RegisteredResources", "type": "RegisteredResources",
             "items": [{"name": f"{THEME_NAME}.json", "path": f"{THEME_NAME}.json", "type": "CustomTheme"},
                       {"name": BG_IMAGE, "path": BG_IMAGE, "type": "Image"}]}],
        "settings": {"useStylableVisualContainerHeader": True, "exportDataMode": "AllowSummarized",
                     "defaultDrillFilterOtherVisuals": True, "allowChangeFilterTypes": True,
                     "useEnhancedTooltips": True, "useDefaultAggregateDisplayName": True}})
    tdir = rp / "StaticResources" / "SharedResources" / "BaseThemes"
    tdir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / "dashboards" / "powerbi" / "theme" / f"{REF_THEME}.json", tdir / f"{REF_THEME}.json")
    reg = rp / "StaticResources" / "RegisteredResources"
    write(reg / f"{THEME_NAME}.json", theme())
    background_png(reg / BG_IMAGE)
    bg = {"background": props(image={"image": {"name": q(BG_IMAGE), "scaling": q("Fit"),
                                               "url": {"expr": {"ResourcePackageItem": {
                                                   "PackageName": "RegisteredResources", "PackageType": 1,
                                                   "ItemName": BG_IMAGE}}}}},
                              transparency=lit("0D")),
          "outspace": props(color=color(NAVY), transparency=lit("0D"))}
    names = []
    for pid, title, visuals in pages():
        names.append(pid)
        write(d / "pages" / pid / "page.json", {"$schema": f"{SCHEMA}/page/2.0.0/schema.json", "name": pid,
                                                "displayName": title, "displayOption": "FitToPage",
                                                "height": 720, "width": 1280, "objects": bg})
        for v in visuals:
            write(d / "pages" / pid / "visuals" / v["name"] / "visual.json", v)
    write(d / "pages" / "pages.json", {"$schema": f"{SCHEMA}/pagesMetadata/1.0.0/schema.json",
                                       "pageOrder": names, "activePageName": names[0]})


def platform(kind: str) -> dict:
    return {"$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json",
            "metadata": {"type": kind, "displayName": NAME},
            "config": {"version": "2.0", "logicalId": str(uuid.uuid5(uuid.NAMESPACE_URL, NAME + kind))}}


def write(path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")


def main() -> None:
    sm, rp = OUT / f"{NAME}.SemanticModel", OUT / f"{NAME}.Report"
    write(OUT / f"{NAME}.pbip", {"version": "1.0", "artifacts": [{"report": {"path": f"{NAME}.Report"}}],
                                 "settings": {"enableAutoRecovery": True}})
    write(sm / "definition.pbism", {"version": "1.0", "settings": {}})
    write(sm / "model.bim", model())
    write(sm / ".platform", platform("SemanticModel"))
    write_report(rp)
    (OUT / "measures.dax").write_text("\n\n".join(f"-- {folder}\n{n} =\n    {e}" for n, e, _, folder in MEASURES) + "\n",
                                      encoding="utf-8")
    print(f"wrote {OUT / (NAME + '.pbip')}")



if __name__ == "__main__":
    main()
