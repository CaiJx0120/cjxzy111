"""Run the saved stage 3.1 Notebook cell with its stage 1/2 dependencies."""
from pathlib import Path
import contextlib
import io
import sys

import nbformat

sys.path.insert(0, str(Path.cwd()))
path = Path("第一题-企业经营分析.ipynb")
notebook = nbformat.read(path, as_version=4)
cells = notebook.cells

cells[20].source = "from scripts.build_panel import PanelBuildSession, build_panel\nCUTOFF = pd.Timestamp('2026-01-01')\npanel_builder = PanelBuildSession(CUTOFF)\npanel_builder.step_visibility_and_append()"
cells[22].source = "panel_builder.step_match_firms()"
cells[24].source = "panel_builder.step_resolve_reports()"
cells[26].source = "panel_builder.step_join_registry()"
cells[28].source = "panel_builder.step_join_profile()"
cells[30].source = "panel_builder.step_join_key_history()"
cells[32].source = "annual_panel = build_panel(CUTOFF, session=panel_builder)\npanel_result = {'panel': annual_panel, 'visible_tables': panel_builder.visible, 'report_history': panel_builder.version_history, 'selected_reports': panel_builder.selected_reports, 'version_issues': panel_builder.version_issues}"
cells[35].source = '''metric_panel_step31 = annual_panel.sort_values(["firm_id", "report_year"]).copy()
metric_panel_step31["profit_margin"] = metric_panel_step31["net_profit"].div(metric_panel_step31["revenue"].where(metric_panel_step31["revenue"] > 0))
metric_panel_step31["asset_liability_ratio_calc"] = metric_panel_step31["liabilities"].div(metric_panel_step31["assets"].where(metric_panel_step31["assets"] > 0))
metric_panel_step31["revenue_per_employee"] = metric_panel_step31["revenue"].div(metric_panel_step31["employees"].where(metric_panel_step31["employees"] > 0))
metric_panel_step31["prior_report_year"] = metric_panel_step31.groupby("firm_id", sort=False)["report_year"].shift(1)
metric_panel_step31["prior_year_revenue"] = metric_panel_step31.groupby("firm_id", sort=False)["revenue"].shift(1)
adjacent_year = metric_panel_step31["report_year"].sub(metric_panel_step31["prior_report_year"]).eq(1)
valid_yoy = adjacent_year & metric_panel_step31["prior_year_revenue"].gt(0) & metric_panel_step31["revenue"].notna()
metric_panel_step31["revenue_yoy"] = (metric_panel_step31["revenue"].div(metric_panel_step31["prior_year_revenue"]).sub(1)).where(valid_yoy)

metric_columns = ["profit_margin", "asset_liability_ratio_calc", "revenue_per_employee", "revenue_yoy"]
metric_valid_counts_step31 = metric_panel_step31[metric_columns].notna().sum().astype(int).to_dict()
assert len(metric_panel_step31) == len(annual_panel), "指标计算不得改变企业年度行数"
print("[3.1] 指标有效记录数", metric_valid_counts_step31)
print("[3.1] 结果前10行（金额单位：万元；人均营收：万元/人；比率为小数）")
print(metric_panel_step31[["firm_id", "report_year", "report_id", "revenue", "net_profit", "assets", "liabilities", "equity", "employees", *metric_columns]].head(10).to_string(index=False))
print("[3.1] 输入行数", len(annual_panel), "输出行数", len(metric_panel_step31), "行数未变", len(metric_panel_step31) == len(annual_panel))'''

namespace = {"__name__": "__main__"}
run_indices = [3, 5, 7, 9, 11, 13, 15, 17, 20, 22, 24, 26, 28, 30, 32, 35]
for index in run_indices:
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        exec(compile(cells[index].source, f"notebook-cell-{index}", "exec"), namespace)
    cells[index].execution_count = index
    cells[index].outputs = [nbformat.v4.new_output("stream", name="stdout", text=output.getvalue())]

with Path("logs/2026-12-25-stage3-3.1.txt").open("w", encoding="utf-8") as log:
    log.write(cells[35].outputs[0].text)
nbformat.write(notebook, path)
print("Stage 3.1 Notebook output saved.")
