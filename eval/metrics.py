"""Task-specific metrics for the four BIW prompt roles."""
from __future__ import annotations

import re
from collections import Counter
from typing import Any


def _key(value: str) -> str:
    return value.strip().casefold()


def _rouge1_f1(predicted: str, expected: str) -> float:
    pred_tokens = re.findall(r"\w+", predicted.casefold())
    expected_tokens = re.findall(r"\w+", expected.casefold())
    if not pred_tokens or not expected_tokens:
        return float(not pred_tokens and not expected_tokens)
    overlap = sum((Counter(pred_tokens) & Counter(expected_tokens)).values())
    precision = overlap / len(pred_tokens)
    recall = overlap / len(expected_tokens)
    return 2 * precision * recall / (precision + recall) if precision + recall else 0.0


def _names(items: list[dict[str, Any]]) -> list[str]:
    return [_key(item["activity_name"]) for item in items]


def extractor(pred: dict[str, Any], exp: dict[str, Any]) -> dict[str, float]:
    predicted = pred.get("activities", [])
    expected = exp.get("activities", [])
    pred_names = Counter(_names(predicted))
    expected_names = Counter(_names(expected))
    overlap = sum((pred_names & expected_names).values())
    precision = overlap / sum(pred_names.values()) if pred_names else float(not expected)
    recall = overlap / sum(expected_names.values()) if expected_names else float(not predicted)
    name_f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall
        else 0.0
    )

    pred_by_name = {_key(item["activity_name"]): item for item in predicted}
    field_names = ("owner", "planned_date", "progress_pct", "blocker", "blocker_category")
    field_hits = Counter()
    field_total = len(expected)
    exact_hits = 0
    for item in expected:
        actual = pred_by_name.get(_key(item["activity_name"]))
        if actual is not None and all(actual.get(field) == item.get(field) for field in field_names):
            exact_hits += 1
        for field in field_names:
            field_hits[field] += int(
                actual is not None and actual.get(field) == item.get(field)
            )
    metrics = {
        "activity_name_precision": precision,
        "activity_name_recall": recall,
        "activity_name_f1": name_f1,
        "activity_exact_match": exact_hits / field_total if field_total else float(not predicted),
        "out_of_scope_accuracy": float(
            pred.get("out_of_scope", False) == exp.get("out_of_scope", False)
        ),
    }
    for field in field_names:
        metrics[f"{field}_accuracy"] = (
            field_hits[field] / field_total if field_total else float(not predicted)
        )
    return metrics


def classifier(pred: dict[str, Any], exp: dict[str, Any]) -> dict[str, float]:
    predicted = {
        _key(item["activity_name"]): item
        for item in pred.get("classified", [])
    }
    expected = exp.get("classified", [])
    labels = ("Completed", "In Progress", "Delayed", "Blocked")
    true_positive = Counter()
    false_positive = Counter()
    false_negative = Counter()
    status_hits = 0
    delay_hits = 0
    escalation_hits = 0
    for item in expected:
        actual = predicted.get(_key(item["activity_name"]))
        target = item["status"]
        guessed = actual.get("status") if actual else None
        status_hits += int(guessed == target)
        delay_hits += int(actual is not None and actual.get("delay_days") == item["delay_days"])
        escalation_hits += int(
            actual is not None
            and actual.get("escalation_owner") == item.get("escalation_owner")
        )
        for label in labels:
            if guessed == label and target == label:
                true_positive[label] += 1
            elif guessed == label:
                false_positive[label] += 1
            elif target == label:
                false_negative[label] += 1
    f1_scores = []
    for label in labels:
        denominator = (
            2 * true_positive[label]
            + false_positive[label]
            + false_negative[label]
        )
        f1_scores.append(
            2 * true_positive[label] / denominator if denominator else 0.0
        )
    total = len(expected)
    return {
        "status_accuracy": status_hits / total if total else 1.0,
        "status_macro_f1": sum(f1_scores) / len(labels),
        "delay_days_accuracy": delay_hits / total if total else 1.0,
        "escalation_owner_accuracy": escalation_hits / total if total else 1.0,
    }


def validator(pred: dict[str, Any], exp: dict[str, Any]) -> dict[str, float]:
    def violations(value: dict[str, Any]) -> Counter[tuple[str, str]]:
        return Counter(
            (_key(item["activity_name"]), item["rule_id"])
            for item in value.get("violations", [])
        )

    predicted = violations(pred)
    expected = violations(exp)
    overlap = sum((predicted & expected).values())
    pred_total = sum(predicted.values())
    expected_total = sum(expected.values())
    precision = overlap / pred_total if pred_total else float(not expected_total)
    recall = overlap / expected_total if expected_total else float(not pred_total)
    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall
        else 0.0
    )
    return {
        "passed_accuracy": float(pred.get("passed") == exp.get("passed")),
        "violation_precision": precision,
        "violation_recall": recall,
        "violation_f1": f1,
        "violation_count_abs_error": float(abs(pred_total - expected_total)),
    }


def summariser(pred: dict[str, Any], exp: dict[str, Any]) -> dict[str, float]:
    count_fields = ("total", "completed", "in_progress", "delayed", "blocked")
    count_accuracy = sum(pred.get(field) == exp.get(field) for field in count_fields)
    count_accuracy /= len(count_fields)
    pred_risks = " ".join(pred.get("risks", []))
    exp_risks = " ".join(exp.get("risks", []))
    pred_actions = " ".join(item.get("action", "") for item in pred.get("next_actions", []))
    exp_actions = " ".join(item.get("action", "") for item in exp.get("next_actions", []))
    return {
        "count_accuracy": count_accuracy,
        "headline_rouge1_f1": _rouge1_f1(pred.get("headline", ""), exp.get("headline", "")),
        "risk_rouge1_f1": _rouge1_f1(pred_risks, exp_risks),
        "action_rouge1_f1": _rouge1_f1(pred_actions, exp_actions),
    }


METRICS = {
    "activity_extractor": extractor,
    "progress_classifier": classifier,
    "rule_validator": validator,
    "management_summariser": summariser,
}
