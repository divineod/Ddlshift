import os
import sys

import psycopg

LIVE, TARGET = "ddlshift_live", "ddlshift_target"

SETUP = f"""
DROP SCHEMA IF EXISTS {LIVE}, {TARGET} CASCADE;
CREATE SCHEMA {LIVE};
CREATE SCHEMA {TARGET};
CREATE TABLE {LIVE}.member (id bigint, name text, phone text);
CREATE TABLE {LIVE}.loan (id bigint, member_id bigint, due text);
CREATE TABLE {LIVE}.fax_log (sent_at timestamptz);
CREATE TABLE {TARGET}.member (id bigint, name text, joined date);
CREATE TABLE {TARGET}.loan (id bigint, member_id bigint, due date);
CREATE TABLE {TARGET}.branch (id integer, city text);
"""

SEED = f"""
INSERT INTO {LIVE}.member SELECT i, 'Member ' || i, '555-' || i FROM generate_series(1, 100) i;
INSERT INTO {LIVE}.loan SELECT i, 1 + i % 100, date '2026-01-01' + i % 90 FROM generate_series(1, 1000) i;
"""

COLUMNS = """
SELECT quote_ident(c.relname), quote_ident(a.attname), format_type(a.atttypid, a.atttypmod)
FROM pg_class c JOIN pg_attribute a ON a.attrelid = c.oid
WHERE c.relnamespace = %s::regnamespace AND c.relkind = 'r' AND a.attnum > 0 AND NOT a.attisdropped
ORDER BY c.relname, a.attnum
"""


def read_schema(conn, schema):
    tables = {}
    for table, column, kind in conn.execute(COLUMNS, (schema,)):
        tables.setdefault(table, {})[column] = kind
    return tables


def plan(conn):
    live, target = read_schema(conn, LIVE), read_schema(conn, TARGET)
    steps = []
    for table, columns in target.items():
        if table not in live:
            body = ", ".join(f"{name} {kind}" for name, kind in columns.items())
            steps.append(f"CREATE TABLE {LIVE}.{table} ({body})")
            continue
        alter = f"ALTER TABLE {LIVE}.{table}"
        for name, kind in columns.items():
            if name not in live[table]:
                steps.append(f"{alter} ADD COLUMN {name} {kind}")
            elif live[table][name] != kind:
                steps.append(f"{alter} ALTER COLUMN {name} TYPE {kind} USING {name}::{kind}")
        steps += [f"{alter} DROP COLUMN {name}" for name in live[table] if name not in columns]
    return steps + [f"DROP TABLE {LIVE}.{table}" for table in live if table not in target]


def main():
    commands = sys.argv[1:] or ["init", "seed", "plan", "apply", "plan"]
    if not set(commands) <= {"init", "seed", "plan", "apply"}:
        sys.exit("usage: ddlshift.py [init | seed | plan | apply]")
    with psycopg.connect(os.environ.get("DATABASE_URL", "")) as conn:
        for command in commands:
            if command == "init":
                conn.execute(SETUP)
                print(f"created {LIVE} and {TARGET}")
            elif command == "seed":
                conn.execute(SEED)
                print("added 100 members and 1000 loans")
            elif command == "plan":
                print("\n".join(plan(conn)) or "no differences")
            else:
                steps = plan(conn)
                for step in steps:
                    conn.execute(step)
                print(f"applied {len(steps)} steps")


if __name__ == "__main__":
    main()
