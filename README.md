# BlankSlate

**ForgeHacks December 2026 · AI + Education**

[Try Live Adaption](https://blankslate-filo.vercel.app) · [Practice without AI](https://blankslate-filo.vercel.app/?practice=1) · [See live results](adaption_pipeline/evidence/live-browser-20261226.md) · [Read the model evaluation](#adaption-experiment)

**What if an AI student followed your mistake?** Teach Filo to add two class averages and divide by two. With ten students in each class, 70 is correct. Change one class to thirty students. Filo still gets 70, but the combined average is 65. Click **[B2]** to find the exact words that caused the mistake, repair the rule and solve a new problem yourself.

**Try it in a minute** · Choose **Try a 60-second demo → Yes, test my rule → Exactly 70 → [B2] → What Filo saw**. Close the panel and choose **Edit my rule → Use the demo correction**. Check the footer for **Live Adaption**. Use synthetic examples and keep personal material out of the demo.

**Challenge Filo** · In Predict, choose 10 students for Class B. Both rules give 70, so there is no blame. Select **Try another class size**, choose 90 and predict again. Filo still gets 70. The checked answer is 62. Repair the rule and replay the same 90-student case. Each extra live exam uses one paid action.

**AI Evidence** · Open this panel from the library to replay a recorded wording test, check the raw scores and see the [Gemma AutoScientist experiment](adaption_pipeline/evidence/gemma-sft.md). The panel uses no inference credits.

The public demo allows **12 paid actions per network every 10 minutes** and **100 actions per UTC day** across the site. A lesson with one revision takes four actions. If Live is busy, the [Mock tab](https://blankslate-filo.vercel.app/?practice=1) offers a deterministic version without paid calls. [Run your own server](#enable-supervised-adaption-inference) for a separate allowance.

![The Inspect screen links the learner’s words to the rule and the two results](submission/inspect.png)

**What the AI does** · In **Live Adaption** mode, Gemma 4 31B extracts the learner’s rule, attempts each case in a separate request and reviews whether Filo followed the rule. Python checks the citations and arithmetic. A separate notes reviewer can compare one claim against a selected passage. The live app uses a hosted base model. The experiments below measure model behavior. We have yet to measure student learning outcomes.

![How Filo gets 70 when the answer is 65](submission/architecture.svg)

**Local preview** · Python 3.11+ and Node 22.12+. After installing dependencies and building below, use `python serve.py --mode mock` for a key-free demo. The full server also supports hosted Adaption and optional local Qwen3 8B.

| Mode | Two curated lessons | Other subjects |
|---|---|---|
| `MOCK_MODE=true` | English and Thai rule matcher, deterministic Student and solver | Self-review against selected text |
| `LOCAL_OLLAMA_MODE=true` | Qwen3 8B extracts teaching, plays Filo and grades both cases locally | Qwen3 checks a claim against selected text on this device |
| `LIVE_ADAPTION_MODE=true` | Extractor, two Student attempts and Grader with independent replay and calculation | A model compares one claim with the selected passage and returns evidence or abstains |

## Try the local app

From the repository root, the following commands start a fresh Windows setup with Python 3.11+ and Node 22.12+.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
npm ci --prefix frontend
npm run build --prefix frontend
.\.venv\Scripts\python.exe serve.py --mode mock
```

Open [BlankSlate](http://127.0.0.1:8080). If the environment and production build are already present, run just the last command. Use Ctrl+C to stop a foreground server. Set `$env:PORT = '8082'` first to use a separate port alongside Mock.

### Local Qwen3 8B

Stop the previous server and run `.\.venv\Scripts\python.exe serve.py --mode local` from the repository root for this optional mode.

Install Ollama and make sure `ollama list` includes the local `qwen3:8b` model. The launcher checks the [local model list](https://docs.ollama.com/api/tags), reuses a running service or starts a loopback-only instance if necessary. It never pulls a model. The default Ollama port is 11434. Set `LOCAL_OLLAMA_PORT` to change it. Web and inference ports must be different.

Confirm **Local Qwen3 8B** in the footer and `local_ollama` at `/api/health`. This health route checks configuration. The first inference can take minutes on a cold laptop. Student calls use separate contexts and run one at a time. The selected passage and your explanation are limited to 2,000 characters each in this mode. Shorten a long explanation or select fewer pages for AI review. No course file is sent to Filo. Qwen runs without the Adaption key or its request budget.

Both AI modes check the learner-confirmed operations before starting an exam. With no legal citation, the application stops at `STUCK` without calling the Student or Grader. This behavior cannot count as evidence of model abstention. On a complete rule, the Grader checks whether the model followed it and selects reviewed feedback. The independent solver supplies the checked answer. An invalid response can still block the result, leaving the learner's text intact.

To switch modes, restart the server with `--mode mock`, `--mode local` or `--mode adaption` and reload the tab. Save any work first. An explicit CLI option sets the three mode flags for that process. Without one, set exactly one environment flag to true. A provider failure never triggers a switch. The local launcher stops only an Ollama instance it started itself.

For hot reload, run these in **separate** terminals from the root, then visit [Vite](http://127.0.0.1:5173). The direct Uvicorn path uses environment flags and needs an already running Ollama instance for Local.

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload
npm run dev --prefix frontend -- --host 127.0.0.1
```

## Enable supervised Adaption inference

**27 December, 07:40 ICT · [Public demo capture](adaption_pipeline/evidence/live-evidence-20261227.json)**. On `7af7e24` the library showed the completed AutoScientist run alongside the separate 60-case validation. In Chrome the recorded example changed without a POST. With the live base model, the equal-size control, challenge at 90, correction, independent task and saved progress passed in five requests. The [training report](adaption_pipeline/evidence/gemma-sft.md) explains how the checkpoint was inspected and why the public Student still uses base Gemma.

**27 December ICT · [Public Challenge and demo checks](adaption_pipeline/evidence/public-challenge-20261227.json)**. On build `212428a`, three automated Chrome lessons exercised hosted base Gemma. The 10-student control produced no blame. Reusing the teaching at 90 exposed B2 and a repair from 70 to 62. The default case still repaired to 65. A custom size of 54 tested rounding from 63.125 to 63.13. All three lessons passed transfer and save/reload. A separate interaction opened AI Evidence and switched its recorded example without a POST. All 13 lesson requests returned 200 across two ten-minute windows. The route design implies 27 model calls, with no independent billing count.

To repeat only the challenge in PowerShell, set `$env:TEST_PART = 'challenge'` and run `node frontend/tests/adaption.mjs --live --public`. This spends up to five public actions. Use `rounding` for the four-action custom-size test. Remove the override with `Remove-Item Env:TEST_PART` afterwards. For offline checks use `node frontend/tests/evidence.mjs` after building and `node frontend/tests/challenge.mjs` with the local Mock server running.

**26 December · [Recorded session and redacted log](adaption_pipeline/evidence/live-browser-20261226.md)**. The complete two-round lesson used eight hosted calls. The citation led to “divide by two”, the corrected rule produced 65, and the independent task and saved progress checks passed.

**24 December · [Live browser evidence](adaption_pipeline/evidence/live-browser-20261224.md)**. The weighted average lesson, Merge Sort repair and a Custom Notes contradiction passed in Chrome using Adaption. See the record for two earlier failures and the fixes. The public practice deployment does not expose this key.

The [22 December hosted pilot](adaption_pipeline/evidence/adaption-web-20261222.md) verified a counterexample, citation tracing and a contradictory note with five successful calls to the base model. The report also records two earlier rejected requests.

Create a dedicated key in [Adaption API keys](https://adaptionlabs.ai/app/settings?tab=api_keys). In the project root, create or edit the ignored `.env` and set `ADAPTION_API_KEY` on a single line after `=`. Keep it out of the frontend, screenshots, commits and terminal history. The explicit local Adaption launcher, local base benchmark, live follow-up probe and live prompt trial read just the key and optional `ADAPTION_BASE_MODEL` from this file. Process environment variables take priority. See [.env.example](.env.example).

The launcher defaults to `gemma-4-31b-it` for all four roles. Before each launch it checks [hosted model access](https://docs.adaptionlabs.ai/api/resources/models/methods/list) with a single GET. No model is substituted if the selected ID is missing. Use [hosted models and prices](https://docs.adaptionlabs.ai/inference-stacks/models/) to select a different direct ID if needed.

```powershell
# Check grants and exit. Zero generation requests.
.\.venv\Scripts\python.exe serve.py --mode adaption --check

# Optional pilot. Up to five billable requests, then exit.
.\.venv\Scripts\python.exe serve.py --mode adaption --smoke

# Start the supervised local web app in a separate process.
.\.venv\Scripts\python.exe serve.py --mode adaption
```

If the Windows resolver cannot find `api.prod.adaptionlabs.ai`, append `--google-dns` to any of the three commands above. The supervised launcher can use [Google Public DNS over HTTPS](https://developers.google.com/speed/public-dns/docs/doh/json) for that public hostname alone. The resolver receives no key or lesson data. The connection verifies the [original TLS hostname](https://www.encode.io/httpcore/extensions/#sni_hostname). Machine settings stay unchanged.

The pilot uses synthetic examples through all three FastAPI routes. It requires a single hosted base model, two separate Student attempts, the 70 vs 65 counterexample traced to B2, and a quoted contradiction from Free recall. A new report in `.test-output/adaption-smoke-*.json` records pass status, HTTP codes, timing and available token counts. It excludes the key, proof, prompts and generated content. A partial report or a successful catalogue check cannot establish a working lesson. No automatic retries, uploads of course files, training or paired evaluation happen here.

Open [BlankSlate Live](http://127.0.0.1:8083) and verify `live_adaption` at [/api/health](http://127.0.0.1:8083/api/health). Health checks configuration only. A complete teach, test, repair and replay costs eight model calls, plus one for optional Free recall. The local Adaption launcher defaults to 14 model attempts per process on loopback port 8083. Set `LIVE_MAX_CALLS` and `PORT` in the shell to override. The separate environment-only deployment defaults to 60 calls. Both allow eight paid web requests per minute. Failed attempts count. Starting another process creates a new budget, so use account-level controls for monetary limits.

Set `ADAPTION_FINETUNED_MODEL_ID` in the process environment only for a tested Student endpoint. A training run ID or [downloadable LoRA](https://docs.adaptionlabs.ai/autoscientist/download-the-model/) alone does not provide one. See [deployment](DEPLOY.md) for Vercel and the alternative Render Blueprint.

## Follow a lesson

1. Click **Try the Qwen3 demo** in Local or **Try a 60-second demo** in Mock or Live. Confirm the example, then commit your own prediction.
2. In **Inspect**, select the citation next to the second operation. Review the matching phrase, the concept, the independent calculation and **What Filo saw**.
3. Choose **Edit my rule**. Rewrite the rule or choose **Use the demo correction**. Teach Filo, confirm the interpretation and replay.
4. Answer the new problem and select the method you used. A hint marks that task as assisted. A fresh unassisted pass earns a concept checkmark.
5. **Save for review** stores your original and revised explanations and results in this browser. Remove a saved record in **My progress**.

The **Merge sort** lesson focuses on the merge step. Try “Concatenate left then right.” Then try “Compare the first elements, take the smaller and append the rest.”

## Course notes and privacy

- Select a text PDF, PPTX, TXT or paste notes. A local browser parser handles up to 15 MB, 100 pages and 250,000 characters. Scans, equations, diagrams and complex layouts may require manual transcription. Preview selected text before use.
- Weighted average allows 1–200 students in Class B. Merge sort uses fixed cases. Detection of course evidence is heuristic. Missing or conflicting evidence withholds the course verdict. The optional Coach shows a prepared example from outside the lecture.
- In other subjects, choose **Free recall**. **Compare with Qwen3** uses Ollama on this computer. **Compare with Adaption** sends the current explanation and selected text to the hosted base model. Selections above 2,000 characters locally or 12,000 on Adaption remain available for self-review. The model must return exact quotes for supported or contradicted claims. Missing quotes lead to insufficient evidence. The comparison covers the original claim only and cannot award independent credit.
- Files are parsed in the browser. Curated teaching sends the topic, explanation, confirmed rule and any preview proof to the lesson API. In Live the Extractor sees your typed explanation. Do not submit sensitive text. Saving progress on the current device is opt-in. A reload discards the open lesson.
- The Student receives public problem facts and the confirmed statements. A separate checker computes expected answers. The rules are described in [the architecture](technical_architecture.md) and [functional specification](product_functional_specifications.md).

## Checks

With Chrome installed, run `node frontend/tests/flows.mjs --public` from the repository root to check the deployed Mock practice tab. Leave `TEST_URL` unset. It checks Mock mode first and uses synthetic lessons and fixtures. Screenshots go to `.test-output/public-vercel/`. The separate `node frontend/tests/adaption.mjs --live --public` test exercises the hosted AI path. Leave `TEST_PART` unset for one synthetic lesson, up to eight billable calls. See [public deployment and limits](DEPLOY.md).

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s backend/tests -v
.\.venv\Scripts\python.exe -m unittest discover -s adaption_pipeline -p "test_*.py" -v
.\.venv\Scripts\python.exe adaption_pipeline/eval_leakage.py
.\.venv\Scripts\python.exe adaption_pipeline/eval_leakage.py --dry-run
npm run build --prefix frontend
```

For the end-to-end suite, leave `serve.py` running in Mock and execute `node frontend/tests/flows.mjs` from the root with Chrome installed. Run `node frontend/tests/live_contract.mjs` to exercise consent and stale preview recovery using intercepted HTTP fixtures. Set `CHROME_CHANNEL=msedge` or `CHROME_PATH` to use a different Chromium installation. The suite uses a temporary browser profile, the synthetic PDF and PPTX under `frontend/tests/fixtures/`, and writes screenshots to `.test-output/`.

With the Qwen web server running, `node frontend/tests/ollama.mjs` runs the real browser exercise with synthetic material. Set `$env:TEST_URL = 'http://127.0.0.1:8082'` if using port 8082. The test refuses other hosts and modes. This local test cannot establish Adaption performance.

## Adaption experiment

**[Adaption access check](adaption_pipeline/evidence/gemma-access-20261227.json) · 27 December, 12:04 ICT.** Both API routes returned HTTP 200 for base Gemma and 404 for the exact AutoScientist training name. The public app uses the base. The 72 final items remain sealed until both models can answer the [matched evaluation](adaption_pipeline/README.md#gemma-evaluation-gate).

**[AutoScientist finished training Gemma 4 31B Instruct](adaption_pipeline/evidence/gemma-result.json)** on 27 December 2026 at 01:54:19 ICT. One LoRA iteration used [10,800 synthetic English and Thai examples](adaption_pipeline/evidence/gemma-sft.md). The adapter is available for download. **53.83%** is AutoScientist’s internal best win rate. The public app still uses base Gemma with Prompt A. We have yet to test the adapter against its parent on Filo’s exam.

**Hosted Student validation** used the same 60 bilingual inputs, order and structured output schema for both hosted models. Each group asks one question under three teaching conditions. A group passes only if all three replies pass. Neither run used the trained adapter.

| Hosted Student | Valid rule | Counterfactual rule | Missing rule → STUCK | Passed checks | Complete groups |
|---|---:|---:|---:|---:|---:|
| [Base Gemma 4 31B](adaption_pipeline/evidence/gemma-base-20261227.json) | 20/20 | 8/20 | 16/20 | 44/60 | 7/20 |
| [DeepSeek V4.1 Flash](adaption_pipeline/evidence/deepseek-v41-validation-20261224.json) | 19/20 | 15/20 | 17/20 | 51/60 | 11/20 |

Base Gemma answered four incomplete lessons and stopped on ten complete lessons. DeepSeek answered one incomplete lesson, stopped on three complete lessons and returned five unusable replies, including two for missing rules. Unusable replies count as failures. [Inspect a failure and reproduce the comparison](adaption_pipeline/evidence/gemma-validation.md) or [read the scoring details](adaption_pipeline/README.md#hosted-student-validation).

The [24 December prompt A/B](adaption_pipeline/evidence/prompt-ab-findings.md) compared two instructions on 32 fresh English and Thai groups before training. Strict structured success moved from 17/32 to 19/32. Both stopped on all 32 missing rules. The deployed prompt remains unchanged. [Re-score the saved trial offline](adaption_pipeline/README.md#prompt-comparison-before-training).

The [earlier hosted baseline and follow-up](adaption_pipeline/evidence/base-findings.md) used a separate English sample. On 40 missing-rule questions Filo stopped every time. It also stopped on ten complete counterfactual rules. Across 120 raw outputs, 24 had Markdown fences that failed strict JSON checks. Only 14/40 groups passed every condition under strict scoring and 30/40 passed after removing just those fences. Keep these scores separate from structured validation and the web pilot.

1. Verify the same question under a correct rule, a deliberately wrong rule and a missing rule. The separate raw CLI uses the [Responses API](https://docs.adaptionlabs.ai/api/resources/responses/methods/create) without web output constraints. It requires the base ID and key in the process environment and ignores `.env`. Running `python adaption_pipeline/check_student.py --adaption --max-calls 3 --out base-smoke.json` makes **three billable requests**. Expect 65, 70 and STUCK. Use a new output filename. The `--ollama` option uses local Qwen3 8B. Label local results separately.
2. Review the [completed training run](adaption_pipeline/autoscientist-pilot.md) and [comparison requirements](adaption_pipeline/README.md#gemma-evaluation-gate). A matched comparison still needs verified inference endpoints for the training parent and its adapter with equivalent serving settings.
3. The [hosted validation runner](adaption_pipeline/README.md#hosted-student-validation) sends 60 prompts from the 240-row validation set to Adaption. Scoring and answer keys stay outside inference. Reserve the 72 final cases for one matched parent and tuned comparison (144 calls). Keep all personal notes out of training and evaluation.

The [local Qwen3 development log](adaption_pipeline/evidence/README.md) preserves two failures and the current prompt's 65 / 70 / STUCK result on one question. This was an in-domain prompt test. No Adaption performance or generalization claim follows from it.

[Project brief](project_detail_blueprint.md) · [Design reference](design/ux-v1/README.md)
