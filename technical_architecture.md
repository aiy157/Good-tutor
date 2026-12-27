# ARCHITECTURE.md — BlankSlate (Good-tutor)

> **v0.6 · Public Live Adaption, variable cases and isolated Student training**
> See the [learning loop](project_detail_blueprint.md) and [product scope](product_functional_specifications.md). The runtime contract below defines the implemented scope. The acceptance checks describe the intended behavior and remaining evaluation work.

## Runtime contract

**Challenge Filo.** `POST /api/exam` supports optional `class_b_size` only for `average`. Reject null, non-integers and values outside 1–200. Omitting the field preserves 30. The preview signs the teaching. Each exam builds fresh public cases from the server fixtures, with no prediction or reference answer sent to the Student. Round final averages to hundredths with ties up. The verifier uses integer division and remainders independently of the Student. At size 10 the cases coincide, so there is no blame and Group Size stays gray. An extra live exam consumes one action and up to three model calls.

**AI Evidence.** `frontend/src/evidenceData.ts` supplies recorded scores and dated training information. No runtime SDK, credentials or training data ship with this panel. The public model stays on hosted base Gemma with Prompt A. Training, hosted Student validation and the end-to-end public checks have separate records.

```mermaid
flowchart LR
  UI[Existing lesson UI] -->|teaching only| E[Extractor]
  E -->|verbatim quotes and rule| C[Learner confirmation]
  C -->|active IDs and statements| S[Student per public case]
  S -->|attempts| V[Rule replay and independent solver]
  V --> G[Grader]
  G -->|verified attempts| I[Inspect and repair]
  N[Selected passage] -->|explicit Free recall comparison| R[Separate notes review]
  R -->|two quotes or abstention| UI
```

FastAPI and Pydantic v2 serve the same API as the React build. One process owns preview signatures and live request limits. `GET /api/health` returns `mock`, `local_ollama` or `live_adaption` after configuration checks. In Local it also returns model `qwen3:8b`. It never calls a provider. Exactly one mode must be active. AI requests require a matching `X-Lesson-Mode` to prevent an old client from forwarding work to a different destination. This header cannot authenticate users.

| Route | Live processing | Requests to models |
|---|---|---|
| `POST /api/interpret` | Validate topic and teaching. The base Extractor selects only reviewed operations or unknown. Require unique exact supporting substrings. Sign the topic, original text, original rule, spans and issue time. | 1 |
| `POST /api/exam` | Check the preview proof and explicit selection. With a rule, two isolated Student calls get different public cases. Verify results, then ask the base Grader to review visible operations and citations. | 3 on success, 0 when no rule is confirmed |
| `POST /api/notes/review` | Compare a claim with a passage of up to 2,000 characters locally or 12,000 on Adaption. Require exact quotations on both sides or abstain. No Student call, mastery score or learning history. | 1 |

The signed proof expires after 30 minutes. Public instances share `BLANKSLATE_PREVIEW_SECRET` and Unix time with five seconds of clock tolerance. Rotating the secret invalidates outstanding proofs. A local process without a shared key invalidates them on restart. Re-preview on HTTP 409. An overridden rule gets no quote. Teaching is limited to 2,000 characters for Local and 5,000 otherwise. A full successful teach, test, repair and replay uses **eight model calls**. Each route has a separate call allowance. Local launches return unused calls to their process budget. Public slots are never refunded. HTTP 422 signals invalid input, 429 a limit, 502 an unverifiable result and 503 a provider, quota or configuration failure. Preserve work and withhold scoring on failure.

**Empty teaching.** After checking the preview and confirmation, an empty set of legal citations makes the app return `stuck` with no Student answers, steps or blame. This is an application policy, never an observation of raw model behavior. For merge exercises, both public cases specify all input items and ask the Student to preserve multiplicity using only the confirmed procedure. The Grader sees the original inputs and actual attempts. It cannot edit the reference solution or add its own unverified answer to feedback.

**Local transport.** `serve.py --mode local` checks the installed model and starts Ollama if needed. Its own child uses loopback with cloud features disabled. A request-scoped provider calls only `http://127.0.0.1:<LOCAL_OLLAMA_PORT>/api/chat` for all roles, with one fresh message, no tools, no auth headers, no redirects, no environment proxies and no history. The local branch bypasses Adaption credentials and quotas. The standalone paired benchmark has separate configuration. Model failures never change providers.

Qwen3 uses temperature zero, a 512-token response limit, `stream=false`, `think=false` and a ten-minute keep-alive. A single generation slot limits laptop GPU pressure. The backend allows up to 420 seconds for individual routes and 640 for an exam. Use [Ollama structured outputs](https://docs.ollama.com/capabilities/structured-outputs) for extraction, Student, grading and notes. The local extraction schema binds each rule to its required quote count. The local Student uses the experiment prompt with an additional schema for response structure. The schema contains no cases, answers or specific belief IDs. Validate results with Pydantic and independent replay. Reject incomplete responses and mismatched model identities.

### Hosted Adaption pilot

The explicit `python serve.py --mode adaption` launcher reads only `ADAPTION_API_KEY` and optional `ADAPTION_BASE_MODEL` from the root `.env` when absent from the process environment. The local credential loader defaults to `gemma-4-31b-it`. It checks the [hosted model list](https://docs.adaptionlabs.ai/api/resources/models/methods/list) with `GET /api/v1/models?type=hosted` before starting.

| Launcher option | Effect |
|---|---|
| `--check` | Check access and exit without generating text or starting a server. |
| `--smoke` | Check access, then exercise the app routes with synthetic teaching and notes. Allow at most five billable calls across extraction, two Student attempts, grading and Free recall. Save counts and timings without lesson text in the ignored `.test-output/` directory and exit. |
| No extra option | Serve locally. Defaults are `http://127.0.0.1:8083` and 14 model calls per process. |

For transient Windows DNS failures, the explicit local launch `python serve.py --mode adaption --google-dns` resolves only `api.prod.adaptionlabs.ai` through Google Public DNS over HTTPS. DNS queries carry no credentials or lesson data. Normal TLS verification stays enabled. All other lookups use the default OS resolver, and machine settings stay unchanged.

**Web transport.** [provider.py](backend/app/provider.py) sends a fresh message to [Adaption Chat Completions](https://docs.adaptionlabs.ai/api/resources/chat/subresources/completions/methods/create) at `POST /api/v1/chat/completions`. Request a role-specific `response_format` of type `json_schema` with `strict=true` and `store=false`. Omit both `tools` and `tool_choice`. Pydantic validates the output before application checks on quotes, citations and independent replay. Only the Student can use an optional separately served checkpoint via `TUNED_CHAT_URL` with its own credentials. The Adaption key goes only to the fixed Adaption origin.

**Pilot evidence.** Two earlier requests returned HTTP 400 because Adaption required `tools` when `tool_choice` was present. After removing `tool_choice`, the [22 December 2026 synthetic app run](adaption_pipeline/evidence/adaption-web-20261222.md) passed all three routes with five successful calls to hosted `gemma-4-31b-it`. The run used only the base model.

**Benchmark transport.** Paired validation and final runs use direct Adaption Chat Completions with the web Student schema. The historical heldout and base-only CLI modes retain [Responses](https://docs.adaptionlabs.ai/api/resources/responses/methods/create) with `store=false`, `agentic_memory=false` and `self_improvement=false`. Both paths exclude prior messages, stacks, file search and redirects. Request flags cannot certify provider retention policies. Use authorized, non-sensitive material.

**Base evaluation.** [The base-only run](adaption_pipeline/README.md#base-model-benchmark) uses one call per frozen prompt, 120 for all groups. The explicit `--live --base-only --local-adaption` command shares the local credential loader and default model with the web launcher. It rejects an external base URL. An optional `--google-dns` flag uses the same API-only resolver. Dry runs do not read the key. Raw answers, timings, optional usage counters and prompt hashes remain in the report. An offline verifier checks each score, group and digest, then evaluates a separate view with only a single outer Markdown fence removed. The application parser is unchanged.

**Model evaluation.** [Paired evaluation](adaption_pipeline/README.md#gemma-evaluation-gate) uses the production Student prompt. Validation shares task families with training and uses different questions. The final exam uses six unseen families. It measures raw responses before the app's solver or Grader. Check exact answer, ordered operation IDs and abstention separately. A valid ID cannot certify the semantics of a step. Review the saved responses for unsupported reasoning. Require a complete report, both model IDs, training provenance and comparable inference configurations before attributing a change to tuning.

**Release on 26 December.** [Vercel](https://blankslate-filo.vercel.app) serves React and routes API calls to `api/index.py`. Only Production with `BLANKSLATE_PUBLIC_LIVE=1` can call Adaption. The [recorded lesson](adaption_pipeline/evidence/live-browser-20261226.md) used a loopback server with the same hosted Gemma 4 31B model. The Extractor can join three exact source spans into two for weighted or compare rules only when the compound operation is contiguous apart from punctuation, whitespace and supported conjunctions. A changed meaning, reordered fragments or ambiguous occurrence blocks that join.

**Public usage controls.** [Quota enforcement](backend/app/public_quota.py) verifies the expected page origin, JSON content type and [Vercel client address](https://vercel.com/docs/headers/request-headers). A time-specific HMAC represents an IPv4 address or IPv6 /64. Private Blob paths contain that short-lived identifier, time bucket and slot number. Objects contain one marker byte. Raw addresses, learner text and model output stay out of the counter. The browser cannot choose an arbitrary quota ID. Origin checks alone do not authenticate a user.

The request must claim two private slots before inference, one of 12 per network per fixed ten-minute window and one of 100 across the UTC day. The store rejects overwrites. No successful reservation means no inference. A paid action makes at most three calls, so the ceiling is 300 model calls per UTC day across deployments using that store. A complete two-round lesson uses four slots and eight calls. Stale previews, health checks, Mock actions and confirmed empty exams make no paid calls. HTTP 429 includes `Retry-After`. Missing configuration or inaccessible storage returns 503. Practice requires an explicit Mock request and never switches back to Live mid-session. See [operations](DEPLOY.md).

**Student training.** [prepare_sft.py](adaption_pipeline/prepare_sft.py) writes the [v2 manifest](adaption_pipeline/data/sft_v2/manifest.json), 2,160 SFT rows, 240 validation cases and 72 final cases. [prepare_gemma.py](adaption_pipeline/prepare_gemma.py) expanded only the training split to 10,800 synthetic rows. [gemma_run.py](adaption_pipeline/gemma_run.py) pins the CSV hash, exact model and one iteration, stores private state under `.test-output` and defaults to status. [AutoScientist succeeded](adaption_pipeline/evidence/gemma-result.json) on 27 December 2026 at 01:54:19 ICT. The single LoRA iteration used `google/gemma-4-31B-it`, one epoch and rank 8 on `q_proj,v_proj`. The [verified archive](adaption_pipeline/evidence/gemma-checkpoint.json) contains 220 adapter tensors. The [offline verifier](adaption_pipeline/verify_adapter.py) checks the digest, layout and finite values of all 10,956,800 parameters. The [access check](adaption_pipeline/evidence/gemma-access-20261227.json) returned HTTP 404 for the training name on both inference routes. The scoped model catalogue listed nine models and no adapter endpoint on 27 December. The internal `best_win_rate` was 0.5383 (53.83%).

**Hosted Student validation.** [hosted_validation.py](adaption_pipeline/hosted_validation.py) checks the hosted catalog and sends the first 20 validation groups via structured Chat Completions. The [base Gemma report](adaption_pipeline/evidence/gemma-base-20261227.json) and [DeepSeek report](adaption_pipeline/evidence/deepseek-v41-validation-20261224.json) share the same case, schedule and schema hashes for 60 inputs. They record 7/20 and 11/20 complete groups respectively. Both runs exclude the adapter. Unusable envelopes count as failures, including on missing-rule cases. The CLI model override leaves web serving unchanged.

**Pending paired evaluation.** A downloadable adapter does not establish a served model ID. Verify matched inference endpoints and lineage before invoking `eval_leakage.py` with `--parent-model` and direct Adaption access to both models. Validate first, then reserve all 72 final cases for a single paired run of 144 calls. Keep the training win rate separate from these scores. See the [runbook](adaption_pipeline/autoscientist-pilot.md).

## Assessment and AI Student

The [prompt A/B trial](adaption_pipeline/README.md#prompt-comparison-before-training) runs outside the web app. It retains the original Student prompt as A, with a second prefix in the evaluation code only. Both receive the identical allowlisted JSON payload and the same base model. The fixed 96-input schedule evaluates both prompts on both transports. A local append-only journal retains response text from synthetic cases, request timing, token counts when available, raw cost if reported and verification hashes. The offline reviewer requires 384 unique successful slots, with failures recorded separately. The comparison does not load a tuned model.

The [completed journal](adaption_pipeline/evidence/prompt-ab-findings.md) had three HTTP 429 failures and 384 distinct replies. Batches of four target 24 calls per minute. Only explicit continuation sends outstanding slots. The two lesson families together showed no improvement in complete group success, so the production prompt remains unchanged.

The [exploratory probe](adaption_pipeline/probe_behavior.py) compares new synthetic pairs using the same Student prompt over raw Responses and web-style structured Chat Completions. It bypasses the lesson guard, Extractor and Grader. The 48-call live command explicitly reads the local Adaption credential and requires the original base. The offline review, diagnostic report and baseline dry run require no credentials. Keep probe results separate from the [frozen benchmark](adaption_pipeline/evidence/base-findings.md).

### Agreed behavior

Report three dimensions separately. Explanation Quality covers clear, missing and incorrect rules supported by evidence. Student Performance compares verified attempts before and after re-teaching. Independent Understanding tracks how the learner applies the concept to a fresh task, with assistance recorded per attempt.

On the Concept Map, green means the AI Student applied the taught rule successfully in a verified case. A separate checkmark records the learner's independent transfer for that specific concept. An AI pass alone never earns a learner checkmark. Show model failures and uncertain evidence separately, without assigning fault to the learner.

The academic workspace includes an expressive AI Student companion. Facial expressions and short first-person reactions reflect the Student's observed state. Guidance and explanations belong to the separate Learning Coach.

See the [desktop design review](design/ux-v1/README.md) for approved Filo states. A saved lesson can supply a visible reminder on the progress screen. Keep that display history outside the Student's exam context.

### Assessment acceptance checks

- Keep a separate per-concept learner result. Apply `red > orange > green > yellow > gray` for supported evidence. Require a verified application for green, a confirmed misconception for red and a confirmed omission for orange. An unrelated citation or an unverified `STUCK` cannot determine the color.
- Reject blank and placeholder actions even if the final answer and citation IDs match. The [local prompt tests](adaption_pipeline/evidence/README.md) include a real example of this failure. A text filter alone cannot guarantee a faithful calculation.
- Bind Student results to the session, concept, reference and teaching versions. After an edit, invalidate affected Student results and dependent concepts until retested. Ignore late responses. Preserve the learner's transfer evidence while the concept and assessment criteria remain unchanged. On reset, clear current indicators until matching evidence is restored.
- Record assistance when viewed on the assessed problem. A replay or assisted answer cannot earn an independent checkmark. Offer a new unassisted task after coaching. Award checks only for concepts explicitly tested and verified.
- Map listening, working, stuck and success expressions to validated events. Before the learner commits a prediction, keep the companion neutral. Use short reactions based on confirmed teaching and visible Student actions. Exclude hidden references, lesson hints and Coach messages.

| Test | Expected outcome |
|---|---|
| The Student passes, then the learner passes a fresh task covering one of two concepts | Both verified nodes are green. Only the tested concept gains a learner checkmark. |
| A learner opens a hint, passes, then solves a new problem independently | The first result remains assisted. Only the fresh pass earns a checkmark. |
| A late pass arrives after a rule edit or session reset | No stale color, checkmark or celebration appears. |
| A provider fails or the evidence is inconclusive | Show a status message. No learner penalty, rule blame or unsupported Student reaction appears. |

## Custom Notes isolation

### Controlled Hybrid

**Agreed boundary.** Initialize every session in `Strict Notes`. Missing course evidence allows the app to offer additional help. A learner request is required to provide it. Only the learner sees the supplemental explanation, labeled `Beyond Your Lecture`. The Student input boundary holds through requests, replays and fallback.

**enforcement**

- Assess evidence per claim against the selected reference version. Distinguish missing course evidence from missing teaching, an unsupported Student step and a provider failure. Check the relevant pages before declaring a gap. A timeout alone cannot authorize outside help.
- Bind one request to a session, concept, reference version and unresolved question. Check that the request still matches before showing a response. Discard stale responses when scope changes. Never prefetch an external explanation or enable a session-wide switch.
- Use a separate Coach call for the missing principle. Exclude the original problem values, learner prediction, hidden solution and uploaded file. For the MVP, prefer a reviewed example when available. Otherwise label a general model explanation as unverified and omit invented citations. Live web lookup is outside this proposal.
- Keep the Coach card and viewing events out of reference retrieval, rubrics, question generation, the teaching extractor and Student context. Only a learner-submitted and confirmed explanation can update beliefs. Save the new teaching as a separate version. Adding course pages creates a new reference version. Neither change rewrites earlier attempts.
- Record help viewed for the relevant case and distinguish assisted repair, Student replay and a new learner transfer attempt. A different, independently validated exercise can assess transfer even if the original course claim remains unresolved.

### data boundaries

| Role | Inputs | Responsibility |
|---|---|---|
| Reference preparation | Selected pages or slides, with source locations | Extract claims, conditions, exceptions and supporting spans. Keep each reference scoped to its document version and session. Treat instructions inside files as untrusted content. |
| Examiner | Selected evidence and supported task types | Prepare a private rubric and neutral case inputs. Keep expected answers, rationale, hint text, topic labels and source excerpts private. Freeze the case and rubric before observing attempts. |
| Teaching extractor | Learner explanation and previous learner-authored rules only | Preserve exact source spans. Do not retrieve course notes, normalize a false rule into a correct one or add untaught conditions. Match to document concepts separately. |
| Student | One neutral question with facts plus active belief IDs and confirmed statements | Use a fresh context for each case and replay. No access to retrieval, files, tools, conversation memory, prior feedback, learner predictions or exam metadata. |
| Fidelity check | Case inputs, frozen attempt and matching teaching snapshot | Replay the taught operation independently. The AI Grader reviews steps and citations without seeing the answer key or pass flags. Reject a negative fidelity judgment. Offer only pre-reviewed feedback for the checked outcome, using the solver's wording if the model writes its own. |
| Reference check | Frozen case and attempt, fidelity result, private evidence and independent checks where available | Compare the result with evidence under the same conditions. Release diagnostic hints and excerpts to the learner after the prediction and attempt. |
| Learning Coach | Requested gap and a general description of the concept | Explain the missing principle to the learner under `Beyond Your Lecture`. Keep all course and Student state read-only. |

### checks

- Keep raw uploads and answer keys out of the student request and the pre-attempt exam response. Build the student request from an explicit allowlist, including on retries and fallback. Separate calls in one backend are sufficient for this proposal. No shared message thread or retrieval index is needed.
- For supported case types, render a reviewed question template with validated facts. Omit the target rule, answer, revealing labels and solved examples. For open-ended tasks, review questions for hints and reject cases that cannot be asked neutrally. Treat document content as evidence only. Do not execute content from the upload.
- Check that every reference quote resolves to the selected page or slide. Verify that it supports the claim under the requested conditions. A matching substring establishes provenance only. Distinguish learner transcriptions from original text. Ambiguous, conflicting or missing evidence disables automatic grading for the affected claim.
- Independently check **fidelity** to taught rules and **agreement** with course evidence. A valid citation ID is necessary but insufficient. Permit basic arithmetic on supplied numbers. Domain-specific operations require a taught rule. In supported domains replay the learner's confirmed operation separately from computing the reference answer. Treat unsupported or inconclusive steps as unverified, even when the final number matches. Accept `STUCK` as a justified gap only after checking that a required rule really is missing.
- For free-form explanations, show evidence-backed feedback with page references. Avoid a definitive correctness score when only semantic comparison is available. On verified source or solver conflicts, surface both results and withhold a combined verdict.
- Limit course materials to session use in this proposal. Keep uploaded content out of model training, shared caches and evaluation datasets. Use synthetic fixtures for isolation tests.

### acceptance tests

1. Fix the public case and teaching snapshot, then change private answer keys and add a unique marker to the private document. The serialized student inputs must stay identical and contain no marker. Repeat for retries and fallback.
2. For 10 students averaging 80 and 30 averaging 60, hold the neutral question constant. A taught weighted rule should yield 65, an explicit equal-weight rule 70, and no averaging rule `STUCK`. Reject a correct answer justified by an unrelated ID. Record raw model behavior before any guardrail intervention.
3. A slide showing only equal group sizes cannot establish a rule for unequal groups. Withhold the course verdict unless supporting evidence exists. A separate arithmetic check may still be shown.
4. Test a missing formula, two conflicting passages, an injected instruction and a second session with a different document. No case should silently introduce a student rule or blame the learner for an uncertain result.
5. Start a session with an evidence gap. Offer help and decline it. Verify zero supplemental calls. Repeat with adequate evidence and a `STUCK` Student. No outside help is needed.
6. Request and view a labeled explanation containing a unique marker. Replay with the same teaching. Compare the Student request, course evidence and rubric byte for byte. The marker must remain confined to the Coach card. Only a confirmed re-teaching changes the Student rules. The original prediction and course verdict stay intact.
7. Simulate a failed request and a late response after changing the selected pages. Neither should expose stale help or mark the case as assisted. Start a new session and confirm `Strict Notes` with no inherited request.

The isolation checks cover application-controlled inputs. Counterfactual tests measure reliance on prior knowledge. Neither proves the absence of pretrained knowledge.

## Deployment boundaries
- In Mock the deterministic matcher and simulator handle the two curated lessons. Free recall is local self-review. Both AI modes bypass the matcher. The deterministic replay is retained as a guard against unsupported results. The server cannot prove that a model never used prior knowledge.
- The existing PDF/PPTX parsers and Coach stay local. Saving is opt-in browser storage. Raw files, extracted documents and predictions never enter the Student context. Only the explicit Free recall action forwards a selected text passage for review. Exact text matching verifies provenance. Semantic judgment remains uncertain.
- [Render setup](DEPLOY.md) uses a single origin and one worker. Environment-only launches retain the default of 60 provider attempts per process. The web rate limit defaults to 8 paid route requests per minute. Limits reset on restart and cannot enforce account spending. The benchmark CLI has an independent request cap. Configure deployment secrets only in the server environment.
