# B6 – Reflection

## What worked

The Prompt Registry successfully separated the BIW activity workflow into four
specialised tasks: activity extraction, progress classification, rule
validation and management summarisation. Versioned prompts and Pydantic
schemas made the outputs more consistent and allowed the same Golden Set to
be evaluated across three open-weight model families.

The evaluation covered 99 Golden Set cases across the three models, giving
297 model-case evaluations. This made it possible to compare schema validity,
task-specific quality, latency and token usage rather than selecting a model
based only on its apparent response quality.

The classifier version experiment also showed the value of prompt versioning.
On the same 24 cases, progress_classifier v1.1.0 improved GPT-OSS first-pass
schema validity from 87.5% to 100% and reduced repair attempts from 3 to 0.
Task accuracy remained unchanged on this test set, while average input-token
usage increased. This illustrates that a prompt change can improve reliability
without necessarily improving task accuracy.

## What failed

Model behaviour varied significantly by task. DeepSeek R1 performed poorly
on the rule-validator workload: only 14 of 24 cases were schema-valid after
repair, with a P50 latency of approximately 141 seconds and 16 repair attempts.
One repair response returned a JSON Schema definition instead of a valid
output instance.

DeepSeek also incorrectly classified an activity as delayed when its planned
date was later than the report date. This exposed a weakness in applying
date-based business rules consistently.

Qwen achieved the highest extractor exact-match score among the reported
valid cases, but one case remained invalid after repair. A separate extractor
example showed a case-sensitive wording difference that affected exact-match
scoring even though the meaning was preserved.

The evaluation metrics also required careful interpretation. The classifier's
native per-case macro-F1 aggregation did not represent pooled activity-level
macro-F1, so an independent metric audit was needed before drawing conclusions.

## What surprised me

No single model was best for every prompt. GPT-OSS 20B was fast and reliable
for several structured-output tasks, while Qwen3 8B gave the strongest
balanced summarisation scores. DeepSeek R1's reasoning-oriented behaviour did
not translate into better rule-validation performance in this setup.

The results showed that model selection must consider task quality, schema
reliability, repair frequency and latency together. Model size or reasoning
capability alone is not enough to predict suitability.

## Limitations of the Golden Set

The evaluation used 99 synthetic cases derived from 27 source updates. This
is larger than the assignment minimum, but it cannot represent every variation
in real BIW reporting, terminology, date patterns, incomplete updates or
exception conditions.

The expected outputs were checked against the defined schemas and business
rules. However, independent domain-expert approval has not been recorded;
therefore, the results should be treated as an evaluation of the defined
synthetic scenarios, not proof of production accuracy.

The Golden Set should be expanded with additional masked and approved real
examples, especially unusual date combinations, ambiguous blockers, missing
owners, conflicting progress statements and new business-rule exceptions.
A separately maintained hold-out set would help detect overfitting to the
current test cases.

## What production would require

Before deployment in the organisation, the system would need:

- Monitoring of first-pass and post-repair schema validity, task accuracy,
  repair frequency, P50/P95 latency, token usage and model errors.
- Drift monitoring for changes in reporting language, activity types,
  ownership structures and business rules.
- Prompt and model governance, including version control, documented changes,
  regression testing and authorised approval before release.
- Human review for uncertain outputs, unresolved blockers and escalations.
  The system should support reporting decisions rather than make unapproved
  operational decisions.
- Data protection controls, access restrictions, retention policies and
  sanitised logs.
- Capacity and cost monitoring for the selected inference hardware or
  deployment provider.

The current local Ollama experiments had no hosted API cost. Production
planning would still need to account for hardware capacity, maintenance,
inference time and operating costs.

## What I would do differently

I would separate deterministic business calculations from language-model
tasks more clearly. For example, overdue days and escalation thresholds
should be calculated and checked in Python using the report date and planned
date, while the language model focuses on extracting activity information
and preparing readable summaries.

I would also establish independent domain review of the Golden Set before
using its scores as a production acceptance benchmark.
