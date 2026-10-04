"""rvce-timetable: class timetable, exams, faculty office hours and a personal calendar."""

from __future__ import annotations

from typing import Annotated, Any

from mcp.server.fastmcp import FastMCP
from pydantic import Field

from servers import state
from servers.state import parse_date, parse_day

mcp = FastMCP("rvce-timetable")


def _data() -> dict[str, Any]:
    return state.load("timetable")


def _find_course(data: dict, course: str) -> tuple[str, dict] | None:
    c = course.strip().lower()
    for code, info in data["courses"].items():
        if c in (code.lower(), info["name"].lower(), info["short"].lower()) or c in info["name"].lower():
            return code, info
    return None


def _section(section: str) -> str:
    s = (section or "A").strip().upper()
    return s[-1] if s else "A"


@mcp.tool()
def get_classes_for_day(
    day: Annotated[str, Field(description="Weekday name, 'today', 'tomorrow' or an ISO date")],
    section: Annotated[str, Field(description="Class section, e.g. 'A' or 'B'")] = "A",
) -> dict[str, Any]:
    """Returns the list of classes for a given day and section."""
    data = _data()
    weekday = parse_day(day)
    sec = _section(section)
    if sec not in data["sections"]:
        raise ValueError(f"unknown section {section!r}; available: {sorted(data['sections'])}")
    classes = []
    for slot, code in zip(data["slots"], data["sections"][sec].get(weekday, [])):
        if code:
            info = data["courses"][code]
            classes.append({"time": slot, "course_code": code, "course": info["name"], "faculty": info["faculty"], "room": info["room"]})
    return {"day": weekday, "section": sec, "classes": classes}


@mcp.tool()
def get_next_class(
    section: Annotated[str, Field(description="Class section, e.g. 'A'")] = "A",
    after_time: Annotated[str | None, Field(description="24h time HH:MM; defaults to 08:00")] = None,
) -> dict[str, Any]:
    """Returns the next upcoming class today for a section after the given time."""
    today = get_classes_for_day("today", section)
    t = after_time or "08:00"
    for c in today["classes"]:
        if c["time"].split("-")[0] >= t:
            return {"next_class": c, "day": today["day"]}
    return {"next_class": None, "day": today["day"], "message": "No more classes today."}


@mcp.tool()
def find_free_slots(
    day: Annotated[str, Field(description="Weekday name, 'today', 'tomorrow' or an ISO date")],
    section: Annotated[str, Field(description="Class section")] = "A",
) -> dict[str, Any]:
    """Finds free periods with no scheduled class in a section's timetable on a given day."""
    data = _data()
    weekday = parse_day(day)
    row = data["sections"][_section(section)].get(weekday, [])
    free = [slot for i, slot in enumerate(data["slots"]) if i >= len(row) or row[i] is None]
    return {"day": weekday, "section": _section(section), "free_slots": free}


@mcp.tool()
def get_course_info(
    course: Annotated[str, Field(description="Course code (e.g. CS351), full name or short name like DBMS")],
) -> dict[str, Any]:
    """Returns details for a course: full name, credits, faculty and classroom."""
    data = _data()
    found = _find_course(data, course)
    if not found:
        raise ValueError(f"no course matching {course!r}")
    code, info = found
    return {"course_code": code, **info}


@mcp.tool()
def get_exam_schedule(
    course: Annotated[str | None, Field(description="Optional course code or name; omit for all exams")] = None,
) -> dict[str, Any]:
    """Returns upcoming internal exam (CIE) and quiz dates, times, rooms and syllabus."""
    data = _data()
    exams = data["exams"]
    if course:
        found = _find_course(data, course)
        if not found:
            raise ValueError(f"no course matching {course!r}")
        exams = [e for e in exams if e["course"] == found[0]]
    return {"exams": [{**e, "course_name": data["courses"][e["course"]]["name"]} for e in exams]}


@mcp.tool()
def get_faculty_office_hours(
    faculty_name: Annotated[str, Field(description="Faculty member's name or surname")],
) -> dict[str, Any]:
    """Returns when and where a faculty member holds office hours."""
    data = _data()
    q = faculty_name.lower().replace("dr.", "").replace("prof.", "").strip()
    for name, hours in data["office_hours"].items():
        if q and q in name.lower():
            return {"faculty": name, **hours}
    raise ValueError(f"no faculty matching {faculty_name!r}")


@mcp.tool()
def schedule_calendar_event(
    title: Annotated[str, Field(description="Event title")],
    date: Annotated[str, Field(description="ISO date or relative day such as 'friday' or 'tomorrow'")],
    start_time: Annotated[str, Field(description="24h start time HH:MM")] = "10:00",
    duration_minutes: Annotated[int, Field(description="Length of the event in minutes")] = 60,
    with_person: Annotated[str | None, Field(description="Person the meeting is with, if any")] = None,
    location: Annotated[str | None, Field(description="Where the event takes place")] = None,
) -> dict[str, Any]:
    """Creates an event or meeting in the student's personal calendar."""
    data = _data()
    event = {
        "event_id": f"ev_{len(data['events']) + 1:03d}",
        "title": title,
        "date": parse_date(date),
        "start_time": start_time,
        "duration_minutes": int(duration_minutes),
        "with": with_person,
        "location": location,
    }
    data["events"].append(event)
    state.save("timetable", data)
    return {"status": "scheduled", "event": event}


@mcp.tool()
def list_calendar_events(
    date: Annotated[str | None, Field(description="Only events on this date (ISO or relative); omit for all")] = None,
) -> dict[str, Any]:
    """Lists events in the student's personal calendar, optionally for one date."""
    events = _data()["events"]
    if date:
        d = parse_date(date)
        events = [e for e in events if e["date"] == d]
    return {"events": sorted(events, key=lambda e: (e["date"], e["start_time"]))}


if __name__ == "__main__":
    mcp.run()
