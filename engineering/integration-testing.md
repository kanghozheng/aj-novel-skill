# 从原稿到第六章的验收

[修复前摘录](validation/legacy.json) · [独立回归](../tests/test_workflow.py) · [用例准备](../tests/sample.py) · [真实两仓运行结果](validation/pair.txt)

## 01　同一位人物为什么既活着又已沉河

旧纲写薛七初七沉河，正文第五章他还在后窗说话。旧索引按 Markdown 文件名兜底分类，报告、占位文件也占据正文结果，generic 已导出的 TXT 全部漏读。把资料混合排序会让错误叙述进入续写提示。

|五章输入|旧索引|新索引|
|---|---|---|
|MD 被标正文的文件|10，含 5 个误报|5|
|TXT 正文章节召回|0/5，另有 3 个 MD 误报|5/5|
|过时大纲、废稿|都归正文|大纲 1、废稿归未确认|
|两份旧线索、人物卡|漏读|另 2 个未确认、1 个辅助|

[湖仓](../scripts/湖仓.py) 用相对路径和清单中的材料类型分流。同步核对列入清单的文件与 SHA-256，缺失或变更时失败并保留旧索引。此时必须停止使用旧结果。旧结构无版本列时拒查，更新后先 sync。默认范围有正文、核心档案、动态记录、废弃警告，警告只作反例。候选、审读、备份、归档不应置于正文下。无清单的创作区依赖目录约定，无法识别伪装成定稿的普通文件。哈希无法证明作品真实性。

test_sources 除标准样本还故意加入一个清单外的正文文件，断言它被降为未确认。test_hash、test_legacy、test_negative_scope 覆盖改写、缺失、旧缓存与负面范围。独立测试生成最小清单，真实导出通过 pair 再验。

## 03　正文已写，档案更新到一半

[旧快照](validation/legacy.json) 记录第六章已经落盘，其余档案仍旧。直接逐个修改原档易在中途暴露不一致状态。[回写工具](../scripts/回写.py) 改用同级副本与原树文件摘要，代价是拷贝空间和逐文件校验。

```mermaid
stateDiagram-v2
    [*] --> Editing: begin
    Editing --> Editing: incomplete / retry in stage
    Editing --> Switching: commit / check and sync
    Switching --> Review: stage renamed
    Switching --> Restored: rollback after interruption
    Editing --> Restored: rollback
    Review --> Restored: rollback if unchanged
    Review --> Held: author edits detected
    Review --> Archived: finish
    Held --> [*]: manual comparison
    Archived --> [*]
    Restored --> [*]
```

使用 `python scripts/回写.py begin --dir BOOK`，仅编辑打印的 stage，登记进行中，逐项核对，标完成。将 begin 替换为 commit，验收后执行 finish，需撤销时改用 rollback。四步始终传同一原路径。单写者操作，独立创作区不得含 .git、链接或导入清单。中断先核对同级隐藏事务目录。尚未切换时补齐 stage，第一次改名后目标缺失则 rollback，切换后若作者另有修改应手工比对，不能硬覆盖。

test_partial 在只写正文及依次部分修改人物、时间线、伏笔、大纲后分别尝试提交，保持进行中，逐次验证原树哈希。恢复时检查第六章内容摘要只出现一次、指定时间线事件只出现一次。test_missing_stage_file 覆盖缺状态文件与缺正文。test_rollback 模拟第一次改名后的磁盘状态、正常提交后回滚和两侧新增手稿。这里没有对回写进程实际断电。脚本只看状态词、正文存在及文件一致性。人为提前标完成仍可能漏项，重复检测是测试断言，不具备通用语义去重。保留历史副本，不保证数据库级事务。

## 05　Agent 应该继续还是停下

旧版短稿纯汉字 253，平台检查打印失败却返回 0。基础检查还会被待确认下的同名状态文件干扰，读不到目标。现在先找写作规则。Agent 应捕获返回值并保存输出，任一非零暂停自动流转，双检通过仍需作者确认。

|输入|[检查.py](../scripts/检查.py)|[朱雀与番茄检查.py](../scripts/朱雀与番茄检查.py)|
|---|---|---|
|短稿|旧 0 未比对 → 1，306 含标点|旧 0 → 1，253 汉字|
|完整稿|旧 0 未比对 → 0，2529 落在 2000–3200|0，2144 落在 2000–4800 且其他硬规则过关|
|缺参数或文件不可读|2|2|
|缺书籍目标|3|不依赖书籍目标|

test_gate 复现嵌套同名文件、两稿、参数缺失和文件不存在。两类检查有独立规则，并非文学质量评分。

## 06　两个仓库一起跑

先分别用 Python 3.11 建立虚拟环境。在导入器仓库安装 `python -m pip install -e ".[dev]"`，用 `python -c "import sys; print(sys.executable)"` 获取解释器。切换到 Skill 根目录和其环境，安装 `python -m pip install -r requirements-dev.txt`，将下列占位参数改为刚才的解释器路径。

```sh
python -m benchmarks.pair --python "<importer-python>"
```

[重放代码](../benchmarks/pair.py) 在临时目录运行真实 CLI 和脚本，本次已在本地配对验证。独立 CI 无跨库依赖。

|环节|执行者与证据|
|---|---|
|五章加五份资料|Python 分别导出 MD 与 TXT，校验清单、重建索引、按类型计数|
|建档与续写|助手依据正文预先整理记录、短稿与修订稿。Python 重放文件，不调用模型|
|检查与采用|两稿双检，模拟作者选择完整稿，真实使用需作者确认|
|回写与恢复|五次未完成提交被阻止，补全预置档案，再提交、核对并归档|
|修订与再导入|替换第一章追加第六章，真实导入另一目录，check 核验 6 章 5 资料|
|差异|调用导入器 Python API，逐项核对 4 未改、1 修改、1 新增及原目录哈希|

案例 02 和 04 见[导入器的恢复与增量测试](https://github.com/kanghozheng/aj-novel-importer/blob/main/engineering/reliability-testing.md)。对应文档随配套修订发布。没有自动恢复人物语义或自动增量分析。
