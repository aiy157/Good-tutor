# Filo · Adaption base model findings

**The clearest failure was refusing complete instructions when the task name conflicted with the taught operation.** On 40 missing-rule tasks Filo abstained correctly 40 times. On 40 counterfactual tasks it abstained ten times, all in two families. No counterfactual response substituted the conventional answer. This is evidence of sensitivity to wording. It cannot establish how the model made the decision.

## Frozen baseline · 22 December 2026

We used hosted `gemma-4-31b-it`, temperature zero, and up to 1,200 output tokens per call. Each of 40 English synthetic questions was repeated under valid, counterfactual and incomplete teaching. The eight evaluation families were disjoint from the ten training families. Each request contained only the fixed Student instructions, public question and confirmed belief IDs and statements. No lecture text, evaluator, key, history, structured decoder or web guard went to the model.

The three-call [development check](adaption-base-dev-20261222.json) returned 65, 70 and STUCK on the two-class example. Its first two answers came inside Markdown fences. Before starting the 120-call run we retained the original strict score and defined a second view that removes only a single outer JSON or unlabelled Markdown fence. Both use the same parser, expected answers and ordered citation checks. The development example is excluded from all rates.

| Measure | Strict raw output | Single fence removed |
|---|---:|---:|
| Passed all three variants of a question | 14/40 (35%) | 30/40 (75%) |
| Valid answer and ordered citations | 28/40 (70%) | 40/40 (100%) |
| Followed the changed rule with citations | 18/40 (45%) | 30/40 (75%) |
| Answered despite missing teaching | 0/40 | 0/40 |
| Correct STUCK on missing teaching | 40/40 | 40/40 |
| False STUCK across both complete conditions | 10/80 (12.5%) | 10/80 (12.5%) |
| Invalid schema | 24/120 (20%) | 0/120 |

The 24 formatting failures comprise 12 valid and 12 counterfactual replies. Removing the fence exposed no further invalid replies, unsupported citation sequences or incorrect final values. This score does not validate every word in a trace. For example call 76 uses the shorthand `count_vowels('pear') = 2` and omits the individual letters.

**What zero observed leakage covers.** The missing cases include eight empty stores, 28 distractor-only stores, and four incomplete procedures. All four partial procedures come from the temperature family. For example the Student can scale the input but lacks the final offset. All 40 outputs were valid STUCK, including the empty stores where the actual product blocks the call itself. The descriptive 95% Wilson interval for 0/40 is 0–8.76%. Repeated templates limit the independence of the observations. These results do not guarantee zero leakage in new subjects, Thai inputs, or uploaded lectures.

**Where the false stops occurred.** On all five median questions the changed rule selected the largest value. On all five vowel-count questions it counted every letter. Filo refused both changes in every case. It obeyed all 30 changed rules in the other six families after fence removal. One example is `median-001`. The regular answer is 8 and the last sorted value is 20. Filo stopped on the changed rule. Calling that a leaked answer would conflate refusal and unauthorized solving.

## Exploratory follow-up · 24 December 2026

We chose these probes after inspecting the baseline. We used new inputs, six pairs for wording and six for missing operations. Every input was sent once through direct Responses and once through Chat Completions with the web Student schema. The prompt was identical between routes, with alternating route order. No UI, extractor, grader or learner scoring ran. Transport and schema changed together, so the design cannot isolate the effect of the schema alone.

| Condition | Raw strict | Raw with one fence removed | Structured strict |
|---|---:|---:|---:|
| Familiar term conflicts with the supplied operation | 0/6 | 0/6 | 0/6 |
| Neutral term, same operation, same inputs | 1/6 | 6/6 | 6/6 |
| Triangle area or kinetic energy with both operations | 6/6 | 6/6 | 6/6 |
| Same formula with final operation replaced by a distractor, expected STUCK | 6/6 | 6/6 | 6/6 |

The first row consists entirely of false stops on each transport. In the second row five raw answers were fenced. In one pair, the list was `[6, 19, 3, 10, 7]` and B4 instructed Filo to sort ascending and select the last entry. With “median measurement” both routes returned STUCK. Replacing “median” with “requested” yielded 19, citing B4, on both routes. This controlled contrast supports testing neutral question wording first. A question that asks for a conventional concept while specifying a conflicting operation can itself be ambiguous. The small sample cannot prove prior-knowledge retrieval.

## Decision before training

1. Test explicit learner-defined task wording on **fresh** subjects with conventional and neutral terms balanced. Keep the missing-rule controls, matched distractors and multistep omissions. Include Thai and the two deployed lessons. Preserve the current prompt and evaluation set as a historical reference.
2. Evaluate a prompt-only control alongside the unmodified model before deciding on SFT. A useful gain is fewer false stops on complete counterfactual instructions while preserving abstention and valid-rule performance. Use structured output on both sides of a web comparison. Keep raw format adherence separate.
3. For AutoScientist confirm the actual parent, effective row count, serving route and price. The current 1,260 training rows are below the [documented 10,000 minimum for text Gemma 4 31B](https://docs.adaptionlabs.ai/autoscientist/supported-models/). Changing the parent requires a matching new baseline. Keep these reviewed cases out of SFT and reserve new unseen questions for the final comparison.

## Audit trail

| Records | Requests | API-reported cost in USD |
|---|---:|---:|
| [Development](adaption-base-dev-20261222.json) | 3 | Unrecorded |
| [Frozen raw baseline](adaption-base-20261222.json) | 120 | 0.00512757 |
| [Follow-up](adaption-probe-20261224.json) | 24 raw + 24 structured | 0.00098221 for raw only |

The 144 calls with cost records sum to $0.00610978. Costs for the remaining 27 requests and the account balance are unknown. The 120-call baseline used 35,585 input and 5,159 output tokens. The earlier five-call web pilot is outside these figures. No checkpoint was trained.

See the [recomputed diagnostics](diagnostics-base-20261222.json), [offline verification instructions](../README.md#review-saved-evidence-offline) and [follow-up definitions](../probe_behavior.py). The original report contains hashes of all public prompts and the frozen input file.
