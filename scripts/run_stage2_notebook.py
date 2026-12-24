"""Execute Notebook questions 2 and 3 in order and retain their real output."""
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
cells[33].source = "**本题作答。** 本次因同号冲突或版本链不能唯一确定而暂缓 43 个企业年度，最终入选报告 5,030 行；暂缓会减少企业年度分析样本。另有 11 行未匹配登记、58 行未匹配年末属性、455 行未匹配重点名录，指标表未匹配为 0。对这些补充表未匹配的记录，仍保留入选财报，因此企业年度行数不变，但对应字段的有效分析样本减少，重点身份记为“未知”。连接检查确认行数未变、`firm_id`+`report_year` 唯一，五项基础财务字段未变化。具体原因计数见本小题 `[2.4]` 与 `[2.9]` 输出及日志。"

namespace = {"__name__": "__main__"}
run_indices = [3, 5, 7, 9, 11, 13, 15, 17, 20, 22, 24, 26, 28, 30, 32]
for index in run_indices:
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        exec(compile(cells[index].source, f"notebook-cell-{index}", "exec"), namespace)
    cells[index].execution_count = index
    cells[index].outputs = [nbformat.v4.new_output("stream", name="stdout", text=output.getvalue())]

with Path("logs/2026-12-24-stage2-panel.txt").open("w", encoding="utf-8") as log:
    for index in [i for i in run_indices if i >= 20]:
        for out in cells[index].outputs:
            if out.output_type == "stream":
                log.write(f"\n--- notebook cell {index} ---\n")
                log.write(out.text)
nbformat.write(notebook, path)
print("Notebook stage 1 and stage 2 cells executed; outputs saved.")
