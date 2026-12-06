import json
import unittest
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import yaml
from pydantic import ValidationError

from build_golden import check_rules
from eval import evaluate
from registry import registry
from schemas.biw import ClassifiedActivity, Status, SummaryInput, SummaryOutput

ROOT = Path(__file__).resolve().parents[1]


class ModelConfigurationTests(unittest.TestCase):
    def test_only_requested_local_ollama_models_are_configured_at_zero_cost(self):
        configs = yaml.safe_load(
            (ROOT / "models" / "config.yaml").read_text(encoding="utf-8")
        )
        expected_models = {
            "deepseek-r1-0528": ("deepseek", "deepseek-r1:8b"),
            "qwen3-14b": ("qwen", "qwen3:8b"),
            "gpt-oss-20b": ("openai/gpt-oss", "gpt-oss:20b"),
        }
        self.assertEqual(set(configs), set(expected_models))
        for alias, (family, model_id) in expected_models.items():
            with self.subTest(model=alias):
                config = configs[alias]
                self.assertEqual(config["family"], family)
                self.assertEqual(config["model_name"], model_id)
                self.assertEqual(config["provider"], "Ollama")
                self.assertEqual(config["base_url"], "http://localhost:11434/v1")
                self.assertEqual(
                    config["quantisation"],
                    "not verified (model not pulled on this machine)",
                )
                self.assertEqual(config["input_cost_per_million"], 0.0)
                self.assertEqual(config["output_cost_per_million"], 0.0)

    def test_client_uses_local_ollama_without_reading_an_api_key(self):
        with (
            patch(
                "eval.evaluate.os.getenv",
                side_effect=AssertionError("No API key environment lookup expected"),
            ) as getenv,
            patch("eval.evaluate.OpenAI") as openai,
        ):
            _, client = evaluate._client_config("gpt-oss-20b")

        getenv.assert_not_called()
        openai.assert_called_once()
        self.assertEqual(openai.call_args.kwargs["api_key"], "ollama")
        self.assertEqual(
            openai.call_args.kwargs["base_url"], "http://localhost:11434/v1"
        )
        self.assertIs(client, openai.return_value)


class RegistryTests(unittest.TestCase):
    def test_latest_semver_and_model_variants(self):
        entry = registry.get("progress_classifier", model="qwen3-14b")
        self.assertEqual(entry.version, "1.1.0")
        self.assertEqual(entry.params["temperature"], 0.0)
        self.assertTrue(entry.params["strip_think_tags"])
        self.assertEqual(
            registry.get("progress_classifier", "1.0.0").version,
            "1.0.0",
        )

    def test_rule_prompt_updates_preserve_prior_versions(self):
        extractor_v1 = registry.get("activity_extractor", "1.0.0")
        extractor_latest = registry.get("activity_extractor")
        validator_v1 = registry.get("rule_validator", "1.0.0")
        validator_latest = registry.get("rule_validator")

        self.assertIn(
            "required whenever blocker is not null", extractor_v1.meta["template"]
        )
        self.assertIn(
            "preserve the missing information as null",
            extractor_latest.meta["template"],
        )
        self.assertEqual(extractor_latest.version, "1.0.1")
        self.assertIn("must not be null", validator_v1.meta["template"])
        self.assertIn(
            'must equal exactly "Section Head"', validator_latest.meta["template"]
        )
        self.assertEqual(validator_latest.version, "1.0.1")

    def test_unknown_model_variant_fails(self):
        with self.assertRaises(KeyError):
            registry.get("activity_extractor", model="not-configured")


class SchemaTests(unittest.TestCase):
    def test_classifier_enforces_exact_escalation_boundary(self):
        base = {
            "activity_name": "Door Panel Validation",
            "status": Status.DELAYED,
            "rationale": "The date has passed and work is incomplete.",
        }
        with self.assertRaises(ValidationError):
            ClassifiedActivity(**base, delay_days=0, escalation_owner=None)
        with self.assertRaises(ValidationError):
            ClassifiedActivity(**base, delay_days=4, escalation_owner="Manager")
        with self.assertRaises(ValidationError):
            ClassifiedActivity(**base, delay_days=3, escalation_owner="Section Head")
        result = ClassifiedActivity(
            **base, delay_days=4, escalation_owner="Section Head"
        )
        self.assertEqual(result.status, Status.DELAYED)
        at_boundary = ClassifiedActivity(
            **base, delay_days=3, escalation_owner=None
        )
        self.assertEqual(at_boundary.escalation_owner, None)

    def test_validator_enforces_r5_for_three_and_four_days(self):
        extracted = [
            {
                "activity_name": "Hood Panel Validation",
                "planned_date": "2026-12-02",
                "progress_pct": 50,
                "blocker": None,
                "blocker_category": None,
            },
            {
                "activity_name": "Door Panel Fit Trial",
                "planned_date": "2026-12-01",
                "progress_pct": 50,
                "blocker": None,
                "blocker_category": None,
            },
        ]
        classified = [
            {
                "activity_name": "Hood Panel Validation",
                "status": "Delayed",
                "delay_days": 3,
                "escalation_owner": "Section Head",
                "rationale": "Three days overdue and should not be escalated.",
            },
            {
                "activity_name": "Door Panel Fit Trial",
                "status": "Delayed",
                "delay_days": 4,
                "escalation_owner": "Manager",
                "rationale": "Four days overdue and needs the Section Head.",
            },
        ]
        violations = check_rules(
            extracted, classified, date.fromisoformat("2026-12-05")
        )
        self.assertEqual(
            [(item["activity_name"], item["rule_id"]) for item in violations],
            [
                ("Hood Panel Validation", "R5"),
                ("Door Panel Fit Trial", "R5"),
            ],
        )

    def test_summary_counts_must_reconcile(self):
        with self.assertRaises(ValidationError):
            SummaryOutput(
                headline="One activity reviewed.",
                total=1,
                completed=0,
                in_progress=0,
                delayed=0,
                blocked=0,
                risks=[],
                next_actions=[],
            )


class GoldenSetTests(unittest.TestCase):
    def test_every_case_input_and_expected_output_matches_its_schemas(self):
        cases = [
            json.loads(line)
            for line in (ROOT / "data" / "golden_set.jsonl").read_text(
                encoding="utf-8"
            ).splitlines()
            if line.strip()
        ]
        self.assertGreaterEqual(len(cases), 20)
        self.assertGreaterEqual(
            sum(case["category"] in {"edge", "adversarial"} for case in cases),
            4,
        )
        for case in cases:
            entry = registry.get(case["prompt_id"])
            entry.input_model.model_validate(case["input"])
            entry.output_model.model_validate(case["expected"])

    def test_validator_faults_cover_business_rules(self):
        cases = [
            json.loads(line)
            for line in (ROOT / "data" / "golden_set.jsonl").read_text(
                encoding="utf-8"
            ).splitlines()
        ]
        by_id = {case["case_id"]: case for case in cases}
        self.assertEqual(
            {item["rule_id"] for item in by_id["A18-val"]["expected"]["violations"]},
            {"R1", "R4", "R5"},
        )
        self.assertEqual(
            {item["rule_id"] for item in by_id["E17-val"]["expected"]["violations"]},
            {"R6"},
        )
        extraction = by_id["E17-ext"]["expected"]["activities"][0]
        validator_input = by_id["E17-val"]["input"]["extracted"][0]
        self.assertIsNone(extraction["blocker_category"])
        self.assertEqual(extraction, validator_input)
        self.assertIn("Inspection certificate not received", extraction["blocker"])

    def test_summary_case_reports_non_empty_validator_violations(self):
        cases = [
            json.loads(line)
            for line in (ROOT / "data" / "golden_set.jsonl").read_text(
                encoding="utf-8"
            ).splitlines()
            if line.strip()
        ]
        case = next(case for case in cases if case["case_id"] == "E27-sum")
        input_value = SummaryInput.model_validate(case["input"])
        output_value = SummaryOutput.model_validate(case["expected"])

        self.assertEqual(len(input_value.violations), 1)
        self.assertEqual(input_value.violations[0].rule_id, "R6")
        self.assertEqual(output_value.total, 1)
        self.assertEqual(
            output_value.completed
            + output_value.in_progress
            + output_value.delayed
            + output_value.blocked,
            output_value.total,
        )
        self.assertTrue(
            any(risk.startswith("Data quality:") for risk in output_value.risks)
        )


class EvaluatorTests(unittest.TestCase):
    def test_json_extraction_strips_reasoning_and_fences(self):
        raw = '<think>not the answer</think>```json\n{"ok": true}\n```'
        self.assertEqual(evaluate.extract_json(raw, strip_think_tags=True), '{"ok": true}')
        with self.assertRaises(ValueError):
            evaluate.extract_json("No JSON here")

    def test_repair_usage_is_included_in_case_metrics(self):
        case = next(
            json.loads(line)
            for line in (ROOT / "data" / "golden_set.jsonl").read_text(
                encoding="utf-8"
            ).splitlines()
            if json.loads(line)["case_id"] == "E03-cla"
        )
        entry = registry.get(case["prompt_id"], "1.1.0", "gpt-oss-20b")
        config = {
            "input_cost_per_million": 0.0,
            "output_cost_per_million": 0.0,
        }
        with patch(
            "eval.evaluate.call",
            side_effect=[
                ("not json", 0.1, 11, 5),
                (json.dumps(case["expected"]), 0.2, 13, 7),
            ],
        ):
            result = evaluate.evaluate_case(
                case,
                SimpleNamespace(),
                config,
                entry,
                entry.input_model,
                entry.output_model,
            )
        self.assertFalse(result["first_pass_valid"])
        self.assertTrue(result["valid_after_repair"])
        self.assertTrue(result["repair_attempted"])
        self.assertEqual(result["tokens_in"], 24)
        self.assertEqual(result["tokens_out"], 12)
        self.assertAlmostEqual(result["latency_s"], 0.3)
        self.assertEqual(result["estimated_cost_usd"], 0.0)
        self.assertEqual(result["status_accuracy"], 1.0)


if __name__ == "__main__":
    unittest.main()
