"""sqlite: port of the SQLite MCP server, operating on a sandboxed database seeded
with a small student-records schema."""

from __future__ import annotations

import contextlib
import sqlite3
from collections.abc import Iterator
from typing import Annotated, Any

from mcp.server.fastmcp import FastMCP
from pydantic import Field

from core.paths import sandbox_dir

mcp = FastMCP("sqlite")

SEED_SQL = """
CREATE TABLE students (usn TEXT PRIMARY KEY, name TEXT, section TEXT, cgpa REAL);
CREATE TABLE marks (usn TEXT, course TEXT, cie1 INTEGER, cie2 INTEGER, lab INTEGER);
INSERT INTO students VALUES ('1RV24CS018','Aditya Sridhar','A',8.9),('1RV24CS027','Akshay Avinash','A',9.1),
 ('1RV24CS031','Bhavana K','B',8.4),('1RV24CS044','Chirag M','B',7.8),('1RV24CS052','Diya Rao','A',9.4);
INSERT INTO marks VALUES ('1RV24CS018','CS351',42,45,48),('1RV24CS027','CS351',46,44,49),('1RV24CS031','CS351',38,40,45),
 ('1RV24CS044','CS351',35,39,41),('1RV24CS052','CS351',48,47,50),('1RV24CS018','CS352',40,43,46),('1RV24CS027','CS352',44,46,47);
CREATE TABLE insights (id INTEGER PRIMARY KEY AUTOINCREMENT, insight TEXT);
"""


def db_path():
    return sandbox_dir() / "university.db"


def reset_db() -> None:
    """Re-seed in place. Deleting the file fails on Windows while another process (the
    sqlite server) has it open, so drop every table instead."""
    p = db_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with contextlib.closing(sqlite3.connect(p)) as conn:
        tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
        conn.executescript("".join(f'DROP TABLE IF EXISTS "{t}";' for t in tables) + SEED_SQL)
        conn.commit()


@contextlib.contextmanager
def _conn() -> Iterator[sqlite3.Connection]:
    """Commit on success, roll back on error, and always close (``with sqlite3.connect()``
    alone never closes, which leaves the file locked on Windows)."""
    if not db_path().exists():
        reset_db()
    conn = sqlite3.connect(db_path())
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            yield conn
    finally:
        conn.close()


@mcp.tool()
def read_query(query: Annotated[str, Field(description="SELECT SQL query to execute")]) -> list[dict[str, Any]]:
    """Execute a SELECT query on the SQLite database and return the rows."""
    if not query.strip().lower().startswith(("select", "with", "pragma")):
        raise ValueError("read_query only accepts SELECT queries")
    with _conn() as conn:
        return [dict(r) for r in conn.execute(query).fetchall()]


@mcp.tool()
def write_query(query: Annotated[str, Field(description="INSERT, UPDATE or DELETE SQL statement")]) -> dict[str, Any]:
    """Execute an INSERT, UPDATE, or DELETE query on the SQLite database."""
    if query.strip().lower().startswith("select"):
        raise ValueError("use read_query for SELECT statements")
    with _conn() as conn:
        cur = conn.execute(query)
        return {"affected_rows": cur.rowcount}


@mcp.tool()
def create_table(query: Annotated[str, Field(description="CREATE TABLE SQL statement")]) -> str:
    """Create a new table in the SQLite database."""
    if not query.strip().lower().startswith("create table"):
        raise ValueError("only CREATE TABLE statements are allowed")
    with _conn() as conn:
        conn.execute(query)
    return "Table created"


@mcp.tool()
def list_tables() -> list[str]:
    """List all tables in the SQLite database."""
    with _conn() as conn:
        return [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]


@mcp.tool()
def describe_table(table_name: Annotated[str, Field(description="Name of the table")]) -> list[dict[str, Any]]:
    """Get the schema information (columns and types) for a specific table."""
    if not table_name.replace("_", "").isalnum():
        raise ValueError("invalid table name")
    with _conn() as conn:
        rows = conn.execute(f"PRAGMA table_info({table_name})").fetchall()
    if not rows:
        raise ValueError(f"table {table_name} not found")
    return [{"name": r["name"], "type": r["type"], "pk": bool(r["pk"])} for r in rows]


@mcp.tool()
def append_insight(insight: Annotated[str, Field(description="Business insight discovered from data analysis")]) -> str:
    """Add a business insight to the analysis memo."""
    with _conn() as conn:
        conn.execute("INSERT INTO insights (insight) VALUES (?)", (insight,))
    return "Insight added to memo"


if __name__ == "__main__":
    mcp.run()
