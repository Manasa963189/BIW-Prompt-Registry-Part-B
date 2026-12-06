"""File-based, versioned prompt registry with schema-backed rendering."""
from __future__ import annotations

import copy
import importlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from jinja2 import Environment, StrictUndefined
from pydantic import BaseModel

PROMPT_DIR = Path(__file__).parent / "prompts"
REQUIRED = {
    "id",
    "version",
    "owner",
    "description",
    "task_type",
    "input_schema",
    "output_schema",
    "template",
    "model_variants",
    "default_params",
    "changelog",
    "created_at",
}
_SEMVER = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")
_env = Environment(undefined=StrictUndefined, trim_blocks=True, lstrip_blocks=True)
_env.filters["json"] = lambda value: json.dumps(
    value, indent=1, ensure_ascii=False, default=str
)


def _semver(version: str) -> tuple[int, int, int]:
    match = _SEMVER.fullmatch(version)
    if not match:
        raise ValueError(f"Invalid semantic version: {version!r}")
    return tuple(int(part) for part in match.groups())


def _load_class(path: str) -> type[BaseModel]:
    try:
        module_name, class_name = path.rsplit(".", 1)
    except ValueError as exc:
        raise ValueError(f"Schema path must be 'module.Class': {path!r}") from exc
    schema = getattr(importlib.import_module(module_name), class_name)
    if not isinstance(schema, type) or not issubclass(schema, BaseModel):
        raise TypeError(f"Schema {path!r} is not a Pydantic BaseModel")
    return schema


def _load_metadata(path: Path) -> dict[str, Any]:
    metadata = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(metadata, dict):
        raise ValueError(f"{path.name} must contain a YAML mapping")
    missing = sorted(REQUIRED - metadata.keys())
    if missing:
        raise ValueError(f"{path.name} missing metadata: {missing}")
    if not isinstance(metadata["id"], str) or not metadata["id"].strip():
        raise ValueError(f"{path.name} has an empty prompt id")
    _semver(metadata["version"])
    for field in ("owner", "description", "task_type", "created_at", "template"):
        if not isinstance(metadata[field], str) or not metadata[field].strip():
            raise ValueError(f"{path.name} has an empty or invalid {field}")
    for field in ("model_variants", "default_params"):
        if not isinstance(metadata[field], dict):
            raise ValueError(f"{path.name} field {field} must be a mapping")
    if not isinstance(metadata["changelog"], list) or not metadata["changelog"]:
        raise ValueError(f"{path.name} changelog must be a non-empty list")
    _load_class(metadata["input_schema"])
    _load_class(metadata["output_schema"])
    return metadata


@dataclass(frozen=True)
class PromptEntry:
    meta: dict[str, Any]
    model: str | None = None

    @property
    def id(self) -> str:
        return self.meta["id"]

    @property
    def version(self) -> str:
        return self.meta["version"]

    @property
    def input_model(self) -> type[BaseModel]:
        return _load_class(self.meta["input_schema"])

    @property
    def output_model(self) -> type[BaseModel]:
        return _load_class(self.meta["output_schema"])

    @property
    def params(self) -> dict[str, Any]:
        params = copy.deepcopy(self.meta["default_params"])
        if self.model:
            variants = self.meta["model_variants"]
            if self.model not in variants:
                raise KeyError(f"{self.id} has no model variant for {self.model!r}")
            params.update(copy.deepcopy(variants[self.model]))
        return params

    def render(self, **variables: Any) -> str:
        variables.setdefault(
            "output_json_schema",
            json.dumps(self.output_model.model_json_schema(), indent=1),
        )
        return _env.from_string(self.meta["template"]).render(**variables)


def _entries() -> list[tuple[Path, dict[str, Any]]]:
    entries = [
        (path, _load_metadata(path))
        for path in sorted(PROMPT_DIR.glob("*.yaml"))
    ]
    seen: set[tuple[str, str]] = set()
    for path, metadata in entries:
        key = (metadata["id"], metadata["version"])
        if key in seen:
            raise ValueError(
                f"Duplicate prompt version {metadata['id']} {metadata['version']} ({path.name})"
            )
        seen.add(key)
    return entries


def list_prompts() -> list[tuple[str, str]]:
    """Return all prompt IDs and versions in deterministic order."""
    entries = [
        (metadata["id"], metadata["version"])
        for _, metadata in _entries()
    ]
    return sorted(entries, key=lambda item: (item[0], _semver(item[1])))


def get(
    prompt_id: str, version: str = "latest", model: str | None = None
) -> PromptEntry:
    """Load a prompt by ID and exact version, or resolve its highest SemVer."""
    candidates = [
        metadata
        for _, metadata in _entries()
        if metadata["id"] == prompt_id
    ]
    if not candidates:
        raise KeyError(f"No prompt with id {prompt_id!r}")
    if version == "latest":
        metadata = max(candidates, key=lambda item: _semver(item["version"]))
    else:
        _semver(version)
        matches = [item for item in candidates if item["version"] == version]
        if not matches:
            raise KeyError(f"{prompt_id!r} has no version {version!r}")
        metadata = matches[0]
    entry = PromptEntry(metadata, model)
    if model is not None:
        entry.params
    return entry
