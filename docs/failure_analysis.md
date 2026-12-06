# Failure Analysis – Part B, Task B5

Three annotated examples were selected from the model evaluation
results to illustrate extraction, classification and validation failures.

## 1. Activity Extractor – N02-ext

**Model:** DeepSeek R1 8B  
**Prompt:** activity_extractor v1.0.1  
**Category:** Normal  
**Failure type:** Text-format / exact-match discrepancy

Expected blocker: `Approval note pending`

Predicted blocker: `Approval Note Pending`

The model extracted the correct blocker meaning and category, but
capitalization differed from the reference output. The response was
schema-valid. This is a formatting mismatch rather than a substantive
blocker-identification error.

**Cause:** Inconsistent capitalization of extracted free text.

**Proposed improvement:** Define a consistent capitalization convention
in the prompt. Where business semantics permit, use case-insensitive
comparison for this field. Preserve the original recorded metric and
document any evaluation normalization separately.

## 2. Progress Classifier – N01-cla

**Model:** DeepSeek R1 8B  
**Prompt:** progress_classifier v1.1.0  
**Category:** Normal  
**Failure type:** Incorrect temporal reasoning

Input:
- Report date: 2026-12-05
- Planned date: 2026-12-09
- Progress: 70%

Expected:
- Status: In Progress
- Delay days: 0
- Escalation owner: null

Predicted:
- Status: Delayed
- Delay days: 4
- Escalation owner: Section Head

The model incorrectly interpreted a future planned date as a past date,
causing an incorrect status and unnecessary escalation.

**Cause:** Reversed date comparison / temporal reasoning error.

**Proposed improvement:** State the delay calculation explicitly:
`max(0, report_date - planned_date)` in calendar days.
A future planned date must not be treated as delayed. Date arithmetic
can also be performed deterministically in Python.

## 3. Rule Validator – E04-val

**Model:** DeepSeek R1 8B  
**Prompt:** rule_validator v1.0.1  
**Category:** Edge  
**Failure type:** Structured-output / schema-instance confusion

Expected output:
`{"passed": true, "violations": []}`

The initial response was empty or non-text. The repair response returned
a JSON Schema definition containing `$defs` rather than only the
required output instance. Pydantic rejected `$defs` as an extra field.

The expected result was valid: the activity was delayed by three days,
and no escalation was required for this boundary case under the
defined business rules.

**Cause:** The model confused the output schema definition with the
JSON instance required by the application.

**Proposed improvement:** Explicitly prohibit schema metadata such as
`$defs`, `properties` and `required` in the response. Require only the
output object and use supported structured-output enforcement where
available.

## Overall findings

The examples reveal three distinct weaknesses:

1. Surface-form inconsistency can affect exact-match extraction metrics.
2. Date reasoning can produce incorrect business classifications.
3. Schema-instance confusion can cause structured-output validation
   failures even after a repair attempt.

These findings demonstrate why both semantic task metrics and
first-pass / after-repair schema validity must be measured.

The evaluated data is synthetic and does not establish production
readiness. Further validation on representative, approved business
data would be required.
