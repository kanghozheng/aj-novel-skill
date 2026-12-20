import argparse
import hashlib
import json
import tempfile
from pathlib import Path
import os
import sys
import duckdb

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def classify_doc(rel, materials, chapters):
    path = Path(rel)
    if path.name == "PLACEHOLDER.md":
        return None
    if path.parts[0] == "正文" and path.suffix.lower() in (".md", ".txt"):
        if chapters is None and any(
            part in {"待确认", "废稿", "备份", "归档", "记录-归档", "审读", "outline", "unconfirmed"}
            for part in path.parts[1:-1]
        ):
            return None
        if chapters is not None and rel not in chapters:
            return "未确认"
        return "正文"
    if path.parts[0] == "project_materials":
        return {"outline": "大纲", "unconfirmed": "未确认"}.get(
            materials.get(rel, {}).get("material_type", "unconfirmed"), "辅助资料"
        )
    if len(path.parts) != 1 or path.suffix.lower() != ".md":
        return None
    if rel == "记录-废弃设定.md":
        return "废弃雷区"
    if rel.startswith("记录-"):
        return "动态记录"
    if rel.startswith("04-"):
        return "大纲"
    if rel.startswith(("01-", "02-", "03-", "05-")):
        return "核心档案"
    return None


def get_parquet_path(novel_dir: str) -> str:
    lake_dir = os.path.join(os.path.abspath(novel_dir), ".lakehouse")
    os.makedirs(lake_dir, exist_ok=True)
    return os.path.join(lake_dir, "novel.parquet").replace("\\", "/")


def cmd_sync(novel_dir):
    root = Path(novel_dir).resolve(strict=True)
    mf = root / "import_manifest.json"
    doc = json.loads(mf.read_text("utf-8-sig")) if mf.exists() else {}
    chapters = (
        {c["rel_path"]: c["chapter_sha256"] for c in doc["chapters"]}
        if mf.exists()
        else None
    )
    materials = {
        m["rel_path"]: m for m in doc.get("materials", []) if m.get("rel_path")
    }
    rows = []
    files = list(root.glob("*.md"))
    for sub in ("正文", "project_materials"):
        files.extend((root / sub).rglob("*"))
    found = set()
    for path in sorted(files):
        if not path.is_file() or path.resolve() != path:
            continue
        rel = path.relative_to(root).as_posix()
        kind = classify_doc(rel, materials, chapters)
        if not kind:
            continue
        raw = path.read_bytes()
        meta = materials.get(rel, {})
        expected = (chapters or {}).get(rel) or meta.get("source_sha256")
        if expected and hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError("导入证据已改变，请先核对清单 " + rel)
        found.add(rel)
        if path.suffix.lower() not in {".md", ".txt", ".yaml", ".yml", ".json"}:
            continue
        text = raw.decode(meta.get("detected_encoding") or "utf-8-sig").replace(
            chr(13) + chr(10), chr(10)
        )
        for i, t in enumerate(filter(None, map(str.strip, text.split(chr(10) * 2))), 1):
            rows.append((rel, kind, i, len(t), t))
    missing = (set(chapters or {}) | set(materials)) - found
    if missing:
        raise ValueError("清单中的文件缺失 " + str(sorted(missing)))
    pq = Path(get_parquet_path(novel_dir))
    with tempfile.TemporaryDirectory(dir=pq.parent) as td:
        tmp = Path(td) / "novel.parquet"
        with duckdb.connect() as con:
            con.execute(
                "CREATE TABLE chunks (file VARCHAR, doc_type VARCHAR, para_id INT, chars INT, content VARCHAR)"
            )
            if rows:
                con.executemany("INSERT INTO chunks VALUES (?, ?, ?, ?, ?)", rows)
            con.execute("COPY (SELECT *, 2 AS aj_index_version FROM chunks) TO ? (FORMAT PARQUET)", [str(tmp)])
        tmp.replace(pq)
    print(f"同步完成，共 {len(rows)} 条切片")


def require_current_index(pq):
    with duckdb.connect() as con:
        cols = con.execute("SELECT * FROM read_parquet(?) LIMIT 0", [pq]).description
        if "aj_index_version" not in {c[0] for c in cols}:
            sys.exit("旧版湖仓可能误分资料，请先运行 sync 重建。")


def cmd_search(novel_dir: str, keyword: str, doc_type: str, limit: int):
    pq = get_parquet_path(novel_dir)
    if not os.path.exists(pq):
        print("尚未建库，请先运行 sync。")
        return
    require_current_index(pq)
    pq_sql = pq.replace("'", "''")
    con = duckdb.connect()
    if doc_type == "全部":
        sql = f"""
            SELECT doc_type, file, para_id, left(content, 200)
            FROM read_parquet('{pq_sql}')
            WHERE content ILIKE ? AND doc_type IN ('正文','动态记录','核心档案','废弃雷区')
            ORDER BY CASE doc_type
                WHEN '废弃雷区' THEN 1
                WHEN '动态记录' THEN 2
                WHEN '核心档案' THEN 3
                ELSE 4 END, file, para_id
            LIMIT ?
        """
        res = con.execute(sql, [f"%{keyword}%", limit]).fetchall()
    else:
        sql = f"""
            SELECT doc_type, file, para_id, left(content, 200)
            FROM read_parquet('{pq_sql}')
            WHERE doc_type = ? AND content ILIKE ?
            ORDER BY file, para_id
            LIMIT ?
        """
        res = con.execute(sql, [doc_type, f"%{keyword}%", limit]).fetchall()

    if not res:
        print(f"未找到与「{keyword}」相关的切片（范围：{doc_type}）。")
        return
    for dtype, f, pid, txt in res:
        clean_txt = txt.replace("\n", " ")
        prefix = "⚠️[废弃雷区]" if dtype == "废弃雷区" else f"[{dtype}]"
        print(f"- {prefix} {f} #P{pid}: {clean_txt}")


def cmd_brief(novel_dir: str, keywords: list[str], limit_per_kw: int):
    for kw in keywords:
        print(f"\n=== 体检关键词：{kw} ===")
        cmd_search(novel_dir, kw, "全部", limit_per_kw)


def cmd_stats(novel_dir: str):
    pq = get_parquet_path(novel_dir)
    if not os.path.exists(pq):
        print("尚未建库，请先运行 sync。")
        return
    require_current_index(pq)
    pq_sql = pq.replace("'", "''")
    con = duckdb.connect()
    rows = con.execute(f"""
        SELECT doc_type, count(DISTINCT file) AS files, sum(chars) AS total_chars
        FROM read_parquet('{pq_sql}')
        GROUP BY doc_type
        ORDER BY doc_type
    """).fetchall()
    for dtype, files, chars in rows:
        print(f"- {dtype}: {files} 个文件，约 {chars} 字")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="aj-novel-skill (aj小说skill) 本地轻量湖仓工具"
    )
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_sync = sub.add_parser("sync")
    p_sync.add_argument("--dir", default=".")
    p_search = sub.add_parser("search")
    p_search.add_argument("keyword")
    p_search.add_argument("--dir", default=".")
    p_search.add_argument(
        "--type",
        default="全部",
        choices=[
            "全部",
            "核心档案",
            "动态记录",
            "废弃雷区",
            "正文",
            "大纲",
            "未确认",
            "辅助资料",
        ],
    )
    p_search.add_argument("--limit", type=int, default=6)
    p_brief = sub.add_parser("brief")
    p_brief.add_argument("keywords", nargs="+")
    p_brief.add_argument("--dir", default=".")
    p_brief.add_argument("--limit", type=int, default=5)
    p_stats = sub.add_parser("stats")
    p_stats.add_argument("--dir", default=".")
    args = parser.parse_args()
    if args.cmd == "sync":
        cmd_sync(args.dir)
    elif args.cmd == "search":
        cmd_search(args.dir, args.keyword, args.type, args.limit)
    elif args.cmd == "brief":
        cmd_brief(args.dir, args.keywords, args.limit)
    elif args.cmd == "stats":
        cmd_stats(args.dir)
