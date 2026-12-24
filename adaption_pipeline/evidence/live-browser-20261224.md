# Live browser verification · 24 December 2026

Chrome exercised a loopback React and FastAPI web build with real Gemma 4 31B inference on Adaption. These are synthetic development checks. The public preview is Mock. Nothing here measures a fine-tuning effect.

| Successful runs | What was checked | Model calls |
|---|---|---:|
| Weighted average | Filo 70 vs checked 65, citation and input separation, repair to 65, independent task, saved progress after reload | 8 |
| Merge sort | Incorrect concatenation and correction with repeated comparison and appending the remainder | 8 |
| Free recall | Contradiction in a synthetic note with an exact quote from both inputs | 1 |

[Redacted browser checks and provider statuses](live-browser-20261224.json) include earlier unsuccessful attempts. Extraction first returned three fragments for two operations. A later preview failed to select the intended rule. The revised extractor groups only contiguous fragments and the demo corrections spell out each operation. Both failed attempts used five calls each. Six additional extraction diagnostics and 17 calls in the successful runs bring the development total to 33.

To reproduce, start the supervised server with `LIVE_MAX_CALLS` at least 17 and a fresh budget. Set `TEST_URL=http://127.0.0.1:8083`, `TEST_PART=all` and `TEST_REPORT` to a new JSON path, then run `node frontend/tests/adaption.mjs --live`. This uses real credits. The browser test uses synthetic data. Keep learner material and secrets out of published records.
