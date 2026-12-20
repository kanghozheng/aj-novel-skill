# 安装与调用

以下提示词针对已公开的版本。本地开发修订须从对应源码目录验证。不同宿主的技能目录和权限需自行核对，此轮未实测多端自动安装。

```text
请帮我安装长篇小说工作流 Skill：aj-novel-skill。

仓库地址：https://github.com/kanghozheng/aj-novel-skill.git
备用下载（无 Git 环境时使用）：https://github.com/kanghozheng/aj-novel-skill/archive/refs/heads/main.zip

请按以下步骤自动执行：
1. 判断你当前运行的客户端类型，确定对应的本地 Skill 目录：
   - WorkBuddy：~/.workbuddy/skills/aj-novel-skill
   - Antigravity：~/.gemini/antigravity/skills/aj-novel-skill
   - Codex：~/.codex/skills/aj-novel-skill
   - 通用跨客户端目录（若不确定）：~/.agents/skills/aj-novel-skill
2. 若目标目录已存在，先备份或提示我确认，不要直接覆盖删除。
3. 优先执行 `git clone https://github.com/kanghozheng/aj-novel-skill.git <目标目录>`；
   若本机未安装 git 或 clone 失败，则下载 `main.zip` 解压后将仓库内容完整放入 `<目标目录>`（确保 `SKILL.md` 直接位于 `<目标目录>/SKILL.md`，不要多套一层父文件夹）。
4. 确认 `<目标目录>` 下同时包含 `SKILL.md`、`LICENSE`、`assets/`、`references/`、`scripts/` 后，向我汇报安装路径与唤醒词（aj小说 / aj小说skill / aj-novel-skill）。
```


Python 3.11+，湖仓依赖 DuckDB，开发验证依赖见 requirements-dev.txt。
