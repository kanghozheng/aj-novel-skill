import argparse
import glob
import os
import sys
import duckdb

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

def classify_doc(rel_path: str) -> str:
    name = os.path.basename(rel_path)
    if name == "记录-废弃设定.md":
        return "废弃雷区"
    if name.startswith("记录-"):
        return "动态记录"
    if name.startswith(("01-", "02-", "03-", "04-", "05-")):
        return "核心档案"
    return "正文"

def get_parquet_path(novel_dir: str) -> str:
    lake_dir = os.path.join(os.path.abspath(novel_dir), ".lakehouse")
    os.makedirs(lake_dir, exist_ok=True)
    return os.path.join(lake_dir, "novel.parquet").replace("\\", "/")

def cmd_sync(novel_dir: str):
    novel_dir = os.path.abspath(novel_dir)
    rows = []
    for path in sorted(glob.glob(os.path.join(novel_dir, "**", "*.md"), recursive=True)):
        rel = os.path.relpath(path, novel_dir).replace("\\", "/")
        if rel.startswith((".lakehouse/", ".git/", ".agents/", "axu-novel/", "aj-novel-skill/")) or os.path.basename(rel) == "00-写作规则.md":
            continue
        doc_type = classify_doc(rel)
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            paras = [p.strip() for p in f.read().split("\n\n") if p.strip()]
        for idx, p in enumerate(paras, 1):
            rows.append((rel, doc_type, idx, len(p), p))

    if not rows:
        print("未在目录中找到可入库的 Markdown 文档。")
        return

    pq = get_parquet_path(novel_dir)
    pq_sql = pq.replace("'", "''")
    con = duckdb.connect()
    con.execute("CREATE TABLE chunks (file VARCHAR, doc_type VARCHAR, para_id INT, chars INT, content VARCHAR)")
    con.executemany("INSERT INTO chunks VALUES (?, ?, ?, ?, ?)", rows)
    con.execute(f"COPY chunks TO '{pq_sql}' (FORMAT PARQUET)")
    print(f"同步完成：共写入 {len(rows)} 条切片 -> {pq}")

def cmd_search(novel_dir: str, keyword: str, doc_type: str, limit: int):
    pq = get_parquet_path(novel_dir)
    if not os.path.exists(pq):
        print("尚未建库，请先运行 sync。")
        return
    pq_sql = pq.replace("'", "''")
    con = duckdb.connect()
    if doc_type == "全部":
        sql = f"""
            SELECT doc_type, file, para_id, left(content, 200)
            FROM read_parquet('{pq_sql}')
            WHERE content ILIKE ?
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
    parser = argparse.ArgumentParser(description="aj-novel-skill (aj小说skill) 本地轻量湖仓工具")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_sync = sub.add_parser("sync")
    p_sync.add_argument("--dir", default=".")
    p_search = sub.add_parser("search")
    p_search.add_argument("keyword")
    p_search.add_argument("--dir", default=".")
    p_search.add_argument("--type", default="全部", choices=["全部", "核心档案", "动态记录", "废弃雷区", "正文"])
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
