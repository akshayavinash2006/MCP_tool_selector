"""github: port of the GitHub MCP server. Mocked: all reads and writes hit a local
JSON store, never the real GitHub API."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from mcp.server.fastmcp import FastMCP
from pydantic import Field

from servers import state as store

mcp = FastMCP("github")

Owner = Annotated[str, Field(description="Repository owner (user or organization)")]
Repo = Annotated[str, Field(description="Repository name")]


def _db() -> dict[str, Any]:
    return store.load("github")


def _repo(db: dict, owner: str, repo: str) -> dict:
    key = f"{owner}/{repo}"
    if key not in db["repos"]:
        raise ValueError(f"repository {key} not found")
    return db["repos"][key]


def _issue(db: dict, owner: str, repo: str, number: int) -> dict:
    for i in db["issues"]:
        if i["repo"] == f"{owner}/{repo}" and i["number"] == int(number):
            return i
    raise ValueError(f"issue #{number} not found in {owner}/{repo}")


@mcp.tool()
def create_issue(
    owner: Owner, repo: Repo,
    title: Annotated[str, Field(description="Issue title")],
    body: Annotated[str, Field(description="Issue description")] = "",
    labels: Annotated[list[str] | None, Field(description="Labels to apply")] = None,
) -> dict[str, Any]:
    """Create a new issue in a GitHub repository."""
    db = _db()
    _repo(db, owner, repo)
    number = max([i["number"] for i in db["issues"] if i["repo"] == f"{owner}/{repo}"] + [len(db["pulls"])]) + 1
    issue = {"repo": f"{owner}/{repo}", "number": number, "title": title, "body": body, "state": "open",
             "labels": labels or [], "assignees": [], "comments": []}
    db["issues"].append(issue)
    store.save("github", db)
    return {"status": "created", "issue": issue, "mock": True}


@mcp.tool()
def list_issues(
    owner: Owner, repo: Repo,
    state: Annotated[Literal["open", "closed", "all"], Field(description="Issue state filter")] = "open",
) -> dict[str, Any]:
    """List issues in a GitHub repository with optional state filter."""
    db = _db()
    issues = [i for i in db["issues"] if i["repo"] == f"{owner}/{repo}"]
    if state != "all":
        issues = [i for i in issues if i["state"] == state]
    return {"issues": issues}


@mcp.tool()
def get_issue(owner: Owner, repo: Repo, issue_number: Annotated[int, Field(description="Issue number")]) -> dict[str, Any]:
    """Get the details of a specific issue in a GitHub repository."""
    return _issue(_db(), owner, repo, issue_number)


@mcp.tool()
def update_issue(
    owner: Owner, repo: Repo,
    issue_number: Annotated[int, Field(description="Issue number")],
    title: Annotated[str | None, Field(description="New title")] = None,
    body: Annotated[str | None, Field(description="New body")] = None,
    state: Annotated[Literal["open", "closed"] | None, Field(description="New state")] = None,
    assignees: Annotated[list[str] | None, Field(description="Usernames to assign")] = None,
) -> dict[str, Any]:
    """Update an existing issue's title, body, state or assignees."""
    db = _db()
    issue = _issue(db, owner, repo, issue_number)
    for key, val in (("title", title), ("body", body), ("state", state), ("assignees", assignees)):
        if val is not None:
            issue[key] = val
    store.save("github", db)
    return {"status": "updated", "issue": issue, "mock": True}


@mcp.tool()
def add_issue_comment(
    owner: Owner, repo: Repo,
    issue_number: Annotated[int, Field(description="Issue number")],
    body: Annotated[str, Field(description="Comment text")],
) -> dict[str, Any]:
    """Add a comment to an existing issue."""
    db = _db()
    issue = _issue(db, owner, repo, issue_number)
    issue["comments"].append({"body": body})
    store.save("github", db)
    return {"status": "commented", "issue_number": issue["number"], "mock": True}


@mcp.tool()
def create_pull_request(
    owner: Owner, repo: Repo,
    title: Annotated[str, Field(description="Pull request title")],
    head: Annotated[str, Field(description="Branch containing the changes")],
    base: Annotated[str, Field(description="Branch to merge into")] = "main",
    body: Annotated[str, Field(description="Pull request description")] = "",
) -> dict[str, Any]:
    """Create a new pull request in a GitHub repository."""
    db = _db()
    _repo(db, owner, repo)
    pr = {"repo": f"{owner}/{repo}", "number": len(db["pulls"]) + 100, "title": title, "head": head, "base": base, "body": body, "state": "open"}
    db["pulls"].append(pr)
    store.save("github", db)
    return {"status": "created", "pull_request": pr, "mock": True}


@mcp.tool()
def list_pull_requests(owner: Owner, repo: Repo) -> dict[str, Any]:
    """List pull requests in a GitHub repository."""
    return {"pull_requests": [p for p in _db()["pulls"] if p["repo"] == f"{owner}/{repo}"]}


@mcp.tool()
def search_repositories(query: Annotated[str, Field(description="Search query")]) -> dict[str, Any]:
    """Search for GitHub repositories by keyword."""
    q = query.lower()
    hits = [{"full_name": k, "description": v["description"], "stars": v["stars"], "language": v["language"]}
            for k, v in _db()["repos"].items() if q in k.lower() or q in v["description"].lower()]
    return {"total_count": len(hits), "items": hits}


@mcp.tool()
def get_file_contents(owner: Owner, repo: Repo, path: Annotated[str, Field(description="Path to the file in the repository")]) -> dict[str, Any]:
    """Get the contents of a file or directory from a GitHub repository."""
    files = _repo(_db(), owner, repo)["files"]
    if path not in files:
        raise ValueError(f"{path} not found")
    return {"path": path, "content": files[path]}


@mcp.tool()
def create_or_update_file(
    owner: Owner, repo: Repo,
    path: Annotated[str, Field(description="Path of the file in the repository")],
    content: Annotated[str, Field(description="New file content")],
    message: Annotated[str, Field(description="Commit message")],
    branch: Annotated[str, Field(description="Branch to commit to")] = "main",
) -> dict[str, Any]:
    """Create or update a single file in a GitHub repository with a commit."""
    db = _db()
    r = _repo(db, owner, repo)
    r["files"][path] = content
    r["commits"].append({"sha": f"mock{len(r['commits']):03d}", "message": message, "author": "agent", "date": store.today().isoformat()})
    store.save("github", db)
    return {"status": "committed", "path": path, "branch": branch, "mock": True}


@mcp.tool()
def list_commits(owner: Owner, repo: Repo) -> dict[str, Any]:
    """Get the list of recent commits of a branch in a GitHub repository."""
    return {"commits": list(reversed(_repo(_db(), owner, repo)["commits"]))}


@mcp.tool()
def create_branch(
    owner: Owner, repo: Repo,
    branch: Annotated[str, Field(description="Name of the new branch")],
    from_branch: Annotated[str | None, Field(description="Source branch; defaults to the repo's default branch")] = None,
) -> dict[str, Any]:
    """Create a new branch in a GitHub repository."""
    db = _db()
    r = _repo(db, owner, repo)
    r["branches"].append(branch)
    store.save("github", db)
    return {"status": "created", "branch": branch, "from": from_branch or r["default_branch"], "mock": True}


@mcp.tool()
def fork_repository(owner: Owner, repo: Repo) -> dict[str, Any]:
    """Fork a GitHub repository to your account."""
    db = _db()
    src = _repo(db, owner, repo)
    key = f"akshay-avinash/{repo}"
    db["repos"].setdefault(key, {**src, "stars": 0})
    store.save("github", db)
    return {"status": "forked", "full_name": key, "mock": True}


@mcp.tool()
def search_code(query: Annotated[str, Field(description="Code search query")]) -> dict[str, Any]:
    """Search for code across GitHub repositories."""
    q = query.lower()
    hits = [{"repo": k, "path": p} for k, v in _db()["repos"].items() for p, c in v["files"].items() if q in c.lower() or q in p.lower()]
    return {"total_count": len(hits), "items": hits}


if __name__ == "__main__":
    mcp.run()
