# BlankSlate on Adaption · 26 December 2026

**Filo repeated the learner's mistake, then changed its answer after the learner edited the rule.** Chrome ran the weighted average lesson against a local FastAPI server. Adaption served the untuned `gemma-4-31b-it` model for all eight calls in the completed session. The later public release has separate [Live](https://blankslate-filo.vercel.app) and [Mock](https://blankslate-filo.vercel.app/?practice=1) entry points.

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
