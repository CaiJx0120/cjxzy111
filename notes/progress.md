# 进度记录 · 第一题（企业经营分析）

> 本文件记录当前进度，便于中断后接续。更新时间：2026-12-24。

## 已完成

1. 通读第一题 Notebook（八个小题）、两份模板与 README，完成题目拆解分析。
2. 制定执行计划 `notes/plan.md`（阶段 0—6 + 附录容差备忘）。
3. 搭建目录骨架：`outputs/`、`logs/`、`scripts/`（含 `.gitkeep`）。
4. 新建 `.gitignore`（排除 `data/` 及各类缓存）。
5. 起草 `CODEBUDDY.md`（保留模板三部分 + 十三项）与 `notes/task-brief.md`（五栏，第 2 小题）。
6. `git init` + 首次提交 `ecbdc8e`（12 个文件，已核对不含 `data/` 七张原表）并推送到 https://github.com/CaiJx0120/cjxzy111 ，分支 main，此后本地与远程同步。
7. 检查点 0.8 完成：Codex 阅读 `CODEBUDDY.md` 与 `notes/plan.md` 后复述，本人核对并纠正一处 `outputs/` 措辞；两轮对话与核对结论记录于 `logs/2026-12-23-0.8-AI复述.md`。
8. 阶段 1（第 2 小题七表清洗）已完成：按四步流程逐表处理，清洗代码在 `scripts/clean_stage1.py`，Notebook 第 2 小题保留实际输出，逐表诊断与异常记录在 `logs/2026-12-23-stage1-cleaning.txt`。异常计数为：企业登记公布日早于成立日 3；属性历史全空行 1、重复表头 1、完整重复 3；财报批 1/批 2 各剔除完整重复 3 条、恒等式超限 6 条；批 2 另有全空行 1、重复表头 1；代码对照表关键字段缺失和复合键重复均 0；重点名录全空行 1、重复表头 1；指标表 `total_asset_turnover` 全空，ROE 上年报告引用无目标 4、自引用 3。清洗后行数依次为 1,085、1,038、3,316、3,658、1,037、4,667、5,216。两批最高营收记录均换算为 595,413.0 万元，原始值、单位及行号见日志。
9. 本阶段验证：Notebook 阶段 1 单元格按序运行并保存输出，Notebook 无错误输出；`git diff --check` 通过；`outputs/` 仅有 `.gitkeep`，原始 `data/` 未修改且未暂存。
10. 环境复核：Python 3.14.7、pandas 3.1.2、openpyxl 3.1.5、matplotlib 3.11.2。
11. 阶段 1 已提交并推送：`d8bfec7`（2026-12-23，`完成第2小题七表清洗`），分支 `main`；提交内容不含 `data/` 原表。
12. 阶段 2（第 3 小题拼接企业年度面板）已完成：可复用函数 `build_panel(cutoff)` 位于 `scripts/build_panel.py`；Notebook 第 3 小题 2.1—2.9 已顺序运行，实际结果见 Notebook 和 `logs/2026-12-24-stage2-panel.txt`。基准截止日 `2026-01-01` 下，财报拼接 6,962 行、跨批超限副本拦截 8 行；最终入选报告/企业年度 5,030 行、1,000 家企业。`firm_id`+`report_year` 唯一，连接前后行数和五项基础财务字段不变。四表未匹配数（登记/属性/重点名录/指标）为 11/58/455/0；同号冲突 80 个来源行涉及 38 个企业年度，另有 4 个并列/断链及 1 个冲突前档，合计暂缓 43 个企业年度。
13. 阶段 2 尚未提交；本次新增/修改的 Notebook、`scripts/build_panel.py`、`scripts/clean_stage1.py`、`scripts/run_stage2_notebook.py` 和阶段日志待提交。`outputs/` 仍仅有 `.gitkeep`，`data/` 未修改。Git 显示 upstream `origin/main` 为 gone；沙箱内 `git ls-remote` 曾因网络连接失败，提交后需在允许网络的情况下重设/核验上游并推送。

## 下一步

1. 核对并提交阶段 2 的 Notebook、代码、日志和记录，确认提交不含 `data/`。
2. 核验 GitHub `main` 远程上游并推送阶段 2 提交；目前本地 `origin/main` 跟踪引用显示为 `gone`。
3. 进入阶段 3，计算四项经营指标并核对资产负债率及两种 ROE。

## 关键约定备忘

- 仓库：https://github.com/CaiJx0120/cjxzy111 （Public）；本地在 `D:\OneDrive\Desktop\期末作业第一题`。
- 日常提交：`git add .` → `git commit -m "说明"` → `git push`；`git status` 先确认没有 `data/`；若 push 报 `Connection was reset`，直接重敲同一命令重试（凭据已存，无需再输令牌）。
- 三处容差：会计恒等式绝对差 > 0.03 万元剔除该财报；同号副本换算万元后绝对差 ≤ 1e-8 视为等价；资产负债率/ROE 重算 vs 原表 > 1e-8 剔除对应企业年度。
- 第 3、4 小题写成 `build_panel(cutoff)` 参数化函数，第 7 小题复用三遍（2026-01-01 / 2023-07-01 / 2024-07-01）。
- 提交邮箱 liuxb53@mail.sysu.edu.cn；两题各独立 GitHub 仓库，各附 `提交记录.md`（仓库链接 + 完整 commit 列表：哈希/日期/说明）。
- 七张原表仅本地 `data/`，不进仓库、不进提交包。
