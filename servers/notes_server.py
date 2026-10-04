"""rvce-notes: the student's personal study notes, organised by subject."""

from __future__ import annotations

import re
from typing import Annotated, Any

from mcp.server.fastmcp import FastMCP
from pydantic import Field

from servers import state

mcp = FastMCP("rvce-notes")


def _notes() -> dict[str, Any]:
    return state.load("notes")


def _get(data: dict, note_id: str) -> dict:
    for n in data["notes"]:
        if n["note_id"] == note_id or n["title"].lower() == note_id.lower():
            return n
    raise ValueError(f"no note with id {note_id!r}")


def _summary(n: dict) -> dict:
    return {"note_id": n["note_id"], "title": n["title"], "subject": n["subject"], "created": n["created"]}


@mcp.tool()
def search_notes(
    query: Annotated[str, Field(description="Keywords to look for in note titles and contents")],
    subject: Annotated[str | None, Field(description="Optional subject filter, e.g. DBMS")] = None,
) -> dict[str, Any]:
    """Searches the student's study notes by keyword and returns matching notes with snippets."""
    terms = [t for t in re.findall(r"\w+", query.lower()) if len(t) > 1]
    hits = []
    for n in _notes()["notes"]:
        if subject and n["subject"].lower() != subject.lower():
            continue
        text = f"{n['title']} {n['subject']} {n['content']}".lower()
        score = sum(text.count(t) for t in terms)
        if score:
            hits.append((score, {**_summary(n), "snippet": n["content"][:120]}))
    hits.sort(key=lambda x: -x[0])
    return {"query": query, "results": [h for _, h in hits]}


@mcp.tool()
def read_note(note_id: Annotated[str, Field(description="Id of the note, e.g. n_001")]) -> dict[str, Any]:
    """Returns the full content of a single note."""
    return _get(_notes(), note_id)


@mcp.tool()
def create_note(
    title: Annotated[str, Field(description="Note title")],
    content: Annotated[str, Field(description="Body text of the note")],
    subject: Annotated[str, Field(description="Subject the note belongs to, e.g. OS")] = "General",
) -> dict[str, Any]:
    """Creates a new study note under a subject."""
    data = _notes()
    note = {
        "note_id": f"n_{len(data['notes']) + 1:03d}",
        "title": title,
        "subject": subject,
        "created": state.today().isoformat(),
        "content": content,
    }
    data["notes"].append(note)
    state.save("notes", data)
    return {"status": "created", "note": _summary(note)}


@mcp.tool()
def list_notes(
    subject: Annotated[str | None, Field(description="Optional subject filter")] = None,
) -> dict[str, Any]:
    """Lists all notes (titles only), optionally filtered by subject."""
    notes = _notes()["notes"]
    if subject:
        notes = [n for n in notes if n["subject"].lower() == subject.lower()]
    return {"notes": [_summary(n) for n in notes]}


@mcp.tool()
def append_to_note(
    note_id: Annotated[str, Field(description="Id of the note to extend")],
    text: Annotated[str, Field(description="Text to add at the end of the note")],
) -> dict[str, Any]:
    """Appends text to the end of an existing note."""
    data = _notes()
    note = _get(data, note_id)
    note["content"] = note["content"].rstrip() + "\n" + text
    state.save("notes", data)
    return {"status": "updated", "note": _summary(note)}


@mcp.tool()
def delete_note(note_id: Annotated[str, Field(description="Id of the note to delete")]) -> dict[str, Any]:
    """Permanently deletes a note."""
    data = _notes()
    note = _get(data, note_id)
    data["notes"].remove(note)
    state.save("notes", data)
    return {"status": "deleted", "note_id": note["note_id"]}


if __name__ == "__main__":
    mcp.run()
