"""Run and save Notebook output for question 5, step 1."""
from __future__ import annotations

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import json
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.build_panel import PanelBuildSession, build_panel

NOTEBOOK = ROOT / "第一题-企业经营分析.ipynb"
FINAL_TABLE = ROOT / "outputs" / "qualified_enterprise_year_panel.csv"
LOG = ROOT / "logs" / "2026-12-27-stage4-4.1.txt"
CUTOFF = "2026-01-01"

CELL_SOURCE = '''from scripts.clean_stage1 import raw_read, norm_text

coverage_registry = panel_builder.registry_active.copy()
raw_registry_for_exit = raw_read("registry")
raw_exit_blank_by_id = (
    raw_registry_for_exit.assign(_exit_text=raw_registry_for_exit["exit_date"].map(norm_text))
    .set_index("registry_record_id")["_exit_text"].isna()
)
coverage_registry["exit_was_blank"] = coverage_registry["registry_record_id"].map(raw_exit_blank_by_id)
assert coverage_registry["exit_was_blank"].notna().all(), "有效登记记录必须能回溯原始退出日期空值状态"
assert coverage_registry["firm_id"].notna().all() and coverage_registry["firm_id"].is_unique

unknown_establishment = coverage_registry["established_date"].isna()
unconfirmed_nonblank_exit = (~coverage_registry["exit_was_blank"].astype(bool)) & coverage_registry["exit_date"].isna()
uncertain_status = unknown_establishment | unconfirmed_nonblank_exit

if {"firm_id", "report_year"}.issubset(qualified_enterprise_years.columns):
    qualified_pairs = set(zip(
        qualified_enterprise_years["firm_id"].astype(str),
        pd.to_numeric(qualified_enterprise_years["report_year"], errors="raise").astype(int),
    ))
else:
    qualified_pairs = set(zip(
        qualified_enterprise_years["统一企业编号"].astype(str),
        pd.to_numeric(qualified_enterprise_years["报告年度"], errors="raise").astype(int),
    ))

visible_financial = panel_builder.matched["financial"]
visible_financial = visible_financial.loc[visible_financial["firm_match_status"].eq("unique_match")]
visible_pairs = set(zip(
    visible_financial["firm_id"].astype(str),
    pd.to_numeric(visible_financial["report_year"], errors="raise").astype(int),
))
assert qualified_pairs.issubset(visible_pairs), "合格报告必须属于唯一匹配的可见财报集合"

coverage_rows = []
for coverage_year in range(2019, 2025):
    year_start = pd.Timestamp(f"{coverage_year}-01-01")
    year_end = pd.Timestamp(f"{coverage_year}-12-31")
    established_by_year_end = coverage_registry["established_date"].notna() & coverage_registry["established_date"].le(year_end)
    exit_status_confirmed = coverage_registry["exit_was_blank"].astype(bool) | (
        coverage_registry["exit_date"].notna() & coverage_registry["exit_date"].ge(year_start)
    )
    active_rows = coverage_registry.loc[established_by_year_end & exit_status_confirmed]
    active_firms = set(active_rows["firm_id"].astype(str))
    uncertain_est_firms = set(coverage_registry.loc[unknown_establishment, "firm_id"].astype(str))
    uncertain_exit_firms = set(coverage_registry.loc[unconfirmed_nonblank_exit, "firm_id"].astype(str))
    uncertain_firms = uncertain_est_firms | uncertain_exit_firms

    qualified_active = active_firms & {firm for firm, report_year in qualified_pairs if report_year == coverage_year}
    visible_active = active_firms & {firm for firm, report_year in visible_pairs if report_year == coverage_year}
    visible_not_qualified = visible_active - qualified_active
    no_visible_report = active_firms - visible_active
    assert not (qualified_active & visible_not_qualified)
    assert not (qualified_active & no_visible_report)
    assert not (visible_not_qualified & no_visible_report)
    class_sum = len(qualified_active) + len(visible_not_qualified) + len(no_visible_report)
    assert class_sum == len(active_firms), f"{coverage_year} 三类合计与存续总数不等"
    coverage_rows.append({
        "年度": coverage_year,
        "可确认存续企业总数": len(active_firms),
        "成立日期未知": len(uncertain_est_firms),
        "退出日非空但无法确认": len(uncertain_exit_firms),
        "存续状态不确定企业（去重）": len(uncertain_firms),
        "有合格入选报告": len(qualified_active),
        "有可见财报但未入选": len(visible_not_qualified),
        "未发现当年可见财报": len(no_visible_report),
        "三类合计": class_sum,
        "核对": "通过",
    })

coverage_summary_41 = pd.DataFrame(coverage_rows)
print("有效登记企业母集：", len(coverage_registry))
print("其中成立日期未知：", int(unknown_establishment.sum()))
print("其中退出日原本非空但无法解析：", int(unconfirmed_nonblank_exit.sum()))
print("财报集合：截止日前可见、跨批失衡同号副本已剔除且唯一匹配 firm_id 的报告键")
print("合格报告集合：阶段 3.7 合格企业年度表中的 firm_id + report_year")
print("\\n2019—2024 年存续企业报告覆盖统计：")
print(coverage_summary_41.to_string(index=False))
print("\\n逐年三类之和等于可确认存续企业总数：全部通过")
'''


def run() -> None:
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    cell = notebook["cells"][45]
    if cell["cell_type"] != "code":
        raise AssertionError("Notebook cell 45 is not the Q5 step 1 code cell")
    cell["source"] = CELL_SOURCE.splitlines(keepends=True)

    setup_capture = StringIO()
    session = PanelBuildSession(CUTOFF)
    with redirect_stdout(setup_capture):
        build_panel(CUTOFF, session=session)

    # The saved final table is the stage 3.7 qualified sample. The Notebook cell
    # also accepts the in-memory qualified_enterprise_years from a full run.
    qualified = pd.read_csv(FINAL_TABLE, encoding="utf-8-sig")
    namespace = {
        "pd": pd,
        "panel_builder": session,
        "qualified_enterprise_years": qualified,
        "__name__": "__main__",
    }
    output = StringIO()
    with redirect_stdout(output):
        exec("".join(cell["source"]), namespace)
    result = output.getvalue()
    if not result.strip():
        raise AssertionError("Q5 step 1 produced no output")

    # Save the exact code output as a visible Notebook stream output.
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
        "阶段 4.1｜第 5 小题第一步：存续企业报告覆盖统计\n"
        f"日期：2026-12-27；Notebook 内核复核环境：{sys.executable}\n"
        "口径：基准截止日 2026-01-01 前可见、唯一匹配 firm_id 且保留为有效登记记录的企业；"
        "逐年按成立日期与退出日期判断可确认存续状态。财报集合为截止日前可见、跨批失衡同号副本已剔除、"
        "且唯一匹配 firm_id 的财报。合格报告键来自阶段 3.7 最终表。\n"
        "中间覆盖表仅在内存计算并展示于 Notebook；没有写入 outputs/。\n\n"
        "[复核输出]\n" + result + "\n"
        "[独立核验]\n"
        "Notebook cell 45 代码由本脚本在当前 Python 环境执行；逐年断言三类互斥且计数和等于可确认存续企业数。\n"
        f"登记母集、财报集合和最终表读取证据：{len(session.registry_active)} 条有效登记记录、"
        f"{len(session.matched['financial'])} 条跨批副本处理后的财报记录、最终表 {len(qualified)} 行。\n"
        "原表 data/ 只读；本步未写入 outputs/。\n"
    )
    LOG.write_text(log_text, encoding="utf-8")
    print(result, end="")
    print(f"Notebook 已保存：{NOTEBOOK.name}")
    print(f"运行日志已保存：{LOG.relative_to(ROOT)}")


if __name__ == "__main__":
    run()
