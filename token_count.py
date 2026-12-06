"""Count latest prompt templates with the pinned Qwen3-14B tokenizer."""
from __future__ import annotations

from pathlib import Path

import yaml
from huggingface_hub import hf_hub_download
from tokenizers import Tokenizer

from registry.registry import PROMPT_DIR

TOKENIZER_REPO = "Qwen/Qwen3-14B"
TOKENIZER_REVISION = "40c069824f4251a91eefaf281ebe4c544efd3e18"


def count_latest_templates() -> dict[str, dict[str, int | str]]:
    tokenizer_path = hf_hub_download(
        repo_id=TOKENIZER_REPO,
        filename="tokenizer.json",
        revision=TOKENIZER_REVISION,
        local_dir=Path.home() / ".cache" / "biw-prompt-registry" / "qwen3-14b",
    )
    tokenizer = Tokenizer.from_file(tokenizer_path)

    latest: dict[str, tuple[tuple[int, int, int], dict]] = {}
    for path in sorted(PROMPT_DIR.glob("*.yaml")):
        metadata = yaml.safe_load(path.read_text(encoding="utf-8"))
        version = tuple(int(part) for part in metadata["version"].split("."))
        current = latest.get(metadata["id"])
        if current is None or version > current[0]:
            latest[metadata["id"]] = (version, metadata)

    counts: dict[str, dict[str, int | str]] = {}
    for prompt_id, (_, metadata) in sorted(latest.items()):
        count = len(tokenizer.encode(metadata["template"]).ids)
        counts[prompt_id] = {"version": metadata["version"], "tokens": count}
    return counts


def main() -> None:
    counts = count_latest_templates()
    print(f"Tokenizer: {TOKENIZER_REPO}@{TOKENIZER_REVISION}")
    print(f"{'prompt':28}{'version':12}{'template tokens':>16}")
    for prompt_id, item in counts.items():
        print(f"{prompt_id:28}{item['version']:12}{item['tokens']:>16}")

    total = sum(int(item["tokens"]) for item in counts.values())
    print(f"{'TOTAL':40}{total:>16}")
    if any(int(item["tokens"]) < 500 for item in counts.values()):
        raise SystemExit("Every latest prompt template must contain at least 500 tokens.")
    if total < 4000:
        raise SystemExit("Latest prompt templates must contain at least 4,000 tokens total.")


if __name__ == "__main__":
    main()
