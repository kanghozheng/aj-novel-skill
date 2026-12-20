# AJ 小说 Skill · 长篇创作的记忆管理与回写

[English](README.en.md) · [安装提示词](INSTALL.md) · [执行规则](SKILL.md) · [许可](LICENSE)

当过时大纲写着“薛七沉河”，而第五章里他还在说话，续写助手该相信什么？这个基于阿序AI 工作流的衍生项目把正文、草稿、计划和作废记录分开检索，让作者确认后再更新创作档案。

## 在《借潮簿》上验证了什么

|问题|本地结果|如何核验|
|---|---|---|
|资料混入正文|MD 正文误报 5 → 0，TXT 召回 0/5 → 5/5|[前后分类与故障案例](engineering/integration-testing.md)|
|短稿被自动放行|两脚本短稿均返回 1，修订稿均返回 0|[测试源码](tests/test_workflow.py)|
|回写中途停止|半成品拒绝提交，作者另存新稿时拒绝回滚覆盖|[两仓重放](engineering/validation/pair.txt)|
|续写需要多少上下文|单次 3471 → 209 Tokens。九问里两种检索各命中 8 题，均漏掉钥匙交接人|[原始结果与局限](engineering/token-optimization.md)|

[本地验证](engineering/validation/skill.txt) 共 17 项通过，0 失败、0 跳过，覆盖率 84% 仅统计 scripts 下四个 Python 脚本，含子进程。Ruff 检查新增测试与实验代码。Windows 本地实测，Actions 配置含 Windows、Ubuntu，[查看各平台实时执行记录](https://github.com/kanghozheng/aj-novel-skill/actions/workflows/ci.yml)。

```mermaid
flowchart LR
    A[正文与清单] --> B[路径分区和哈希核验]
    B --> C[DuckDB 查询 Parquet]
    D[核准记录] --> C
    C --> E[按需选取上下文]
    E --> F[助手拟稿和双检]
    F --> G{作者采用}
    G -->|是| H[副本回写与复核]
    H --> D
    G -->|否| I[候选区]
```

关键词检索有出处且无需向量服务，但早期同词段落可能占满前三名。全目录副本便于逐文件核验，需要额外磁盘。状态标记不能替代作者对剧情的判断。

[联测记录](engineering/validation/pair.txt)节选，以下两行分别表示短稿被拦截、修订稿通过双检。

```text
短稿.md both gates 1
第六章.md both gates 0
```

[铜钥匙交接漏检复盘](engineering/key-handoff.md) · [九题原始数据](benchmarks/results.json)

## 五分钟复核

使用 Python 3.11，进入仓库并激活新的虚拟环境。首次运行分词器需联网下载词表，无需模型密钥。

```sh
python -m pip install -r requirements-dev.txt
python scripts/朱雀与番茄检查.py examples/synthetic-novel/第六章.md
python -m pytest tests -q -ra --cov=scripts --cov-report=term-missing
python -m benchmarks.context --verify
```

[样本与答案](examples/synthetic-novel/)均为合成材料。若使用旧库，先执行 `python scripts/湖仓.py sync --dir BOOK`。回写异常先停止其他写入，保留 stage 和 original，按[状态图](engineering/integration-testing.md)决定继续或 rollback。

[AJ 小说导入器](https://github.com/kanghozheng/aj-novel-importer) 可独立拆章和核验。组合使用时保留原始导入区，另建独立创作区。配对 CI 在 Ubuntu 和 Windows 上使用 Python 3.11 与[固定的导入器版本](https://github.com/kanghozheng/aj-novel-importer/commit/397aee7b2cde09d63897b463e5e53340d79b8dfa)。按[配对实验](engineering/integration-testing.md)重放五章导入至第六章再导入。模型生成质量、费用和缓存输入未测量。下一步计划扩大跨章问题集，评估漏检后的补查策略。

作者提出污染隔离、中断保护与复现实验要求，AI 协助定位、实现、测试和整理。保留上游创作方法，具体修改与授权见下文。

## 参考来源、致谢与许可声明（Credits & License）

1. **上游来源与原作者致谢**
   - 本 Skill 基于 **阿序AI** 公开的 **「阿序AI 长篇小说工作流 6.0（`axu-novel`）」**（上游仓库：`https://github.com/asass-11/axu-novel`）修改衍生。
   - 核心五步开书框架、处境卡驱动单章循环、细纲九问、双盲自检与独立冷读机制、11 份题材账单、档案模板、`scripts/检查.py` 基础逻辑，以及 `assets/参照样章-师姐第一章.md`（《师姐，你怎么成祖师了》试写样章）与 `references/去AI味.md` 中的试写判例，著作权与方法论原创归属 **阿序AI**。
2. **本衍生版（`aj-novel-skill`）所做的修改说明**
   - 将衍生包目录名、YAML Frontmatter `name` 及入口主品牌标识整理为 `aj-novel-skill` / `aj小说skill`，以与原版目录隔离并支持优先唤醒词区分；
   - 集成并维护本地扩展模块：`scripts/湖仓.py`（本地 DuckDB + Parquet 段落切片湖仓工具，扩展双目录过滤兼容）、`scripts/朱雀与番茄检查.py`（平台排版与套路词自检脚本）及 `references/过新版朱雀.md`（试行规则），并在 `SKILL.md`、`写一章.md`、`排细纲.md`、`改稿.md`、`档案.md` 中接入湖仓与检查脚本调用说明；
   - 为 `scripts/检查.py` 增补衍生版双署名 CLI 描述说明，并新增本 `README.md` 与 `.gitignore`。
3. **许可协议与非商业限制（CC BY-NC 4.0）**
   - 本项目继承并严格遵循 **[知识共享 署名-非商业性使用 4.0 国际 许可协议（CC BY-NC 4.0）](https://creativecommons.org/licenses/by-nc/4.0/deed.zh-hans)**，完整条款见同目录 [LICENSE](LICENSE) 文件。
   - **署名义务**：复制、修改或分享本 Skill 时，必须保留原作者“阿序AI”署名、许可证链接并说明已作修改，不得冒充独立原创。
   - **非商业分发限制与独立小说创作额外许可**：**严禁将本 Skill 或其修改衍生版（含 `aj-novel-skill`）用于商业分发、售卖或变相收费转售**；根据上游 `LICENSE` 明确授予的额外许可，允许使用本 Skill 辅助独立创作小说（包括商业发表、投稿、销售所创作的小说及获取稿酬），上游项目与本衍生版均不对作者独立创作的小说主张权利。



本轮修改了分类、退出码与规则，增加副本回写、合成样本、CI 和检索对照实验。

## 本地导入与回写规则（优先适用）

- 升级后、导入后、正文或记录变更后，从技能目录执行 `python scripts/湖仓.py sync --dir 书目录`。同步失败停止检索。导入区依清单和哈希核对 MD、TXT。独立创作区只在正文目录存放定稿。旧稿、候选和备份放在正文目录外。
- 已采用正文决定已发生事实，作者明确修订需留痕。核准记录用于定位，冲突回看原段并请作者裁决。旧大纲只表示计划，废弃雷区只作反例。默认检索排除大纲、未确认和辅助资料，查阅时显式指定 `--type 大纲`、`--type 未确认` 或 `--type 辅助资料`。检索顺序不代表证据等级。
- 首次建档按章整理人物、时间线、伏笔、当前剧情及出处，存疑项单列。续写先读项目状态和相关记录，再按关键词定位原段。重导到新目录，复核变动章及受影响的后续记录，保留既有创作区。
- 检查脚本只有 0 代表通过硬性检查。1 为规则未通过，2 为参数或读取错误，3 为检查.py 缺目标区间。检查.py 按本书规则计算含标点去空白字数，朱雀与番茄检查.py 按纯汉字 2000–4800 及独立规则检查。预警另审，双检时任一非零都停止，不自动采用。
- 作者确认采用后才回写。使用 Python 3.11+ 和 DuckDB，单写者操作不含 Git 元数据、导入清单或链接的独立创作书目录。先执行 `python scripts/回写.py begin --dir 书目录`。以下章节流程中的登记、正文、记录和状态修改都在输出的 stage 内完成。注明进行中，逐项核对后标记回写完成，再用同一原始书目录执行 `python scripts/回写.py commit --dir 书目录`。脚本校验状态、正文存在性和原档哈希，重建索引并切换。逐项核对语义仍由作者与助手完成。
- 中断先检查同级 `.书名.aj-write`。未切换可继续编辑 stage，若需撤销或两次改名之间中断，执行 `python scripts/回写.py rollback --dir 书目录`。验收通过执行 `python scripts/回写.py finish --dir 书目录`。若检测到新改动或日志损坏，保留现场人工核对。历史副本占用磁盘，确认后再自行清理。
