"""YAML experiment configs with `base:` inheritance and dotted CLI overrides.

A config file may name a parent with ``base: other.yaml``; the child is deep-merged
on top of the parent. Overrides such as ``retrieval.rerank.enabled=false`` are parsed
as YAML scalars and applied last.
"""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from typing import Any

import yaml

from core.paths import CONFIGS


def deep_merge(base: dict, override: dict) -> dict:
    out = copy.deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = deep_merge(out[key], value)
        else:
            out[key] = copy.deepcopy(value)
    return out


def resolve_config_path(name_or_path: str | Path) -> Path:
    p = Path(name_or_path)
    if p.exists():
        return p
    for candidate in (CONFIGS / p, CONFIGS / f"{p}.yaml"):
        if candidate.exists():
            return candidate
    raise FileNotFoundError(f"config not found: {name_or_path}")


def load_config(name_or_path: str | Path, overrides: list[str] | None = None) -> dict[str, Any]:
    path = resolve_config_path(name_or_path)
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    parent = raw.pop("base", None)
    if parent:
        cfg = deep_merge(load_config(path.parent / parent), raw)
    else:
        cfg = raw
    # A child never inherits its parent's name.
    cfg["name"] = raw.get("name", path.stem)
    for ov in overrides or []:
        apply_override(cfg, ov)
    return cfg


def apply_override(cfg: dict, override: str) -> None:
    key, _, value = override.partition("=")
    if not _:
        raise ValueError(f"override must look like a.b=value, got {override!r}")
    node = cfg
    parts = key.strip().split(".")
    for part in parts[:-1]:
        node = node.setdefault(part, {})
    node[parts[-1]] = yaml.safe_load(value)


def get(cfg: dict, dotted: str, default: Any = None) -> Any:
    node: Any = cfg
    for part in dotted.split("."):
        if not isinstance(node, dict) or part not in node:
            return default
        node = node[part]
    return node


def config_hash(cfg: dict) -> str:
    blob = json.dumps(cfg, sort_keys=True, default=str).encode()
    return hashlib.sha1(blob).hexdigest()[:10]
