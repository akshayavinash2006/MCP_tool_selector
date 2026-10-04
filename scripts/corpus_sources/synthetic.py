"""Synthetic distractors.

1. ``HARD_NEGATIVES``: hand-designed near-duplicates of executable tools. Each differs
   from its partner in one decisive detail (drafts vs sends, archived vs active notes).
2. ``REAL_CONFUSABLE_PAIRS``: near-duplicate pairs that already exist among real tools.
3. ``generate_template_distractors``: seeded CRUD-style tools over enterprise/campus
   entities, used to fill the corpus up to the target size.
"""

from __future__ import annotations

import random
from typing import Any

from scripts.corpus_sources.dsl import params_to_schema

# (server, prefix, name, description, params_dsl, partner_tool_id, why_confusable)
HARD_NEGATIVES: list[tuple[str, str, str, str, str, str, str]] = [
    ("mail-scheduler", "mailsched", "schedule_email_send", "Schedules an email to be sent automatically at a future date and time.",
     "to*:array<string>:Recipients; subject*:string:Subject; body*:string:Body; send_at*:string:Datetime to send",
     "gmail.send_email", "sends later instead of now"),
    ("campus-planner", "planner", "create_task_template", "Creates a reusable task template (checklist blueprint) that can be instantiated later; it does not add a task to the to-do list.",
     "name*:string:Template name; steps:array<string>:Checklist steps", "tasks.create_task", "template, not a task"),
    ("device-clock", "clock", "set_alarm", "Sets an alarm on the phone's clock app to ring at a specific time.",
     "time*:string:Alarm time HH:MM; label:string:Alarm label; repeat:array<string>:Weekdays", "tasks.set_reminder", "device alarm, not a task reminder"),
    ("notes-archive", "notesarchive", "search_archived_notes", "Searches only archived notes from previous semesters by keyword.",
     "query*:string:Keywords; semester:integer:Semester number", "notes.search_notes", "archived notes only"),
    ("campus-portal", "campus", "get_classes_for_week", "Returns the full weekly timetable grid for a section as a table of all days.",
     "section*:string:Section; week_start:string:Monday of the week", "timetable.get_classes_for_day", "whole week vs one day"),
    ("campus-portal", "campus", "get_exam_results", "Returns published marks and grades from past exams for a student.",
     "usn*:string:University seat number; exam:string:Exam name", "timetable.get_exam_schedule", "results vs schedule"),
    ("campus-portal", "campus", "get_faculty_contact", "Returns the email address, phone extension and cabin of a faculty member.",
     "faculty_name*:string:Name", "timetable.get_faculty_office_hours", "contact details vs office hours"),
    ("desktop-widgets", "widgets", "create_sticky_note", "Creates a sticky note on the desktop home-screen widget.",
     "text*:string:Note text; color:string[yellow|pink|blue]:Color", "notes.create_note", "desktop sticky note vs study note"),
    ("notes-history", "noteshistory", "read_note_versions", "Returns the revision history (previous versions) of a note, not its current content.",
     "note_id*:string:Note id", "notes.read_note", "history vs current content"),
    ("campus-planner", "planner", "reopen_task", "Reopens a task that was previously marked as completed.",
     "task_id*:string:Task id", "tasks.complete_task", "opposite state change"),
    ("campus-planner", "planner", "archive_task", "Archives a task so it is hidden from the list without being deleted.",
     "task_id*:string:Task id", "tasks.delete_task", "archive vs delete"),
    ("env-data", "envdata", "get_pollen_count", "Returns pollen levels and allergy risk for a city.",
     "city*:string:City", "utility.get_air_quality", "pollen vs pollution"),
    ("gitlab", "gitlab", "create_merge_request", "Creates a merge request in a GitLab project.",
     "project_id*:string:Project; source_branch*:string:Source; target_branch*:string:Target; title*:string:Title", "github.create_pull_request", "GitLab vs GitHub"),
    ("feeds", "feeds", "fetch_rss_feed", "Fetches and parses an RSS or Atom feed and returns its latest entries.",
     "feed_url*:string:Feed URL; limit:integer:Max entries", "fetch.fetch", "feed parser vs page fetch"),
    ("mail-tools", "mailtools", "search_email_attachments", "Searches only the attachments of emails by file name or type.",
     "filename*:string:File name pattern; file_type:string:e.g. pdf", "gmail.search_emails", "attachments only"),
    ("campus-portal", "campus", "find_free_classrooms", "Finds empty classrooms that can be booked at a given time.",
     "day*:string:Day; time*:string:Time slot; capacity:integer:Seats needed", "timetable.find_free_slots", "rooms vs free periods"),
    ("astro", "astro", "get_moon_phase", "Returns the moon phase and moonrise/moonset times for a date.",
     "date*:string:Date; city:string:City", "utility.get_sunrise_sunset", "moon vs sun"),
    ("docs-review", "docsreview", "suggest_edits", "Suggests edits to a document as tracked changes without modifying the file.",
     "path*:string:Document path; instructions*:string:What to change", "filesystem.edit_file", "suggest vs apply"),
    ("bigquery", "bigquery", "describe_dataset", "Describes the tables in a BigQuery dataset.",
     "dataset_id*:string:Dataset id", "sqlite.describe_table", "BigQuery dataset vs SQLite table"),
    ("campus-portal", "campus", "list_campus_events", "Lists college fests, workshops and club events happening on campus.",
     "from_date:string:From; category:string:Event category", "timetable.list_calendar_events", "campus events vs personal calendar"),
    ("notes-share", "notesshare", "share_note", "Shares a note with classmates by generating a view link.",
     "note_id*:string:Note id; emails:array<string>:Classmates", "notes.append_to_note", "share vs edit"),
    ("currency-history", "fxhistory", "get_historical_exchange_rate", "Returns the exchange rate between two currencies on a past date.",
     "base*:string:Base currency; target*:string:Target currency; date*:string:Past date", "utility.get_exchange_rate", "historical vs current rate"),
    ("mail-scheduler", "mailsched", "send_bulk_email", "Sends the same email to a mailing list of many recipients.",
     "list_id*:string:Mailing list; subject*:string:Subject; body*:string:Body", "gmail.send_email", "bulk list vs individual email"),
    ("weather-radar", "radar", "get_rain_radar", "Returns a rain radar map image URL for a region.",
     "region*:string:Region", "utility.get_weather_forecast", "radar image vs forecast"),
]

# Real tool pairs that are confusable with each other.
REAL_CONFUSABLE_PAIRS: list[tuple[str, str, str]] = [
    ("gmail.send_email_draft", "gmail.send_email", "draft vs send"),
    ("utility.convert_currency", "utility.get_exchange_rate", "convert an amount vs quote a rate"),
    ("utility.get_current_weather", "utility.get_weather_forecast", "now vs future"),
    ("filesystem.read_file", "filesystem.read_multiple_files", "one vs many"),
    ("sqlite.read_query", "sqlite.write_query", "select vs modify"),
    ("tasks.list_tasks", "tasks.get_tasks_due", "all vs due soon"),
    ("timetable.schedule_calendar_event", "gcal.create_event", "personal calendar vs Google Calendar"),
    ("tasks.create_task", "todoist.add_task", "local tracker vs Todoist"),
    ("utility.get_weather_forecast", "owm.get_daily_forecast", "same capability, different provider"),
    ("filesystem.search_files", "gdrive.search_files", "same name, local vs Drive"),
    ("github.create_issue", "jira.create_issue", "same name, GitHub vs Jira"),
    ("notes.search_notes", "notion.search_pages", "study notes vs Notion"),
    ("gmail.send_email", "slack.post_message", "email vs chat"),
]

# (server, prefix, entity, plural, system description, fields (name, type, desc), extra actions, tags)
ENTITIES: list[tuple[str, str, str, str, str, list[tuple[str, str, str]], list[str], list[str]]] = [
    ("salesforce-crm", "crm", "lead", "leads", "the CRM", [("company", "string", "Company name"), ("status", "string", "Lead status"), ("owner", "string", "Sales owner")], ["assign", "convert"], ["sales"]),
    ("salesforce-crm", "crm", "contact", "contacts", "the CRM", [("email", "string", "Email"), ("phone", "string", "Phone"), ("account", "string", "Account name")], [], ["sales"]),
    ("salesforce-crm", "crm", "deal", "deals", "the sales pipeline", [("amount", "number", "Deal value"), ("stage", "string", "Pipeline stage"), ("close_date", "string", "Expected close date")], ["assign"], ["sales"]),
    ("hr-portal", "hr", "employee", "employees", "the HR system", [("department", "string", "Department"), ("designation", "string", "Job title"), ("manager", "string", "Reporting manager")], [], ["hr"]),
    ("hr-portal", "hr", "leave_request", "leave_requests", "the HR leave module", [("start_date", "string", "First day"), ("end_date", "string", "Last day"), ("leave_type", "string", "Casual, sick or earned")], ["approve"], ["hr"]),
    ("payroll", "payroll", "payslip", "payslips", "the payroll system", [("employee_id", "string", "Employee"), ("month", "string", "Pay month"), ("gross", "number", "Gross pay")], [], ["hr", "finance"]),
    ("inventory-mgr", "inventory", "stock_item", "stock_items", "the inventory system", [("sku", "string", "Stock keeping unit"), ("quantity", "integer", "Units on hand"), ("warehouse", "string", "Warehouse code")], [], ["inventory"]),
    ("logistics", "logistics", "shipment", "shipments", "the logistics platform", [("origin", "string", "Origin"), ("destination", "string", "Destination"), ("carrier", "string", "Carrier")], ["assign"], ["logistics"]),
    ("helpdesk", "helpdesk", "support_ticket", "support_tickets", "the helpdesk", [("subject", "string", "Ticket subject"), ("priority", "string", "Priority"), ("requester", "string", "Customer email")], ["assign", "escalate"], ["support"]),
    ("billing", "billing", "invoice", "invoices", "the billing system", [("customer", "string", "Customer"), ("amount", "number", "Amount due"), ("due_date", "string", "Due date")], ["approve", "send"], ["finance"]),
    ("billing", "billing", "subscription", "subscriptions", "the billing system", [("plan", "string", "Plan name"), ("customer", "string", "Customer"), ("renewal_date", "string", "Renewal date")], ["cancel"], ["finance"]),
    ("mailchimp", "marketing", "campaign", "campaigns", "the marketing platform", [("audience", "string", "Audience segment"), ("subject_line", "string", "Subject line"), ("send_time", "string", "Scheduled send time")], ["send"], ["marketing"]),
    ("analytics", "analytics", "dashboard", "dashboards", "the analytics tool", [("title", "string", "Dashboard title"), ("data_source", "string", "Data source"), ("refresh_interval", "string", "Refresh schedule")], ["share"], ["analytics"]),
    ("wordpress-cms", "cms", "blog_post", "blog_posts", "the CMS", [("title", "string", "Post title"), ("body", "string", "Post body"), ("tags", "array", "Tags")], ["publish"], ["content"]),
    ("moodle-lms", "moodle", "quiz", "quizzes", "the Moodle LMS", [("course", "string", "Course"), ("open_date", "string", "Opens at"), ("time_limit_minutes", "integer", "Time limit")], ["publish"], ["education"]),
    ("moodle-lms", "moodle", "forum_post", "forum_posts", "the Moodle course forum", [("course", "string", "Course"), ("title", "string", "Post title"), ("message", "string", "Message")], [], ["education"]),
    ("library-mgmt", "library", "book_loan", "book_loans", "the library system", [("book_id", "string", "Book"), ("member_id", "string", "Library member"), ("due_date", "string", "Return date")], ["renew"], ["education"]),
    ("hospital-his", "clinic", "appointment", "appointments", "the hospital system", [("patient_id", "string", "Patient"), ("doctor", "string", "Doctor"), ("slot", "string", "Time slot")], ["cancel"], ["health"]),
    ("fleet", "fleet", "vehicle", "vehicles", "the fleet tracker", [("registration", "string", "Registration number"), ("driver", "string", "Driver"), ("status", "string", "Status")], ["assign"], ["logistics"]),
    ("venue-booking", "venues", "venue_booking", "venue_bookings", "the venue booking system", [("venue", "string", "Venue"), ("date", "string", "Date"), ("attendees", "integer", "Headcount")], ["approve", "cancel"], ["events"]),
    ("legal-docs", "legal", "contract", "contracts", "the contract repository", [("counterparty", "string", "Counterparty"), ("effective_date", "string", "Effective date"), ("value", "number", "Contract value")], ["approve"], ["legal"]),
    ("procurement", "procurement", "purchase_order", "purchase_orders", "the procurement system", [("vendor", "string", "Vendor"), ("total", "number", "Order total"), ("delivery_date", "string", "Delivery date")], ["approve"], ["finance"]),
    ("access-control", "access", "access_badge", "access_badges", "the building access system", [("holder", "string", "Badge holder"), ("zones", "array", "Allowed zones"), ("expiry", "string", "Expiry date")], ["revoke"], ["security"]),
    ("iot-hub", "iothub", "sensor", "sensors", "the IoT hub", [("device_type", "string", "Sensor type"), ("location", "string", "Installed location"), ("threshold", "number", "Alert threshold")], [], ["iot"]),
    ("property-portal", "property", "listing", "listings", "the real-estate portal", [("city", "string", "City"), ("rent", "number", "Monthly rent"), ("bedrooms", "integer", "Bedrooms")], ["publish"], ["real-estate"]),
    ("insurance", "insurance", "claim", "claims", "the insurance claims system", [("policy_number", "string", "Policy"), ("amount", "number", "Claim amount"), ("incident_date", "string", "Incident date")], ["approve"], ["insurance"]),
    ("surveys", "surveys", "survey", "surveys", "the survey tool", [("title", "string", "Survey title"), ("questions", "array", "Questions"), ("close_date", "string", "Closes on")], ["publish"], ["research"]),
    ("hostel-mgmt", "hostel", "room_allocation", "room_allocations", "the hostel management system", [("student_usn", "string", "Student USN"), ("block", "string", "Hostel block"), ("room_number", "string", "Room")], ["approve"], ["campus"]),
    ("club-portal", "clubs", "club_membership", "club_memberships", "the student club portal", [("club", "string", "Club name"), ("student_usn", "string", "Student USN"), ("role", "string", "Member role")], ["approve"], ["campus"]),
    ("expense-tracker", "expenses", "expense_report", "expense_reports", "the expense management tool", [("employee", "string", "Submitter"), ("total", "number", "Total amount"), ("category", "string", "Category")], ["approve"], ["finance"]),
    ("recruiting-ats", "ats", "candidate", "candidates", "the applicant tracking system", [("name", "string", "Candidate name"), ("position", "string", "Role applied for"), ("stage", "string", "Interview stage")], ["assign"], ["hr"]),
    ("asset-mgmt", "assets", "it_asset", "it_assets", "the IT asset register", [("asset_tag", "string", "Asset tag"), ("assigned_to", "string", "User"), ("category", "string", "Laptop, monitor, etc.")], ["assign"], ["it"]),
]

TEMPLATES: dict[str, list[str]] = {
    "create": ["Creates a new {e} in {sys} with the given {f0} and {f1}.", "Adds a {e} record to {sys}."],
    "get": ["Retrieves a single {e} from {sys} by its id.", "Fetches full details of one {e} stored in {sys}."],
    "list": ["Lists {p} in {sys}, optionally filtered by {f0}.", "Returns a paginated list of {p} from {sys}."],
    "update": ["Updates the {f0} or {f1} of an existing {e} in {sys}.", "Modifies fields on a {e} record in {sys}."],
    "delete": ["Permanently deletes a {e} from {sys}.", "Removes a {e} record from {sys}."],
    "search": ["Searches {p} in {sys} by keyword across {f0} and {f1}.", "Full-text search over {p} stored in {sys}."],
    "export": ["Exports {p} from {sys} to a CSV or PDF file.", "Downloads a report of {p} from {sys} as a spreadsheet."],
    "archive": ["Archives a {e} in {sys} so it no longer appears in active views.", "Moves a {e} to the archive in {sys}."],
    "approve": ["Approves a pending {e} in {sys}.", "Marks a {e} as approved in {sys} and notifies the requester."],
    "assign": ["Assigns a {e} in {sys} to a team member.", "Changes the owner of a {e} in {sys}."],
    "convert": ["Converts a {e} in {sys} into a customer account and opportunity."],
    "escalate": ["Escalates a {e} in {sys} to the next support tier."],
    "send": ["Sends a {e} from {sys} to its recipients."],
    "cancel": ["Cancels a {e} in {sys}."],
    "share": ["Shares a {e} from {sys} with other users."],
    "publish": ["Publishes a draft {e} in {sys} so it becomes visible."],
    "renew": ["Renews a {e} in {sys}, extending its due date."],
    "revoke": ["Revokes a {e} in {sys} immediately."],
}
BASE_ACTIONS = ["create", "get", "list", "update", "delete", "search", "export", "archive"]


def _human(s: str) -> str:
    return s.replace("_", " ")


def _params(action: str, entity: str, fields: list[tuple[str, str, str]]) -> dict[str, Any]:
    idp = f"{entity}_id*:string:Id of the {_human(entity)}"
    def f(name, typ, desc, req=False):
        t = "array<string>" if typ == "array" else typ
        return f"{name}{'*' if req else ''}:{t}:{desc}"
    if action == "create":
        dsl = "; ".join(f(n, t, d, i == 0) for i, (n, t, d) in enumerate(fields))
    elif action == "list":
        dsl = f(*fields[0]) + "; limit:integer:Maximum results; page:integer:Page number"
    elif action == "update":
        dsl = idp + "; " + "; ".join(f(n, t, d) for n, t, d in fields)
    elif action == "search":
        dsl = "query*:string:Search keywords; limit:integer:Maximum results"
    elif action == "export":
        dsl = "format*:string[csv|pdf|xlsx]:Export format; " + f(*fields[0])
    elif action == "assign":
        dsl = idp + "; assignee*:string:User to assign"
    else:
        dsl = idp
    return params_to_schema(dsl)


def generate_template_distractors(n: int, seed: int = 13, exclude_ids: set[str] | None = None) -> list[dict[str, Any]]:
    """Generate ``n`` seeded CRUD-style tools. Deterministic for a given seed."""
    rng = random.Random(seed)
    exclude_ids = exclude_ids or set()
    pool: list[dict[str, Any]] = []
    for server, prefix, entity, plural, sys, fields, extra, tags in ENTITIES:
        for action in BASE_ACTIONS + extra:
            obj = plural if action in ("list", "search", "export") else entity
            name = f"{action}_{obj}"
            tool_id = f"{prefix}.{name}"
            if tool_id in exclude_ids:
                continue
            tmpl = rng.choice(TEMPLATES[action])
            desc = tmpl.format(e=_human(entity), p=_human(plural), sys=sys, f0=_human(fields[0][0]), f1=_human(fields[1][0]))
            pool.append({
                "tool_id": tool_id, "name": name, "server": server, "source": "synthetic", "description": desc,
                "input_schema": _params(action, entity, fields), "tags": list(tags), "is_mock": True, "synthetic_queries": [],
            })
    rng.shuffle(pool)
    if n > len(pool):
        raise ValueError(f"asked for {n} template distractors but only {len(pool)} are available")
    return sorted(pool[:n], key=lambda r: r["tool_id"])


def hard_negative_records() -> list[dict[str, Any]]:
    out = []
    for server, prefix, name, desc, params, _partner, _why in HARD_NEGATIVES:
        out.append({
            "tool_id": f"{prefix}.{name}", "name": name, "server": server, "source": "synthetic", "description": desc,
            "input_schema": params_to_schema(params), "tags": ["hard-negative"], "is_mock": True, "synthetic_queries": [],
        })
    return out


LLM_DISTRACTOR_PROMPT = """You write realistic MCP tool definitions used as distractors in a retrieval benchmark.
Given this real tool:
{tool}
Write ONE different tool that a retriever could easily confuse with it, but which does something subtly different
(e.g. drafts instead of sends, a different provider, a different time range, archived items only).
Answer with only JSON: {{"server": str, "name": snake_case str, "description": one sentence, "params": {{"param": "type: description"}}}}"""


def generate_llm_distractors(llm, seeds: list[dict[str, Any]], n: int, exclude_ids: set[str]) -> list[dict[str, Any]]:
    """Ask an LLM for near-duplicate distractors of real tools (optional corpus mode)."""
    import json
    import re

    out: list[dict[str, Any]] = []
    for rec in seeds:
        if len(out) >= n:
            break
        prompt = LLM_DISTRACTOR_PROMPT.format(tool=json.dumps({"name": rec["name"], "description": rec["description"]}))
        text = llm.complete(prompt)
        m = re.search(r"\{.*\}", text, re.S)
        if not m:
            continue
        try:
            spec = json.loads(m.group(0))
            name = re.sub(r"\W+", "_", spec["name"].lower()).strip("_")
            prefix = re.sub(r"\W+", "", spec.get("server", "gen").lower())[:16] or "gen"
            tool_id = f"{prefix}.{name}"
            if tool_id in exclude_ids:
                continue
            props = {k: {"type": (v.split(":")[0].strip() if v.split(":")[0].strip() in ("string", "integer", "number", "boolean") else "string"),
                         "description": v.split(":", 1)[-1].strip()} for k, v in spec.get("params", {}).items()}
            out.append({"tool_id": tool_id, "name": name, "server": spec.get("server", "generated"), "source": "synthetic",
                        "description": spec["description"], "input_schema": {"type": "object", "properties": props},
                        "tags": ["llm-generated"], "is_mock": True, "synthetic_queries": []})
            exclude_ids.add(tool_id)
        except (KeyError, ValueError, AttributeError):
            continue
    return out
