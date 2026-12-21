# Test Results

Run: `python -m pytest -v` on 2026-12-21, Windows 11, Python 3.12.

```
tests/test_pipeline.py::test_clean_rules_on_fixture PASSED               [  9%]
tests/test_pipeline.py::test_region_mapping PASSED                       [ 18%]
tests/test_pipeline.py::test_classify_cancellation_overrides_sale PASSED [ 27%]
tests/test_pipeline.py::test_clean_data_integrity PASSED                 [ 36%]
tests/test_pipeline.py::test_sql_kpis_match_pandas PASSED                [ 45%]
tests/test_pipeline.py::test_sql_results_consistent PASSED               [ 54%]
tests/test_pipeline.py::test_every_sql_file_runs PASSED                  [ 63%]
tests/test_pipeline.py::test_star_schema_keys PASSED                     [ 72%]
tests/test_pipeline.py::test_excel_dashboard_matches_sql PASSED          [ 81%]
tests/test_pipeline.py::test_powerbi_model_definition PASSED             [ 90%]
tests/test_pipeline.py::test_powerbi_validation_passed PASSED            [100%]
======================= 11 passed, 2 warnings in 37.51s =======================
```

Also verified: DAX measures equal SQL results in the Power BI engine (see powerbi_validation.md); Excel dashboard KPIs equal SQL (test_excel_dashboard_matches_sql).
