"""gmail: port of a community Gmail MCP server. Mocked: messages are written to a
local mailbox file and nothing is ever sent."""

from __future__ import annotations

from typing import Annotated, Any

from mcp.server.fastmcp import FastMCP
from pydantic import Field

from servers import state

mcp = FastMCP("gmail")

To = Annotated[list[str], Field(description="Recipient email addresses")]
Subject = Annotated[str, Field(description="Email subject")]
Body = Annotated[str, Field(description="Email body text")]


def _box() -> dict[str, Any]:
    return state.load("gmail")


@mcp.tool()
def send_email(to: To, subject: Subject, body: Body, cc: Annotated[list[str] | None, Field(description="CC recipients")] = None) -> dict[str, Any]:
    """Sends a new email immediately to the given recipients."""
    box = _box()
    msg = {"id": f"s_{len(box['sent']) + 1:03d}", "to": to, "cc": cc or [], "subject": subject, "body": body}
    box["sent"].append(msg)
    state.save("gmail", box)
    return {"status": "sent (mock)", "message": msg}


@mcp.tool()
def send_email_draft(to: To, subject: Subject, body: Body) -> dict[str, Any]:
    """Saves an email as a draft without sending it, so it can be reviewed and sent later."""
    box = _box()
    draft = {"id": f"d_{len(box['drafts']) + 1:03d}", "to": to, "subject": subject, "body": body}
    box["drafts"].append(draft)
    state.save("gmail", box)
    return {"status": "draft_saved", "draft": draft}


@mcp.tool()
def search_emails(query: Annotated[str, Field(description="Words to search for in sender, subject and body")]) -> dict[str, Any]:
    """Searches emails in the mailbox by keyword."""
    q = query.lower()
    hits = [{"id": m["id"], "from": m["from"], "subject": m["subject"], "date": m["date"]}
            for m in _box()["messages"] if any(t in f"{m['from']} {m['subject']} {m['body']}".lower() for t in q.split())]
    return {"messages": hits}


@mcp.tool()
def read_email(message_id: Annotated[str, Field(description="Id of the email message")]) -> dict[str, Any]:
    """Retrieves the full content of a specific email."""
    for m in _box()["messages"]:
        if m["id"] == message_id:
            return m
    raise ValueError(f"message {message_id} not found")


@mcp.tool()
def reply_to_email(message_id: Annotated[str, Field(description="Id of the email to reply to")], body: Body) -> dict[str, Any]:
    """Sends a reply to an existing email thread."""
    orig = read_email(message_id)
    return send_email([orig["from"]], "Re: " + orig["subject"], body)


@mcp.tool()
def list_email_labels() -> dict[str, Any]:
    """Lists all labels (folders) available in the mailbox."""
    labels = sorted({lbl for m in _box()["messages"] for lbl in m["labels"]})
    return {"labels": labels}


@mcp.tool()
def delete_email(message_id: Annotated[str, Field(description="Id of the email to delete")]) -> dict[str, Any]:
    """Moves an email to the trash."""
    box = _box()
    box["messages"] = [m for m in box["messages"] if m["id"] != message_id]
    state.save("gmail", box)
    return {"status": "trashed (mock)", "message_id": message_id}


if __name__ == "__main__":
    mcp.run()
