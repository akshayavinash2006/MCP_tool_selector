"""Loading and validating the tool corpus, query set and hard-negative pairs."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import jsonschema

from core.paths import HARD_NEGATIVES_JSON, QUERIES_JSON, SCHEMA_DIR, TOOLS_JSON


@dataclass
class Tool:
    tool_id: str
    name: str
    server: str
    source: str
    description: str
    input_schema: dict[str, Any]
    tags: list[str] = field(default_factory=list)
    is_mock: bool = False
    synthetic_queries: list[str] = field(default_factory=list)

    @property
    def fn_name(self) -> str:
        """LLM-facing function name. Function names may not contain dots, so the
        server prefix is joined with a double underscore; both agents use this form."""
        return tool_id_to_fn(self.tool_id)

    @property
    def param_names(self) -> list[str]:
        return list((self.input_schema or {}).get("properties", {}).keys())

    def to_record(self) -> dict[str, Any]:
        return {
            "tool_id": self.tool_id,
            "name": self.name,
            "server": self.server,
            "source": self.source,
            "description": self.description,
            "input_schema": self.input_schema,
            "tags": self.tags,
            "is_mock": self.is_mock,
            "synthetic_queries": self.synthetic_queries,
        }

    def openai_schema(self) -> dict[str, Any]:
        """Function-calling schema shown to the LLM."""
        return {
            "type": "function",
            "function": {
                "name": self.fn_name,
                "description": self.description,
                "parameters": self.input_schema or {"type": "object", "properties": {}},
            },
        }


@dataclass
class Query:
    query_id: str
    text: str
    ground_truth: list[str]
    type: str
    split: str
    verified: bool = False
    expected_args: dict[str, dict[str, Any]] = field(default_factory=dict)

    @property
    def match_any(self) -> bool:
        """Ambiguous queries list several acceptable tools; any one of them counts."""
        return self.type == "ambiguous"


def tool_id_to_fn(tool_id: str) -> str:
    return tool_id.replace(".", "__")


def fn_to_tool_id(fn_name: str) -> str:
    return fn_name.replace("__", ".", 1)


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def load_tools(path: Path = TOOLS_JSON) -> list[Tool]:
    return [Tool(**rec) for rec in _read_json(path)]


def load_queries(path: Path = QUERIES_JSON, split: str | None = None) -> list[Query]:
    qs = [Query(**{k: v for k, v in rec.items() if k in Query.__dataclass_fields__}) for rec in _read_json(path)]
    if split and split != "all":
        qs = [q for q in qs if q.split == split]
    return qs


def load_hard_negatives(path: Path = HARD_NEGATIVES_JSON) -> list[dict[str, Any]]:
    return _read_json(path)


@lru_cache(maxsize=None)
def _schema(name: str) -> dict[str, Any]:
    return _read_json(SCHEMA_DIR / name)


def validate_tools(records: list[dict[str, Any]]) -> list[str]:
    """Return a list of problems (empty when the corpus is valid)."""
    errors: list[str] = []
    validator = jsonschema.Draft202012Validator(_schema("tool.schema.json"))
    seen: set[str] = set()
    for i, rec in enumerate(records):
        for err in validator.iter_errors(rec):
            errors.append(f"tools[{i}] ({rec.get('tool_id')}): {err.message}")
        tid = rec.get("tool_id")
        if tid in seen:
            errors.append(f"duplicate tool_id: {tid}")
        seen.add(tid)
        try:
            jsonschema.Draft202012Validator.check_schema(rec.get("input_schema", {}))
        except jsonschema.SchemaError as exc:
            errors.append(f"{tid}: invalid input_schema: {exc.message}")
        if tid and rec.get("name") and not tid.endswith("." + rec["name"]):
            errors.append(f"{tid}: tool_id must end with .{rec['name']}")
    return errors


def validate_queries(records: list[dict[str, Any]], tool_ids: set[str]) -> list[str]:
    errors: list[str] = []
    validator = jsonschema.Draft202012Validator(_schema("query.schema.json"))
    seen: set[str] = set()
    for i, rec in enumerate(records):
        for err in validator.iter_errors(rec):
            errors.append(f"queries[{i}] ({rec.get('query_id')}): {err.message}")
        if rec.get("query_id") in seen:
            errors.append(f"duplicate query_id: {rec.get('query_id')}")
        seen.add(rec.get("query_id"))
        for gt in rec.get("ground_truth", []):
            if gt not in tool_ids:
                errors.append(f"{rec.get('query_id')}: ground-truth tool {gt} not in corpus")
        for gt in rec.get("expected_args", {}):
            if gt not in rec.get("ground_truth", []):
                errors.append(f"{rec.get('query_id')}: expected_args for non ground-truth tool {gt}")
    return errors
