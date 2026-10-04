"""A compact notation for writing many tool schemas by hand.

``"city*:string:City name; units:string[metric|imperial]:Unit system; ids:array<string>:Ids"``

``*`` marks a required parameter; ``string[a|b]`` becomes an enum; ``array<T>`` an array.
"""

from __future__ import annotations

from typing import Any

_TYPES = {"string", "integer", "number", "boolean", "object"}


def _type_schema(spec: str) -> dict[str, Any]:
    spec = spec.strip()
    if spec.startswith("array<") and spec.endswith(">"):
        return {"type": "array", "items": _type_schema(spec[6:-1])}
    if "[" in spec and spec.endswith("]"):
        base, enum = spec[:-1].split("[", 1)
        return {"type": base, "enum": enum.split("|")}
    if spec not in _TYPES:
        raise ValueError(f"unknown type {spec!r}")
    return {"type": spec}


def params_to_schema(params: str) -> dict[str, Any]:
    props: dict[str, Any] = {}
    required: list[str] = []
    for chunk in filter(None, (c.strip() for c in params.split(";"))):
        name, type_spec, *desc = chunk.split(":", 2)
        if name.endswith("*"):
            name = name[:-1]
            required.append(name)
        prop = _type_schema(type_spec)
        if desc and desc[0].strip():
            prop["description"] = desc[0].strip()
        props[name] = prop
    schema: dict[str, Any] = {"type": "object", "properties": props}
    if required:
        schema["required"] = required
    return schema
