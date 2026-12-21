"""Run the full reproducible pipeline: download -> clean -> SQL -> EDA -> model export -> Excel -> Power BI files."""
import sys

from scripts import build_powerbi, clean, eda, export_model, run_sql

if __name__ == "__main__":
    clean.main()
    con = run_sql.build_db()
    run_sql.run_queries(con)
    con.close()
    eda.main()
    export_model.main()
    build_powerbi.main()
    if "--excel" in sys.argv:  # needs Windows + Microsoft Excel
        from scripts import build_excel
        build_excel.main()
