from pathlib import Path
import contextlib
import io
import json
import nbformat

path = Path("第一题-企业经营分析.ipynb")
notebook = nbformat.read(path, as_version=4)
cells = notebook.cells
calls = {
    5: "registry_clean = clean_one('registry')",
    7: "profile_clean = clean_one('profile')",
    9: "financial_1_clean = clean_one('financial_1')\nhighest_revenue(financial_1_clean, '批1')",
    11: "financial_2_clean = clean_one('financial_2')\nhighest_revenue(financial_2_clean, '批2')",
    13: "crosswalk_clean = clean_one('crosswalk')",
    15: "key_history_clean = clean_one('key_history')",
    17: "indicators_clean = clean_one('indicators')",
}
cells[5].source = "from pathlib import Path\nexec((Path('scripts') / 'clean_stage1.py').read_text(encoding='utf-8'), globals())\n" + calls[5]
for index, source in calls.items():
    if index != 5:
        cells[index].source = source
answer = cells[18]
answer.source += "\n\n**本题作答。** 本次按四步流程处理七表：原始内容按文件格式读入并保留来源文件名及行号；统一文本、空值标记并删除导出附列、无名序号列、重复表头及全空行；依据字段规则转换 ID、年份、日期、金额、员工数和比例；最后核查完整重复、业务键与修订引用。金额统一为万元，指标依据 `ratio_unit` 转换，Excel 日期按 `1899-12-30` 原点解释；公布日早于成立日记缺失，无法判定日月顺序的日期记缺失。会计恒等式绝对差超过 0.03 万元的财报按规则剔除；其余业务记录保留，不在本题按公布日或有效期筛选。异常原因、计数和代表记录见各表输出及 `logs/2026-12-23-stage1-cleaning.txt`。\n\n仍影响后续的缺失包括无法解析或含糊的公布/参照日期、空的登记日期或 `valid_to`、缺少指标值/上年报告引用，以及待后续按有效期才能确定的代码或属性匹配。可修正示例：`来源_roe_prior_report_id` 列名前缀、BOM/零宽字符和全角内容可按文本规范化规则清理，恢复标准字段名与值。只能记缺失示例：`03/04/2023` 无法确认是 3 月 4 日还是 4 月 3 日，原表没有额外信息佐证时不猜测日期。"
nbformat.write(notebook, path)

# Execute only the stage 1 code cells in notebook order in one shared Python namespace.
namespace = {"__name__": "__main__"}
for index in [3, 5, 7, 9, 11, 13, 15, 17]:
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        exec(compile(cells[index].source, f"notebook-cell-{index}", "exec"), namespace)
    cells[index].execution_count = index
    cells[index].outputs = [nbformat.v4.new_output("stream", name="stdout", text=output.getvalue())]
nbformat.write(notebook, path)

with Path("logs/2026-12-23-stage1-cleaning.txt").open("w", encoding="utf-8") as log:
    for index in [5, 7, 9, 11, 13, 15, 17]:
        for output in cells[index].outputs:
            if output.output_type == "stream": log.write(output.text)
            elif output.output_type == "error": log.write("\n".join(output.traceback) + "\n")
print("Notebook stage 1 cells executed and outputs saved.")
