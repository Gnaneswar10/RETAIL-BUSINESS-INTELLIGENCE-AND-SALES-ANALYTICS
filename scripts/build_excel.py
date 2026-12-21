"""Build excel/Retail_Sales_Analysis.xlsx through Excel itself (COM), so formulas, PivotTables, a slicer,
a Power Query query and charts are all native Excel objects. Requires Windows + Microsoft Excel.
"""
import shutil
import subprocess
import tempfile
import time

import openpyxl
import pythoncom
from pathlib import Path
import pandas as pd
import win32com.client as win32

from scripts.clean import region_for
from scripts.config import CLEAN_PARQUET, EXCEL_DIR

OUT = EXCEL_DIR / "Retail_Sales_Analysis.xlsx"
REGIONS = ["All", "United Kingdom", "European Union", "Other Europe", "Rest of World", "Unspecified"]
PERIODS = ["All", "P1 Dec09-Nov10", "P2 Dec10-Nov11", "Dec 2011 (partial)"]
XL_SUM, XL_ROW, XL_COL, XL_PAGE = -4157, 1, 2, 3
GBP = "£#,##0"


def period_of(month: pd.Timestamp) -> str:
    if month <= pd.Timestamp("2010-11-01"):
        return PERIODS[1]
    return PERIODS[2] if month <= pd.Timestamp("2011-11-01") else PERIODS[3]


def tables() -> dict[str, pd.DataFrame]:
    df = pd.read_parquet(CLEAN_PARQUET)
    merch = df[df.line_type.isin(["sale", "return"])].copy()
    merch["gross_sales"] = merch.line_revenue.where(merch.line_type == "sale", 0)
    merch["returns_value"] = -merch.line_revenue.where(merch.line_type == "return", 0)
    merch["sale_invoice"] = merch.invoice.where(merch.line_type == "sale")
    merch["sale_qty"] = merch.quantity.where(merch.line_type == "sale", 0)

    monthly = merch.groupby(["invoice_month", "country"]).agg(
        gross_sales=("gross_sales", "sum"), returns_value=("returns_value", "sum"),
        orders=("sale_invoice", "nunique"), units=("sale_qty", "sum")).reset_index()
    monthly.insert(1, "period", monthly.invoice_month.map(period_of))
    monthly.insert(3, "region", monthly.country.map(region_for))
    monthly = monthly.rename(columns={"invoice_month": "month"})

    prod = merch.groupby(["stock_code", "product_name"]).agg(
        units=("sale_qty", "sum"), gross_sales=("gross_sales", "sum"), returns_value=("returns_value", "sum"),
        customers=("customer_id", lambda s: s[s != ""].nunique())).reset_index()
    prod["net_sales"] = prod.gross_sales - prod.returns_value
    prod = prod.sort_values("net_sales", ascending=False).head(500)

    reg = merch[merch.customer_id != ""]
    cust = reg.groupby("customer_id").agg(
        home_country=("country", lambda s: s.value_counts().index[0]), orders=("sale_invoice", "nunique"),
        gross_sales=("gross_sales", "sum"), returns_value=("returns_value", "sum"),
        first_order=("invoice_date", "min"), last_order=("invoice_date", "max")).reset_index()
    cust["net_sales"] = cust.gross_sales - cust.returns_value
    cust = cust[cust.orders > 0].drop(columns=["gross_sales", "returns_value"])
    cust.insert(2, "region", cust.home_country.map(region_for))
    return {"monthly": monthly, "products": prod, "customers": cust}


EXCEL_EXE = r"C:\Program Files\Microsoft Office\root\Office16\EXCEL.EXE"


def open_in_excel(path):
    """Open `path` in a new desktop-Excel instance and return (process, workbook).

    Neither Dispatch("Excel.Application") nor GetObject(path) is used: other office suites (e.g. WPS) can
    take over those COM registrations. Instead we launch EXCEL.EXE and bind to the workbook only once it
    appears in the Running Object Table, so we always drive the Excel binary we started.
    """
    proc = subprocess.Popen([EXCEL_EXE, "/x", str(path)])
    target = str(path).lower()
    for _ in range(90):
        time.sleep(1)
        rot = pythoncom.GetRunningObjectTable()
        ctx = pythoncom.CreateBindCtx(0)
        for moniker in rot:
            if moniker.GetDisplayName(ctx, None).lower() == target:
                obj = rot.GetObject(moniker).QueryInterface(pythoncom.IID_IDispatch)
                return proc, win32.Dispatch(obj)
    proc.kill()
    raise RuntimeError("Microsoft Excel did not open the workbook")


def to_rows(df: pd.DataFrame) -> list[tuple]:
    def conv(v):
        if isinstance(v, pd.Timestamp):  # Excel serial date: avoids COM time-zone shifting of datetimes
            return float((v.normalize() - pd.Timestamp("1899-12-30")).days)
        return v.item() if hasattr(v, "item") else v
    return [tuple(df.columns)] + [tuple(conv(v) for v in row) for row in df.itertuples(index=False)]


def write_table(ws, df: pd.DataFrame, name: str):
    rows = to_rows(df)
    rng = ws.Range(ws.Cells(1, 1), ws.Cells(len(rows), len(rows[0])))
    rng.Value = rows
    lo = ws.ListObjects.Add(1, rng, None, 1)
    lo.Name = name
    lo.TableStyle = "TableStyleMedium2"
    return lo


def add_calc_column(lo, name: str, formula: str, fmt: str | None = None):
    col = lo.ListColumns.Add()
    col.Name = name
    col.DataBodyRange.Formula = formula
    if fmt:
        col.DataBodyRange.NumberFormat = fmt


def kpi(ws, row: int, label: str, formula: str, fmt: str):
    ws.Cells(row, 2).Value = label
    c = ws.Cells(row, 3)
    c.Formula = formula
    c.NumberFormat = fmt
    c.Font.Bold = True


def build(t: dict[str, pd.DataFrame]) -> None:
    EXCEL_DIR.mkdir(parents=True, exist_ok=True)
    # Build in local temp: files under OneDrive open with a cloud URL name, which breaks the ROT lookup.
    work = Path(tempfile.gettempdir()) / OUT.name
    work.unlink(missing_ok=True)
    openpyxl.Workbook().save(work)  # seed file; Excel builds everything else
    proc, wb = open_in_excel(work)
    xl = wb.Application
    xl.DisplayAlerts = False
    xl.ScreenUpdating = False
    try:
        while wb.Worksheets.Count < 7:
            wb.Worksheets.Add(After=wb.Worksheets(wb.Worksheets.Count))
        names = ["README", "Dashboard", "Pivots", "PowerQuery_Region", "Data_Monthly", "Products", "Customers"]
        for i, n in enumerate(names, 1):
            wb.Worksheets(i).Name = n
        readme, dash, piv, pq, dm, pr, cu = (wb.Worksheets(n) for n in names)

        # --- Data sheets (Excel tables + calculated columns) ---
        lo_m = write_table(dm, t["monthly"], "tblMonthly")
        add_calc_column(lo_m, "net_sales", "=[@[gross_sales]]-[@[returns_value]]", GBP)
        for c in ("gross_sales", "returns_value"):
            lo_m.ListColumns(c).DataBodyRange.NumberFormat = GBP
        lo_m.ListColumns("month").DataBodyRange.NumberFormat = "mmm yyyy"

        lo_p = write_table(pr, t["products"], "tblProducts")
        for c in ("gross_sales", "returns_value", "net_sales"):
            lo_p.ListColumns(c).DataBodyRange.NumberFormat = GBP
        add_calc_column(lo_p, "rank", "=RANK.EQ([@[net_sales]],[net_sales])")
        add_calc_column(lo_p, "share_of_top500", "=[@[net_sales]]/SUM([net_sales])", "0.00%")
        add_calc_column(lo_p, "cum_share", "=SUMIFS([net_sales],[rank],\"<=\"&[@[rank]])/SUM([net_sales])", "0.0%")
        add_calc_column(lo_p, "abc_class", "=_xlfn.IFS([@[cum_share]]<=0.8,\"A\",[@[cum_share]]<=0.95,\"B\",TRUE,\"C\")")
        add_calc_column(lo_p, "return_rate", "=IFERROR([@[returns_value]]/[@[gross_sales]],0)", "0.0%")
        add_calc_column(lo_p, "avg_unit_price", "=IFERROR([@[gross_sales]]/[@[units]],0)", "£0.00")

        lo_c = write_table(cu, t["customers"], "tblCustomers")
        lo_c.ListColumns("net_sales").DataBodyRange.NumberFormat = GBP
        for c in ("first_order", "last_order"):
            lo_c.ListColumns(c).DataBodyRange.NumberFormat = "yyyy-mm-dd"
        add_calc_column(lo_c, "recency_days", "=DATE(2011,12,10)-[@[last_order]]", "0")
        add_calc_column(lo_c, "value_pct", "=PERCENTRANK.INC([net_sales],[@[net_sales]])", "0%")
        add_calc_column(lo_c, "value_segment", "=_xlfn.IFS([@[value_pct]]>=0.9,\"Top 10%\",[@[value_pct]]>=0.8,\"Next 10%\","
                                               "[@[value_pct]]>=0.5,\"Middle 30%\",TRUE,\"Bottom 50%\")")
        add_calc_column(lo_c, "buyer_type", "=IF([@[orders]]>1,\"Repeat\",\"One-time\")")
        add_calc_column(lo_c, "status", "=IF([@[recency_days]]>180,\"Lapsed (>180d)\",IF([@[recency_days]]>90,"
                                        "\"At risk (91-180d)\",\"Active (<=90d)\"))")
        for ws in (dm, pr, cu):
            ws.Columns.AutoFit()

        # Country list for the lookup drop-down (created before the validation that uses it)
        lists = wb.Worksheets.Add(After=wb.Worksheets(wb.Worksheets.Count))
        lists.Name = "Lists"
        lists.Move(None, wb.Worksheets(wb.Worksheets.Count))
        countries = sorted(t["monthly"].country.unique())
        lists.Range(f"A1:A{len(countries) + 1}").Value = [("country",)] + [(c,) for c in countries]

        # --- Dashboard: selector-driven KPIs with SUMIFS / INDEX-MATCH ---
        dash.Range("B2").Value = "Retail Sales Dashboard (UCI Online Retail II, Dec 2009 - Dec 2011)"
        dash.Range("B2").Font.Size = 16
        dash.Range("B2").Font.Bold = True
        dash.Range("B4").Value, dash.Range("B5").Value = "Region", "Period"
        dash.Range("C4").Value, dash.Range("C5").Value = "All", "All"
        dash.Range("C4").Validation.Add(3, 1, 1, ",".join(REGIONS))
        dash.Range("C5").Validation.Add(3, 1, 1, ",".join(PERIODS))
        dash.Range("C4:C5").Interior.Color = 0xCCF2FF  # light yellow input cells (BGR)
        dash.Range("D4").Value = "<- pick from the drop-downs; every KPI below recalculates"
        f = 'tblMonthly[region],IF($C$4="All","*",$C$4),tblMonthly[period],IF($C$5="All","*",$C$5)'
        kpi(dash, 7, "Gross sales", f"=SUMIFS(tblMonthly[gross_sales],{f})", GBP)
        kpi(dash, 8, "Returns", f"=SUMIFS(tblMonthly[returns_value],{f})", GBP)
        kpi(dash, 9, "Net sales", "=C7-C8", GBP)
        kpi(dash, 10, "Return rate", "=IFERROR(C8/C7,0)", "0.00%")
        kpi(dash, 11, "Orders", f"=SUMIFS(tblMonthly[orders],{f})", "#,##0")
        kpi(dash, 12, "Average order value", "=IFERROR(C7/C11,0)", "£#,##0.00")
        kpi(dash, 13, "Units sold", f"=SUMIFS(tblMonthly[units],{f})", "#,##0")
        kpi(dash, 14, "Share of total net sales", "=IFERROR(C9/SUM(tblMonthly[net_sales]),0)", "0.0%")

        dash.Range("B16").Value = "Year over year (selected region)"
        dash.Range("B16").Font.Bold = True
        r = 'tblMonthly[region],IF($C$4="All","*",$C$4)'
        kpi(dash, 17, "P1 net sales (Dec09-Nov10)", f'=SUMIFS(tblMonthly[net_sales],{r},tblMonthly[period],"{PERIODS[1]}")', GBP)
        kpi(dash, 18, "P2 net sales (Dec10-Nov11)", f'=SUMIFS(tblMonthly[net_sales],{r},tblMonthly[period],"{PERIODS[2]}")', GBP)
        kpi(dash, 19, "YoY growth", "=IFERROR(C18/C17-1,0)", "0.0%")

        dash.Range("B21").Value = "Country lookup"
        dash.Range("B21").Font.Bold = True
        dash.Range("B22").Value = "Country"
        dash.Range("C22").Value = "Germany"
        dash.Range("C22").Interior.Color = 0xCCF2FF
        dash.Range("C22").Validation.Add(3, 1, 1, f"=Lists!$A$2:$A${len(countries) + 1}")
        kpi(dash, 23, "Region", "=IFERROR(INDEX(tblMonthly[region],MATCH(C22,tblMonthly[country],0)),\"not found\")", "@")
        kpi(dash, 24, "Net sales", "=SUMIFS(tblMonthly[net_sales],tblMonthly[country],C22)", GBP)
        kpi(dash, 25, "Orders", "=SUMIFS(tblMonthly[orders],tblMonthly[country],C22)", "#,##0")
        kpi(dash, 26, "Customers", "=COUNTIFS(tblCustomers[home_country],C22)", "#,##0")
        kpi(dash, 27, "Avg order value", "=IFERROR(SUMIFS(tblMonthly[gross_sales],tblMonthly[country],C22)/C25,0)", "£#,##0.00")

        dash.Range("F6").Value = "Top 10 products (net sales)"
        dash.Range("F6").Font.Bold = True
        dash.Range("F7:H7").Value = ("Rank", "Product", "Net sales")
        dash.Range("F7:H7").Font.Bold = True
        for i in range(1, 11):
            row = 7 + i
            dash.Cells(row, 6).Value = i
            dash.Cells(row, 7).Formula = f"=INDEX(tblProducts[product_name],MATCH(F{row},tblProducts[rank],0))"
            dash.Cells(row, 8).Formula = f"=INDEX(tblProducts[net_sales],MATCH(F{row},tblProducts[rank],0))"
            dash.Cells(row, 8).NumberFormat = GBP

        dash.Range("F20").Value = "Customer health (registered customers)"
        dash.Range("F20").Font.Bold = True
        for i, s in enumerate(["Active (<=90d)", "At risk (91-180d)", "Lapsed (>180d)"]):
            dash.Cells(21 + i, 7).Value = s
            dash.Cells(21 + i, 8).Formula = f'=COUNTIFS(tblCustomers[status],G{21 + i})'
        dash.Cells(24, 7).Value = "Repeat-buyer rate"
        dash.Cells(24, 8).Formula = '=COUNTIFS(tblCustomers[buyer_type],"Repeat")/ROWS(tblCustomers[buyer_type])'
        dash.Cells(24, 8).NumberFormat = "0.0%"
        dash.Columns("B").ColumnWidth = 30
        dash.Columns("C").ColumnWidth = 16
        dash.Columns("G").ColumnWidth = 40
        dash.Columns("H").ColumnWidth = 14


        # --- PivotTables, slicer and pivot chart ---
        cache = wb.PivotCaches().Create(1, "tblMonthly", 6)
        pt = cache.CreatePivotTable(piv.Range("A3"), "ptRegionPeriod")
        pt.PivotFields("region").Orientation = XL_ROW
        pt.PivotFields("period").Orientation = XL_COL
        pt.AddDataField(pt.PivotFields("net_sales"), "Net sales ", XL_SUM).NumberFormat = GBP
        piv.Range("A1").Value = "Net sales by region and period (PivotTable on tblMonthly)"
        piv.Range("A1").Font.Bold = True

        pt2 = wb.PivotCaches().Create(1, "tblMonthly", 6).CreatePivotTable(piv.Range("A14"), "ptMonthly")
        pt2.PivotFields("month").Orientation = XL_ROW
        pt2.AddDataField(pt2.PivotFields("net_sales"), "Monthly net sales", XL_SUM).NumberFormat = GBP
        pt2.AddDataField(pt2.PivotFields("orders"), "Orders ", XL_SUM).NumberFormat = "#,##0"
        try:  # Excel may auto-group dates into years/quarters; keep months for the trend chart
            pt2.PivotFields("month").DataRange.Cells(1).Ungroup()
        except Exception:
            pass
        piv.Range("A13").Value = "Monthly trend (filter with the Region slicer)"
        piv.Range("A13").Font.Bold = True
        sc = wb.SlicerCaches.Add2(pt2, "region")
        sc.Slicers.Add(SlicerDestination=piv, Name="slRegion", Caption="Region",
                       Top=piv.Range("E14").Top, Left=piv.Range("E14").Left, Width=150, Height=170)

        pt3 = wb.PivotCaches().Create(1, "tblCustomers", 6).CreatePivotTable(piv.Range("K3"), "ptCustomerSegments")
        pt3.PivotFields("value_segment").Orientation = XL_ROW
        pt3.PivotFields("buyer_type").Orientation = XL_COL
        pt3.AddDataField(pt3.PivotFields("customer_id"), "Customers", -4112)  # xlCount
        piv.Range("K1").Value = "Customers by value segment and buyer type"
        piv.Range("K1").Font.Bold = True

        pt4 = wb.PivotCaches().Create(1, "tblProducts", 6).CreatePivotTable(piv.Range("K12"), "ptABC")
        pt4.PivotFields("abc_class").Orientation = XL_ROW
        pt4.AddDataField(pt4.PivotFields("stock_code"), "Products", -4112)
        pt4.AddDataField(pt4.PivotFields("net_sales"), "Net sales  ", XL_SUM).NumberFormat = GBP
        piv.Range("K11").Value = "ABC classification of the top 500 products"
        piv.Range("K11").Font.Bold = True

        ch = dash.Shapes.AddChart2(227, 4, dash.Range("J2").Left, dash.Range("J2").Top, 520, 280).Chart
        ch.SetSourceData(pt2.TableRange1)
        ch.HasTitle = True
        ch.ChartTitle.Text = "Monthly net sales and orders"
        bar = dash.Shapes.AddChart2(216, 57, dash.Range("J22").Left, dash.Range("J22").Top, 520, 260).Chart
        bar.SetSourceData(dash.Range("G8:H17"))
        bar.HasTitle = True
        bar.ChartTitle.Text = "Top 10 products by net sales"
        bar.Axes(1).ReversePlotOrder = True

        # --- Power Query: region summary built from the workbook's own table (portable, no file paths) ---
        m = ('let\n Source = Excel.CurrentWorkbook(){[Name="tblMonthly"]}[Content],\n'
             ' Typed = Table.TransformColumnTypes(Source,{{"gross_sales", type number},{"returns_value", type number},'
             '{"orders", Int64.Type},{"units", Int64.Type}}),\n'
             ' Grouped = Table.Group(Typed, {"region", "period"}, {{"gross_sales", each List.Sum([gross_sales]), type number},'
             '{"returns_value", each List.Sum([returns_value]), type number},{"orders", each List.Sum([orders]), Int64.Type}}),\n'
             ' AddNet = Table.AddColumn(Grouped, "net_sales", each [gross_sales] - [returns_value], type number),\n'
             ' AddAOV = Table.AddColumn(AddNet, "avg_order_value", each if [orders] = 0 then null else [gross_sales] / [orders], type number),\n'
             ' Sorted = Table.Sort(AddAOV, {{"region", Order.Ascending}, {"period", Order.Ascending}})\n'
             'in\n Sorted')
        wb.Queries.Add("qRegionSummary", m)
        conn = ("OLEDB;Provider=Microsoft.Mashup.OleDb.1;Data Source=$Workbook$;Location=qRegionSummary;"
                "Extended Properties=\"\"")
        qlo = pq.ListObjects.Add(0, conn, None, 1, pq.Range("A3"))
        qlo.Name = "tblRegionSummary"
        qlo.QueryTable.CommandType = 2
        qlo.QueryTable.CommandText = ["SELECT * FROM [qRegionSummary]"]
        qlo.QueryTable.Refresh(False)
        pq.Range("A1").Value = "Power Query output: query 'qRegionSummary' groups tblMonthly by region and period (Data > Queries & Connections)"
        pq.Range("A1").Font.Bold = True
        pq.Columns.AutoFit()

        readme.Range("A1:A12").Value = [(s,) for s in [
            "Retail Sales Analysis workbook",
            "Data: UCI Online Retail II (Chen, 2012), CC BY 4.0, doi:10.24432/C5CG6D. Built by scripts/build_excel.py.",
            "Values are GBP. Net sales = merchandise sales minus returns (cancelled invoices). No cost data exists, so no profit figures.",
            "Dashboard: pick a region/period (yellow cells); KPIs use SUMIFS with wildcards, country lookup uses INDEX/MATCH, top 10 uses INDEX/MATCH.",
            "Pivots: 4 PivotTables (region x period, monthly trend with Region slicer, customer segments, product ABC).",
            "PowerQuery_Region: Power Query (M) grouping of tblMonthly. Refresh with Data > Refresh All.",
            "Data_Monthly: tblMonthly, one row per month x country (gross, returns, net, orders, units).",
            "Products: tblProducts, top 500 products; formula columns for rank, share, cumulative share, ABC class, return rate.",
            "Customers: tblCustomers, registered customers; formula columns for recency, percentile, value segment, buyer type, status.",
            "Periods: P1 = Dec 2009-Nov 2010, P2 = Dec 2010-Nov 2011 (comparable 12 months); Dec 2011 holds only 9 days.",
            "Recency is measured from 10 Dec 2011, the day after the last transaction.",
            "Lists: country list feeding the lookup drop-down.",
        ]]
        readme.Range("A1").Font.Size = 14
        readme.Range("A1").Font.Bold = True
        readme.Columns("A").ColumnWidth = 120

        wb.RefreshAll()
        xl.CalculateUntilAsyncQueriesDone()
        xl.Calculate()
        dash.Activate()
        wb.Save()
        wb.Close(False)
    finally:
        xl.Quit()
        del wb, xl
        try:
            proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proc.kill()
    shutil.copyfile(work, OUT)


def main():
    build(tables())
    print(f"saved {OUT}")


if __name__ == "__main__":
    main()
