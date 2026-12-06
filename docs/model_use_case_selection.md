# Model-to-Use-Case Selection

## Recommended model allocation

| Prompt | Selected model | Main justification |
|---|---|---|
| Activity Extractor | gpt-oss:20b | 100% schema validity over 26 cases, zero repairs, 71.15% exact match and 2.86 s median latency |
| Progress Classifier | gpt-oss:20b | 100% global activity-level accuracy and macro-F1, zero repairs and 4.09 s median latency |
| Rule Validator | gpt-oss:20b | 24/24 schema-valid, zero repairs, 95.83% violation F1 and 3.88 s median latency |
| Management Summariser | qwen3:8b | Best balanced action, headline and risk ROUGE results, with 100% schema validity |

## Trade-offs and limitations

Qwen achieved 74% Activity Extractor exact match compared with 71.15% for gpt-oss.
However, Qwen's metrics were calculated over 25 schema-valid cases, while gpt-oss had 26 valid cases.
The selection therefore gives priority to complete schema-valid coverage and execution speed.

For Management Summariser, gpt-oss was faster and had higher action and risk ROUGE scores.
Qwen had substantially stronger headline ROUGE and the best average across the three text-quality metrics.

The selected models should be validated further on representative, non-confidential production data before deployment.
