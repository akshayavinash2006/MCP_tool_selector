"""filesystem: port of @modelcontextprotocol/server-filesystem, confined to the sandbox."""

from __future__ import annotations

import datetime as dt
import fnmatch
import shutil
from pathlib import Path
from typing import Annotated, Any

from mcp.server.fastmcp import FastMCP
from pydantic import Field

from core.paths import sandbox_dir

mcp = FastMCP("filesystem")

SEED_FILES = {
    "semester5/dbms/lab_record.md": "# DBMS Lab Record\n\nExp 1: ER diagram for library system\nExp 2: SQL DDL and constraints\nExp 3: Joins and subqueries\n",
    "semester5/dbms/er_diagram_notes.txt": "Entities: Student, Course, Enrollment. Weak entity: Dependent.\n",
    "semester5/cn/assignment2.txt": "Q1. Subnet 192.168.10.0/24 into 6 subnets.\nQ2. Compute the broadcast address for each.\n",
    "semester5/ml/svm_experiments.py": "from sklearn.svm import SVC\nclf = SVC(kernel='rbf', C=1.0)\n",
    "projects/tool-retrieval/README.md": "# Tool retrieval EL project\nHybrid BM25 + dense retrieval over 500 MCP tools.\n",
    "projects/tool-retrieval/todo.txt": "- label queries\n- build indexes\n- run scaling experiment\n",
    "personal/resume.md": "# Resume\nSkills: Python, SQL, PyTorch\n",
}


def root() -> Path:
    r = sandbox_dir() / "files"
    if not r.exists():
        reset_sandbox()
    return r


def reset_sandbox() -> None:
    r = sandbox_dir() / "files"
    if r.exists():
        shutil.rmtree(r)
    for rel, text in SEED_FILES.items():
        p = r / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")


def _resolve(path: str) -> Path:
    base = root().resolve()
    p = (base / path.lstrip("/\\")).resolve()
    if p != base and base not in p.parents:
        raise PermissionError(f"access denied: {path} is outside the allowed directory")
    return p


def _rel(p: Path) -> str:
    return p.resolve().relative_to(root().resolve()).as_posix() or "."


@mcp.tool()
def read_file(path: Annotated[str, Field(description="Path of the file to read")]) -> str:
    """Read the complete contents of a file from the file system as text."""
    return _resolve(path).read_text(encoding="utf-8")


@mcp.tool()
def read_multiple_files(paths: Annotated[list[str], Field(description="Paths of the files to read")]) -> dict[str, str]:
    """Read the contents of multiple files simultaneously. Failed reads for individual files do not stop the operation."""
    out = {}
    for p in paths:
        try:
            out[p] = read_file(p)
        except Exception as exc:
            out[p] = f"Error: {exc}"
    return out


@mcp.tool()
def write_file(
    path: Annotated[str, Field(description="Path of the file to create or overwrite")],
    content: Annotated[str, Field(description="Full text content to write")],
) -> str:
    """Create a new file or completely overwrite an existing file with new content."""
    p = _resolve(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return f"Successfully wrote to {_rel(p)}"


@mcp.tool()
def edit_file(
    path: Annotated[str, Field(description="Path of the file to edit")],
    old_text: Annotated[str, Field(description="Exact text to replace")],
    new_text: Annotated[str, Field(description="Replacement text")],
) -> str:
    """Make a line-based edit to a text file by replacing an exact text match."""
    p = _resolve(path)
    text = p.read_text(encoding="utf-8")
    if old_text not in text:
        raise ValueError("old_text not found in file")
    p.write_text(text.replace(old_text, new_text, 1), encoding="utf-8")
    return f"Edited {_rel(p)}"


@mcp.tool()
def create_directory(path: Annotated[str, Field(description="Directory path to create")]) -> str:
    """Create a new directory or ensure a directory exists, including parent directories."""
    p = _resolve(path)
    p.mkdir(parents=True, exist_ok=True)
    return f"Created directory {_rel(p)}"


@mcp.tool()
def list_directory(path: Annotated[str, Field(description="Directory path to list")] = ".") -> list[str]:
    """Get a detailed listing of all files and directories in a specified path, marked [FILE] or [DIR]."""
    p = _resolve(path)
    return [f"{'[DIR]' if c.is_dir() else '[FILE]'} {c.name}" for c in sorted(p.iterdir())]


@mcp.tool()
def directory_tree(path: Annotated[str, Field(description="Root directory of the tree")] = ".") -> dict[str, Any]:
    """Get a recursive tree view of files and directories as a JSON structure."""

    def walk(p: Path) -> dict[str, Any]:
        if p.is_dir():
            return {"name": p.name or ".", "type": "directory", "children": [walk(c) for c in sorted(p.iterdir())]}
        return {"name": p.name, "type": "file"}

    return walk(_resolve(path))


@mcp.tool()
def move_file(
    source: Annotated[str, Field(description="Current path")],
    destination: Annotated[str, Field(description="New path")],
) -> str:
    """Move or rename files and directories."""
    src, dst = _resolve(source), _resolve(destination)
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(src), str(dst))
    return f"Moved {_rel(dst)}"


@mcp.tool()
def search_files(
    pattern: Annotated[str, Field(description="Case-insensitive name pattern, e.g. '*.md' or 'lab'")],
    path: Annotated[str, Field(description="Directory to search from")] = ".",
) -> list[str]:
    """Recursively search for files and directories whose names match a pattern."""
    base = _resolve(path)
    pat = pattern.lower()
    glob = pat if any(ch in pat for ch in "*?[") else f"*{pat}*"
    return [_rel(p) for p in sorted(base.rglob("*")) if fnmatch.fnmatch(p.name.lower(), glob)]


@mcp.tool()
def get_file_info(path: Annotated[str, Field(description="Path of the file or directory")]) -> dict[str, Any]:
    """Retrieve detailed metadata about a file or directory: size, timestamps, type."""
    p = _resolve(path)
    st = p.stat()
    return {"path": _rel(p), "type": "directory" if p.is_dir() else "file", "size_bytes": st.st_size,
            "modified": dt.datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds")}


@mcp.tool()
def list_allowed_directories() -> list[str]:
    """Returns the list of directories this server is allowed to access."""
    return ["/"]


if __name__ == "__main__":
    mcp.run()
