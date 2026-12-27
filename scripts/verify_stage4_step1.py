"""Independent aiecon verification of the Q5 step 1 coverage counts."""
from __future__ import annotations

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import clean_stage1
from scripts.build_panel import PanelBuildSession, build_panel


def main() -> None:
    sink = StringIO()
    session = PanelBuildSession("2026-01-01")
    with redirect_stdout(sink):
        build_panel("2026-01-01", session=session)

    registry = session.registry_active.copy()
    assert registry["firm_id"].notna().all() and registry["firm_id"].is_unique
    raw = clean_stage1.raw_read("registry")
    raw_exit_blank = raw.assign(_norm=raw["exit_date"].map(clean_stage1.norm_text)).set_index(
        "registry_record_id"
    )["_norm"].isna()
    registry["exit_blank"] = registry["registry_record_id"].map(raw_exit_blank)
    assert registry["exit_blank"].notna().all()

    final = pd.read_csv(ROOT / "outputs" / "qualified_enterprise_year_panel.csv", encoding="utf-8-sig")
    qualified = set(zip(final["统一企业编号"].astype(str), final["报告年度"].astype(int)))
    visible = session.matched["financial"].query("firm_match_status == 'unique_match'")
    observed = set(zip(visible["firm_id"].astype(str), visible["report_year"].astype(int)))

    expected = [
        (2019, 784, 750, 2, 32),
        (2020, 827, 784, 4, 39),
        (2021, 870, 812, 18, 40),
        (2022, 906, 847, 15, 44),
        (2023, 940, 901, 6, 33),
        (2024, 967, 919, 4, 44),
    ]
    rows = []
    for year, exp_total, exp_qualified, exp_unqualified, exp_none in expected:
        start, end = pd.Timestamp(f"{year}-01-01"), pd.Timestamp(f"{year}-12-31")
        established = registry["established_date"].notna() & registry["established_date"].le(end)
        exit_open = registry["exit_blank"] | (registry["exit_date"].notna() & registry["exit_date"].ge(start))
        active = set(registry.loc[established & exit_open, "firm_id"].astype(str))
        q = active & {firm for firm, report_year in qualified if report_year == year}
        v = active & {firm for firm, report_year in observed if report_year == year}
        categories = (len(q), len(v - q), len(active - v))
        assert (len(active), *categories) == (exp_total, exp_qualified, exp_unqualified, exp_none), year
        assert sum(categories) == len(active)
        rows.append((year, len(active), *categories, "通过"))

    unknown_est = int(registry["established_date"].isna().sum())
    unknown_exit = int((~registry["exit_blank"] & registry["exit_date"].isna()).sum())
    assert unknown_est == 0 and unknown_exit == 0
    print("独立复核环境：", sys.executable)
    print("Python：", sys.version.split()[0], "；pandas：", pd.__version__)
    print("有效登记企业：", len(registry), "；成立日未知：", unknown_est, "；退出日非空无法解析：", unknown_exit)
    print("年份 | 可确认存续 | 有合格报告 | 有报告未入选 | 无当年可见报告 | 求和核对")
    for row in rows:
        print(" | ".join(map(str, row)))
    print("六年计数逐项与 Notebook 输出一致，所有三类合计断言通过。")

    log = ROOT / "logs" / "2026-12-27-stage4-4.1.txt"
    with log.open("a", encoding="utf-8") as stream:
        stream.write("\n[独立复核：aiecon 环境重新构建并直接重算]\n")
        stream.write(f"解释器：{sys.executable}\nPython：{sys.version.split()[0]}；pandas：{pd.__version__}\n")
        stream.write("年份 | 可确认存续 | 有合格报告 | 有报告未入选 | 无当年可见报告 | 求和核对\n")
        for row in rows:
            stream.write(" | ".join(map(str, row)) + "\n")
        stream.write(f"有效登记企业 {len(registry)}；成立日未知 {unknown_est}；退出日非空无法解析 {unknown_exit}。\n")
        stream.write("六年计数逐项与 Notebook 输出一致，所有三类合计断言通过。\n")


if __name__ == "__main__":
    main()
