# BlankSlate hosted Adaption pilot · 22 December 2026

The [completed run](adaption-smoke-20261222T054156940326Z.json) used `gemma-4-31b-it` through [Adaption Chat Completions](https://docs.adaptionlabs.ai/api/resources/chat/subresources/completions/methods/create) for all four roles. The [pilot](../../backend/app/pilot.py) called the FastAPI app in process with synthetic inputs and sent five real HTTPS requests to the hosted base model. All five returned HTTP 200. The browser was checked separately for the live mode label and data disclosure without generating another answer.

## What the app verified

| Stage | Observed result | Input tokens | Output tokens | Elapsed per call |
|---|---|---:|---:|---:|
| Extractor | Located the instruction to divide by two in the learner's text | 209 | 21 | 1,848 ms |
| Student × 2 | Followed the same equal-weight rule in both class-size conditions | 314 + 314 | 64 + 63 | 1,917 and 2,070 ms |
| Grader | Accepted the two traces as faithful executions of the confirmed rule | 422 | 36 | 1,796 ms |
| Custom Notes | Detected four sides vs three sides and returned evidence from both inputs | 195 | 37 | 1,732 ms |

The learner taught “Add both class averages, then divide by two.” In the first case both groups had ten students and the mean was 70. In the second case the group averaging 60 had thirty students. Filo still answered 70. The independent calculation produced 65, and the application traced the discrepancy to the division in B2. Each Student call received only the public question and confirmed operations. The solver and Grader ran after the attempts.

The successful trial reported 1,454 input and 221 output tokens. The Student calls overlapped. Per-call timings cannot be added to estimate end-to-end latency. The reports do not contain billed credits.

## Failures and scope

The [first attempt](adaption-smoke-20261222T053933188949Z.json) and [diagnostic attempt](adaption-smoke-20261222T054131283185Z.json) stopped on HTTP 400 during extraction. The service required `tools` when `tool_choice` was present. Omitting both fields fixed the request. Across these three runs there were seven generation requests, five successful and two rejected. Catalogue checks are separate.

Intermittent Windows DNS failures required resolving the public API hostname with Google Public DNS over HTTPS for the successful run. TLS verification used the original Adaption hostname. The launcher now provides an optional `--google-dns` switch for the same network condition. Its catalogue check and browser startup passed.

The result covers one development lesson and one contradiction. No learner files, fine-tuned checkpoint, raw abstention measure or held-out comparison were involved. Use the [paired evaluation protocol](../README.md) for claims about tuning.
