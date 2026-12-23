# 进度记录 · 第一题（企业经营分析）

> 本文件记录当前进度，便于中断后接续。更新时间：2026-12-23。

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

## 下一步

1. 核对本阶段变更和 Git 暂存内容，确认没有 `data/` 原表或 `outputs/` 中间文件。
2. 本地提交阶段 1 变更，提交说明为 `完成第2小题七表清洗`，随后推送到 `main`。
3. 进入阶段 2，按 `notes/plan.md` 实现 `build_panel(cutoff)`，先用本阶段留在内存的清洗流程重新构建清洗表。

## 关键约定备忘

- 仓库：https://github.com/CaiJx0120/cjxzy111 （Public）；本地在 `D:\OneDrive\Desktop\期末作业第一题`。
- 日常提交：`git add .` → `git commit -m "说明"` → `git push`；`git status` 先确认没有 `data/`；若 push 报 `Connection was reset`，直接重敲同一命令重试（凭据已存，无需再输令牌）。
- 三处容差：会计恒等式绝对差 > 0.03 万元剔除该财报；同号副本换算万元后绝对差 ≤ 1e-8 视为等价；资产负债率/ROE 重算 vs 原表 > 1e-8 剔除对应企业年度。
- 第 3、4 小题写成 `build_panel(cutoff)` 参数化函数，第 7 小题复用三遍（2026-01-01 / 2023-07-01 / 2024-07-01）。
- 提交邮箱 liuxb53@mail.sysu.edu.cn；两题各独立 GitHub 仓库，各附 `提交记录.md`（仓库链接 + 完整 commit 列表：哈希/日期/说明）。
- 七张原表仅本地 `data/`，不进仓库、不进提交包。
