"""Run the saved stage 3.2 Notebook cell with its stage 1/2 dependencies."""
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
print("[3.1] 结果前 10 行（金额单位：万元；人均营收：万元/人；比率为小数）")
print(metric_panel_step31[["firm_id", "report_year", "report_id", "revenue", "net_profit", "assets", "liabilities", "equity", "employees", *metric_columns]].head(10).to_string(index=False))
print("[3.1] 输入行数", len(annual_panel), "输出行数", len(metric_panel_step31), "行数未变", len(metric_panel_step31) == len(annual_panel))'''

cells[37].source = '''ASSET_LIABILITY_TOLERANCE = 1e-8
metric_panel_step32 = metric_panel_step31.copy()
calc = metric_panel_step32["asset_liability_ratio_calc"]
original = metric_panel_step32["asset_liability_ratio"]
calc_available = calc.notna()
original_available = original.notna()
comparable = calc_available & original_available
metric_panel_step32["asset_liability_ratio_abs_diff"] = (calc - original).abs().where(comparable)
over_tolerance = comparable & metric_panel_step32["asset_liability_ratio_abs_diff"].gt(ASSET_LIABILITY_TOLERANCE)
metric_panel_step32["asset_liability_ratio_check_status"] = "核对一致"
metric_panel_step32.loc[~calc_available, "asset_liability_ratio_check_status"] = "重算值无法计算"
metric_panel_step32.loc[calc_available & ~original_available, "asset_liability_ratio_check_status"] = "原表值缺失，无法核对"
metric_panel_step32.loc[over_tolerance, "asset_liability_ratio_check_status"] = "超限，待统一剔除"
metric_panel_step32["exclude_asset_liability_ratio"] = over_tolerance

status_counts_step32 = metric_panel_step32["asset_liability_ratio_check_status"].value_counts().reindex(
    ["核对一致", "超限，待统一剔除", "原表值缺失，无法核对", "重算值无法计算"], fill_value=0
).astype(int).to_dict()
assert len(metric_panel_step32) == len(metric_panel_step31) == len(annual_panel), "3.2 只标记，不在本步删行"
assert int(comparable.sum()) == status_counts_step32["核对一致"] + status_counts_step32["超限，待统一剔除"]
assert metric_panel_step32["exclude_asset_liability_ratio"].equals(over_tolerance), "剔除标记必须严格对应差值 > 1e-8"
assert not (comparable & metric_panel_step32["asset_liability_ratio_abs_diff"].eq(ASSET_LIABILITY_TOLERANCE) & metric_panel_step32["exclude_asset_liability_ratio"]).any(), "差值等于阈值不得标记剔除"
print("[3.2] 容差：绝对差严格大于", ASSET_LIABILITY_TOLERANCE, "标记待剔除；不舍入、不在本步删除")
print("[3.2] 可比较记录数", int(comparable.sum()))
print("[3.2] 状态计数", status_counts_step32)
print("[3.2] 待剔除企业年度数", int(over_tolerance.sum()))
if over_tolerance.any():
    print("[3.2] 超限代表记录（最多 10 行）")
    indicator_source = panel_builder.visible["indicators"][["report_id", "ratio_unit", "source_row"]].rename(columns={"source_row": "indicator_source_row"})
    over_examples = metric_panel_step32.loc[over_tolerance, ["firm_id", "report_year", "report_id", "asset_liability_ratio_calc", "asset_liability_ratio", "asset_liability_ratio_abs_diff"]].merge(indicator_source, on="report_id", how="left", validate="one_to_one")
    print(over_examples[["firm_id", "report_year", "report_id", "indicator_source_row", "ratio_unit", "asset_liability_ratio_calc", "asset_liability_ratio", "asset_liability_ratio_abs_diff"]].head(10).to_string(index=False))
else:
    print("[3.2] 超限代表记录：0 条")
print("[3.2] 无法重算（资产缺失或非正）", int((~calc_available).sum()))
print("[3.2] 原表值缺失但重算可用", int((calc_available & ~original_available).sum()))
print("[3.2] 输入行数", len(metric_panel_step31), "输出行数", len(metric_panel_step32), "行数未变", len(metric_panel_step32) == len(metric_panel_step31))'''

namespace = {"__name__": "__main__"}
run_indices = [3, 5, 7, 9, 11, 13, 15, 17, 20, 22, 24, 26, 28, 30, 32, 35, 37]
for index in run_indices:
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        exec(compile(cells[index].source, f"notebook-cell-{index}", "exec"), namespace)
    cells[index].execution_count = index
    cells[index].outputs = [nbformat.v4.new_output("stream", name="stdout", text=output.getvalue())]

log_path = Path("logs/2026-12-25-stage3-3.2.txt")
log_path.write_text("2026-12-25 · 阶段 3.2 资产负债率原表核对\n\n人工核对记录：用户已核对并确认阶段 3.1 Notebook 输出及 `logs/2026-12-25-stage3-kernel-verify.txt`，通过后授权开始 3.2。\n\n" + cells[37].outputs[0].text, encoding="utf-8")
nbformat.write(notebook, path)
print("Stage 3.2 Notebook output and audit log saved.")
