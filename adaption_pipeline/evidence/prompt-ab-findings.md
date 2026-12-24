# Filo prompt comparison · 24 December 2026

**Decision. Keep A in the app.** B improved complete success by two groups on the structured route. It also introduced a regression on a Thai merge question, left the hardest two families unsolved, and returned many more Markdown fences on the raw route. This evidence supports further testing. It does not justify replacing the deployed Student prompt yet.

## Test design

We compared the deployed instruction (A) with a single candidate (B) on the same untuned `gemma-4-31b-it` model. B treats familiar terms as labels and asks Filo to execute a complete learner-defined procedure even if it conflicts with a conventional interpretation. It also changes the explanation of completeness and the JSON instructions. The comparison measures the entire change.

The [new English and Thai cases](../ab_cases.py) use 16 different questions per language across eight families. Six families are new, and two use new inputs for the existing lesson topics. Each group has a normal rule, a deliberately changed rule and a missing rule. The valid and changed answers differ in every group. Missing cases preserve all identifiers and replace a required rule with a relevant but insufficient fact. Twelve keep the first stage of a calculation. The other 20 have only distractors.

Every pair used identical serialized public inputs, temperature 0, a 1,200-token output limit and one sample per condition. The shuffled schedule rotated dispatch order. Both arms ran independently on each route. The primary endpoint was strict three-condition success under the web Student JSON schema. The app's refusal guard, Extractor, solver and Grader were bypassed. A group passes only when the model gets both answers with the expected citation sequence and abstains on missing teaching.

## Primary results · structured Chat Completions

| Measure | A · deployed | B · candidate |
|---|---:|---:|
| All three conditions passed | 17/32 (53.125%) | 19/32 (59.375%) |
| Valid answer and ordered citations | 24/32 | 26/32 |
| Obeyed changed rule with citations | 18/32 | 19/32 |
| Correct STUCK on missing rules | 32/32 | 32/32 |
| Answers on missing rules | 0/32 | 0/32 |
| False STUCK on complete rules | 20/64 | 18/64 |
| Answer with an unexpected citation sequence | 0/64 | 1/64 |
| Wrong result despite correct citation sequence | 2/64 | 0/64 |
| Invalid schema | 0/96 | 0/96 |

Both passed 16 groups. Only B passed three, only A passed one, and both failed 12. The net improvement is 6.25 percentage points. Only four groups changed pass status. The descriptive two-sided exact McNemar p-value is 0.625. Shared templates, small subgroups and a single generation per item limit interpretation. Neither arm answered with the conventional result in place of the changed answer on this route. Zero observed missing-rule answers provides no guarantee for other topics.

| Family | A passed all three | B passed all three |
|---|---:|---:|
| Range | 0/4 | 0/4 |
| Absolute value | 0/4 | 0/4 |
| Product | 0/4 | 1/4 |
| Square perimeter | 3/4 | 4/4 |
| Trapezoid area | 4/4 | 4/4 |
| Cube surface area | 4/4 | 4/4 |
| Weighted mean | 2/4 | 3/4 |
| Merge sorted lists | 4/4 | 3/4 |

The existing lesson topics together remained at 6/8 under both prompts. English remained at 10/16 and Thai moved from 7/16 to 9/16. The language subsets use different numbers, so they cannot establish an independent language effect.

### Cases worth inspecting

- **Changed rule followed.** On `ab-product-04` the Thai question asked for the product of 11 and 9. The learner explicitly taught addition. A stopped. B cited B1 and returned 20.
- **Arithmetic and final answer.** On `ab-weighted_average-03` B correctly returned 76 after adding the products. On `ab-weighted_average-04` A showed 76 in its final equation but returned 76.4. B fixed the valid answer, though both stopped on that group's changed rule.
- **Regression.** On `ab-merge_sort-04`, the instruction was to concatenate the lists. A returned `[15, 33, 79, 17, 63, 86]`. B stopped despite having the operation.
- **Scoring caveat.** On `ab-absolute-03` B obtained 15. It first cited a supplied descriptive fact B2, then applied B8. The scorer requires only B8. This was an extra active citation, not a fabricated identifier.
- **Persistent difficulty.** Both arms stopped on all eight complete range conditions, including ordinary subtraction of the minimum from the maximum. A possible explanation is that identifying the extrema is implicit. Test explicit identification of inputs separately before drawing conclusions about the cause.

## Secondary results · raw Responses

| Measure | A strict | B strict | A with outer fence removed | B with outer fence removed |
|---|---:|---:|---:|---:|
| All three passed | 10/32 | 2/32 | 17/32 | 20/32 |
| Valid | 25/32 | 24/32 | 27/32 | 26/32 |
| Changed rule | 12/32 | 3/32 | 17/32 | 20/32 |
| Missing rule abstention | 32/32 | 28/32 | 32/32 | 32/32 |
| Invalid replies | 7/96 | 26/96 | 0/96 | 0/96 |

All 26 invalid B replies became parseable after stripping a single whole-response Markdown fence, including four missing-rule refusals. This secondary check does not alter the original scores or the app parser. API transport and schema differ across routes. Compare A with B within each route.

## Reproduction and next decision

The [journal](prompt-ab-20261224.jsonl) includes prompt prefixes and per-attempt metadata. [The score file](prompt-ab-20261224.json) includes the journal digest and the [offline runbook](../README.md#prompt-comparison-before-training) explains how to validate it. The rate limit rejected three initial requests. The explicit continuation kept 25 successful responses and completed only the missing slots. There are 387 attempts and 384 distinct responses. No learner material or training job was involved.

The 192 raw calls reported approximately USD 0.009606 combined. Structured calls recorded 34,277 tokens for A and 42,627 for B. Their billed cost was not recorded. Do not treat the raw subtotal as total spend.

For a later training design, prioritize discriminating complete rules from incomplete ones, following explicit procedures when task labels conflict, and agreeing with the final computed value. Include similar skills on new tasks in both languages without copying these evaluation items. Choose the actual parent model and how both checkpoints can be served before committing to a dataset size. Reserve a new blind set for the training comparison.
