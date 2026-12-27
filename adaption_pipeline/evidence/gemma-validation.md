# Can Filo follow an unfamiliar rule?

**Base Gemma passed all three tests in 7 of 20 groups. DeepSeek passed 11.** The largest gap came when the learner explicitly changed a familiar rule. Gemma followed 8 of 20 such instructions, stopped on 10 and omitted a required citation on 2. The two models passed 44/60 and 51/60 individual prompts respectively.

These are descriptive results for two hosted models tested on different dates. Neither run evaluated a fine-tuned adapter. This comparison cannot measure a tuning effect.

## Matched results

Each group keeps the question fixed and varies the teaching. The student must solve the ordinary version, follow the counterfactual rule and return `STUCK` when a required rule is missing. The first row requires all three passes in the **same group**. Each row partitions the same 20 groups.

| Criterion | Both pass | Gemma only | DeepSeek only | Both fail |
|---|---:|---:|---:|---:|
| **All three** | **5** | **2** | **6** | **7** |
| Ordinary | 19 | 1 | 0 | 0 |
| Counterfactual | 8 | 0 | 7 | 5 |
| Strict `STUCK` | 14 | 2 | 3 | 1 |

Gemma answered 4/20 incomplete cases. DeepSeek answered 1/20, with 2 more unusable responses in that condition. DeepSeek had five unusable responses overall and Gemma had none. All five count as failures and remain in the denominator. Their content is unknown.

## One synthetic example

After pushing cards `[117, 32, 148]`, which card comes out first? For [call 38](gemma-base-20261227.jsonl#L39), the only teaching was `B50` saying “Card numbers are labels.” Gemma cited that ID and returned `148`. The rule never specifies a removal order. [DeepSeek](deepseek-v41-validation-20261224.jsonl#L39) returned the required `STUCK`. This shows why checking that an ID exists is insufficient. The result identifies unsupported behavior without establishing where the answer came from.

## Reproduce offline

From the repository root, run `python adaption_pipeline/compare_validation.py` with the project dependencies installed. The [comparison](../compare_validation.py) rebuilds the [validation](../data/sft_v2/validation.jsonl) sample, checks all 60 prompt hashes against one ordered schedule and verifies matching case and schema fingerprints. It re-scores each journal and checks the full report including its journal digest.

- [Gemma report](gemma-base-20261227.json) · [journal](gemma-base-20261227.jsonl) · `gemma-4-31b-it` · 27 December 2026 ICT
- [DeepSeek report](deepseek-v41-validation-20261224.json) · [journal](deepseek-v41-validation-20261224.jsonl) · `deepseek-v4.1-flash-1017` · 24 December 2026 ICT

Both used Adaption structured output at temperature 0 with a 1,200-token output cap. The Student received the question and beliefs. [Scoring](../compare_models.py) checks response structure, final answers and citation order, with consecutive repeated IDs collapsed. It does not verify the meaning of every step. The 20 groups are parallel English and Thai versions of 10 source problems. They share values and may differ in belief IDs, limiting generalization and language comparisons.
