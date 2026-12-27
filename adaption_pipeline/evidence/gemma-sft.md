# Teaching Filo when to answer

**27 December 2026, 01:21–01:54 ICT** · [AutoScientist completed one LoRA SFT iteration](gemma-result.json) on `google/gemma-4-31B-it`. The adapted model won **53.83%** of the trainer's internal comparisons with stock Gemma, below the configured 80% target. The job finished at the one-iteration limit. [Adaption derives these comparisons from the uploaded dataset](https://docs.adaptionlabs.ai/autoscientist/interpreting-results/). The API did not return a comparison count. We cannot estimate uncertainty from that percentage or infer a Filo accuracy gain.

**Deployment check at 12:04 ICT.** Production serves base `gemma-4-31b-it`. Our [model catalogue](https://docs.adaptionlabs.ai/api/resources/models/methods/list/) returned the same nine models with and without the hosted filter. The Stack picker showed those nine options. The [AutoScientist results](https://docs.adaptionlabs.ai/runbooks/autoscientist-app-walkthrough/) displayed a training model name and an export option. We tested that exact name on both inference routes using the same account, synthetic counting prompt and settings as the corresponding base control.

| Adaption API | Base Gemma | AutoScientist training name |
|---|---|---|
| Structured Chat Completions | HTTP 200, model ID matched | HTTP 404, `model_not_found` |
| Responses | HTTP 200, model ID matched | HTTP 404, Model not found |

These [access checks](gemma-access-20261227.json) establish availability for this account at the time of testing. Neither 404 produced a Student answer. We assigned no exam score and sent none of the 72 final items. A direct inference ID mapped to this checkpoint is still needed for a [matched comparison](../README.md#gemma-evaluation-gate).

## Checkpoint inspection

We [downloaded the checkpoint](https://docs.adaptionlabs.ai/autoscientist/download-the-model/) privately. Training completed 30/30 steps over one epoch. The [offline verifier](../verify_adapter.py) checked the [archive digest](gemma-checkpoint.json), rank-8 configuration, shapes, byte ranges and 10,956,800 finite parameters in 220 query and value projection tensors. All 110 LoRA B matrices contained nonzero values. This confirms the archive contains adapter weights. It does not measure model behavior.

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
