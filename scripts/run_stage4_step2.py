"""Run and save Notebook output for question 5, step 2."""
from __future__ import annotations

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import json
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

NOTEBOOK = ROOT / "第一题-企业经营分析.ipynb"
FINAL_TABLE = ROOT / "outputs" / "qualified_enterprise_year_panel.csv"
LOG = ROOT / "logs" / "2026-12-27-stage4-4.2.txt"

CELL_SOURCE = r'''# 兼容第 3.7 步内存表和已保存的中文最终表列名。
coverage_missing_source = qualified_enterprise_years.copy()
coverage_missing_rename = {
    "统一企业编号": "firm_id", "企业名称": "firm_name", "报告年度": "report_year",
    "行业": "industry", "成立日期": "established_date", "退出日期": "exit_date",
    "营业收入（万元）": "revenue", "净利润（万元）": "net_profit",
    "资产（万元）": "assets", "负债（万元）": "liabilities", "权益（万元）": "equity",
    "员工人数（人）": "employees", "区县": "district", "企业类型": "enterprise_type",
    "原表速动比率（小数）": "quick_ratio", "原表流动比率（小数）": "current_ratio",
    "原表 ROE（小数）": "roe", "原表资产负债率（小数）": "asset_liability_ratio",
    "登记匹配状态": "registry_match_status", "属性匹配状态": "profile_match_status",
    "重点名录匹配状态": "key_match_status", "指标匹配状态": "indicator_match_status",
    "重点企业标识": "is_key",
}
coverage_missing_source = coverage_missing_source.rename(columns={
    old: new for old, new in coverage_missing_rename.items() if old in coverage_missing_source.columns
})

coverage_required_columns = [
    "report_year", "industry", "registry_match_status", "profile_match_status",
    "key_match_status", "indicator_match_status", "firm_name", "established_date",
    "exit_date", "revenue", "net_profit", "assets", "liabilities", "equity",
    "employees", "district", "enterprise_type", "quick_ratio", "current_ratio",
    "roe", "asset_liability_ratio", "is_key",
]
coverage_missing_absent = sorted(set(coverage_required_columns) - set(coverage_missing_source.columns))
assert not coverage_missing_absent, f"合格企业年度表缺少统计字段：{coverage_missing_absent}"
coverage_missing_source["report_year"] = pd.to_numeric(coverage_missing_source["report_year"], errors="raise").astype(int)
coverage_missing_source["industry_group"] = (
    coverage_missing_source["industry"].astype("string").str.strip().replace("", pd.NA).fillna("未知")
)

coverage_status_columns = {
    "登记未匹配": "registry_match_status",
    "年末属性未匹配": "profile_match_status",
    "重点名录未匹配": "key_match_status",
    "原表指标未匹配": "indicator_match_status",
}
coverage_status_values = {"matched", "no_valid_record", "multiple_valid_records"}
for status_column in coverage_status_columns.values():
    assert coverage_missing_source[status_column].notna().all(), f"{status_column} 匹配状态存在空值"
    assert set(coverage_missing_source[status_column].astype(str)).issubset(coverage_status_values)

coverage_field_columns = {
    "企业名称空值": "firm_name",
    "成立日期空值": "established_date",
    "退出日期空值": "exit_date",
    "营业收入空值": "revenue",
    "净利润空值": "net_profit",
    "资产空值": "assets",
    "负债空值": "liabilities",
    "权益空值": "equity",
    "员工人数空值": "employees",
    "区县空值": "district",
    "企业类型空值": "enterprise_type",
    "原表速动比率空值": "quick_ratio",
    "原表流动比率空值": "current_ratio",
    "原表 ROE 空值": "roe",
    "原表资产负债率空值": "asset_liability_ratio",
}
coverage_missing_rows = []
for (year, industry), group in coverage_missing_source.groupby(
    ["report_year", "industry_group"], dropna=False, sort=True
):
    row = {"年度": int(year), "行业": str(industry), "样本数": int(len(group))}
    row.update({label: int(group[column].ne("matched").sum()) for label, column in coverage_status_columns.items()})
    row.update({label: int(group[column].isna().sum()) for label, column in coverage_field_columns.items()})
    row["重点身份未知"] = int(group["is_key"].eq("未知").sum())
    coverage_missing_rows.append(row)

coverage_missing_summary_42 = pd.DataFrame(coverage_missing_rows)
coverage_missing_count_columns = [
    "样本数", *coverage_status_columns.keys(), *coverage_field_columns.keys(), "重点身份未知"
]
assert set(coverage_missing_summary_42["年度"]) == set(range(2019, 2025))
assert coverage_missing_summary_42["行业"].eq("未知").any()
print("样本：阶段 3.7 合格企业年度表，按报告年度 × 行业分组；行业空值单列为‘未知’。")
print("未匹配定义：对应匹配状态不等于 matched；no_valid_record 与 multiple_valid_records 均计入未匹配到唯一有效记录。")
print("字段空值直接按对应字段 isna() 统计；重点身份未知只计 is_key == ‘未知’。")
print("\n完整统计表（六年 × 行业）：")
print(coverage_missing_summary_42.to_string(index=False, max_rows=None, max_cols=None))
print("\n四表匹配状态总计（另列多条有效记录）：")
for label, status_column in coverage_status_columns.items():
    print(label, coverage_missing_source[status_column].value_counts(dropna=False).to_dict())
print("\n‘退出日期’原本为空表示登记资料中没有记录退出/注销日期；按题目口径视为未记录退出，不等同于数值 0。它与非空但无法解析的日期不同，后者不能确认存续状态。")
'''


def run() -> None:
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    cell = notebook["cells"][47]
    if cell["cell_type"] != "code":
        raise AssertionError("Notebook cell 47 is not the Q5 step 2 code cell")
    cell["source"] = CELL_SOURCE.splitlines(keepends=True)

    qualified = pd.read_csv(FINAL_TABLE, encoding="utf-8-sig")
    captured = StringIO()
    with redirect_stdout(captured):
        exec("".join(cell["source"]), {
            "pd": pd,
            "qualified_enterprise_years": qualified,
            "__name__": "__main__",
        })
    result = captured.getvalue()
    if not result.strip():
        raise AssertionError("Q5 step 2 produced no output")
    cell["outputs"] = [{
        "output_type": "stream",
        "name": "stdout",
        "text": result.splitlines(keepends=True),
    }]
    prior_counts = [
        existing.get("execution_count") or 0
        for existing in notebook["cells"]
        if existing.get("cell_type") == "code"
    ]
    cell["execution_count"] = max(prior_counts, default=0) + 1
    NOTEBOOK.write_text(json.dumps(notebook, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    log_text = (
        "阶段 4.2｜第 5 小题第二步：信息匹配与字段缺失统计\n"
        f"日期：2026-12-27；解释器：{sys.executable}\n"
        "样本：outputs/qualified_enterprise_year_panel.csv（阶段 3.7 最终表）；不对原始 data/ 写入。\n"
        "分组：报告年度 × 行业；空行业显示为‘未知’。未匹配按四个最终匹配状态不等于 matched 统计，"
        "字段空值独立按对应字段 isna() 统计，重点身份未知按‘未知’文本值统计。\n"
        "下列完整统计仅保存在 Notebook 输出及本日志中；没有写入 outputs/ 中间表。\n\n"
        "[Notebook 实际输出]\n" + result
    )
    LOG.write_text(log_text, encoding="utf-8")
    print(result, end="")
    print(f"Notebook 已保存：{NOTEBOOK.name}")
    print(f"运行日志已保存：{LOG.relative_to(ROOT)}")


if __name__ == "__main__":
    run()
