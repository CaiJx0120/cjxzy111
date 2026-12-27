"""Independent aiecon recheck of the Q5 step 2 Notebook table."""
from __future__ import annotations

from pathlib import Path
import json
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = ROOT / "第一题-企业经营分析.ipynb"
FINAL_TABLE = ROOT / "outputs" / "qualified_enterprise_year_panel.csv"
LOG = ROOT / "logs" / "2026-12-27-stage4-4.2.txt"

STATUS = {
    "登记未匹配": "登记匹配状态",
    "年末属性未匹配": "属性匹配状态",
    "重点名录未匹配": "重点名录匹配状态",
    "原表指标未匹配": "指标匹配状态",
}
MISSING = {
    "企业名称空值": "企业名称",
    "成立日期空值": "成立日期",
    "退出日期空值": "退出日期",
    "营业收入空值": "营业收入（万元）",
    "净利润空值": "净利润（万元）",
    "资产空值": "资产（万元）",
    "负债空值": "负债（万元）",
    "权益空值": "权益（万元）",
    "员工人数空值": "员工人数（人）",
    "区县空值": "区县",
    "企业类型空值": "企业类型",
    "原表速动比率空值": "原表速动比率（小数）",
    "原表流动比率空值": "原表流动比率（小数）",
    "原表 ROE 空值": "原表 ROE（小数）",
    "原表资产负债率空值": "原表资产负债率（小数）",
}


def main() -> None:
    df = pd.read_csv(FINAL_TABLE, encoding="utf-8-sig")
    df["报告年度"] = pd.to_numeric(df["报告年度"], errors="raise").astype(int)
    industry = df["行业"].astype("string").str.strip().replace("", pd.NA).fillna("未知")
    df["_行业组"] = industry
    expected = {}
    for (year, sector), group in df.groupby(["报告年度", "_行业组"], sort=True, dropna=False):
        counts = [len(group)]
        counts += [int(group[column].ne("matched").sum()) for column in STATUS.values()]
        counts += [int(group[column].isna().sum()) for column in MISSING.values()]
        counts += [int(group["重点企业标识"].eq("未知").sum())]
        expected[(int(year), str(sector))] = tuple(counts)

    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    text = "".join(notebook["cells"][47]["outputs"][0]["text"])
    assert "完整统计表（六年 × 行业）：" in text
    body = text.split("完整统计表（六年 × 行业）：\n", 1)[1].split("\n\n四表匹配状态总计", 1)[0]
    lines = body.splitlines()
    table_rows = {}
    for line in lines[1:]:  # skip the displayed column header
        tokens = line.split()
        if not tokens:
            continue
        year, sector = int(tokens[0]), tokens[1]
        values = tuple(int(value) for value in tokens[2:])
        assert len(values) == 21, f"输出行字段数不正确：{line}"
        table_rows[(year, sector)] = values
    assert table_rows == expected, "Notebook 显示表与独立按 CSV 重算的 30 个年度×行业组不一致"
    assert set(year for year, _ in expected) == set(range(2019, 2025))
    assert len(expected) == 30
    assert sum(values[0] for values in expected.values()) == 5024
    assert sum(values[-1] for values in expected.values()) == 455

    status_totals = {
        label: df[column].value_counts(dropna=False).to_dict()
        for label, column in STATUS.items()
    }
    field_missing_totals = {label: int(df[column].isna().sum()) for label, column in MISSING.items()}
    print("独立复核环境：", sys.executable)
    print("Python：", sys.version.split()[0], "；pandas：", pd.__version__)
    print("最终样本：", len(df), "行；年度×行业组：", len(expected), "组；年份：2019—2024 全覆盖")
    print("行业未知：", int(industry.eq("未知").sum()), "行；重点身份未知：", int(df["重点企业标识"].eq("未知").sum()), "行")
    print("四类匹配状态：", status_totals)
    print("十五项字段空值合计：", field_missing_totals)
    print("Notebook 展示的 30 行 × 21 项计数与独立重算完全一致；0 计数按原值保留。")

    with LOG.open("a", encoding="utf-8") as stream:
        stream.write("\n[独立复核：aiecon 环境直接读取最终表分组重算，并逐格对照 Notebook 输出]\n")
        stream.write(f"解释器：{sys.executable}\nPython：{sys.version.split()[0]}；pandas：{pd.__version__}\n")
        stream.write(f"样本 {len(df)} 行；年度×行业 {len(expected)} 组；行业未知 {int(industry.eq('未知').sum())} 行；重点身份未知 {int(df['重点企业标识'].eq('未知').sum())} 行。\n")
        stream.write(f"四类匹配状态：{status_totals}\n")
        stream.write(f"十五项字段空值总数：{field_missing_totals}\n")
        stream.write("Notebook 展示表 30 行 × 21 项计数与独立重算完全一致；0 计数已保留。\n")


if __name__ == "__main__":
    main()
