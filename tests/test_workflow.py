import shutil
from collections import Counter

import duckdb
import pytest

from .sample import DATA, EXPECTED, adoption, book, build, digest, script, tree, write


@pytest.mark.parametrize("ext", ["md", "txt"])
def test_sources(tmp_path, ext):
    root = build(tmp_path / "A", ext)
    for f in [
        "待确认/候选.md",
        "备份/定稿.md",
        "审读/PLACEHOLDER.md",
        "记录-归档/初稿.md",
        "import_report.md",
        "正文/额外.md",
    ]:
        write(root / f, "假线索")
    script("湖仓", "sync", "--dir", root)
    with duckdb.connect() as db:
        docs = db.execute(
            "select distinct file,doc_type from read_parquet(?)",
            [str(root / ".lakehouse/novel.parquet")],
        ).fetchall()
    assert Counter(t for _, t in docs) == {**EXPECTED["index"], "未确认": 4}
    assert all(
        f.startswith("正文/") and f.endswith("." + ext) for f, t in docs if t == "正文"
    )
    for key in ["假线索", "白鹭妖", "沉河身亡", "雪松木印", "紫藤木印", "旧卡"]:
        for kind in ["全部", "正文"]:
            assert "未找到" in script(
                "湖仓", "search", key, "--type", kind, "--dir", root
            )
    assert "[大纲]" in script(
        "湖仓", "search", "沉河身亡", "--dir", root, "--type", "大纲"
    )
    assert "[正文]" in script("湖仓", "search", "右边袖袋", "--dir", root)


@pytest.mark.parametrize("path", ["正文", "project_materials"])
@pytest.mark.parametrize("change", ["missing", "altered"])
def test_hash(tmp_path, path, change):
    root = build(tmp_path / "A")
    script("湖仓", "sync", "--dir", root)
    pq = root / ".lakehouse/novel.parquet"
    original = digest(pq)
    p = next((root / path).iterdir())
    if change == "missing":
        p.unlink()
    else:
        write(p, "污染")
    script("湖仓", "sync", "--dir", root, code=1)
    assert digest(pq) == original


def test_legacy(tmp_path):
    pq = tmp_path / ".lakehouse/novel.parquet"
    pq.parent.mkdir()
    with duckdb.connect() as db:
        db.execute("copy (select '正文' doc_type) to ? (format parquet)", [str(pq)])
    script("湖仓", "search", "词", "--dir", tmp_path, code=1)
    script("湖仓", "sync", "--dir", tmp_path)
    assert "未找到" in script("湖仓", "search", "词", "--dir", tmp_path)


@pytest.mark.parametrize("name", ["检查", "朱雀与番茄检查"])
def test_gate(tmp_path, name):
    root = book(tmp_path / "B", build(tmp_path / "A"), False)
    write(root / "待确认/01-项目状态.md", "不可抢占根目录")
    script(name, code=2)
    script(name, tmp_path / "missing", code=2)
    for file, code, size in [("短稿.md", 1, "253"), ("第六章.md", 0, "2144")]:
        p = root / "待确认" / file
        shutil.copyfile(DATA / file, p)
        out = script(name, p, code=code)
        assert size in out
        if name == "检查":
            assert "2000—3200" in out
    if name == "检查":
        script(name, DATA / "第六章.md", code=3)


def test_partial(tmp_path):
    adoption(book(tmp_path / "B", build(tmp_path / "A"), False))


@pytest.mark.parametrize("case", ["switch", "committed", "author", "original"])
def test_rollback(tmp_path, case):
    root = book(tmp_path / "B", build(tmp_path / "A"))
    before = tree(root)
    tx = tmp_path / ".B.aj-write"

    def act(name, code=0):
        script("回写", name, "--dir", root, code=code)

    act("begin")
    write(tx / "stage/备注.md", "新")
    if case == "original":
        write(root / "新增.md", "作者手稿")
        snap = tree(root)
        act("commit", 1)
        assert tree(root) == snap
        return
    if case == "switch":
        root.rename(tx / "original")
    else:
        act("commit")
    if case == "author":
        write(root / "新增.md", "作者手稿")
        snap = tree(root)
        act("rollback", 1)
        assert tree(root) == snap and tree(tx / "original") == before
    else:
        act("rollback")
        assert tree(root) == before


def test_negative_scope():
    from scripts.湖仓 import classify_doc

    for folder in ["备份", "废稿", "归档", "待确认", "审读", "记录-归档"]:
        assert classify_doc(f"正文/{folder}/旧稿.md", {}, None) is None
    assert classify_doc("04-大纲.md", {}, None) == "大纲"
    assert classify_doc("正文/草稿.md", {}, {}) == "未确认"


@pytest.mark.parametrize("missing", ["status", "body"])
def test_missing_stage_file(tmp_path, missing):
    root = book(tmp_path / "B", build(tmp_path / "A"))
    before = tree(root)
    script("回写", "begin", "--dir", root)
    stage = tmp_path / ".B.aj-write/stage"
    if missing == "status":
        (stage / "01-项目状态.md").unlink()
    else:
        (stage / "正文").rename(stage / "隔离")
    script("回写", "commit", "--dir", root, code=1)
    assert tree(root) == before
