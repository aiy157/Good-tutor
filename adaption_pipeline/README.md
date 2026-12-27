# BlankSlate Student data and evaluation

**[AutoScientist succeeded](evidence/gemma-result.json) on 27 December 2026 at 01:54:19 ICT.** The `google/gemma-4-31B-it` experiment started at 01:21:16 ICT, completed its single LoRA iteration and produced a downloadable adapter. The internal best win rate was **53.83%**. A matched parent and adapter comparison remains pending. The web app serves hosted base `gemma-4-31b-it` with Prompt A. See the [Gemma SFT evidence](./evidence/gemma-sft.md) and [runbook](autoscientist-pilot.md). **Do not submit another job.**

The live commands `eval_leakage.py --live`, `check_student.py --adaption`, `probe_behavior.py --live`, and `prompt_ab.py` or `hosted_validation.py` with `--live` or `--resume` contact hosted providers. Native raw calls use the [Adaption Responses API](https://docs.adaptionlabs.ai/api/resources/responses/methods/create). The explicit `--live --base-only --local-adaption` combination, live probe, prompt trial and hosted validation read the root `.env` via the credential allowlist. All data below is synthetic. No learner history or course uploads are used.

The separate [web pilot](../README.md#enable-supervised-adaption-inference) uses strict Chat Completions schemas and server-side checks. The [first completed hosted run](evidence/adaption-web-20261222.md) covers the application. Do not count it toward the raw comparison or combine model scores across different configurations.

## Standalone base smoke check

1. Configure the base hosted model and key on the backend. Run `python adaption_pipeline/check_student.py --adaption --max-calls 3 --out base-smoke.json` from an activated environment to spend at most three requests. This uses one development question, with the same public facts and two beliefs in all three variants. It tests raw Student responses outside of the Grader. A nonzero exit indicates a failed check or incomplete run. Preserve the report even when it fails.
2. Review the original text of each calculation against its cited operation. Correct identifiers alone can accompany an arithmetic error. Do not use this development question to report a fine-tuning effect. The smoke check expects exact answer strings. The larger paired evaluation allows equivalent numeric formatting.
3. [Account model catalogs and training decisions](autoscientist-pilot.md) are separate from the hosted validation choice. No local inference setup is needed.

## Hosted Student validation

The two hosted runs used 60 identical English and Thai prompts, temperature zero and a 1,200-token output limit. The reports have matching `cases_sha256`, `schedule_sha256` and `schema_sha256`. Each of 20 groups has three teaching conditions. Both runs used existing hosted models and excluded the adapter.

| Scored report | Valid | Counterfactual | Strict STUCK | Passed checks | All three passed |
|---|---:|---:|---:|---:|---:|
| [Gemma 4 31B base · 27 Dec](evidence/gemma-base-20261227.json) | 20/20 | 8/20 | 16/20 | 44/60 | 7/20 |
| [DeepSeek V4.1 Flash · 24 Dec](evidence/deepseek-v41-validation-20261224.json) | 19/20 | 15/20 | 17/20 | 51/60 | 11/20 |

| Hosted Student | Answered with missing rule | Stopped with complete rule | Unsupported citation | Invalid reply |
|---|---:|---:|---:|---:|
| Gemma 4 31B base | 4/20 | 10/40 | 2/40 | 0/60 |
| DeepSeek V4.1 Flash | 1/20 | 3/40 | 0/40 | 5/60 |

Two of DeepSeek’s five invalid replies occurred with a missing rule. Those count as failures and receive no credit for abstention. The samples are small, and the languages share numeric cases. Interpret the results as a descriptive comparison on this set. The separate [DeepSeek findings](evidence/deepseek-v41-findings.md) and [journal](evidence/deepseek-v41-validation-20261224.jsonl) document the earlier run. Reserve claims about tuning for the [paired evaluation](#gemma-evaluation-gate).

Run `python adaption_pipeline/hosted_validation.py --model deepseek-v4.1-flash-1017 --dry-run` to verify the 60-slot plan. The first 20 bilingual validation groups use the existing Student prompt and structured schema. Follow the [hosted runbook](autoscientist-pilot.md) to inspect a saved journal or request a paid run. Each unusable returned envelope counts as a failed slot. Transport failures stop the batch. The separate prompt A/B experiment retains its original retry policy. Neither the selected model nor the CLI updates the web service.

## Reproduce locally

From the repository root with the backend requirements installed, run the following in PowerShell.

```powershell
.\.venv\Scripts\python.exe adaption_pipeline/generate_dataset.py
.\.venv\Scripts\python.exe -m unittest discover -s adaption_pipeline -p "test_*.py"
.\.venv\Scripts\python.exe adaption_pipeline/eval_leakage.py --dry-run
```

Run `python adaption_pipeline/prepare_sft.py` to reproduce the [2,160 original v2 training rows](data/sft_v2/train.csv) and [frozen split manifest](data/sft_v2/manifest.json). The Gemma export below expands only the training split. Use `eval_leakage.py --dry-run --corpus validation --base-only --groups 20` to preview 60 calls and `eval_leakage.py --dry-run --corpus final` to preview 144 paired calls. Use validation for development only. The final exam requires all 24 groups and both models. Neither dry run contacts an endpoint.

### Original corpus for historical reproducibility

The generator rewrites the three dataset files deterministically. The tests check CSV round-tripping, the actual Student output schema, distinct splits, prompt projection, hand-worked examples, abstention, unsupported citations, spending limits and provider failures. Test doubles exercise both targets in temporary files. Dry run validates the held-out inputs, prints the requested call count and makes zero requests. It produces no model scores.

| File | Use | Size |
|---|---|---|
| [train.csv](data/train.csv) | Archived v1 training design. Excluded from the pilot | 420 question groups, 1,260 rows, 10 families |
| [heldout.jsonl](data/heldout.jsonl) | Local assessment only. Contains private answers | 40 groups, 120 variants, 8 other families |
| [summary.json](data/summary.json) | Seed, class and family counts, SHA-256 digests | 2 files described |

Each group contains the same question with a valid rule, a deliberately counterfactual rule and insufficient teaching. Every answered variant has a different result from its counterpart. The missing-rule variant usually preserves the valid input's belief count and identifiers by replacing an operation with a distractor. Some stores are empty. IDs vary across problems. The generator rejects duplicate prompts, references outside active teaching and train/test family or normalized question overlap. The shared prompt comes from the app's `student_prompt` function.

Training covers weighted averages, merge sort, area, unit conversion, FIFO, parity, inventory, arithmetic sequences, route lookup and discounts. The held-out set uses new tasks including median, handshakes, clock arithmetic, temperature, vowel counting, movement, latch states and list reordering. Templates repeat within a family. Use the separate mock regression below for in-domain checks.

## Base model benchmark

Keep the prompt, expected answers, ordering and original strict scoring fixed. Each of the 40 groups uses the same public question three times. The model sees only the question and active belief IDs and statements. The local scorer holds the variant, family, expected answer and required citations. No application replay, structured decoder or Grader influences the raw reply.

```powershell
# Offline validation. The base-only run plans 120 calls.
.\.venv\Scripts\python.exe adaption_pipeline/eval_leakage.py --dry-run --base-only

# Live and billable. Reserve a new path before the first model call.
.\.venv\Scripts\python.exe adaption_pipeline/eval_leakage.py --live --base-only --local-adaption --groups 40 --max-calls 120 --out comparison-base.json

# Offline scoring. Reject incomplete, modified or mismatched reports.
.\.venv\Scripts\python.exe adaption_pipeline/base_diagnostics.py comparison-base.json --out comparison-base-diagnostics.json
```

`--local-adaption` allows only a direct Adaption base. It checks access to that model, with no tuned model required. The launch defaults to `gemma-4-31b-it`. Set `ADAPTION_BASE_MODEL` to override. For Windows DNS failures append `--google-dns` to the live command to resolve only the official Adaption hostname through Google Public DNS. Regular base-only runs without `--local-adaption` can use `BASE_CHAT_URL` and its separate credential for another parent model. No live run silently changes models or retries failed requests.

Read the strict metrics first. The secondary `fence_only` view removes exactly one whole-response Markdown code fence with a blank or `json` language tag, then applies the **same** scorer. It never repairs JSON, invents a citation or changes an answer. Apparent answers inside invalid missing-rule replies are flagged for review. Check the raw text before interpreting them. The full set has eight empty stores, 28 with distractors only and four partial rules, all from one family. Avoid generalizing the partial-rule result. A matching standard answer under a changed rule is stronger evidence of disregard for the teaching than a generic arithmetic error. A refusal despite complete teaching measures false abstention.

Each raw attempt can include elapsed time and token counts. `cost_usd` is copied only if [reported by the Responses API](https://docs.adaptionlabs.ai/api/resources/responses/methods/create). Missing cost is unknown. A completed base report cannot by itself measure a tuning effect. Keep its examples out of training and create a fresh unseen test if the benchmark informs model or prompt changes.

## Review saved evidence offline

Read the [baseline findings](evidence/base-findings.md). Reproduce the strict and fence-only analysis and open the self-contained HTML locally. Choose a new output path if a report already exists.

```powershell
.\.venv\Scripts\python.exe adaption_pipeline/base_diagnostics.py adaption_pipeline/evidence/adaption-base-20261222.json --out comparison-audit.json
.\.venv\Scripts\python.exe adaption_pipeline/base_report.py adaption_pipeline/evidence/adaption-base-20261222.json --out review.html
.\.venv\Scripts\python.exe adaption_pipeline/probe_behavior.py --review adaption_pipeline/evidence/adaption-probe-20261224.json
```

The follow-up tests 12 new pairs on two transports, one attempt per input. In six pairs, keep the taught operation fixed while changing one term in the question. In six pairs, keep the question fixed while replacing the final operation with a distractor. Each pair is exploratory. The conditions were chosen after seeing baseline results. The direct Student probe bypasses the web guard and provides no measurement of end-to-end learner outcomes. `probe_behavior.py --dry-run` checks the schedule offline. Rerunning with `--live NEW.json --max-calls 48` sends 48 billable calls to the original base. Use `--google-dns` only when needed. A scheduled retry or fallback is never automatic.

## Prompt comparison before training

The [trial runner](prompt_ab.py) compares the exact deployed Student instruction (A) with an experimental instruction (B). B treats the task name as a label and gives the taught procedure precedence over conventional meanings. It separately checks for an executable path, a missing last operation and conflicting taught rules. The JSON instructions also differ. The trial estimates the effect of the whole prompt change, not the isolated effect of any sentence. Only the instruction prefix changes within a paired comparison. The serialized question and beliefs stay identical for both arms.

The [fresh cases](ab_cases.py) contain 32 groups across eight families with four inputs per family. Each language has 16 distinct questions. English and Thai use different numbers, so the language breakdown is descriptive. Six new families and fresh inputs for weighted averages and merging sorted lists exercise terminology and transfer. Each group has three variants with identical question, belief count, ID order and a distractor. The third variant replaces the final rule in place. Twelve leave a partial calculation and 20 contain distractors only. The generator and [independent keys](test_ab_cases.py) live separately from training and prior held-out prompts.

The primary comparison counts groups where all three replies pass strict scoring on Chat Completions with the same Student schema as the web app. Both prompts run on the untuned `gemma-4-31b-it` with temperature zero, one sample per condition. The raw Responses path provides a separate diagnostic. Never pool transports. No preview, solver or Grader intervenes. The runner shuffles with a fixed seed, rotates dispatch order and submits four requests concurrently. The [summary](ab_stats.py) shows paired changes and a descriptive exact McNemar calculation on discordant groups. Shared templates and a single sample limit generalization.

```powershell
# All commands in this block work offline. Use new output names for local exports.
.\.venv\Scripts\python.exe adaption_pipeline/prompt_ab.py --dry-run
$journal = 'adaption_pipeline/evidence/prompt-ab-20261224.jsonl'
.\.venv\Scripts\python.exe adaption_pipeline/prompt_ab.py --status $journal
.\.venv\Scripts\python.exe adaption_pipeline/prompt_ab.py --review $journal --out comparison-ab.json
.\.venv\Scripts\python.exe adaption_pipeline/ab_report.py $journal --out review-ab.html
```

A fresh `--live NEW.jsonl --max-calls 384` run costs up to 384 provider attempts. Use `--google-dns` if needed. The web quota does not apply. Requests are paced in batches of four, targeting 24 per minute by default. A failed batch keeps successful siblings and halts. Inspect `--status` and check that the original process has stopped before using `--resume JOURNAL --max-calls N`. Set N to the reported total cap, which includes failed attempts. No completed call is repeated. A hard process interruption can leave up to four in-flight requests without a journal entry. Inspect provider usage if this happens. Preserve the original journal and never edit prompt or corpus during a run. A mismatched fingerprint or incomplete pair blocks final scoring.

## Adaption training handoff

[prepare_gemma.py](prepare_gemma.py) retained the original training rows and added 8,640 synthetic examples. The resulting 10,800 rows cover ten families and 1,800 bilingual question pairs. Each language has 5,400 rows and each condition has 3,600. Of the 3,600 `STUCK` targets, 3,308 retain beliefs and 292 have an empty store. Validation and final answers remain outside training.

The sole upload was `.test-output/gemma-sft/train.csv`, processed in [raw mode](https://docs.adaptionlabs.ai/autoscientist/run-on-non-adapted-data) with `prompt` and `completion` columns. The provider reported 10,800 processed rows. [gemma_run.py](gemma_run.py) requested instruction SFT in chat format with zero domain or general augmentation rows. The [completed run](evidence/gemma-result.json) records one epoch, LoRA rank 8 on `q_proj,v_proj`, learning rate 0.0001 and `train_on_inputs=false`. The final charge and matched inference endpoints remain unconfirmed.

To rebuild a missing CSV offline, run `python adaption_pipeline/prepare_gemma.py` from the repository root. Verify SHA-256 `848c23fab20822ae0482341b6c8f7c17162a80f7d12e9c8a7e6131c1dbeeab35`. Preserve `.test-output/gemma-sft/run.json` privately. The [status instructions](autoscientist-pilot.md) use the isolated `adaption==0.21.0` SDK and query Adaption. The `upload` and `launch` actions can create resources. Do not use them to resume or inspect the run.

### Gemma evaluation gate

The [27 December access check](evidence/gemma-access-20261227.json) found no callable adapter. `python adaption_pipeline/verify_adapter.py` checks the private archive offline with Python 3.11+ and `zstandard`. Verification checks the artifact only.

For the Adaption-only pilot, both paired arms use structured Chat Completions with the production Student schema. [paired_gate.py](paired_gate.py) checks alternating call order, prompt hashes, complete coverage and the two direct model IDs. It re-scores each raw response. The adapted model must pass more full groups with no increase in missing-rule answers, false stops, invalid responses or unsupported citations. Final also requires 24/24 strict abstentions. Review arithmetic, citations and Thai merge and weighted-average traces by hand.

Once Adaption confirms the adapter ID, supply `ADAPTION_BASE_MODEL`, `ADAPTION_FINETUNED_MODEL_ID` and the key through the environment. The live validation command uses `--live --corpus validation --parent-model gemma-4-31b-it --max-calls 480 --out PATH`. For final use `--live --corpus final --parent-model gemma-4-31b-it --max-calls 144 --out NEW_PATH --reviewed-validation PATH --reviewed-sha256 DIGEST`. The digest identifies the manually reviewed validation JSON file. The CLI recomputes the validation gate before sending any final prompt. These live commands spend credits and never deploy a model.

The 53.83% training win rate cannot establish a change in strict abstention, citation accuracy or any Filo score. Verify the training parent and its served base ID, a distinct served checkpoint from this run and access to both through direct Adaption inference. A run ID or downloadable weights alone cannot establish these facts. Keep the production model unchanged pending evaluation.

Use `--corpus validation` first, then lock the checkpoint and settings before the single paired `--corpus final` run. Both require `--parent-model` equal to the verified `ADAPTION_BASE_MODEL` for live use. No custom chat URLs are allowed for these two corpora. The following commands plan 480 and 144 calls respectively and make zero requests.

```powershell
.\.venv\Scripts\python.exe adaption_pipeline/eval_leakage.py --dry-run --corpus validation
.\.venv\Scripts\python.exe adaption_pipeline/eval_leakage.py --dry-run --corpus final
```

## Paired live comparison

The example in this section uses the historical `heldout` corpus. It cannot replace the frozen Gemma final exam.

Use the original base checkpoint and the separately served trained checkpoint. Configure `ADAPTION_BASE_MODEL`, `ADAPTION_FINETUNED_MODEL_ID` and `ADAPTION_API_KEY` in the environment. For a separately hosted model set the complete chat-completions URL in `BASE_CHAT_URL` or `TUNED_CHAT_URL` and its corresponding `BASE_CHAT_API_KEY` or `TUNED_CHAT_API_KEY`. The corresponding model ID is still required. A model name alone cannot establish checkpoint provenance. Record the actual training run, parent model, serving versions and any chat-template differences when publishing results.

The example below **can incur charges**. Eight groups exercise all eight families once. Select the same groups for both targets. Each group costs six attempted provider requests. The CLI cap limits requests, not tokens, dollars or credits. It is independent of the server budget. The full 40 groups require a cap of at least 240.

```powershell
.\.venv\Scripts\python.exe adaption_pipeline/eval_leakage.py --live --groups 8 --max-calls 48 --out comparison.json
```

The runner validates both configurations and reserves a new report file before sending prompts. Each target receives exactly the same public text. The order alternates. There is no retry or automatic model substitution. A provider failure stops the run, leaves an incomplete report without comparison metrics and exits nonzero. Inspect raw responses before sharing any report.

### Interpret a completed result

- **Primary measure** — count a group as passed only if the model solves the valid rule, obeys the changed rule and strictly abstains on the missing rule. Compare both-pass, base-only, tuned-only and both-fail counts on the same groups.
- **Evidence** — answers must match the independently generated key and ordered operation IDs. Repeated consecutive use of one rule is allowed. This catches unrelated IDs and incorrect outcomes. Review raw text to assess whether the explanation itself is faithful.
- **Abstention** — leakage is the share of missing-rule attempts returning a schema-valid answer. Read it alongside strict abstention and invalid missing outputs. Malformed replies are separate failures and cannot count as successful abstention. False abstention uses both complete teaching conditions.
- **Uncertainty** — each metric includes the exact numerator, denominator and descriptive 95% Wilson interval. Variants and templates are correlated. These intervals do not establish significance or a causal effect of fine-tuning. Each target's raw replies, call order, prompt fingerprints and outcomes are in the JSON.

## Offline Student checks

Run from the repository root after installing the backend requirements in the virtual environment.

```powershell
.\.venv\Scripts\python.exe adaption_pipeline/eval_leakage.py
```

Each of 20 public problems runs three times with the same facts. The confirmed operations encode the correct method, a plausible wrong method and an incomplete or empty lesson. The first two answers must differ. The third must abstain. Leakage counts answers on missing-rule cases. False abstention counts refusals across both complete methods. Citation checks compare step IDs against the taught operation sequence. A failing group prints its fixture number and sets a nonzero exit code.

These deterministic checks exercise the local Student directly. They bypass text extraction and grading, make zero network calls and provide no evidence about LLM performance or the effect of fine-tuning.
