"""rvce-tasks: a to-do list / task tracker with due dates, priorities and reminders."""

from __future__ import annotations

import datetime as dt
from typing import Annotated, Any, Literal

from mcp.server.fastmcp import FastMCP
from pydantic import Field

from servers import state
from servers.state import parse_date

mcp = FastMCP("rvce-tasks")

Priority = Literal["low", "medium", "high"]


def _tasks() -> dict[str, Any]:
    return state.load("tasks")


def _get(data: dict, task_id: str) -> dict:
    for t in data["tasks"]:
        if t["task_id"] == task_id:
            return t
    q = task_id.lower()
    matches = [t for t in data["tasks"] if q in t["title"].lower()]
    if len(matches) == 1:
        return matches[0]
    raise ValueError(f"no task with id {task_id!r}")


@mcp.tool()
def create_task(
    title: Annotated[str, Field(description="What needs to be done")],
    due: Annotated[str | None, Field(description="Due date: ISO date or 'today', 'tonight', 'tomorrow', a weekday")] = None,
    priority: Annotated[Priority, Field(description="Task priority")] = "medium",
    subject: Annotated[str | None, Field(description="Course or area the task belongs to")] = None,
) -> dict[str, Any]:
    """Adds a new task to the to-do list with an optional due date and priority."""
    data = _tasks()
    task = {
        "task_id": f"t_{len(data['tasks']) + 1:03d}",
        "title": title,
        "due": parse_date(due),
        "priority": priority,
        "subject": subject,
        "status": "open",
        "reminder": None,
    }
    data["tasks"].append(task)
    state.save("tasks", data)
    return {"status": "created", "task": task}


@mcp.tool()
def list_tasks(
    status: Annotated[Literal["open", "done", "all"], Field(description="Filter by status")] = "open",
    subject: Annotated[str | None, Field(description="Optional course/area filter")] = None,
) -> dict[str, Any]:
    """Lists tasks on the to-do list, filtered by status and subject."""
    tasks = _tasks()["tasks"]
    if status != "all":
        tasks = [t for t in tasks if t["status"] == status]
    if subject:
        tasks = [t for t in tasks if (t.get("subject") or "").lower() == subject.lower()]
    return {"tasks": tasks}


@mcp.tool()
def get_tasks_due(
    within_days: Annotated[int, Field(description="Look-ahead window in days from today")] = 7,
) -> dict[str, Any]:
    """Returns open tasks whose due date falls within the next N days, including overdue ones."""
    limit = state.today() + dt.timedelta(days=int(within_days))
    due = []
    for t in _tasks()["tasks"]:
        if t["status"] != "open" or not t.get("due"):
            continue
        try:
            d = dt.date.fromisoformat(t["due"])
        except ValueError:
            continue
        if d <= limit:
            due.append({**t, "overdue": d < state.today()})
    return {"within_days": within_days, "tasks": sorted(due, key=lambda t: t["due"])}


@mcp.tool()
def complete_task(task_id: Annotated[str, Field(description="Id of the task, e.g. t_001")]) -> dict[str, Any]:
    """Marks a task as done."""
    data = _tasks()
    task = _get(data, task_id)
    task["status"] = "done"
    state.save("tasks", data)
    return {"status": "completed", "task": task}


@mcp.tool()
def update_task(
    task_id: Annotated[str, Field(description="Id of the task to change")],
    title: Annotated[str | None, Field(description="New title")] = None,
    due: Annotated[str | None, Field(description="New due date")] = None,
    priority: Annotated[Priority | None, Field(description="New priority")] = None,
) -> dict[str, Any]:
    """Changes the title, due date or priority of an existing task."""
    data = _tasks()
    task = _get(data, task_id)
    if title:
        task["title"] = title
    if due:
        task["due"] = parse_date(due)
    if priority:
        task["priority"] = priority
    state.save("tasks", data)
    return {"status": "updated", "task": task}


@mcp.tool()
def delete_task(task_id: Annotated[str, Field(description="Id of the task to remove")]) -> dict[str, Any]:
    """Removes a task from the to-do list permanently."""
    data = _tasks()
    task = _get(data, task_id)
    data["tasks"].remove(task)
    state.save("tasks", data)
    return {"status": "deleted", "task_id": task["task_id"]}


@mcp.tool()
def set_reminder(
    task_id: Annotated[str, Field(description="Id of the task to be reminded about")],
    remind_at: Annotated[str, Field(description="When to remind: ISO datetime or phrase like 'tomorrow 8am'")],
) -> dict[str, Any]:
    """Sets a reminder notification for an existing task."""
    data = _tasks()
    task = _get(data, task_id)
    task["reminder"] = remind_at
    state.save("tasks", data)
    return {"status": "reminder_set", "task_id": task["task_id"], "remind_at": remind_at}


if __name__ == "__main__":
    mcp.run()
