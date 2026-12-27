# Teaching Filo when to answer

**27 December 2026, 01:21–01:54 ICT** · [AutoScientist completed one LoRA SFT iteration](gemma-result.json) on `google/gemma-4-31B-it`. The adapted model won **53.83%** of the trainer's internal comparisons with stock Gemma, below the configured 80% target. The job finished at the one-iteration limit. [Adaption derives these comparisons from the uploaded dataset](https://docs.adaptionlabs.ai/autoscientist/interpreting-results/). The API did not return a comparison count. We cannot estimate uncertainty from that percentage or infer a Filo accuracy gain.

**Deployment check at 07:35 ICT.** The [model catalogue](https://docs.adaptionlabs.ai/api/resources/models/methods/list/) returned the same nine IDs both with and without the hosted filter. They included base `gemma-4-31b-it` and no model ID for the new adapter. Production therefore serves base Gemma. The 72 final items are reserved for a matched test once both checkpoints can be served on Adaption.

## Checkpoint inspection

We [downloaded the checkpoint](https://docs.adaptionlabs.ai/autoscientist/download-the-model/) privately and checked the archive, adapter configuration, tensor offsets and trainer state without executing any model code. The [sanitized record](gemma-checkpoint.json) includes the archive digest. Training completed 30/30 steps over one epoch. The rank-8 adapter contains 220 tensors for the query and value projections.

| Training step | 6 | 12 | 18 | 24 | 30 |
|---|---:|---:|---:|---:|---:|
| Trainer evaluation loss | 1.035 | 0.570 | 0.353 | 0.306 | 0.289 |

The loss fell during training. The checkpoint has yet to be tested for unsupported answers and false stops on the separate Filo exam.

## Independent base-model validation

[Base Gemma validation](gemma-base-20261227.json) used the [same 60 English and Thai inputs as DeepSeek](gemma-validation.md). Base Gemma passed 20/20 ordinary rules, 8/20 counterfactuals and 16/20 missing rules. It answered 4 incomplete cases, stopped on 10 complete ones and passed 7/20 groups. This sample is separate from the initial 40 English groups and the sealed final exam.

## Why this experiment

[Redacted launch status from the Adaption API](gemma-launch.json) records the model, creation time, mapping and first observed status alongside the local CSV digest. Dataset and run identifiers stay private.

In [40 groups of base-model tests](base-findings.md), the model stopped on all 40 incomplete rules. It also refused 10 complete rules that contradicted familiar knowledge. A learner who taught an unusual rule could receive the wrong signal about missing information. The goal is to reduce those false stops while continuing to abstain when a required operation is absent. An independent solver still checks the mathematics.

## What was sent

| Synthetic Student target | Rows | Expected behavior |
|---|---:|---|
| Ordinary complete rule | 3,600 | Answer using the taught steps and cite active IDs |
| Complete counterfactual rule | 3,600 | Follow even the unusual step, with citations |
| Missing operation | 3,600 | Return STUCK without invented steps |

The same 3,600 question strings each appear under three teaching conditions. The 10 families have 1,080 rows each. English and Thai each account for 5,400 rows. The generator extends the original 2,160 training rows. The 240 validation and 72 final items remain separate. No course material, user text or scoring keys were uploaded.

The [generator](../prepare_gemma.py) validates the original split hashes, duplicate prompts, expected behavior and citations. The [manifest](gemma-sft-manifest.json) records the seed, counts and SHA-256. Adaption reported `succeeded` and 10,800 rows for the **dataset**. That processing status precedes training.

## Training and evaluation

The [public browser checks](public-challenge-20261227.json) used **base Gemma** while the experiment ran. The controlled lesson changed Class B from 10 to 90 students, preserved the confirmed rule, traced the shortcut to B2 and repaired the result to 62. The library's AI Evidence panel shows separate, recorded base-model results.

The [runner](../gemma_run.py) used the Adaption Python SDK 0.21.0, raw prompt/completion columns, instruction SFT, LoRA, one epoch requested, one iteration maximum, no training on inputs and no extra augmentation. The create response identified the source columns as `original_prompt` and `original_completion`. The launch response supplied no final cost. See the [runbook](../autoscientist-pilot.md).

The planned paired run must use the same serving conditions. Report all 24 three-condition groups, false stops, unsupported answers, unusable outputs and citation errors. These are model tests. Student learning gains remain unmeasured.
