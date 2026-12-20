"""单写者回写。只在 stage 编辑，commit 前检查两份目录。"""

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from shutil import copytree


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def hashes(root):
    require(root.is_dir() and root.resolve() == root, "目录不存在或为链接")
    result = {}
    for path in sorted(root.rglob("*")):
        require(not path.is_symlink() and path.resolve() == path, "书档包含链接，停止")
        if path.is_file():
            with path.open("rb") as stream:
                result[path.relative_to(root).as_posix()] = hashlib.file_digest(
                    stream, "sha256"
                ).hexdigest()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["begin", "commit", "rollback", "finish"])
    parser.add_argument("--dir", type=Path, required=True)
    args = parser.parse_args()
    root = args.dir.absolute()
    require(root == root.resolve() and root.name, "请指定原始书档目录，勿用链接")
    tx = root.with_name("." + root.name + ".aj-write")
    require(tx.resolve() == tx, "事务目录不能是链接")
    stage, old = tx / "stage", tx / "original"
    log = tx / "state.json"

    def save(state):
        tmp = tx / "next.json"
        with tmp.open("w", encoding="utf8") as f:
            json.dump(state, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        tmp.replace(log)

    if args.action == "begin":
        require(
            (root / "01-项目状态.md").is_file()
            and not (root / "import_manifest.json").exists(),
            "只对独立创作区回写",
        )
        require(not (root / ".git").exists(), "请选择不含 .git 的书档子目录")
        before = hashes(root)
        tx.mkdir()
        save({"before": before})
        copytree(root, stage)
        require(hashes(stage) == before, "副本不一致")
        print("只编辑", stage)
        return
    state = json.loads(log.read_text(encoding="utf8"))
    before = state["before"]
    if args.action == "commit":
        require(not old.exists() and hashes(root) == before, "原档有变化或事务已切换")
        hashes(stage)
        status = (stage / "01-项目状态.md").read_text(encoding="utf8")
        require("进行中" not in status and "未完成" not in status and "完成" in status, "回写未完成")
        require(
            (stage / "正文").is_dir() and any((stage / "正文").rglob("*.md")),
            "未找到正文",
        )
        subprocess.run(
            [
                sys.executable,
                str(Path(__file__).with_name("湖仓.py")),
                "sync",
                "--dir",
                str(stage),
            ],
            check=True,
        )
        state["after"] = hashes(stage)
        save(state)
        require(hashes(root) == before, "原档已更新")
        root.rename(old)
        try:
            stage.rename(root)
        except BaseException:
            if not root.exists():
                old.rename(root)
            raise
        print("已切换，可 rollback 或 finish", tx)
        return
    if args.action == "rollback":
        if old.exists():
            require(hashes(old) == before, "备份变化，拒绝恢复")
            if root.exists():
                require(hashes(root) == state.get("after"), "切换后有新改动，拒绝覆盖")
                root.rename(tx / "rejected")
            old.rename(root)
        require(hashes(root) == before, "原档变化，请人工核对")
    else:
        require(
            old.is_dir()
            and hashes(old) == before
            and hashes(root) == state.get("after"),
            "未完成或目录有新变化",
        )
    from uuid import uuid4

    history = tx.with_name(tx.name + "-" + uuid4().hex)
    tx.rename(history)
    print(args.action, "保留现场", history)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, subprocess.CalledProcessError) as exc:
        sys.exit("回写停止，保留现场：" + str(exc))
