# PCAM ZG516 Assignment 2 - Individual Part B

## Versioned Prompt Registry with Schema-Validated Evaluation and Model Migration

This project implements a simulated BIW process-engineering workflow:
`activity_extractor -> progress_classifier -> rule_validator -> management_summariser`.
All source records and business rules are synthetic coursework assumptions.
They are not real organisational data or an approved company standard.

## Prompt registry

| Prompt | Version evaluated | Tokens |
|---|---:|---:|
| Activity extractor | 1.0.1 | 1,361 |
| Progress classifier | 1.1.0 | 1,117 |
| Rule validator | 1.0.1 | 1,386 |
| Management summariser | 1.0.0 | 932 |
| **Total** | | **4,796** |

Counts use the pinned Qwen3-14B tokenizer. Every latest prompt exceeds 500 tokens.
The progress classifier retains v1.0.0 as a version-comparison baseline.

## Golden Set and data provenance

The reviewed Golden Set contains 99 schema-validated prompt-stage cases derived
from 27 synthetic source updates: 36 normal, 42 edge and 21 adversarial cases.
Expected extractor labels were authored for these synthetic examples; downstream
targets were generated from the deterministic coursework rules. The labels have
not been independently approved by BIW domain experts. Review-sheet decisions
remain Pending. See `data/DATA_STATEMENT.md`.

## Model configuration and evaluation environment

Inference was performed locally through Ollama in a Kaggle environment with
two NVIDIA T4 GPUs. Quantisation was verified with `ollama show`.

| Registry alias | Actual Ollama tag | Quantisation |
|---|---|---|
| `deepseek-r1-0528` | `deepseek-r1:8b` | Q4_K_M |
| `qwen3-14b` | `qwen3:8b` | Q4_K_M |
| `gpt-oss-20b` | `gpt-oss:20b` | MXFP4 |

The alias `qwen3-14b` maps to the actual evaluated tag `qwen3:8b`.
Configured API token costs are zero for local Ollama calls; hardware,
electricity and infrastructure costs are not included.

## Evaluation completed

The main matrix contains 99 cases evaluated with each of three model families
(297 model-case evaluations). An additional 24-case classifier v1.0.0 baseline
was evaluated with GPT-OSS for comparison with v1.1.0.

The repository contains 13 per-run JSON summaries and 13 per-case CSV files.
They record first-pass and post-repair schema validity, task metrics, P50/P95
latency, average input/output tokens, estimated API cost and per-case results.

Rule Validator coverage after repair was 14/24 valid cases for DeepSeek,
22/24 for Qwen and 24/24 for GPT-OSS. Interpret task metrics with these
valid-case denominators; do not treat the first two as full-coverage results.

## Classifier version comparison

GPT-OSS was evaluated on the same 24 Golden Set cases with classifier v1.0.0
and v1.1.0. First-pass schema validity increased from 87.5% to 100%;
post-repair validity remained 100%; repair attempts decreased from 3 to 0.
Audited activity-level status accuracy remained 100%. The updated prompt
used more input tokens on average. This version comparison was not run
for the other two model families.

## Model selection and failure analysis

Evidence-based per-prompt recommendations are documented in
`docs/model_use_case_selection.md`. They are specific to this synthetic
Golden Set and are not production performance claims.

`docs/failure_analysis.md` annotates three observed examples: a case-sensitive
extraction mismatch, a future-date classification error and a validator repair
that returned a schema definition instead of a result instance.
`docs/reflection.md` records the project reflection and limitations.

## Reproduction

From the project root, with dependencies installed, Ollama running and all
three model tags available, execute:

```bash
python -m eval.run_all
```

The runner uses the frozen reviewed Golden Set and does not call
`build_golden.py`. It runs token counting, unit tests, the Ollama connection
check and the model evaluation matrix, including the GPT-OSS classifier
v1.0.0 baseline. Evaluation output filenames are deterministic; a rerun
overwrites corresponding CSV and summary files. Back up `eval/results/`
before rerunning if you need to preserve the current results.

Generate the PDF using `python generate_report.py` after the results are present.
Inspect the PDF and verify that it is no more than eight pages.

## Project structure

- `registry/prompts/` - versioned YAML prompt templates.
- `registry/registry.py` - prompt registry API and version resolution.
- `schemas/biw.py` - Pydantic schemas and business-rule validation.
- `data/` - synthetic source data, Golden Set and data statement.
- `eval/` - evaluation, metrics and reproducible runner.
- `eval/results/` - per-case CSVs and JSON summaries.
- `models/config.yaml` - local model tags, endpoint and quantisation.
- `docs/` - model selection, failure analysis and reflection.
- `report.pdf` - individual Part B report.

## AI-use declaration

ChatGPT and the VS Code AI coding assistant were used to support learning,
debugging, code development, synthetic example drafting, test development,
evaluation interpretation and report preparation. The student is responsible
for reviewing and understanding the submitted code, prompts, schemas, labels,
results and conclusions, and for ensuring this declaration accurately reflects
the tools used.
