# 迭代经验（lessons）

> 记录作业过程中的纠正、根因与可复用经验。区分一次性记录与长期经验，合并重复或过期条目。

## 2026-12-23 环境与 Git 初始化

- 【长期】`git config --global` 不要连中文占位符一起粘：`user.email "你注册GitHub用的邮箱"` 会把占位符原样写入，改完用 `git config --global --list` 逐条核对。
- 【长期】VS Code 终端（PowerShell）粘贴多行会进入续行缓冲（提示符变 `>>`），要再按一次回车才执行；稳妥做法是复制一条、粘贴一次、回车一次。
- 【长期】`git push` 报 `Recv failure: Connection was reset` 是到 github.com 的网络波动（实测 443 时通时断），不是配置问题——直接重试；连上后 Git Credential Manager 弹窗里选 `Token` 标签粘 PAT，凭据存入 Windows 凭据管理器后不再询问。
- 【长期】Windows 上 `git add .` 的 `LF will be replaced by CRLF` warning 无害，可忽略；`git status` 里中文文件名显示为 `\347\254\254...` 是 git 的转义显示，不影响提交。
- 【长期】提交前用 `git status` 确认暂存区不含 `data/`（`.gitignore` 已排除，七张原表绝不入库）。
