# 进度记录 · 第一题（企业经营分析）

> 本文件记录当前进度，便于中断后接续。更新时间：2026-12-23。

## 已完成

1. 通读第一题 Notebook（八个小题）、两份模板与 README，完成题目拆解分析。
2. 制定执行计划 `notes/plan.md`（阶段 0—6 + 附录容差备忘）。
3. 搭建目录骨架：`outputs/`、`logs/`、`scripts/`（含 `.gitkeep`）。
4. 新建 `.gitignore`（排除 `data/` 及各类缓存）。
5. 起草 `CODEBUDDY.md`（保留模板三部分 + 十三项）与 `notes/task-brief.md`（五栏，第 2 小题）。
6. `git init` + 首次提交 `ecbdc8e`（12 个文件，已核对不含 `data/` 七张原表）并推送到 https://github.com/CaiJx0120/cjxzy111 ，分支 main，此后本地与远程同步。

## 待用户确认 / 提供的输入

- 审阅 `CODEBUDDY.md` 开头的「关键业务规则」与 `task-brief.md` 的「约束」栏是否准确。

## 下一步（对应 plan.md 阶段 0 剩余步骤）

1. 检查点 0.8：让 AI 读取 `CODEBUDDY.md` 并复述，确认理解无误（留 AI 对话记录到 `logs/`）。
2. 进入阶段 1：探查 7 张原表，逐表清洗（第 2 小题）。

## 关键约定备忘

- 仓库：https://github.com/CaiJx0120/cjxzy111 （Public）；本地在 `D:\OneDrive\Desktop\期末作业第一题`。
- 日常提交：`git add .` → `git commit -m "说明"` → `git push`；`git status` 先确认没有 `data/`；若 push 报 `Connection was reset`，直接重敲同一命令重试（凭据已存，无需再输令牌）。
- 三处容差：会计恒等式绝对差 > 0.03 万元剔除该财报；同号副本换算万元后绝对差 ≤ 1e-8 视为等价；资产负债率/ROE 重算 vs 原表 > 1e-8 剔除对应企业年度。
- 第 3、4 小题写成 `build_panel(cutoff)` 参数化函数，第 7 小题复用三遍（2026-01-01 / 2023-07-01 / 2024-07-01）。
- 提交邮箱 liuxb53@mail.sysu.edu.cn；两题各独立 GitHub 仓库，各附 `提交记录.md`（仓库链接 + 完整 commit 列表：哈希/日期/说明）。
- 七张原表仅本地 `data/`，不进仓库、不进提交包。
