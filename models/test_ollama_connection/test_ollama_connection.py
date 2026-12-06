"""Verify the local Ollama API and required model tags without inference."""
from __future__ import annotations

import json
from urllib.error import URLError
from urllib.request import urlopen

BASE_URL = "http://localhost:11434"
REQUIRED_MODELS = ("deepseek-r1:8b", "qwen3:8b", "gpt-oss:20b")


def read_local_json(path: str) -> dict:
    url = f"{BASE_URL}{path}"
    try:
        with urlopen(url, timeout=5) as response:
            payload = json.load(response)
    except (TimeoutError, URLError) as exc:
        raise SystemExit(f"Cannot reach the local Ollama API at {url}: {exc}") from exc
    if not isinstance(payload, dict):
        raise SystemExit(f"Ollama returned an invalid response from {url}")
    return payload


def main() -> None:
    version = read_local_json("/api/version").get("version")
    if not version:
        raise SystemExit("Ollama did not provide a version in /api/version")

    installed = read_local_json("/api/tags").get("models")
    if not isinstance(installed, list):
        raise SystemExit("Ollama did not provide a model list in /api/tags")
    installed_names = {
        item.get("name")
        for item in installed
        if isinstance(item, dict) and isinstance(item.get("name"), str)
    }
    missing = [model for model in REQUIRED_MODELS if model not in installed_names]

    print(f"Ollama {version} is reachable at {BASE_URL}.")
    print("Installed model tags:", ", ".join(sorted(installed_names)) or "(none)")
    if missing:
        commands = "; ".join(f"ollama pull {model}" for model in missing)
        raise SystemExit(
            "Required local models are missing; no automatic downloads were started. "
            f"Pull them individually when hardware is adequate: {commands}"
        )
    print("All required local model tags are installed.")


if __name__ == "__main__":
    main()
