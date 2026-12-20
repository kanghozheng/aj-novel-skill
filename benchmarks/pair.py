"""Optional live two-repository acceptance run. Both environments stay separate."""

import argparse
import json
import shutil
import tempfile
from pathlib import Path

import duckdb

from tests.sample import (
    DATA,
    EXPECTED,
    MATERIALS,
    adoption,
    book,
    run,
    script,
    tree,
    write,
)

DIFF = """
import sys,json
from pathlib import Path
from aj_novel_importer.services import check_project,compute_incremental_diff,load_snapshots_from_project
a,b=map(Path,sys.argv[1:])
x,y=check_project(a).manifest,check_project(b).manifest
result=compute_incremental_diff(base_manifest=x,old_chapters=load_snapshots_from_project(a,x),new_chapters=load_snapshots_from_project(b,y),new_materials=y.materials,new_source_sha256=y.source_metadata.source_sha256)
print(json.dumps([r.diff_status for r in result.chapter_diffs]))
"""


def replay(work, python):
    def ingest(source, name, n):
        dest = work / name
        args = [
            python,
            "-m",
            "aj_novel_importer",
            "import",
            "--source",
            source,
            "--output",
            dest,
        ]
        for material in MATERIALS:
            args.extend(["--materials", DATA / material])
        if name == "txt":
            args += ["--profile", "generic"]
        run(
            *args,
            "--material-type",
            "过时大纲.md=outline",
            "--material-type",
            "人物卡.txt=character_sheet",
            "--outline-status",
            "partial",
        )
        info = run(python, "-m", "aj_novel_importer", "check", dest)
        assert f"verified_chapters={n} verified_materials=5 recovery_warnings=0" in info
        script("湖仓", "sync", "--dir", dest)
        with duckdb.connect() as db:
            counts = dict(
                db.execute(
                    "select doc_type,count(distinct file) from read_parquet(?) group by doc_type",
                    [str(dest / ".lakehouse/novel.parquet")],
                ).fetchall()
            )
        assert counts == {**EXPECTED["index"], "正文": n}
        print(name, counts)
        return dest

    src = DATA / "借潮簿.txt"
    a = ingest(src, "md", 5)
    ingest(src, "txt", 5)
    initial = tree(a)
    creative = book(work / "creative", a, False)
    for record in ("人物现状", "时间线", "伏笔"):
        write(
            creative / f"记录-{record}.md",
            {
                "人物现状": "第五章，陶小满在东闸，持钥匙。",
                "时间线": "初七退棺，初八抵东闸。",
                "伏笔": "旧票的鱼纹来历未明。",
            }[record],
        )
    for name, code in [("短稿.md", 1), ("第六章.md", 0)]:
        candidate = creative / "待确认" / name
        candidate.parent.mkdir(exist_ok=True)
        shutil.copyfile(DATA / name, candidate)
        for gate in ["检查", "朱雀与番茄检查"]:
            script(gate, candidate, code=code)
        print(name, "both gates", code)
    adoption(creative)
    print("simulated approval, partial commit rejected, resumed once")
    old = src.read_text("utf8")
    new = work / "revision.txt"
    write(
        new,
        (DATA / "首章修订.txt").read_text("utf8")
        + "\n"
        + old[old.index("第二章") :].strip()
        + "\n\n"
        + (creative / "正文/第006章.md").read_text("utf8"),
    )
    b = ingest(new, "revision", 6)
    delta = json.loads(run(python, "-c", DIFF, a, b))
    assert delta == EXPECTED["delta"] and tree(a) == initial
    print(delta, "original hashes preserved")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--python", required=True, type=Path, help="Importer environment interpreter"
    )
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        replay(Path(temp).resolve(), args.python.resolve())
