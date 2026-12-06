
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

MODELS = ("qwen3-14b", "deepseek-r1-0528", "gpt-oss-20b")
PROMPTS = (
    "activity_extractor",
    "progress_classifier",
    "rule_validator",
    "management_summariser",
)

def run(command):
    subprocess.run(command, cwd=ROOT, check=True)

def main():
    os.environ.setdefault("API_TIMEOUT", "600")

    golden = ROOT / "data" / "golden_set.jsonl"
    if not golden.exists():
        raise FileNotFoundError("Reviewed Golden Set is missing.")

    cases = [
        json.loads(line)
        for line in golden.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    if len(cases) != 99:
        raise ValueError(
            f"Expected 99 reviewed cases, found {len(cases)}. Stopping."
        )

    print(f"Using frozen Golden Set: {len(cases)} cases")

    run([sys.executable, "token_count.py"])
    run([
        sys.executable, "-m", "unittest",
        "discover", "-s", "tests", "-v"
    ])
    run([
        sys.executable,
        "models/test_ollama_connection/test_ollama_connection.py"
    ])

    for model in MODELS:
        for prompt in PROMPTS:
            run([
                sys.executable, "-m", "eval.evaluate",
                "--model", model,
                "--prompt-id", prompt
            ])

    # Required classifier v1.0.0 baseline, in addition to v1.1.0
    run([
        sys.executable, "-m", "eval.evaluate",
        "--model", "gpt-oss-20b",
        "--prompt-id", "progress_classifier",
        "--prompt-version", "1.0.0"
    ])

if __name__ == "__main__":
    main()
