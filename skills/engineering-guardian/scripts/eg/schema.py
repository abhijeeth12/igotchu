"""Minimal JSON-Schema subset validator (type, required, enum, properties, items,
additionalProperties=false, minItems, pattern) so schemas are enforced without dependencies."""
from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, List

from .util import skill_dir

TYPES = {"object": dict, "array": list, "string": str, "integer": int, "number": (int, float), "boolean": bool, "null": type(None)}


def validate(instance: Any, schema: Dict, path: str = "$", root: Dict = None) -> List[str]:
    root = root or schema
    if "$ref" in schema and schema["$ref"].startswith("#/"):
        target = root
        for part in schema["$ref"][2:].split("/"):
            target = target[part]
        schema = target
    errs: List[str] = []
    t = schema.get("type")
    if t:
        types = t if isinstance(t, list) else [t]
        if not any(isinstance(instance, TYPES[x]) and not (x in ("integer", "number") and isinstance(instance, bool)) for x in types):
            return [f"{path}: expected {t}, got {type(instance).__name__}"]
    if "enum" in schema and instance not in schema["enum"]:
        errs.append(f"{path}: {instance!r} not in {schema['enum']}")
    if isinstance(instance, str) and "pattern" in schema and not re.search(schema["pattern"], instance):
        errs.append(f"{path}: {instance!r} does not match {schema['pattern']}")
    if isinstance(instance, dict):
        for k in schema.get("required", []):
            if k not in instance:
                errs.append(f"{path}: missing required '{k}'")
        props = schema.get("properties", {})
        for k, v in instance.items():
            if k in props:
                errs += validate(v, props[k], f"{path}.{k}", root)
            elif schema.get("additionalProperties") is False:
                errs.append(f"{path}: unexpected property '{k}'")
    if isinstance(instance, list):
        if len(instance) < schema.get("minItems", 0):
            errs.append(f"{path}: needs at least {schema['minItems']} items")
        if "items" in schema:
            for i, v in enumerate(instance):
                errs += validate(v, schema["items"], f"{path}[{i}]", root)
    return errs


def load_schema(name: str) -> Dict:
    with open(os.path.join(skill_dir(), "schemas", name), encoding="utf-8") as fh:
        return json.load(fh)
