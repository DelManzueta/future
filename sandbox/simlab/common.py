from __future__ import annotations
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path

class Invalid(ValueError):
    pass

class Pending(Exception):
    def __init__(self, path):
        self.path = str(path)
        super().__init__("Awaiting an external agent response")

def stamp(text):
    try:
        value = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
        if value.tzinfo is None:
            raise ValueError()
        return value.astimezone(timezone.utc)
    except (TypeError, ValueError):
        raise Invalid("Timestamp must include timezone: " + str(text)[:70]) from None

def number(value):
    if isinstance(value, bool):
        raise Invalid("Boolean is not a number")
    try:
        value = float(value)
    except (ValueError, TypeError):
        raise Invalid("Expected a finite number") from None
    if not math.isfinite(value):
        raise Invalid("Expected a finite number")
    return value

def dump(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)

def fingerprint(value):
    return hashlib.sha256(dump(value).encode()).hexdigest()

def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))

def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8")
    temp.replace(path)

def validate(value, schema):
    kind = schema["type"]
    if kind == "object":
        if not isinstance(value, dict) or set(value) != set(schema["properties"]):
            raise Invalid("Unexpected or missing object fields")
        for key, spec in schema["properties"].items():
            validate(value[key], spec)
    elif kind == "array":
        if not isinstance(value, list) or len(value) > 100:
            raise Invalid("Invalid array")
        for item in value:
            validate(item, schema["items"])
    elif kind == "string":
        if not isinstance(value, str) or len(value) > 12000:
            raise Invalid("Invalid text")
    elif kind == "number":
        if not isinstance(value, (int,float)) or isinstance(value,bool):
            raise Invalid("Expected a JSON number")
        number(value)
    else:
        raise Invalid("Unsupported schema")
    if "enum" in schema and value not in schema["enum"]:
        raise Invalid("Value outside allowed choices")
    return value

def obj(properties):
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}

TEXT = {"type": "string"}
TEXTS = {"type": "array", "items": TEXT}
