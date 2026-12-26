# BlankSlate on Adaption · 26 December 2026

**Filo repeated the learner's mistake, then changed its answer after the learner edited the rule.** Try the [Live lesson](https://blankslate-filo.vercel.app) or [Mock practice](https://blankslate-filo.vercel.app/?practice=1).

## Public Vercel deployment

Chrome exercised revision `6f24b14` in Live Adaption mode at the public URL. The [browser report](public-browser-20261226.json) records **9 successful lesson requests**. The [public runner](../../frontend/tests/adaption.mjs) used only synthetic examples. These are browser observations. The per-call provider statuses below come from the separately recorded session.

| Live scenario | Lesson requests | Observed result |
|---|---:|---|
| Weighted average | 4 | Filo returned 70 against the checked 65. Citation B2 highlighted the source. The repair, independent answer of 15 and saved progress survived the flow. |
| Merge sort | 4 | Concatenating the lists failed on the changed case. Comparing remaining elements and appending the remainder resolved it. |
| Free recall | 1 | The notes reviewer flagged “four sides” as contradictory and provided exact quotes from the claim and the passage. |

The separate Mock suite passed both topics, Thai input, PDF and PPTX import, the Coach, opt-in saving and mobile layouts after deployment. One earlier reload timed out while deployment was changing. A simulated HTTP 429 in Chrome preserved the learner's text, showed the retry delay and opened Mock practice in a separate tab. [Offline quota tests](../../backend/tests/test_public_quota.py) also exercise competing requests for the final slot and failure of the private store.

## Production quota check

In the same ten-minute window, three additional synthetic notes requests returned HTTP 200. After 12 successful actions on this connection, the next Live request returned **HTTP 429** with a **64-second** retry delay. The explicit Mock tab still returned a valid interpretation. The site-wide daily cap was tested with isolated fixtures to preserve the public allowance.

## Recorded session

Chrome ran the weighted average lesson against a local FastAPI server. Adaption served the untuned `gemma-4-31b-it` model for all eight calls in the completed session. The video uses this session.

| What changed | Equal classes | Second class grows | Independent check |
|---|---:|---:|---|
| Add both averages and divide by two | 70 | 70 | The second answer should be 65. B2 highlights “divide by two”. |
| Weight each average by class size | 70 | 65 | Both results match the deterministic solver. |

Each round made one Extractor call, two Student calls with separate contexts and one Grader call. The browser checked the citation highlight and the Student input panel. The learner then answered a different problem with **15 minutes per order** and chose **Count each item once**. The saved result survived a reload. A scripted input drove the learner actions. These checks establish a working flow, with no claim about learning gains.

![Live Adaption summary showing Filo improving from one of two to two of two and the learner passing independently](live-summary-20261226.png)

## How to read the record

The [redacted run log](live-browser-20261226.json) includes both attempts. A stale local frontend used different repair wording, so the test blocked that request after four successful provider calls. Rebuilding the current frontend fixed the mismatch. The second run completed with eight successful calls. The 12 total calls include the incomplete run. Browser timings include scripted pauses and are unsuitable for inference speed comparisons.

To reproduce the lesson, build the frontend from the checkout being tested and start the [supervised server](../../README.md#enable-supervised-adaption-inference). In a separate PowerShell window at the repository root, run the following once with a fresh report path. A full run uses eight billable model calls.

```powershell
$env:TEST_URL = 'http://127.0.0.1:8083'
$env:TEST_PART = 'demo'
New-Item -ItemType Directory -Force .test-output | Out-Null
$env:TEST_REPORT = ".test-output/live-demo-$(Get-Date -Format yyyyMMdd-HHmmss).json"
node frontend/tests/adaption.mjs --live
```

The browser report records app requests and checks. For the published run a separate server-side observer recorded the hosted model ID and HTTP status. The [24 December checks](live-browser-20261224.md) also cover Merge sort and Free recall. See the [synthetic Student evaluation](base-findings.md) for prior-knowledge and abstention tests.
