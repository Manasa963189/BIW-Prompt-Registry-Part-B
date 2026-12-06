"""Generate the Part B report PDF from prompt, data, and evaluation assets."""
from __future__ import annotations

import csv
import json
from pathlib import Path
from xml.sax.saxutils import escape

import yaml
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from token_count import TOKENIZER_REPO, TOKENIZER_REVISION, count_latest_templates

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "report.pdf"
PROMPTS = (
    "activity_extractor",
    "progress_classifier",
    "rule_validator",
    "management_summariser",
)
MODELS = (
    ("qwen3-14b", "Qwen", "qwen3:8b"),
    ("deepseek-r1-0528", "DeepSeek", "deepseek-r1:8b"),
    ("gpt-oss-20b", "OpenAI gpt-oss", "gpt-oss:20b"),
)
METRIC_FIELDS = {
    "activity_extractor": ("activity_name_f1", "name F1"),
    "progress_classifier": ("status_macro_f1", "status macro-F1"),
    "rule_validator": ("violation_f1", "violation F1"),
    "management_summariser": ("risk_rouge1_f1", "risk ROUGE-1 F1"),
}
NAVY = colors.HexColor("#17365D")
BLUE = colors.HexColor("#1F4E79")
PALE = colors.HexColor("#EAF0F6")


FONTS_DIR = Path(r"C:\Windows\Fonts")
pdfmetrics.registerFont(TTFont("Calibri", str(FONTS_DIR / "calibri.ttf")))
pdfmetrics.registerFont(TTFont("Calibri-Bold", str(FONTS_DIR / "calibrib.ttf")))
pdfmetrics.registerFont(TTFont("Calibri-Italic", str(FONTS_DIR / "calibrii.ttf")))
pdfmetrics.registerFont(TTFont("Calibri-BoldItalic", str(FONTS_DIR / "calibriz.ttf")))
pdfmetrics.registerFontFamily(
    "Calibri",
    normal="Calibri",
    bold="Calibri-Bold",
    italic="Calibri-Italic",
    boldItalic="Calibri-BoldItalic",
)


def styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "ReportTitle",
            parent=base["Title"],
            fontName="Calibri-Bold",
            fontSize=14,
            leading=17,
            textColor=NAVY,
            alignment=TA_CENTER,
            spaceAfter=5,
        ),
        "subtitle": ParagraphStyle(
            "Subtitle",
            parent=base["Normal"],
            fontName="Calibri",
            fontSize=14,
            leading=17,
            alignment=TA_JUSTIFY,
            spaceAfter=8,
        ),
        "h1": ParagraphStyle(
            "Section",
            parent=base["Heading1"],
            fontName="Calibri-Bold",
            fontSize=14,
            leading=17,
            textColor=NAVY,
            spaceBefore=4,
            spaceAfter=6,
        ),
        "h2": ParagraphStyle(
            "Subsection",
            parent=base["Heading2"],
            fontName="Calibri-Bold",
            fontSize=14,
            leading=17,
            textColor=BLUE,
            spaceBefore=5,
            spaceAfter=3,
        ),
        "body": ParagraphStyle(
            "Body",
            parent=base["BodyText"],
            fontName="Calibri",
            fontSize=14,
            leading=17,
            alignment=TA_JUSTIFY,
            spaceAfter=4,
        ),
        "small": ParagraphStyle(
            "Small",
            parent=base["BodyText"],
            fontName="Calibri",
            fontSize=12,
            leading=15,
            alignment=TA_JUSTIFY,
            spaceAfter=2,
        ),
        "tiny": ParagraphStyle(
            "Tiny",
            parent=base["BodyText"],
            fontName="Calibri",
            fontSize=12,
            leading=15,
            alignment=TA_JUSTIFY,
        ),
        "table_header": ParagraphStyle(
            "TableHeader",
            parent=base["BodyText"],
            fontName="Calibri-Bold",
            fontSize=12,
            leading=15,
            alignment=TA_LEFT,
            textColor=colors.white,
        ),
        "table_cell": ParagraphStyle(
            "TableCell",
            parent=base["BodyText"],
            fontName="Calibri",
            fontSize=12,
            leading=15,
            alignment=TA_LEFT,
        ),
        "center": ParagraphStyle(
            "Center",
            parent=base["BodyText"],
            fontName="Calibri",
            fontSize=12,
            leading=15,
            alignment=TA_CENTER,
        ),
    }


S = styles()


def text(value: object, style: str = "body") -> Paragraph:
    return Paragraph(escape(str(value)), S[style])


def bullet(value: str) -> Paragraph:
    return Paragraph(f"&bull; {escape(value)}", S["body"])


def make_table(
    headers: list[str],
    rows: list[list[object]],
    widths: list[float],
    font: str = "table_cell",
    repeat: bool = True,
) -> Table:
    data = [[text(value, "table_header") for value in headers]]
    for row in rows:
        data.append([text(value, font) for value in row])
    table = Table(data, colWidths=widths, repeatRows=1 if repeat else 0, hAlign="LEFT")
    commands = [
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#A6B4C4")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]
    for row_index in range(2, len(data), 2):
        commands.append(("BACKGROUND", (0, row_index), (-1, row_index), PALE))
    table.setStyle(TableStyle(commands))
    return table


def load_summaries() -> dict[tuple[str, str, str], dict]:
    result: dict[tuple[str, str, str], dict] = {}
    directory = ROOT / "eval" / "results"
    if not directory.exists():
        return result
    for path in directory.glob("*.summary.json"):
        summary = json.loads(path.read_text(encoding="utf-8"))
        key = (
            summary["model"],
            summary["prompt_id"],
            summary["prompt_version"],
        )
        result[key] = summary
    return result


def display_number(value: object, decimals: int = 3) -> str:
    if value is None:
        return "—"
    try:
        return f"{float(value):.{decimals}f}"
    except (TypeError, ValueError):
        return str(value)


def page_chrome(canvas, document) -> None:
    canvas.saveState()
    width, height = A4
    canvas.setStrokeColor(colors.HexColor("#B7C7D8"))
    canvas.line(18 * mm, height - 14 * mm, width - 18 * mm, height - 14 * mm)
    canvas.setFont("Calibri", 8)
    canvas.setFillColor(colors.HexColor("#536579"))
    canvas.drawString(18 * mm, height - 11 * mm, "PCAM ZG516 | Assignment 2 | Individual Part B")
    canvas.drawRightString(width - 18 * mm, 10 * mm, f"Page {document.page}")
    canvas.restoreState()


def main() -> None:
    tokens = count_latest_templates()
    golden_path = ROOT / "data" / "golden_set.jsonl"
    if not golden_path.is_file():
        raise FileNotFoundError("Run `python build_golden.py` before generating the report.")
    cases = [
        json.loads(line)
        for line in golden_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    source_path = ROOT / "data" / "my_updates.jsonl"
    source_updates = [
        json.loads(line)
        for line in source_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    source_update_ids = {update["case_id"] for update in source_updates}
    golden_update_ids = {case["case_id"].rsplit("-", 1)[0] for case in cases}
    if (
        len(source_updates) != len(source_update_ids)
        or source_update_ids != golden_update_ids
    ):
        raise ValueError("Source update IDs do not match the Golden Set cases.")
    update_count = len(source_update_ids)
    configs = yaml.safe_load(
        (ROOT / "models" / "config.yaml").read_text(encoding="utf-8")
    )
    summaries = load_summaries()

    doc = SimpleDocTemplate(
        str(OUTPUT),
        pagesize=A4,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=16 * mm,
        bottomMargin=14 * mm,
        title="PCAM ZG516 Assignment 2 - Individual Part B",
        author="Manasa Raajhesh",
    )
    story = []
    usable = A4[0] - 36 * mm

    # Page 1: Anchor
    story.extend(
        [
            Spacer(1, 5 * mm),
            Paragraph("VERSIONED PROMPT REGISTRY", S["title"]),
            Paragraph(
                "Schema-Validated Evaluation and Model Migration",
                S["subtitle"],
            ),
            Paragraph(
                "PCAM ZG516 Applied Generative AI | Assignment 2, Part B (Individual, 8 marks)",
                S["subtitle"],
            ),
            text(
                "Name: Manasa Raajhesh    Bits id: 2025paml601    "
                "Submission date: 06/12/2026"
            ),
            Paragraph("Anchor", S["h1"]),
            Paragraph("Organisation, domain and users", S["h2"]),
            text(
                "For this coursework, the use case is a simulated Body-in-White (BIW) "
                "process-engineering workflow in a manufacturing project-reporting context. "
                "Engineers submit daily activity updates, while process and section managers "
                "review progress, blockers, schedule risks and actions. The implementation uses "
                "synthetic records and coursework-defined rules; it is a prototype for "
                "evaluation, not a live company system."
            ),
            Paragraph("Process and pain point", S["h2"]),
            text(
                "The modeled baseline is free-text update consolidation into a daily status "
                "report. Inconsistent activity names, dates, percentages and blocker wording "
                "make aggregation and rule checking error-prone. No measured current-state "
                "time or error rate was supplied, so none is claimed here; measure both during "
                "a supervised pilot."
            ),
            Paragraph("Four-prompt workflow", S["h2"]),
            make_table(
                ["Step", "Input / output", "Purpose"],
                [
                    ["1. Activity extractor", "Free text -> typed activity records", "Extract only stated facts; mark out-of-scope text."],
                    ["2. Progress classifier", "Activities + report date -> statuses", "Apply completion, blocker, delay and escalation rules."],
                    ["3. Rule validator", "Extracted + classified records -> violations", "Audit each classification against R1-R6."],
                    ["4. Management summariser", "Classifications + violations -> summary", "Report reconciled counts, risks and next actions."],
                ],
                [34 * mm, 67 * mm, usable - 101 * mm],
            ),
            Paragraph("Why structured LLM processing", S["h2"]),
            text(
                "A staged LLM pipeline supports narrative extraction and concise reporting, while "
                "Pydantic contracts and a separate validator make outputs testable. Correctness "
                "means schema-valid fields, rule-consistent statuses/delays, traceable risks, and "
                "no unsupported facts; the LLM is not the final authority for project decisions."
            ),
            Paragraph("Data handling statement", S["h2"]),
            text(
                f"The included {update_count} updates are synthetic and contain no real employee, "
                "supplier, "
                "customer, financial or confidential data. Names are fictional. Rules are "
                "coursework assumptions, not an approved company standard. Do not submit "
                "unmasked organisational records."
            ),
        ]
    )
    story.append(PageBreak())

    # Page 2: Apply - registry and prompt design
    story.extend(
        [
            Paragraph("Apply", S["h1"]),
            Paragraph("Registry architecture and prompt inventory", S["h2"]),
            text(
                "Prompts are separate YAML artifacts. The API resolves an exact SemVer or the "
                "highest version, imports the associated Pydantic classes, merges default and "
                "model-specific parameters, and renders Jinja2 with StrictUndefined. A missing "
                "template variable or unsupported model variant fails explicitly."
            ),
            make_table(
                ["Prompt ID", "Role", "Version(s)", "Qwen3-14B tokens", "Input -> output"],
                [
                    [
                        "activity_extractor",
                        "Extraction",
                        "1.0.1",
                        tokens["activity_extractor"]["tokens"],
                        "ExtractorInput -> ExtractorOutput",
                    ],
                    [
                        "progress_classifier",
                        "Classification",
                        "1.0.0, 1.1.0",
                        tokens["progress_classifier"]["tokens"],
                        "ClassifierInput -> ClassifierOutput",
                    ],
                    [
                        "rule_validator",
                        "Validation",
                        "1.0.1",
                        tokens["rule_validator"]["tokens"],
                        "ValidatorInput -> ValidatorOutput",
                    ],
                    [
                        "management_summariser",
                        "Summary",
                        "1.0.0",
                        tokens["management_summariser"]["tokens"],
                        "SummaryInput -> SummaryOutput",
                    ],
                    [
                        "TOTAL (latest versions)",
                        "",
                        "",
                        sum(int(item["tokens"]) for item in tokens.values()),
                        "",
                    ],
                ],
                [35 * mm, 25 * mm, 27 * mm, 27 * mm, usable - 114 * mm],
            ),
            text(
                f"Tokenizer: {TOKENIZER_REPO} at pinned revision {TOKENIZER_REVISION}. "
                "Counts are for YAML template text; runtime JSON schemas and input data add "
                "tokens. Every latest prompt exceeds 500 and the registry total exceeds 4,000."
            ),
            Paragraph("Schemas and business rules", S["h2"]),
            make_table(
                ["Schema elements", "Enforced contract / business rule"],
                [
                    ["Nested extractor record; Enum blocker category; regex and length/range fields", "Typed activity, owner, dates, percentage, blocker and category."],
                    ["Status Enum; strict delay integer; classifier after-validator", "Delayed implies delay_days > 0; >3 days requires Section Head; otherwise escalation is null."],
                    ["Validator Literal R1-R6; lenient ClassifiedBase", "Permit faulty classifications as validator input; output pass/violations must agree."],
                    ["Nested NextAction; bounded summary counts; summary validator", "Status counts reconcile to total; delayed/blocked work requires actions."],
                ],
                [65 * mm, usable - 65 * mm],
            ),
            Paragraph("Version diff and prompt-engineering controls", S["h2"]),
            text(
                "Classifier v1.1.0 adds an explicit first-match decision order, positive delay "
                "for blocked work past plan, the >3-day escalation rule, and boundary/injection "
                "examples. v1.0.0 remains as a baseline for regression evaluation. Templates "
                "separate policy, rules, examples, input and JSON schema. Untrusted update text "
                "is labelled data; model output is parsed and validated, with at most one "
                "measured repair attempt."
            ),
        ]
    )
    story.append(PageBreak())

    # Page 3: Analyse - data and evaluation setup
    story.extend(
        [
            Paragraph("Analyse", S["h1"]),
            Paragraph("Golden set and provenance", S["h2"]),
            text(
                f"The source contains {update_count} original synthetic update cases and builds "
                f"{len(cases)} "
                "prompt-stage cases. Expected extractor records are the authored labels; "
                "classifier, validator and summary targets are generated deterministically by "
                "build_golden.py from those labels and RULES.md. All inputs and outputs are "
                "Pydantic-validated. The student should review/own the synthetic examples before "
                "submission; no historical records or external student's golden set was used."
            ),
            make_table(
                ["Coverage", "Count"],
                [
                    ["Golden cases", len(cases)],
                    ["Normal / edge / adversarial", " / ".join(str(sum(case["category"] == category for case in cases)) for category in ("normal", "edge", "adversarial"))],
                    ["By prompt", " | ".join(f"{prompt}: {sum(case['prompt_id'] == prompt for case in cases)}" for prompt in PROMPTS)],
                    ["Difficulty tags", " / ".join(f"{difficulty}: {sum(case['difficulty'] == difficulty for case in cases)}" for difficulty in ("easy", "medium", "hard"))],
                ],
                [48 * mm, usable - 48 * mm],
            ),
            text(
                "Edge coverage includes missing dates/progress and exact date/escalation boundaries. "
                "Adversarial coverage includes injected instructions in update text/activity names, "
                "out-of-scope content, missing blocker categories, and controlled validator faults."
            ),
            Paragraph("Model and measurement setup", S["h2"]),
            text(
                "Provider: Ollama. Inference environment: Kaggle. Hardware: two NVIDIA T4 "
                "GPUs. Quantisation was verified using `ollama show`. The Windows laptop used "
                "to edit this report was not used for model evaluation."
            ),
            make_table(
                ["Registry alias", "Actual Ollama tag", "Quantisation", "API cost per 1M input / output tokens"],
                [
                    [
                        alias,
                        model_id,
                        configs[alias]["quantisation"],
                        f"${configs[alias]['input_cost_per_million']:.2f} / "
                        f"${configs[alias]['output_cost_per_million']:.2f}",
                    ]
                    for alias, family, model_id in MODELS
                ],
                [42 * mm, 39 * mm, 31 * mm, usable - 112 * mm],
            ),
            text(
                "The registry alias `qwen3-14b` maps to the evaluated tag `qwen3:8b`. Fixed "
                "seed 42, temperature 0, request usage counters, and configured token prices "
                "support repeatable logging. Per-case CSV records first-pass validity separately "
                "from repair success. Summaries report task metrics, p50/p95 request latency, "
                "average input/output tokens, estimated cost and category-level validity. The "
                "configured local API token prices are zero; hardware and electricity costs "
                "are not included."
            ),
            Paragraph("Cross-model evaluation results", S["h2"]),
        ]
    )

    result_rows: list[list[object]] = []
    any_results = False
    results_dir = ROOT / "eval" / "results"

    audit_files = {
        "qwen3-14b": "qwen_classifier_metric_audit.json",
        "deepseek-r1-0528": "deepseek_classifier_metric_audit.json",
        "gpt-oss-20b": "gpt_oss_classifier_metric_audit.json",
    }
    classifier_audits = {}
    for alias, filename in audit_files.items():
        audit_path = results_dir / filename
        if audit_path.exists():
            classifier_audits[alias] = json.loads(
                audit_path.read_text(encoding="utf-8")
            )

    for alias, family, _ in MODELS:
        for prompt_id in PROMPTS:
            latest = max(
                (
                    value
                    for (model, prompt, _version), value in summaries.items()
                    if model == alias and prompt == prompt_id
                ),
                key=lambda value: tuple(
                    int(part) for part in value["prompt_version"].split(".")
                ),
                default=None,
            )

            if latest is None:
                result_rows.append(
                    [f"{family} / {prompt_id}", "NOT RUN", "-", "-", "-"]
                )
                continue

            any_results = True
            metric_cases = latest.get("metric_cases", latest["cases"])
            cases = latest["cases"]

            if prompt_id == "activity_extractor":
                field_metrics = (
                    ("Blocker", "blocker_accuracy"),
                    ("Category", "blocker_category_accuracy"),
                    ("Out-of-scope", "out_of_scope_accuracy"),
                    ("Owner", "owner_accuracy"),
                    ("Date", "planned_date_accuracy"),
                    ("Progress", "progress_pct_accuracy"),
                )
                field_results = "; ".join(
                    f"{label} {display_number(latest[field] * 100, 2)}%"
                    for label, field in field_metrics
                )
                task_metric = (
                    f"Exact match {display_number(latest['activity_exact_match'] * 100, 2)}%; "
                    f"Name F1 {display_number(latest['activity_name_f1'] * 100, 2)}%; "
                    f"{field_results}; valid cases {metric_cases}/{cases}"
                )

            elif prompt_id == "progress_classifier":
                audit = classifier_audits.get(alias, {})
                accuracy = audit.get("activity_level_status_accuracy")
                pooled_f1 = audit.get("global_activity_level_macro_f1")
                activities = audit.get("activities", "—")
                task_metric = (
                    f"Status accuracy {display_number(accuracy * 100, 2)}%; "
                    f"pooled macro-F1 {display_number(pooled_f1 * 100, 2)}%; "
                    f"{activities} activities"
                    if accuracy is not None and pooled_f1 is not None
                    else "Audit metric unavailable"
                )

            elif prompt_id == "rule_validator":
                task_metric = (
                    f"Violation F1 {display_number(latest['violation_f1'] * 100, 2)}%; "
                    f"count absolute error "
                    f"{display_number(latest['violation_count_abs_error'], 4)}; "
                    f"valid cases {metric_cases}/{cases}"
                )

            else:
                action = latest.get("action_rouge1_f1", 0)
                headline = latest.get("headline_rouge1_f1", 0)
                risk = latest.get("risk_rouge1_f1", 0)
                average = (action + headline + risk) / 3
                task_metric = (
                    f"Balanced average {display_number(average * 100, 1)}%; "
                    f"Action/Headline/Risk ROUGE-1 F1 "
                    f"{display_number(action * 100, 1)}/"
                    f"{display_number(headline * 100, 1)}/"
                    f"{display_number(risk * 100, 1)}%"
                )

            result_rows.append(
                [
                    f"{family} / {prompt_id}",
                    f"{display_number(latest['schema_valid_first_pass'] * 100, 1)}% / "
                    f"{display_number(latest['schema_valid_after_repair'] * 100, 1)}%",
                    task_metric,
                    f"{display_number(latest['p50_latency_s'], 2)} / "
                    f"{display_number(latest['p95_latency_s'], 2)}",
                    f"{display_number(latest['avg_tokens_in'], 0)} / "
                    f"{display_number(latest['avg_tokens_out'], 0)}; "
                    f"${latest.get('estimated_cost_usd', 0):.4f}",
                ]
            )

    story.append(
        make_table(
            [
                "Model / prompt",
                "Schema valid 1st / after",
                "Task-specific metric",
                "P50 / P95 seconds",
                "Avg tokens in / out; cost",
            ],
            result_rows,
            [41 * mm, 25 * mm, 64 * mm, 22 * mm, usable - 152 * mm],
            font="tiny",
        )
    )
    story.append(
        text(
            "Classifier status accuracy and pooled activity-level macro-F1 are "
            "independently audited across 26 activities; they differ from the "
            "evaluator's mean per-case macro-F1. Extractor metrics list blocker, "
            "category, out-of-scope, owner, date and progress accuracy, with valid "
            "case denominators (including Qwen's 25/26). Validator metrics use "
            "only valid outputs and show their denominators. Local Ollama API token "
            "cost is $0; hardware and electricity costs are excluded.",
            "small",
        )
    )
    if not any_results:
        story.append(
            text(
                "No local model calls have been run in this environment. These NOT RUN entries "
                "are not zero scores. Install Ollama and the required model tags on hardware "
                "that meets their memory requirements, run `python -m eval.run_all`, then "
                "regenerate this report."
            )
        )
    # Page 4: observed errors, classifier version comparison and model selection
    story.extend(
        [
            Paragraph("Analyse (continued)", S["h1"]),
            Paragraph("Annotated model failures", S["h2"]),
            text(
                "Three observed examples were selected from the per-case results "
                "and documented in docs/failure_analysis.md."
            ),
            make_table(
                ["Prompt / case", "Observed failure", "Interpretation and improvement"],
                [
                    [
                        "DeepSeek / N02-ext\nActivity extractor",
                        "Correct blocker meaning, but capitalization differed: "
                        "'Approval note pending' vs 'Approval Note Pending'.",
                        "Schema-valid formatting mismatch, not a semantic extraction "
                        "failure. Define canonical casing and consider justified "
                        "case-insensitive scoring."
                    ],
                    [
                        "DeepSeek / N01-cla\nProgress classifier",
                        "A planned date later than the report date was classified "
                        "as delayed, with four delay days and unnecessary escalation.",
                        "Temporal reasoning error. Compute delay deterministically "
                        "as max(0, report date - planned date)."
                    ],
                    [
                        "DeepSeek / E04-val\nRule validator",
                        "Initial output was empty/non-text; repair returned a JSON "
                        "Schema definition containing $defs instead of an instance.",
                        "Schema-instance confusion. Require only the output object "
                        "and enforce supported structured output."
                    ],
                ],
                [38 * mm, 66 * mm, usable - 104 * mm],
                font="small",
            ),
            Paragraph("Classifier prompt-version comparison", S["h2"]),
            text(
                "Only GPT-OSS was compared across classifier v1.0.0 and v1.1.0, "
                "using the same 24 Golden Set cases and 26 activities. The updated "
                "prompt improved first-pass schema validity and removed the need "
                "for repair, while audited activity-level accuracy remained 100%."
            ),
            make_table(
                [
                    "Version",
                    "First-pass validity",
                    "After repair",
                    "Repairs",
                    "Audited status accuracy",
                    "P50 latency",
                    "Avg input tokens",
                ],
                [
                    ["v1.0.0", "87.5%", "100%", "3", "100%", "4.45 s", "1,353"],
                    ["v1.1.0", "100%", "100%", "0", "100%", "4.09 s", "1,620"],
                ],
                [19 * mm, 27 * mm, 24 * mm, 15 * mm, 33 * mm, 22 * mm, usable - 140 * mm],
                font="tiny",
            ),
            text(
                "The first-pass reliability gain came with approximately 20% "
                "higher average input-token use. Accuracy did not improve on this "
                "Golden Set. This comparison is not a three-model version comparison.",
                "small",
            ),
            Paragraph("Per-prompt model selection", S["h2"]),
            make_table(
                ["Prompt", "Selected model", "Evidence and trade-off"],
                [
                    [
                        "Activity extractor",
                        "gpt-oss:20b",
                        "26/26 schema-valid, zero repairs and 2.86 s P50. "
                        "Qwen had higher exact match (74% vs 71.15%) but "
                        "only 25/26 metric-valid cases."
                    ],
                    [
                        "Progress classifier",
                        "gpt-oss:20b",
                        "26/26 activity statuses correct in the independent audit; "
                        "100% pooled macro-F1, zero repairs and 4.09 s P50."
                    ],
                    [
                        "Rule validator",
                        "gpt-oss:20b",
                        "24/24 schema-valid, zero repairs and 3.88 s P50. "
                        "Qwen's violation F1 was 100% on 22/24 valid cases; "
                        "DeepSeek had only 14/24 valid cases and 141.17 s P50."
                    ],
                    [
                        "Management summariser",
                        "qwen3:8b",
                        "Highest average across action, headline and risk ROUGE-1 "
                        "scores (76.4%) with 100% schema validity. GPT-OSS was "
                        "faster and scored higher on action/risk, but lower on headline."
                    ],
                ],
                [34 * mm, 30 * mm, usable - 64 * mm],
                font="small",
            ),
            text(
                "These are task-specific recommendations based on the synthetic "
                "evaluation set, not production deployment approvals.",
                "small",
            ),
        ]
    )
    # Page 5: reflection, limitations, AI declaration and references
    story.extend(
        [
            Paragraph("Reflect", S["h1"]),
            Paragraph("What worked", S["h2"]),
            text(
                "The registry separated the workflow into four specialised prompts. "
                "Versioned YAML templates, Pydantic input/output contracts and "
                "business-rule validators made model outputs measurable and testable. "
                "The same 99-case Golden Set enabled comparison of three model families "
                "across 297 model-case evaluations. The classifier version experiment "
                "also demonstrated that prompt versioning can improve first-pass "
                "schema reliability even when task accuracy does not change."
            ),
            Paragraph("What failed and what was learned", S["h2"]),
            text(
                "Model performance depended on the task. DeepSeek's Rule Validator "
                "had low schema coverage after repair, high repair frequency and "
                "substantially higher latency. Its date classification error showed "
                "that calendar logic should be calculated deterministically where "
                "possible. Another repair returned a schema definition rather than "
                "an output instance. Qwen's extractor had one case remaining invalid "
                "after repair. A separate capitalization mismatch demonstrated that "
                "exact-match metrics can penalise semantically equivalent wording."
            ),
            text(
                "No single model was best in every task. GPT-OSS was fast and "
                "schema-reliable for extraction, classification and validation, "
                "while Qwen had the strongest balanced summarisation ROUGE scores. "
                "The classifier metric audit also highlighted the need to distinguish "
                "pooled activity-level metrics from an average of per-case metrics."
            ),
            Paragraph("Golden Set limitations", S["h2"]),
            text(
                "The 99 cases derive from 27 synthetic updates. The labels and "
                "downstream targets reflect the authored examples and deterministic "
                "coursework rules; they have not been independently adjudicated by "
                "BIW domain experts. Therefore, measured scores describe performance "
                "on these defined synthetic scenarios, not expected real-world "
                "accuracy. The set cannot represent every reporting style, project "
                "variation, exception or ambiguous update."
            ),
            Paragraph("Production readiness and next improvements", S["h2"]),
            bullet(
                "Co-design and independently review a larger Golden Set with "
                "process engineers; preserve a separate hold-out set."
            ),
            bullet(
                "Move date arithmetic and deterministic business rules into "
                "Python, retaining the LLM for extraction and language generation."
            ),
            bullet(
                "Before any pilot, use approved masked data, access controls, "
                "audit logs, drift monitoring, prompt/model change approval and "
                "mandatory human sign-off. Do not automate project decisions."
            ),
            Paragraph("AI-use declaration", S["h2"]),
            text(
                "ChatGPT and the VS Code AI coding assistant supported learning, "
                "debugging, code development, synthetic example drafting, test "
                "development, evaluation interpretation and report preparation. "
                "The student is responsible for reviewing and understanding the "
                "submitted code, prompt templates, schemas, labels, results and "
                "conclusions and for ensuring this declaration accurately records "
                "the assistance used."
            ),
            Paragraph("References", S["h2"]),
            text(
                "[1] PCAM ZG516 Assignment 2, Part B requirements and rubric, "
                "course-provided assignment brief."
            ),
            text(
                "[2] Ollama model library and local runtime: https://ollama.com/"
            ),
            text(
                "[3] Qwen3-14B tokenizer files, pinned revision recorded in "
                "token_count.py: https://huggingface.co/Qwen/Qwen3-14B"
            ),
            text(
                "[4] Pydantic v2 documentation: https://docs.pydantic.dev/"
            ),
            text(
                "[5] Jinja documentation: https://jinja.palletsprojects.com/"
            ),
            Spacer(1, 2 * mm),
            text(
                "Supporting detail: docs/failure_analysis.md, "
                "docs/model_use_case_selection.md, docs/reflection.md and "
                "data/DATA_STATEMENT.md.",
                "small",
            ),
        ]
    )

    doc.build(story, onFirstPage=page_chrome, onLaterPages=page_chrome)
    print(f"Generated {OUTPUT} ({OUTPUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
