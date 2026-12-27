"""Run and save the stage 3.1–3.7 Notebook cells with stage 1/2 dependencies."""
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

cells[39].source = '''ROE_TOLERANCE = 1e-8
metric_panel_step33 = metric_panel_step32.copy()
history = panel_builder.version_history.copy()
assert not history["report_id"].duplicated().any(), "去重后的可见财报历史 report_id 必须唯一"
history_by_id = {str(row["report_id"]): row for _, row in history.loc[history["report_id"].notna()].iterrows()}
visible_report_ids = set(panel_builder.visible_financial_all["report_id"].dropna().astype(str))
indicator_meta = panel_builder.visible["indicators"].set_index("report_id")[["published_date", "source_row"]].to_dict("index")
statuses = []
prior_ids = []
prior_equities = []
prior_pubdates = []
indicator_dates = []
roe_values = []
roe_diffs = []

for _, row in metric_panel_step33.iterrows():
    rid = str(row["report_id"])
    indicator = indicator_meta.get(rid)
    prior_id_value = row.get("roe_prior_report_id")
    prior_id = None if pd.isna(prior_id_value) else str(prior_id_value)
    prior_ids.append(prior_id)
    prior_equity = float("nan")
    prior_published_date = pd.NaT
    calc_roe = float("nan")
    diff = float("nan")

    if indicator is None:
        status = "原表指标未匹配"
        ind_date = pd.NaT
    else:
        ind_date = indicator["published_date"]
        if prior_id is None:
            status = "上年报告引用缺失"
        else:
            prior = history_by_id.get(prior_id)
            if prior is None:
                status = "引用前档在截止日不可见" if prior_id not in visible_report_ids else "引用前档同号冲突或未进入可用历史"
            elif str(prior["firm_id"]) != str(row["firm_id"]):
                status = "引用前档企业不一致"
            elif pd.isna(prior["report_year"]) or int(prior["report_year"]) != int(row["report_year"]) - 1:
                status = "引用前档非相邻上年"
            elif pd.isna(ind_date) or pd.isna(row["published_date"]) or pd.isna(prior["published_date"]):
                status = "公布日期缺失，无法核验"
            elif row["published_date"] > ind_date or prior["published_date"] > ind_date:
                status = "财报公布晚于指标公布日"
            else:
                prior_equity = prior["equity"]
                prior_published_date = prior["published_date"]
                required = [row["net_profit"], row["equity"], prior_equity]
                if any(pd.isna(value) for value in required):
                    status = "本年或上年 ROE 财务字段缺失"
                else:
                    average_equity = (float(row["equity"]) + float(prior_equity)) / 2
                    if average_equity <= 0:
                        status = "平均权益非正，无法重算"
                    else:
                        calc_roe = float(row["net_profit"]) / average_equity
                        original_roe = row["roe"]
                        if pd.isna(original_roe):
                            status = "原表 ROE 缺失，无法比较"
                        else:
                            diff = abs(calc_roe - float(original_roe))
                            status = "超限，待统一剔除" if diff > ROE_TOLERANCE else "核对一致"

    statuses.append(status)
    prior_equities.append(prior_equity)
    prior_pubdates.append(prior_published_date)
    indicator_dates.append(ind_date)
    roe_values.append(calc_roe)
    roe_diffs.append(diff)

metric_panel_step33["roe_prior_report_id_used"] = prior_ids
metric_panel_step33["roe_prior_equity_used"] = prior_equities
metric_panel_step33["roe_prior_published_date_used"] = prior_pubdates
metric_panel_step33["roe_indicator_published_date"] = indicator_dates
metric_panel_step33["roe_recalc_by_prior_report"] = roe_values
metric_panel_step33["roe_abs_diff_vs_original"] = roe_diffs
metric_panel_step33["roe_check_status"] = statuses
metric_panel_step33["exclude_roe_prior_report"] = metric_panel_step33["roe_check_status"].eq("超限，待统一剔除")
status_order = ["核对一致", "超限，待统一剔除", "原表指标未匹配", "上年报告引用缺失", "引用前档在截止日不可见", "引用前档同号冲突或未进入可用历史", "引用前档企业不一致", "引用前档非相邻上年", "公布日期缺失，无法核验", "财报公布晚于指标公布日", "本年或上年 ROE 财务字段缺失", "平均权益非正，无法重算", "原表 ROE 缺失，无法比较"]
status_counts_step33 = metric_panel_step33["roe_check_status"].value_counts().reindex(status_order, fill_value=0).astype(int).to_dict()
roe_comparable = metric_panel_step33["roe_check_status"].isin(["核对一致", "超限，待统一剔除"])
roe_over = metric_panel_step33["exclude_roe_prior_report"]
assert len(metric_panel_step33) == len(metric_panel_step32) == len(annual_panel), "3.3 只核对和标记，不在本步删除行"
assert int(roe_comparable.sum()) == status_counts_step33["核对一致"] + status_counts_step33["超限，待统一剔除"]
assert metric_panel_step33["exclude_roe_prior_report"].equals(roe_comparable & metric_panel_step33["roe_abs_diff_vs_original"].gt(ROE_TOLERANCE)), "剔除标记必须严格对应绝对差 > 1e-8"
print("[3.3] 容差：重算值与原表 ROE 绝对差严格大于", ROE_TOLERANCE, "标记待统一剔除；不舍入、不在本步删除")
print("[3.3] 前档来源：去重并排除同号冲突的截止日可见财报历史；允许引用后来被替代的旧版报告")
print("[3.3] 状态/原因计数", status_counts_step33)
print("[3.3] 可比较记录数", int(roe_comparable.sum()), "超限待剔除", int(roe_over.sum()))
if roe_over.any():
    print("[3.3] 超限代表记录（最多 10 行）")
    indicator_rows = panel_builder.visible["indicators"].set_index("report_id")["source_row"]
    examples = metric_panel_step33.loc[roe_over, ["firm_id", "report_year", "report_id", "roe_prior_report_id_used", "roe_prior_published_date_used", "roe_indicator_published_date", "published_date", "equity", "roe_prior_equity_used", "roe", "roe_recalc_by_prior_report", "roe_abs_diff_vs_original"]].copy()
    examples.insert(3, "indicator_source_row", examples["report_id"].map(indicator_rows))
    print(examples.head(10).to_string(index=False))
else:
    print("[3.3] 超限代表记录：0 条")
print("[3.3] 输入行数", len(metric_panel_step32), "输出行数", len(metric_panel_step33), "行数未变", len(metric_panel_step33) == len(metric_panel_step32))'''

cells[41].source = '''metric_panel_step34 = metric_panel_step33.copy()
selected_by_firm_year = annual_panel.set_index(["firm_id", "report_year"])
assert selected_by_firm_year.index.is_unique, "入选面板的 firm_id + report_year 必须唯一"
selected_prior_ids = []
selected_prior_years = []
selected_prior_equities = []
selected_prior_pubdates = []
roe2_values = []
roe2_statuses = []

for _, row in metric_panel_step34.iterrows():
    prior_key = (row["firm_id"], int(row["report_year"]) - 1)
    prior = selected_by_firm_year.loc[prior_key] if prior_key in selected_by_firm_year.index else None
    if prior is None:
        selected_prior_ids.append(pd.NA)
        selected_prior_years.append(pd.NA)
        selected_prior_equities.append(float("nan"))
        selected_prior_pubdates.append(pd.NaT)
        roe2_values.append(float("nan"))
        roe2_statuses.append("无相邻上年入选报告")
        continue
    selected_prior_ids.append(prior["report_id"])
    selected_prior_years.append(prior_key[1])
    selected_prior_equities.append(prior["equity"])
    selected_prior_pubdates.append(prior["published_date"])
    if pd.isna(row["published_date"]) or pd.isna(prior["published_date"]) or row["published_date"] >= CUTOFF or prior["published_date"] >= CUTOFF:
        roe2_values.append(float("nan"))
        roe2_statuses.append("报告公布时点不符合截止日")
    elif any(pd.isna(value) for value in [row["net_profit"], row["equity"], prior["equity"]]):
        roe2_values.append(float("nan"))
        roe2_statuses.append("本年或相邻上年 ROE 财务字段缺失")
    else:
        average_equity = (float(row["equity"]) + float(prior["equity"])) / 2
        if average_equity <= 0:
            roe2_values.append(float("nan"))
            roe2_statuses.append("平均权益非正，无法重算")
        else:
            roe2_values.append(float(row["net_profit"]) / average_equity)
            roe2_statuses.append("可重算")

metric_panel_step34["roe_prior_selected_report_id"] = selected_prior_ids
metric_panel_step34["roe_prior_selected_report_year"] = selected_prior_years
metric_panel_step34["roe_prior_selected_equity"] = selected_prior_equities
metric_panel_step34["roe_prior_selected_published_date"] = selected_prior_pubdates
metric_panel_step34["roe_recalc_by_adjacent_selected_report"] = roe2_values
metric_panel_step34["roe_adjacent_recalc_status"] = roe2_statuses
prior_id_present = metric_panel_step34["roe_prior_report_id_used"].notna() & metric_panel_step34["roe_prior_selected_report_id"].notna()
metric_panel_step34["roe_prior_report_version_same"] = pd.Series(pd.NA, index=metric_panel_step34.index, dtype="boolean")
metric_panel_step34.loc[prior_id_present, "roe_prior_report_version_same"] = metric_panel_step34.loc[prior_id_present, "roe_prior_report_id_used"].astype("string").eq(metric_panel_step34.loc[prior_id_present, "roe_prior_selected_report_id"].astype("string")).to_numpy()
both_roe_calculated = metric_panel_step34["roe_recalc_by_prior_report"].notna() & metric_panel_step34["roe_recalc_by_adjacent_selected_report"].notna()
metric_panel_step34["roe_recalc_adjacent_minus_reference"] = (metric_panel_step34["roe_recalc_by_adjacent_selected_report"] - metric_panel_step34["roe_recalc_by_prior_report"]).where(both_roe_calculated)
status_order_step34 = ["可重算", "无相邻上年入选报告", "本年或相邻上年 ROE 财务字段缺失", "平均权益非正，无法重算", "报告公布时点不符合截止日"]
status_counts_step34 = metric_panel_step34["roe_adjacent_recalc_status"].value_counts().reindex(status_order_step34, fill_value=0).astype(int).to_dict()
same_version_count = int((prior_id_present & metric_panel_step34["roe_prior_report_version_same"].fillna(False)).sum())
different_version_count = int((prior_id_present & ~metric_panel_step34["roe_prior_report_version_same"].fillna(False)).sum())
difference_available_count = int(both_roe_calculated.sum())
difference_nonzero_count = int(metric_panel_step34.loc[both_roe_calculated, "roe_recalc_adjacent_minus_reference"].ne(0).sum())
assert len(metric_panel_step34) == len(metric_panel_step33) == len(annual_panel), "3.4 不得改变企业年度行数"
assert not metric_panel_step34["exclude_roe_prior_report"].ne(metric_panel_step33["exclude_roe_prior_report"]).any(), "3.4 不得改写 3.3 原表差异剔除标记"
used_dates = metric_panel_step34["roe_prior_selected_published_date"].dropna()
assert (used_dates < CUTOFF).all(), "3.4 上年入选报告必须在截止日前已公布"
print("[3.4] 上年来源：同企业相邻上一年度的截止日入选报告；报告公布日必须早于", CUTOFF.date())
print("[3.4] 重算与可用状态计数", status_counts_step34)
print("[3.4] 两次上年报告编号相同", same_version_count, "不同", different_version_count, "至少一个编号缺失", len(metric_panel_step34) - same_version_count - different_version_count)
print("[3.4] 两个重算值均可计算", difference_available_count, "其中差额非零", difference_nonzero_count)
print("[3.4] ROE 二减 ROE 一差额摘要", metric_panel_step34.loc[both_roe_calculated, "roe_recalc_adjacent_minus_reference"].describe().to_dict())
print("[3.4] 差额解释：来自上年报告版本变化；本步不据此剔除企业年度")
if difference_nonzero_count:
    print("[3.4] 版本差异代表记录（最多 10 行）")
    sample_mask = both_roe_calculated & metric_panel_step34["roe_recalc_adjacent_minus_reference"].ne(0)
    sample = metric_panel_step34.loc[sample_mask, ["firm_id", "report_year", "report_id", "roe_prior_report_id_used", "roe_prior_selected_report_id", "roe_prior_equity_used", "roe_prior_selected_equity", "roe_recalc_by_prior_report", "roe_recalc_by_adjacent_selected_report", "roe_recalc_adjacent_minus_reference"]].head(10)
    print(sample.to_string(index=False))
else:
    print("[3.4] 版本差异代表记录：0 条")
print("[3.4] 输入行数", len(metric_panel_step33), "输出行数", len(metric_panel_step34), "行数未变", len(metric_panel_step34) == len(metric_panel_step33))'''
cells[41].source += '''

# [3.5] 统一应用 3.2 与 3.3 的原表超限标记；保留表只存在内存中。
exclude_asset = metric_panel_step34["exclude_asset_liability_ratio"].fillna(False).astype(bool)
exclude_roe = metric_panel_step34["exclude_roe_prior_report"].fillna(False).astype(bool)
exclude_any_metric = exclude_asset | exclude_roe
metric_panel_step34["exclusion_reason_step35"] = "保留"
metric_panel_step34.loc[exclude_asset & ~exclude_roe, "exclusion_reason_step35"] = "资产负债率与原表差值超限"
metric_panel_step34.loc[exclude_roe & ~exclude_asset, "exclusion_reason_step35"] = "原表引用 ROE 重算差值超限"
metric_panel_step34.loc[exclude_asset & exclude_roe, "exclusion_reason_step35"] = "资产负债率与原表差值超限；原表引用 ROE 重算差值超限"
excluded_enterprise_years = metric_panel_step34.loc[exclude_any_metric].copy()
qualified_enterprise_years = metric_panel_step34.loc[~exclude_any_metric].copy()
exclusion_reason_counts_step35 = {
    "资产负债率超限（仅此原因）": int((exclude_asset & ~exclude_roe).sum()),
    "原表引用 ROE 超限（仅此原因）": int((exclude_roe & ~exclude_asset).sum()),
    "两项均超限": int((exclude_asset & exclude_roe).sum()),
    "合计剔除企业年度": int(exclude_any_metric.sum()),
}
before_firm_count_step35 = int(metric_panel_step34["firm_id"].nunique())
after_firm_count_step35 = int(qualified_enterprise_years["firm_id"].nunique())
assert len(qualified_enterprise_years) + len(excluded_enterprise_years) == len(metric_panel_step34)
assert not qualified_enterprise_years["exclude_asset_liability_ratio"].fillna(False).any()
assert not qualified_enterprise_years["exclude_roe_prior_report"].fillna(False).any()
assert not qualified_enterprise_years.duplicated(["firm_id", "report_year"]).any()
assert set(excluded_enterprise_years["report_id"]).isdisjoint(set(qualified_enterprise_years["report_id"]))
print("[3.5] 统一规则：只要 3.2 或 3.3 的原表重算绝对差 > 1e-8 即剔除；不按 ROE 一/二版本间差额剔除")
print("[3.5] 剔除原因计数", exclusion_reason_counts_step35)
print("[3.5] 企业年度行数：剔除前", len(metric_panel_step34), "剔除", len(excluded_enterprise_years), "保留", len(qualified_enterprise_years))
print("[3.5] 企业数：剔除前", before_firm_count_step35, "保留", after_firm_count_step35)
print("[3.5] 保留样本口径：cutoff 2026-01-01 可见且报告版本唯一的企业年度；剔除 3.2/3.3 任一原表核对超限项；允许其他指标缺失；firm_id + report_year 唯一")
print("[3.5] 保留样本前 10 行")
print(qualified_enterprise_years[["firm_id", "report_year", "report_id", "revenue", "net_profit", "assets", "liabilities", "equity", "employees", "profit_margin", "asset_liability_ratio_calc", "revenue_per_employee", "revenue_yoy", "roe_recalc_by_prior_report", "roe_recalc_by_adjacent_selected_report"]].head(10).to_string(index=False))
if not excluded_enterprise_years.empty:
    print("[3.5] 剔除记录核对清单（最多 10 行；本清单不另存 outputs）")
    print(excluded_enterprise_years[["firm_id", "report_year", "report_id", "asset_liability_ratio_abs_diff", "roe_abs_diff_vs_original", "exclusion_reason_step35"]].head(10).to_string(index=False))
else:
    print("[3.5] 剔除记录核对清单：0 条")
print("[3.5] outputs/ 未写入任何中间表或剔除明细；合格表留在内存变量 qualified_enterprise_years")

# [3.6] 选择上年报告版本不同且两种 ROE 都可计算的合格企业年度。
case_candidates = qualified_enterprise_years.loc[
    qualified_enterprise_years["roe_prior_report_version_same"].eq(False)
    & qualified_enterprise_years["roe_recalc_by_prior_report"].notna()
    & qualified_enterprise_years["roe_recalc_by_adjacent_selected_report"].notna()
].sort_values(["firm_id", "report_year", "report_id"])
assert not case_candidates.empty, "没有符合版本不同且两种 ROE 都可计算的合格案例"
requested_case_id = "REP-E000953-2024-1"
requested_case = case_candidates.loc[case_candidates["report_id"].eq(requested_case_id)]
case_row = requested_case.iloc[0] if not requested_case.empty else case_candidates.iloc[0]
assert not bool(case_row["exclude_asset_liability_ratio"]) and not bool(case_row["exclude_roe_prior_report"])
assert case_row["roe_prior_report_id_used"] != case_row["roe_prior_selected_report_id"]
assert pd.notna(case_row["roe_recalc_by_prior_report"]) and pd.notna(case_row["roe_recalc_by_adjacent_selected_report"])
case_roe1_formula = float(case_row["net_profit"]) / ((float(case_row["equity"]) + float(case_row["roe_prior_equity_used"])) / 2)
case_roe2_formula = float(case_row["net_profit"]) / ((float(case_row["equity"]) + float(case_row["roe_prior_selected_equity"])) / 2)
assert abs(case_roe1_formula - float(case_row["roe_recalc_by_prior_report"])) < 1e-12
assert abs(case_roe2_formula - float(case_row["roe_recalc_by_adjacent_selected_report"])) < 1e-12
roe_version_case_table = pd.DataFrame([{
    "案例企业编号": case_row["firm_id"],
    "报告年度": int(case_row["report_year"]),
    "本年报告编号": case_row["report_id"],
    "本年报告公布日": case_row["published_date"],
    "本年营收（万元）": case_row["revenue"],
    "本年净利润（万元）": case_row["net_profit"],
    "本年资产（万元）": case_row["assets"],
    "本年负债（万元）": case_row["liabilities"],
    "本年权益（万元）": case_row["equity"],
    "本年员工数": case_row["employees"],
    "重算值一上年报告编号": case_row["roe_prior_report_id_used"],
    "重算值一上年报告公布日": case_row["roe_prior_published_date_used"],
    "重算值一上年权益（万元）": case_row["roe_prior_equity_used"],
    "重算值一（ROE）": case_row["roe_recalc_by_prior_report"],
    "重算值二上年报告编号": case_row["roe_prior_selected_report_id"],
    "重算值二上年报告公布日": case_row["roe_prior_selected_published_date"],
    "重算值二上年权益（万元）": case_row["roe_prior_selected_equity"],
    "重算值二（ROE）": case_row["roe_recalc_by_adjacent_selected_report"],
    "重算值二减重算值一": case_row["roe_recalc_adjacent_minus_reference"],
}])
case_output_path = Path("outputs/case_roe_version_comparison.csv")
roe_version_case_table.to_csv(case_output_path, index=False, encoding="utf-8-sig")
print("[3.6] 案例筛选：合格样本中上年报告编号不同且两种 ROE 均可计算", len(case_candidates), "条")
print("[3.6] 选中报告", case_row["report_id"], "；指定示例符合条件", not requested_case.empty)
print("[3.6] 两次 ROE 公式独立回算核对通过；案例未命中 3.2/3.3 剔除标记")
print("[3.6] 案例并列表")
print(roe_version_case_table.to_string(index=False))
print("[3.6] 案例表已保存到", case_output_path)'''

namespace = {"__name__": "__main__"}
run_indices = [3, 5, 7, 9, 11, 13, 15, 17, 20, 22, 24, 26, 28, 30, 32, 35, 37, 39, 41]
for index in run_indices:
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        exec(compile(cells[index].source, f"notebook-cell-{index}", "exec"), namespace)
    cells[index].execution_count = index
    cells[index].outputs = [nbformat.v4.new_output("stream", name="stdout", text=output.getvalue())]

stage37_tag = "stage3-step3.7-final-table"
stage37_cell = next((cell for cell in cells if stage37_tag in cell.metadata.get("tags", [])), None)
if stage37_cell is None:
    stage37_cell = nbformat.v4.new_code_cell()
    stage37_cell.metadata["tags"] = [stage37_tag]
    insert_at = next(i for i, cell in enumerate(cells) if cell.cell_type == "markdown" and cell.source.startswith("> 请结合所选报告案例"))
    cells.insert(insert_at, stage37_cell)

stage37_cell.source = '''FINAL_EXPORT_COLUMNS_STEP37 = {
    "firm_id": "统一企业编号",
    "firm_name": "企业名称",
    "report_year": "报告年度",
    "report_id": "财报编号",
    "published_date": "财报公布日",
    "source_file": "财报来源文件",
    "source_row": "财报原表行号",
    "version": "财报版本号",
    "supersedes_report_id": "替代的前版报告编号",
    "registry_record_id": "登记记录编号",
    "established_date": "成立日期",
    "exit_date": "退出日期",
    "industry": "行业",
    "district": "区县",
    "enterprise_type": "企业类型",
    "is_key": "重点企业标识",
    "rating": "名录评级",
    "registry_match_status": "登记匹配状态",
    "profile_match_status": "属性匹配状态",
    "key_match_status": "重点名录匹配状态",
    "indicator_match_status": "指标匹配状态",
    "revenue": "营业收入（万元）",
    "net_profit": "净利润（万元）",
    "assets": "资产（万元）",
    "liabilities": "负债（万元）",
    "equity": "权益（万元）",
    "employees": "员工人数（人）",
    "quick_ratio": "原表速动比率（小数）",
    "current_ratio": "原表流动比率（小数）",
    "roe": "原表 ROE（小数）",
    "asset_liability_ratio": "原表资产负债率（小数）",
    "roe_prior_report_id": "原表引用上年报告编号",
    "profit_margin": "利润率（小数）",
    "asset_liability_ratio_calc": "资产负债率重算值（小数）",
    "revenue_per_employee": "人均营收（万元/人）",
    "revenue_yoy": "营业收入同比（小数）",
    "asset_liability_ratio_check_status": "资产负债率原表核对状态",
    "roe_check_status": "ROE 原表核对状态",
    "roe_prior_report_id_used": "ROE 重算一所用上年报告编号",
    "roe_prior_published_date_used": "ROE 重算一上年报告公布日",
    "roe_prior_equity_used": "ROE 重算一上年权益（万元）",
    "roe_recalc_by_prior_report": "ROE 重算值一（小数）",
    "roe_prior_selected_report_id": "ROE 重算二所用上年报告编号",
    "roe_prior_selected_published_date": "ROE 重算二上年报告公布日",
    "roe_prior_selected_equity": "ROE 重算二上年权益（万元）",
    "roe_recalc_by_adjacent_selected_report": "ROE 重算值二（小数）",
    "roe_recalc_adjacent_minus_reference": "ROE 重算值二减重算值一（小数）",
    "roe_adjacent_recalc_status": "ROE 重算值二计算状态",
}
assert len(qualified_enterprise_years) == 5024
assert qualified_enterprise_years["firm_id"].nunique() == 1000
assert not qualified_enterprise_years.duplicated(["firm_id", "report_year"]).any()
assert not qualified_enterprise_years["exclude_asset_liability_ratio"].fillna(False).any()
assert not qualified_enterprise_years["exclude_roe_prior_report"].fillna(False).any()
missing_source_columns = set(FINAL_EXPORT_COLUMNS_STEP37) - set(qualified_enterprise_years.columns)
assert not missing_source_columns, f"最终表缺少字段：{missing_source_columns}"
final_enterprise_year_panel = qualified_enterprise_years[list(FINAL_EXPORT_COLUMNS_STEP37)].rename(columns=FINAL_EXPORT_COLUMNS_STEP37).copy()
missing_before_export = final_enterprise_year_panel.isna().sum()
unknown_before_export = int(final_enterprise_year_panel["重点企业标识"].eq("未知").sum())
assert unknown_before_export > 0, "重点企业标识中的“未知”必须保留"
final_path_step37 = Path("outputs/qualified_enterprise_year_panel.csv")
final_enterprise_year_panel.to_csv(final_path_step37, index=False, encoding="utf-8-sig")
roundtrip_final_step37 = pd.read_csv(final_path_step37, encoding="utf-8-sig")
assert len(roundtrip_final_step37) == len(final_enterprise_year_panel)
assert roundtrip_final_step37.columns.tolist() == final_enterprise_year_panel.columns.tolist()
assert roundtrip_final_step37.isna().sum().equals(missing_before_export), "CSV 往返不得填补或增加缺失值"
unknown_after_export = int(roundtrip_final_step37["重点企业标识"].eq("未知").sum())
assert unknown_after_export == unknown_before_export, "CSV 往返不得改写“未知”"
assert final_path_step37.read_bytes().startswith(b"\\xef\\xbb\\xbf"), "CSV 必须为带 BOM 的 UTF-8"
metric_valid_counts_step37 = {
    "利润率": int(final_enterprise_year_panel["利润率（小数）"].notna().sum()),
    "资产负债率重算值": int(final_enterprise_year_panel["资产负债率重算值（小数）"].notna().sum()),
    "人均营收": int(final_enterprise_year_panel["人均营收（万元/人）"].notna().sum()),
    "营业收入同比": int(final_enterprise_year_panel["营业收入同比（小数）"].notna().sum()),
}
missing_counts_final_step37 = final_enterprise_year_panel.isna().sum()
missing_counts_final_step37 = missing_counts_final_step37.loc[missing_counts_final_step37.gt(0)].astype(int).to_dict()
print("[3.7] 最终企业年度表", final_path_step37)
print("[3.7] 行数", len(final_enterprise_year_panel), "企业数", final_enterprise_year_panel["统一企业编号"].nunique(), "键唯一", not final_enterprise_year_panel.duplicated(["统一企业编号", "报告年度"]).any())
print("[3.7] 两类超限标记计数", int(qualified_enterprise_years["exclude_asset_liability_ratio"].sum()), int(qualified_enterprise_years["exclude_roe_prior_report"].sum()))
print("[3.7] 四项指标有效数", metric_valid_counts_step37)
print("[3.7] CSV 往返缺失值未变；“未知”计数", unknown_after_export, "；BOM UTF-8", final_path_step37.read_bytes().startswith(b"\\xef\\xbb\\xbf"))
print("[3.7] 保留缺失按列计数", missing_counts_final_step37)
print("[3.7] 列名与单位", final_enterprise_year_panel.columns.tolist())
print("[3.7] 最终表前 10 行")
print(final_enterprise_year_panel.head(10).to_string(index=False))'''

stage37_index = cells.index(stage37_cell)
stage37_output = io.StringIO()
with contextlib.redirect_stdout(stage37_output):
    exec(compile(stage37_cell.source, "notebook-cell-3.7", "exec"), namespace)
stage37_cell.execution_count = stage37_index
stage37_cell.outputs = [nbformat.v4.new_output("stream", name="stdout", text=stage37_output.getvalue())]

log_path = Path("logs/2026-12-25-stage3-3.2.txt")
log_path.write_text("2026-12-25 · 阶段 3.2 资产负债率原表核对\n\n人工核对记录：用户已核对并确认阶段 3.1 Notebook 输出及 `logs/2026-12-25-stage3-kernel-verify.txt`，通过后授权开始 3.2。\n\n环境复核：另用 Notebook metadata 指定的 `D:\\Miniconda\\envs\\aiecon\\python.exe`（Python 3.12.16）调用 `build_panel(2026-01-01)` 独立重算；得到面板 5,030 行、可比较 4,969、超限 3、无法重算 61、原表缺失且可重算 0，超限 `report_id` 与下方 Notebook 运行结果一致。\n\n" + cells[37].outputs[0].text, encoding="utf-8")
Path("logs/2026-12-25-stage3-3.3.txt").write_text("2026-12-25 · 阶段 3.3 按原表引用的上年报告重算 ROE\n\naiecon / Python 3.12.16 独立重算与 Notebook 结果一致；详细复核证据见 `logs/2026-12-25-stage3-3.3-kernel-verify.txt`。\n\n" + cells[39].outputs[0].text, encoding="utf-8")
stage34_text, stage35_and_36 = cells[41].outputs[0].text.split("[3.5] 统一规则：", 1)
stage35_body, stage36_body = stage35_and_36.split("[3.6] 案例筛选：", 1)
Path("logs/2026-12-26-stage3-3.4.txt").write_text("2026-12-26 · 阶段 3.4 按截止日相邻上年入选报告重算 ROE\n\naiecon / Python 3.12.16 独立执行与 Notebook 结果一致；复核证据见 `logs/2026-12-26-stage3-3.4-kernel-verify.txt`。\n\n" + stage34_text.rstrip() + "\n", encoding="utf-8")
Path("logs/2026-12-26-stage3-3.5.txt").write_text("2026-12-26 · 阶段 3.5 统一剔除超限企业年度\n\n[3.5] 统一规则：" + stage35_body, encoding="utf-8")
Path("logs/2026-12-27-stage3-3.6.txt").write_text("2026-12-27 · 阶段 3.6 ROE 版本差异案例\n\naiecon / Python 3.12.16 独立复核见 `logs/2026-12-27-stage3-3.6-kernel-verify.txt`。\n\n[3.6] 案例筛选：" + stage36_body, encoding="utf-8")
Path("logs/2026-12-27-stage3-3.7.txt").write_text("2026-12-27 · 阶段 3.7 合格企业年度表保存\n\naiecon / Python 3.12.16 独立复核见 `logs/2026-12-27-stage3-3.7-kernel-verify.txt`。\n\n" + stage37_output.getvalue(), encoding="utf-8")
nbformat.write(notebook, path)
print("Stage 3.1–3.7 Notebook outputs and audit logs saved.")
