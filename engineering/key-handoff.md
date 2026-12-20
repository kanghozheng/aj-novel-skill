# 第 6 题复盘 · 为什么搜到钥匙却没有搜到交接人

写下一章前需要确认谁把钥匙交给陶小满。第四章有直接证据“薛七把钥匙递给她”。在[九题标注](../examples/synthetic-novel/questions.json)中，这条证据是第 6 题的判据。两组 Top-3 均未返回此句。命中关键词不保证上下文足以回答问题。

## 复现

在 Skill 仓库安装开发依赖，运行以下命令。输出文件写在临时目录，首次使用需下载分词表。

```sh
python -m pip install -r requirements-dev.txt
python -m benchmarks.context --verify
python -c "import json,pathlib; rows=json.loads(pathlib.Path('benchmarks/results.json').read_text('utf8'))['rows']; print(*[(r['mode'],r['hit'],r['result']) for r in rows if r['task']==6],sep=chr(10))"
```

## 结果与原因

- A 全文含第四章目标句。B 最近一章没有该句。
- C 在默认范围搜“钥匙”。[脚本](../scripts/湖仓.py)优先返回废弃警告和动态记录，前三项为警告、人物现状和时间线，缺少交接动作。
- D 读取项目状态并限定正文，结果按文件名和段号排序。第二章章名和两个较早段落占满名额，第四章排在窗口外。当前持有人和上一次交接人是两种事实。

## 待验证方案

保留当前题库、原答案与失败记录。另建盲测集，比较扩大 K、按章分散名额、按动作词二次查询三种方法。二次查询不可直接使用金标准句。分别报告证据命中、错误来源、上下文量与时延，避免只为本题增加特例。尚未实现这些改进。

[评测方法](token-optimization.md) · [完整返回文本](../benchmarks/results.json)
