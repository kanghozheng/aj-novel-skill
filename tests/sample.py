import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "examples/synthetic-novel"
EXPECTED = json.loads((DATA / "expected.json").read_text("utf8"))
MATERIALS = {
    "过时大纲.md": "outline",
    "废稿.md": "unconfirmed",
    "人物卡.txt": "character_sheet",
    "旧线索.yaml": "unconfirmed",
    "旧线索.json": "unconfirmed",
}


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf8", newline="\n")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tree(root):
    return {p.relative_to(root): digest(p) for p in root.rglob("*") if p.is_file()}


def run(*args, code=0):
    result = subprocess.run(
        list(map(str, args)),
        capture_output=True,
        check=False,
        encoding="utf8",
        env=dict(os.environ, PYTHONUTF8="1"),
    )
    assert result.returncode == code, (args, result.stdout, result.stderr)
    return result.stdout


def script(name, *args, code=0):
    return run(sys.executable, ROOT / "scripts" / (name + ".py"), *args, code=code)


def build(root, ext="md"):
    """Minimal wire fixture. The optional paired run reads a real importer manifest."""
    doc = {"chapters": [], "materials": []}
    raw = (DATA / "借潮簿.txt").read_text("utf8")
    for i, text in enumerate(re.split(r"(?m)(?=^第[一二三四五]章 )", raw)[1:], 1):
        rel = "正文/" + f"{i:04}_" + text.splitlines()[0].replace(" ", "_") + "." + ext
        write(root / rel, text)
        doc["chapters"].append({"rel_path": rel, "chapter_sha256": digest(root / rel)})
    for name, kind in MATERIALS.items():
        rel = "project_materials/" + name
        write(root / rel, (DATA / name).read_text("utf8"))
        doc["materials"].append(
            {
                "rel_path": rel,
                "material_type": kind,
                "source_sha256": digest(root / rel),
            }
        )
    write(root / "import_manifest.json", json.dumps(doc))
    return root


def book(root, source, complete=True):
    shutil.copytree(source / "正文", root / "正文")
    write(root / "00-写作规则.md", "每章目标字数（含标点）：2000—3200 字\n")
    write(root / "01-项目状态.md", "第五章完成")
    write(root / "04-大纲.md", (DATA / "过时大纲.md").read_text("utf8"))
    if complete:
        shutil.copyfile(DATA / "第六章.md", root / "正文/第006章.md")
        shutil.copytree(DATA / "核准记录", root, dirs_exist_ok=True)
    return root


def adoption(root):
    """Replay a prepared revision after simulated approval; no model or real author."""
    tx = root.parent / ("." + root.name + ".aj-write")

    def action(name, code=0):
        script("回写", name, "--dir", root, code=code)

    before = tree(root)
    action("begin")
    stage = tx / "stage"
    write(stage / "01-项目状态.md", "回写进行中")
    shutil.copyfile(DATA / "第六章.md", stage / "正文/第006章.md")
    action("commit", 1)
    assert tree(root) == before
    for f in ["记录-人物现状.md", "记录-时间线.md", "记录-伏笔.md", "04-大纲.md"]:
        write(stage / f, "部分更新")
        action("commit", 1)
        assert tree(root) == before
    shutil.copytree(DATA / "核准记录", stage, dirs_exist_ok=True)
    write(stage / "04-大纲.md", "第六章已归档，第七章待排")
    action("commit")
    assert len(list((root / "正文").glob("*.md"))) == 6
    assert (
        sum(
            digest(p) == digest(DATA / "第六章.md")
            for p in (root / "正文").glob("*.md")
        )
        == 1
    )
    assert (root / "记录-时间线.md").read_text("utf8").count("梳子断裂") == 1
    assert tree(tx / "original") == before
    action("finish")
    assert not tx.exists()
    assert len(list(root.parent.glob(tx.name + "-*/original"))) == 1
