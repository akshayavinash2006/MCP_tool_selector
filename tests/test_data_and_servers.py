import asyncio
import json

from core.data import load_hard_negatives, load_queries, load_tools, validate_queries, validate_tools
from core.paths import TOOLS_JSON
from servers.catalog import SERVERS, load_fastmcp


def test_corpus_is_valid_and_has_500_tools():
    records = json.loads(TOOLS_JSON.read_text(encoding="utf-8"))
    assert len(records) == 500
    assert validate_tools(records) == []


def test_queries_ground_truth_exists_and_split():
    tools = {t.tool_id for t in load_tools()}
    qs = load_queries()
    assert 100 <= len(qs) <= 150
    assert validate_queries([q.__dict__ | {"verified": q.verified} for q in qs], tools) == []
    assert {q.split for q in qs} == {"dev", "test"}


def test_at_least_20_confusable_pairs():
    assert len(load_hard_negatives()) >= 20


def test_custom_servers_have_4_to_8_tools():
    for prefix, spec in SERVERS.items():
        if spec.source == "custom":
            n = len(asyncio.run(load_fastmcp(prefix).list_tools()))
            assert 4 <= n <= 8, (prefix, n)


def _call(prefix, name, args):
    res = asyncio.run(load_fastmcp(prefix).call_tool(name, args))
    # FastMCP returns (content, structured) or content; normalise to text
    content = res[0] if isinstance(res, tuple) else res
    return "".join(getattr(c, "text", "") for c in content)


def test_custom_tools_execute(sandbox):
    assert "CS354" in _call("timetable", "get_classes_for_day", {"day": "monday", "section": "A"})
    assert "converted" in _call("utility", "convert_currency", {"amount": 50, "from_currency": "USD", "to_currency": "INR"})
    assert "4175" in _call("utility", "convert_currency", {"amount": 50, "from_currency": "usd", "to_currency": "inr"})
    out = _call("tasks", "create_task", {"title": "revise DBMS", "due": "tonight", "priority": "high"})
    assert "2026-09-29" in out
    assert "revise DBMS" in _call("tasks", "list_tasks", {})
    assert "Normalization" in _call("notes", "search_notes", {"query": "normalization"})


def test_open_source_ports_are_sandboxed(sandbox):
    assert "DBMS Lab Record" in _call("filesystem", "read_file", {"path": "semester5/dbms/lab_record.md"})
    rows = _call("sqlite", "read_query", {"query": "SELECT name FROM students WHERE cgpa > 9"})
    assert "Akshay" in rows and "Diya" in rows
    assert "draft_saved" in _call("gmail", "send_email_draft", {"to": ["hod@rvce.edu.in"], "subject": "s", "body": "b"})


def test_filesystem_rejects_escape(sandbox):
    import pytest

    from servers.opensource import filesystem

    with pytest.raises(PermissionError):
        filesystem.read_file("../outside.txt")


def test_sqlite_reset_while_another_connection_is_open(sandbox):
    """Windows cannot delete a db file another process holds open; reset must re-seed in place."""
    import sqlite3

    from servers.opensource import sqlite as sq

    other = sqlite3.connect(sq.db_path())
    try:
        sq.write_query("DELETE FROM students")
        sq.reset_db()
        assert len(sq.read_query("SELECT * FROM students")) == 5
    finally:
        other.close()
