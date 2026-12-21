"""Generate the Power BI project (PBIP): an import-mode star schema (model.bim), DAX measures and a
4-page report (report.json). Open dashboards/powerbi/RetailSalesAnalytics.pbip in Power BI Desktop and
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
                    ("abc_class", "string"), ("price_band", "string"), ("avg_unit_price", "double")],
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
    ("Products Sold", f"CALCULATE ( DISTINCTCOUNT ( fact_sales[stock_code] ), {SALE} )", "#,0", "Products"),
    ("Product Rank", "IF ( HASONEVALUE ( dim_product[product_name] ), RANKX ( ALLSELECTED ( dim_product[product_name] ), [Net Sales] ) )",
     "0", "Products"),
    ("Units Written Off",
     'CALCULATE ( -SUM ( fact_sales[quantity] ), fact_sales[line_type] = "stock_adjustment", fact_sales[is_bulk_outlier] = FALSE () )',
     "#,0", "Inventory"),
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
    sort_by = {("dim_date", "month_name"): "month_no", ("dim_date", "weekday"): "weekday_no"}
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


# ---------------- report (PBIR-legacy report.json) ----------------
ALIAS = {"fact_sales": "f", "dim_date": "d", "dim_product": "p", "dim_customer": "c", "dim_geography": "g"}
_z = iter(range(1000, 100000, 1000))


def field(ref: str) -> tuple[dict, str]:
    """'Measure:Net Sales' or 'dim_date.month_start' -> (select item, queryRef)."""
    if ref.startswith("Measure:"):
        prop = ref.split(":", 1)[1]
        qref = f"fact_sales.{prop}"
        return {"Measure": {"Expression": {"SourceRef": {"Source": "f"}}, "Property": prop}, "Name": qref}, qref
    table, prop = ref.split(".", 1)
    return {"Column": {"Expression": {"SourceRef": {"Source": ALIAS[table]}}, "Property": prop}, "Name": ref}, ref


def lit(v) -> dict:
    return {"expr": {"Literal": {"Value": v}}}


def visual(vtype: str, x, y, w, h, roles: dict[str, list[str]], title: str | None = None,
           sort: tuple[str, int] | None = None, objects: dict | None = None) -> dict:
    selects, projections, tables = [], {}, set()
    for role, refs in roles.items():
        projections[role] = []
        for r in refs:
            sel, qref = field(r)
            if qref not in [s["Name"] for s in selects]:
                selects.append(sel)
            projections[role].append({"queryRef": qref})
            tables.add("fact_sales" if r.startswith("Measure:") else r.split(".")[0])
    query = {"Version": 2, "From": [{"Name": ALIAS[t], "Entity": t, "Type": 0} for t in sorted(tables)],
             "Select": selects}
    if sort:
        sel, _ = field(sort[0])
        expr = {k: v for k, v in sel.items() if k != "Name"}
        query["OrderBy"] = [{"Direction": sort[1], "Expression": expr}]
    vc_objects = {}
    if title:
        vc_objects["title"] = [{"properties": {"show": lit("true"), "text": lit(f"'{title}'")}}]
    single = {"visualType": vtype, "projections": projections, "prototypeQuery": query,
              "drillFilterOtherVisuals": True, "vcObjects": vc_objects}
    if objects:
        single["objects"] = objects
    name = uuid.uuid4().hex[:20]
    z = next(_z)
    cfg = {"name": name, "layouts": [{"id": 0, "position": {"x": x, "y": y, "z": z, "width": w, "height": h}}],
           "singleVisual": single}
    return {"x": x, "y": y, "z": z, "width": w, "height": h, "config": json.dumps(cfg), "filters": "[]"}


def text_box(x, y, w, h, text: str, size: int = 20) -> dict:
    name = uuid.uuid4().hex[:20]
    z = next(_z)
    para = [{"textRuns": [{"value": text, "textStyle": {"fontSize": f"{size}pt", "fontWeight": "bold"}}]}]
    cfg = {"name": name, "layouts": [{"id": 0, "position": {"x": x, "y": y, "z": z, "width": w, "height": h}}],
           "singleVisual": {"visualType": "textbox", "drillFilterOtherVisuals": True,
                            "objects": {"general": [{"properties": {"paragraphs": para}}]}}}
    return {"x": x, "y": y, "z": z, "width": w, "height": h, "config": json.dumps(cfg), "filters": "[]"}


def card(x, y, measure: str, w=200, h=110) -> dict:
    return visual("card", x, y, w, h, {"Values": [f"Measure:{measure}"]}, title=measure)


def slicer(x, y, ref: str, title: str, w=200, h=60, dropdown=True) -> dict:
    obj = {"data": [{"properties": {"mode": lit("'Dropdown'" if dropdown else "'Basic'")}}]}
    return visual("slicer", x, y, w, h, {"Values": [ref]}, title=title, objects=obj)


def slicer_row(y=60) -> list[dict]:
    return [slicer(20, y, "dim_date.period", "Period"), slicer(230, y, "dim_geography.region", "Region"),
            slicer(440, y, "dim_geography.country", "Country")]


DESC = 2


def pages() -> list[dict]:
    exec_page = [
        text_box(20, 5, 900, 50, "Executive Overview: Online Retail II (Dec 2009 - Dec 2011, GBP)"),
        *slicer_row(),
        card(20, 130, "Net Sales"), card(230, 130, "Orders"), card(440, 130, "Avg Order Value"),
        card(650, 130, "Customers"), card(860, 130, "Return Rate"), card(1070, 130, "Net Sales YoY %", w=190),
        visual("lineChart", 20, 255, 820, 300, {"Category": ["dim_date.month_start"],
                                              "Y": ["Measure:Net Sales", "Measure:Net Sales 3M Rolling Avg"]},
               title="Net sales by month with 3-month rolling average"),
        visual("donutChart", 860, 255, 400, 300, {"Category": ["dim_geography.region"], "Y": ["Measure:Net Sales"]},
               title="Net sales by region"),
        visual("clusteredBarChart", 20, 570, 1240, 140,
               {"Category": ["dim_date.period"], "Y": ["Measure:Net Sales"]}, title="Comparable 12-month periods",
               sort=("dim_date.period", 1)),
    ]
    sales_page = [
        text_box(20, 5, 900, 50, "Sales Performance"),
        *slicer_row(),
        card(650, 60, "Gross Sales", h=70), card(860, 60, "Returns", h=70), card(1070, 60, "Units Sold", w=190, h=70),
        visual("clusteredColumnChart", 20, 140, 620, 280, {"Category": ["dim_date.month_name"],
                                                         "Series": ["dim_date.year"], "Y": ["Measure:Net Sales"]},
               title="Net sales by month and year (seasonality)"),
        visual("clusteredBarChart", 660, 140, 600, 280, {"Category": ["dim_geography.country"], "Y": ["Measure:Net Sales"]},
               title="Net sales by country", sort=("Measure:Net Sales", DESC)),
        visual("tableEx", 20, 435, 620, 275, {"Values": ["dim_geography.country", "Measure:Net Sales", "Measure:Share of Net Sales",
                                                       "Measure:Orders", "Measure:Avg Order Value", "Measure:Return Rate"]},
               title="Country scorecard", sort=("Measure:Net Sales", DESC)),
        visual("clusteredColumnChart", 660, 435, 600, 275, {"Category": ["dim_date.weekday"], "Y": ["Measure:Orders"]},
               title="Orders by weekday (almost no Saturday orders)"),
    ]
    product_page = [
        text_box(20, 5, 900, 50, "Product Performance and Value Leakage"),
        *slicer_row(),
        slicer(650, 60, "dim_product.abc_class", "ABC class"),
        card(860, 60, "Products Sold", h=70), card(1070, 60, "Units Written Off", w=190, h=70),
        visual("clusteredBarChart", 20, 140, 620, 570, {"Category": ["dim_product.product_name"], "Y": ["Measure:Net Sales"]},
               title="Products ranked by net sales (scroll for more)", sort=("Measure:Net Sales", DESC)),
        visual("clusteredColumnChart", 660, 140, 600, 260, {"Category": ["dim_product.price_band"],
                                                          "Y": ["Measure:Net Sales"]},
               title="Net sales by product price band", sort=("dim_product.price_band", 1)),
        visual("tableEx", 660, 415, 600, 295, {"Values": ["dim_product.product_name", "Measure:Gross Sales", "Measure:Returns",
                                                        "Measure:Return Rate", "Measure:Units Sold"]},
               title="Returns by product (sorted by value lost)", sort=("Measure:Returns", DESC)),
    ]
    customer_page = [
        text_box(20, 5, 900, 50, "Customer Analysis (registered customers)"),
        *slicer_row(),
        card(650, 60, "Customers", h=70), card(860, 60, "Repeat Customer Rate", h=70),
        card(1070, 60, "Sales per Customer", w=190, h=70),
        visual("clusteredColumnChart", 20, 140, 620, 280, {"Category": ["dim_customer.value_segment"],
                                                         "Y": ["Measure:Net Sales"]},
               title="Net sales by customer value segment", sort=("Measure:Net Sales", DESC)),
        visual("donutChart", 660, 140, 600, 280, {"Category": ["dim_customer.buyer_type"], "Y": ["Measure:Customers"]},
               title="Customers by buyer type"),
        visual("clusteredColumnChart", 20, 435, 620, 275, {"Category": ["dim_customer.decile"], "Y": ["Measure:Net Sales"]},
               title="Net sales by customer decile (1 = top 10%)", sort=("dim_customer.decile", 1)),
        visual("tableEx", 660, 435, 600, 275, {"Values": ["dim_customer.customer_key", "dim_customer.home_country",
                                                        "Measure:Net Sales", "Measure:Orders", "Measure:Avg Order Value"]},
               title="Top customers", sort=("Measure:Net Sales", DESC)),
    ]
    out = []
    for i, (title, vcs) in enumerate([("Executive Overview", exec_page), ("Sales Performance", sales_page),
                                       ("Product Performance", product_page), ("Customer Analysis", customer_page)]):
        out.append({"name": f"ReportSection{i}", "displayName": title, "displayOption": 1, "width": 1280,
                    "height": 720, "ordinal": i, "config": "{}", "filters": "[]", "visualContainers": vcs})
    return out


def report() -> dict:
    config = {"version": "5.59", "activeSectionIndex": 0, "defaultDrillFilterOtherVisuals": True,
              "settings": {"useStylableVisualContainerHeader": True, "exportDataMode": 1}}
    return {"config": json.dumps(config), "layoutOptimization": 0, "sections": pages(), "pods": []}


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
    write(rp / "definition.pbir", {"version": "1.0", "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"},
                                                                          "byConnection": None}})
    write(rp / "report.json", report())
    write(rp / ".platform", platform("Report"))
    (OUT / "measures.dax").write_text("\n\n".join(f"-- {folder}\n{n} =\n    {e}" for n, e, _, folder in MEASURES) + "\n",
                                      encoding="utf-8")
    print(f"wrote {OUT / (NAME + '.pbip')}")
    build_pbit()



def build_pbit() -> Path:
    """Package the same model + report as a Power BI template (.pbit), which opens without preview features.
    On open, Power BI asks for the DataFolder parameter (pre-filled) and loads the CSVs."""
    import zipfile
    m = model()
    schema = {"name": str(uuid.uuid5(uuid.NAMESPACE_URL, NAME)), "compatibilityLevel": 1550, "model": m["model"]}
    u16 = lambda s: s.encode("utf-16-le")  # noqa: E731
    parts = {
        "Version": u16("1.28"),
        "DataModelSchema": u16(json.dumps(schema)),
        "Report/Layout": u16(json.dumps(report())),
        "DiagramLayout": u16(json.dumps({"version": "1.1.0", "diagrams": []})),
        "Settings": u16(json.dumps({"Version": 4, "ReportSettings": {}, "QueriesSettings": {
            "TypeDetectionEnabled": True, "RelationshipImportEnabled": False}})),
        "Metadata": u16(json.dumps({"Version": 5, "AutoCreatedRelationships": [], "CreatedFrom": "Cloud",
                                     "CreatedFromRelease": "2025.09"})),
    }
    ct = ('<?xml version="1.0" encoding="utf-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="json" ContentType="" />'
          + "".join(f'<Override PartName="/{p}" ContentType="" />' for p in parts) + "</Types>")
    path = OUT / f"{NAME}.pbit"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct.encode("utf-8"))
        for p, data in parts.items():
            z.writestr(p, data)
    print(f"wrote {path}")
    return path


if __name__ == "__main__":
    main()
