# AJ Novel Skill

A Chinese long-form writing workflow derived from [阿序AI / axu-novel](https://github.com/asass-11/axu-novel). This adaptation separates planning notes and rejected drafts from published chapters, retrieves evidence through DuckDB and stages author-approved updates. See [Chinese guide and attribution](README.md) and [CC BY-NC 4.0 terms and additional permissions](LICENSE).

Use a fresh Python 3.11 environment. Run `python -m pip install -r requirements-dev.txt`, `python -m pytest tests -q --cov=scripts` and `python -m benchmarks.context --verify`. The tokenizer downloads its vocabulary on first use. See [test output](engineering/validation/skill.txt) and [raw evidence](benchmarks/results.json). Both retrieval variants matched eight of nine annotated facts and missed the key handoff. No generation quality or API costs were measured.

The [importer](https://github.com/kanghozheng/aj-novel-importer) is optional. Keep imported evidence separate from the creative workspace. Review staged edits before commit and use rollback before finish if necessary. Human approval and semantic review remain essential. Future work includes evaluating fallback retrieval on a larger question set.
