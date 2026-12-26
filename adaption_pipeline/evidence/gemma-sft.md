# Teaching Filo when to answer

**27 December 2026, 01:21 ICT** · Adaption AutoScientist accepted one instruction fine-tuning run for `google/gemma-4-31B-it`. Its first response showed `running`, zero completed iterations and no score. Production continues to serve the base model. There is no measured improvement yet.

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

We reserve the 72 final items for one paired run with verified parent and tuned endpoints under the same serving conditions. Report all 24 three-condition groups, false stops, unsupported answers, unusable outputs and citation errors. A trainer win rate, if available, is a separate internal metric. A downloadable adapter alone cannot establish live performance. These are model tests. Student learning gains remain unmeasured.
