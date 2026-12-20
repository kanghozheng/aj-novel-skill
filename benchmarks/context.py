"""Static evidence retrieval, no LLM calls."""

import argparse
import contextlib
import datetime
import io
import json
import platform
import statistics
import tempfile
import time
from pathlib import Path

import duckdb
import tiktoken

from scripts import 湖仓 as lake
from tests.sample import DATA, book, build


def search(root, key, kind, k):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        lake.cmd_search(str(root), key, kind, k)
    return out.getvalue()


def benchmark(root):
    enc = tiktoken.get_encoding("o200k_base")

    def count(t):
        return len(enc.encode(t))

    lake.cmd_sync(str(root))
    paths = sorted((root / "正文").glob("*.md"))

    def load(files):
        return "".join(p.read_text("utf8") for p in files)

    def status():
        return (root / "01-项目状态.md").read_text("utf8")

    full = load(paths)
    original = (
        status()
        + search(root, "铜钥匙", "动态记录", 1)
        + search(root, "F02", "动态记录", 1)
        + search(root, "照着描", "正文", 1)
    )
    rows = []
    questions = json.loads((DATA / "questions.json").read_text("utf8"))
    for i, (_, _, key, kind, phrases) in enumerate(questions, 1):

        def select(mode, key=key, kind=kind):
            if mode == "A":
                return load(paths)
            if mode == "B":
                return load(paths[-1:])
            if mode == "C":
                return search(root, key, "全部", 3)
            return status() + search(root, key, kind, 3)

        for mode in "ABCD":
            context = select(mode)
            elapsed = []
            for _ in range(3):
                start = time.perf_counter_ns()
                actual = select(mode)
                elapsed.append(round((time.perf_counter_ns() - start) / 1e6, 4))
                assert actual == context
            chunks = [s for s in context.splitlines() if s.strip()]
            good = [s for s in chunks if any(p in s for p in phrases)]
            wrong = [
                s
                for s in chunks
                if any(
                    t in s
                    for t in (
                        "[大纲]",
                        "[辅助资料]",
                        "[未确认]",
                        "沉河身亡",
                        "薛七其实是白鹭妖",
                    )
                )
            ]
            rows.append(
                {
                    "task": i,
                    "mode": mode,
                    "tokens": count(context),
                    "ms": elapsed,
                    "hit": bool(good),
                    "lines": len(chunks),
                    "unmatched": len(chunks) - len(good),
                    "bad_sources": wrong,
                    "result": context
                    if mode in "CD"
                    else ("正文1–6" if mode == "A" else "第六章"),
                }
            )
    summary = {}
    for mode in "ABCD":
        part = [row for row in rows if row["mode"] == mode]
        summary[mode] = {
            "tokens": sum(x["tokens"] for x in part),
            "hits": sum(x["hit"] for x in part),
            "miss": [x["task"] for x in part if not x["hit"]],
            "median_ms": statistics.median(t for x in part for t in x["ms"]),
            "unmatched_ratio": round(
                sum(x["unmatched"] for x in part) / sum(x["lines"] for x in part), 5
            ),
            "bad": sum(len(x["bad_sources"]) for x in part),
        }
    return {
        "date": datetime.datetime.now(datetime.UTC).isoformat(),
        "python": platform.python_version(),
        "os": platform.system(),
        "duckdb": duckdb.__version__,
        "tiktoken": tiktoken.__version__,
        "encoding": enc.name,
        "full": count(full),
        "selected": count(original),
        "selected_text": original,
        "summary": summary,
        "rows": rows,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--verify", action="store_true")
    p.add_argument("--output", type=Path)
    args = p.parse_args()
    with tempfile.TemporaryDirectory() as d:
        root = Path(d).resolve()
        report = benchmark(book(root / "book", build(root / "import")))
    print(report["full"], report["selected"], report["summary"])
    if args.output:
        args.output.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
        )
    if args.verify:
        ref = json.loads(Path(__file__).with_name("results.json").read_text("utf8"))
        for field in ["full", "selected", "selected_text"]:
            assert report[field] == ref[field]
        for got, expected in zip(report["rows"], ref["rows"], strict=True):
            assert {k: v for k, v in got.items() if k != "ms"} == {
                k: v for k, v in expected.items() if k != "ms"
            }
            assert not got["bad_sources"]
