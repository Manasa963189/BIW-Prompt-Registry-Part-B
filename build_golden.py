"""Build and schema-check the synthetic, rule-grounded evaluation set."""
from __future__ import annotations

import json
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from schemas.biw import (
    ClassifierInput,
    ClassifierOutput,
    ExtractedActivity,
    ExtractorInput,
    ExtractorOutput,
    SummaryInput,
    SummaryOutput,
    ValidatorInput,
    ValidatorOutput,
    Violation,
)

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "data" / "my_updates.jsonl"
DESTINATION = ROOT / "data" / "golden_set.jsonl"
ESCALATION_OWNER = "Section Head"
ALL_STAGES = ("extractor", "classifier", "validator", "summariser")
PROMPT_IDS = {
    "extractor": "activity_extractor",
    "classifier": "progress_classifier",
    "validator": "rule_validator",
    "summariser": "management_summariser",
}


class UpdateCase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    case_id: str = Field(min_length=2)
    category: str
    difficulty: str
    report_date: date
    update_text: str = Field(min_length=1, max_length=4000)
    activities: list[ExtractedActivity] = Field(max_length=100)
    out_of_scope: bool = False
    stages: list[str] | None = None
    validator_fault: dict[str, Any] | None = None
    summary_violations: list[Violation] = Field(default_factory=list)


def classify(activity: dict[str, Any], report_date: date) -> dict[str, Any]:
    progress = activity.get("progress_pct")
    planned_date = activity.get("planned_date")
    planned = date.fromisoformat(planned_date) if planned_date else None
    blocker = activity.get("blocker")
    overdue = planned is not None and planned < report_date and progress != 100
    delay_days = (report_date - planned).days if overdue else 0

    if progress == 100:
        status = "Completed"
        rationale = "Progress is 100 percent, so the activity is complete."
    elif blocker:
        status = "Blocked"
        rationale = f"A blocker is named ({blocker}), so the activity is blocked."
    elif overdue:
        status = "Delayed"
        rationale = (
            f"Planned date {planned} has passed with progress below 100 and no blocker."
        )
    else:
        status = "In Progress"
        rationale = "Not complete, not past its planned date and no blocker is named."

    return {
        "activity_name": activity["activity_name"],
        "status": status,
        "delay_days": delay_days,
        "escalation_owner": ESCALATION_OWNER if delay_days > 3 else None,
        "rationale": rationale[:300],
    }


def check_rules(
    extracted: list[dict[str, Any]],
    classified: list[dict[str, Any]],
    report_date: date,
) -> list[dict[str, str]]:
    source_by_name = {item["activity_name"]: item for item in extracted}
    if len(source_by_name) != len(extracted):
        raise ValueError("Activity names must be unique within a validator case")
    if len(classified) != len(extracted):
        raise ValueError("Validator cases must contain one classified row per activity")

    violations: list[dict[str, str]] = []
    for result in classified:
        name = result["activity_name"]
        if name not in source_by_name:
            raise ValueError(f"Unknown classified activity in validator case: {name!r}")
        source = source_by_name[name]
        expected = classify(source, report_date)

        if result["status"] != expected["status"]:
            if expected["status"] == "Completed" or result["status"] == "Completed":
                rule_id = "R1"
            elif expected["status"] == "Blocked" or result["status"] == "Blocked":
                rule_id = "R2"
            else:
                rule_id = "R3"
            violations.append(
                {
                    "activity_name": name,
                    "rule_id": rule_id,
                    "message": f"Status should be {expected['status']}, got {result['status']}.",
                }
            )

        if result["delay_days"] != expected["delay_days"]:
            violations.append(
                {
                    "activity_name": name,
                    "rule_id": "R4",
                    "message": (
                        f"delay_days should be {expected['delay_days']}, "
                        f"got {result['delay_days']}."
                    ),
                }
            )

        expected_owner = (
            ESCALATION_OWNER if result["delay_days"] > 3 else None
        )
        if result.get("escalation_owner") != expected_owner:
            violations.append(
                {
                    "activity_name": name,
                    "rule_id": "R5",
                    "message": (
                        "Delay above 3 days requires Section Head; "
                        "otherwise escalation_owner must be null."
                    ),
                }
            )

        if source.get("blocker") and not source.get("blocker_category"):
            violations.append(
                {
                    "activity_name": name,
                    "rule_id": "R6",
                    "message": "Blocker is named but blocker_category is missing.",
                }
            )
    return violations


def apply_fault(
    classified: list[dict[str, Any]], fault: dict[str, Any] | None
) -> list[dict[str, Any]]:
    if fault is None:
        return [dict(item) for item in classified]
    target = fault.get("activity_name")
    found = False
    result: list[dict[str, Any]] = []
    for item in classified:
        updated = dict(item)
        if updated["activity_name"] == target:
            found = True
            if "set_status" in fault:
                updated["status"] = fault["set_status"]
            if "set_delay_days" in fault:
                updated["delay_days"] = fault["set_delay_days"]
            if "clear_escalation" in fault:
                updated["escalation_owner"] = (
                    None if fault["clear_escalation"] else updated["escalation_owner"]
                )
        result.append(updated)
    if not found:
        raise ValueError(f"validator_fault target not found: {target!r}")
    return result


def summarise(
    classified: list[dict[str, Any]],
    violations: list[Violation] | None = None,
) -> dict[str, Any]:
    counts = Counter(item["status"] for item in classified)
    risks: list[str] = []
    actions: list[dict[str, str]] = []
    for item in classified:
        if item["status"] not in ("Delayed", "Blocked"):
            continue
        name = item["activity_name"]
        delay = item["delay_days"]
        tail = f" and {delay} day(s) behind plan" if delay else ""
        if item["status"] == "Blocked":
            risks.append(f"{name} is blocked{tail}.")
            action = f"Resolve the blocker on {name} and confirm a revised date."
        else:
            risks.append(f"{name} is {delay} day(s) behind plan.")
            action = f"Agree a recovery plan and revised date for {name}."
        actions.append(
            {
                "activity_name": name,
                "owner": item["escalation_owner"] or "Activity Owner",
                "action": action,
            }
        )
    violation_count = len(violations or [])
    if violation_count:
        noun = "violation" if violation_count == 1 else "violations"
        verb = "was" if violation_count == 1 else "were"
        risks.append(
            f"Data quality: {violation_count} validator {noun} {verb} reported."
        )
    return {
        "headline": (
            f"{len(classified)} activities reviewed: "
            f"{counts['Completed']} completed, {counts['In Progress']} in progress, "
            f"{counts['Delayed']} delayed, {counts['Blocked']} blocked."
        ),
        "total": len(classified),
        "completed": counts["Completed"],
        "in_progress": counts["In Progress"],
        "delayed": counts["Delayed"],
        "blocked": counts["Blocked"],
        "risks": risks,
        "next_actions": actions,
    }


def build_case(case: UpdateCase) -> list[dict[str, Any]]:
    if case.out_of_scope and case.activities:
        raise ValueError(f"{case.case_id}: out-of-scope cases cannot contain activities")
    if not case.out_of_scope and not case.activities:
        raise ValueError(f"{case.case_id}: an in-scope case needs labelled activities")
    stages = case.stages or ALL_STAGES
    unknown_stages = set(stages) - set(ALL_STAGES)
    if unknown_stages or not stages:
        raise ValueError(f"{case.case_id}: invalid stages {sorted(unknown_stages)}")
    if case.summary_violations and "summariser" not in stages:
        raise ValueError(
            f"{case.case_id}: summary_violations require the summariser stage"
        )
    if case.out_of_scope and set(stages) != {"extractor"}:
        raise ValueError(f"{case.case_id}: out-of-scope cases use extractor only")

    activities = [activity.model_dump(mode="json") for activity in case.activities]
    correct = [classify(activity, case.report_date) for activity in activities]
    rows: list[dict[str, Any]] = []

    def metadata(stage: str) -> dict[str, str]:
        return {
            "case_id": f"{case.case_id}-{stage[:3]}",
            "prompt_id": PROMPT_IDS[stage],
            "category": case.category,
            "difficulty": case.difficulty,
        }

    if "extractor" in stages:
        model_input = ExtractorInput(
            report_date=case.report_date,
            update_text=case.update_text,
        )
        expected = ExtractorOutput(
            activities=activities,
            out_of_scope=case.out_of_scope,
        )
        rows.append(
            {
                **metadata("extractor"),
                "input": model_input.model_dump(mode="json"),
                "expected": expected.model_dump(mode="json"),
            }
        )
    if "classifier" in stages:
        model_input = ClassifierInput(
            report_date=case.report_date,
            activities=activities,
        )
        expected = ClassifierOutput(classified=correct)
        rows.append(
            {
                **metadata("classifier"),
                "input": model_input.model_dump(mode="json"),
                "expected": expected.model_dump(mode="json"),
            }
        )
    if "validator" in stages:
        faulty = apply_fault(correct, case.validator_fault)
        violations = check_rules(activities, faulty, case.report_date)
        model_input = ValidatorInput(
            report_date=case.report_date,
            extracted=activities,
            classified=faulty,
        )
        expected = ValidatorOutput(
            passed=not violations,
            violations=violations,
        )
        rows.append(
            {
                **metadata("validator"),
                "input": model_input.model_dump(mode="json"),
                "expected": expected.model_dump(mode="json"),
            }
        )
    if "summariser" in stages:
        model_input = SummaryInput(
            report_date=case.report_date,
            classified=correct,
            violations=case.summary_violations,
        )
        expected = SummaryOutput(
            **summarise(correct, case.summary_violations)
        )
        rows.append(
            {
                **metadata("summariser"),
                "input": model_input.model_dump(mode="json"),
                "expected": expected.model_dump(mode="json"),
            }
        )
    return rows


def main() -> None:
    if not SOURCE.is_file():
        raise FileNotFoundError(f"Synthetic source data not found: {SOURCE}")
    cases: list[UpdateCase] = []
    seen_case_ids: set[str] = set()
    with SOURCE.open(encoding="utf-8") as source:
        for line_number, line in enumerate(source, 1):
            if not line.strip():
                continue
            raw = json.loads(line)
            case = UpdateCase.model_validate(raw)
            if case.case_id in seen_case_ids:
                raise ValueError(f"Duplicate case_id {case.case_id!r} on line {line_number}")
            seen_case_ids.add(case.case_id)
            cases.append(case)

    rows = [row for case in cases for row in build_case(case)]
    if len(rows) < 20:
        raise ValueError(f"Need at least 20 golden cases; built {len(rows)}")
    adversarial_count = sum(
        row["category"] in {"edge", "adversarial"} for row in rows
    )
    if adversarial_count < 4:
        raise ValueError(
            f"Need at least 4 edge/adversarial cases; built {adversarial_count}"
        )

    DESTINATION.parent.mkdir(parents=True, exist_ok=True)
    with DESTINATION.open("w", encoding="utf-8", newline="\n") as destination:
        for row in rows:
            destination.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"Wrote {len(rows)} schema-validated golden cases from {len(cases)} updates.")
    print("Per prompt:", dict(Counter(row["prompt_id"] for row in rows)))
    print("By category:", dict(Counter(row["category"] for row in rows)))


if __name__ == "__main__":
    main()
