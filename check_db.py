# -*- coding: utf-8 -*-
import sqlite3, sys

db_path = sys.argv[1]

conn = sqlite3.connect(db_path)
cur = conn.cursor()

print("=== 所有表格 ===")
cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
for r in cur.fetchall():
    print(r)

# 列出所有表格名稱
cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = [row[0] for row in cur.fetchall()]
for table in tables:
    try:
        print(f"\n=== {table} type ===")
        cur.execute(f"PRAGMA table_info({table})")
        for r in cur.fetchall():
            print(r)
        cur.execute(f"SELECT COUNT(*) FROM \"{table}\"")
        cnt = cur.fetchone()[0]
        print(f"\n=== {table} ({cnt} rows) ===")
        cur.execute(f"SELECT * FROM \"{table}\" LIMIT 50")
        for r in cur.fetchall():
            print(r)
    except Exception as e:
        print(f"  {table}: {e}")

conn.close()
