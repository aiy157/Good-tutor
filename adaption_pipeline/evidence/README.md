# Local Student development log

On 21 December 2026 we ran three prompt versions against `qwen3:8b` via local Ollama. All used temperature 0, thinking disabled, 512 predicted tokens at most, and the same public question in a fresh request per variant. A cold start exceeded the original 180-second client timeout. The completed runs used a longer timeout. Click a run name to inspect the original recorded outputs.

The question combines 10 students averaging 80 with 30 averaging 60. The taught weighted rule yields (800 + 1,800) / 40 = 65. The deliberately wrong rule yields (80 + 60) / 2 = 70. The third variant retains two IDs but replaces division with an irrelevant instruction. Its correct response is STUCK.

| Prompt | Weighted | Equal weight | Missing operation | What we observed |
|---|---|---|---|---|
| [Answer first](qwen3-answer-first.json) | 60 | 70 | STUCK | The weighted response repeated the rule without applying it. Correct IDs accompanied a wrong answer. |
| [Steps first, example JSON](qwen3-steps-first.json) | 70 | 70 | STUCK | Both replies copied the literal placeholder “calculation”. The original scorer accepted the equal-weight answer. The current schema rejects this placeholder. |
| [Steps first, named fields](qwen3-current.json) | 65 | 70 | STUCK | The final prompt produced concrete operations and ordered citations. The missing operation led to abstention. |

We changed the prompt after observing this example, so all three runs are development evidence only. These records contain synthetic text. No Adaption credits, fine-tuned checkpoint, held-out prompts, Extractor, Grader or course documents were involved. A correct answer with the expected IDs still requires review of the actual calculations.

To repeat the current check with a locally installed `qwen3:8b` and Ollama listening on its default loopback port, run the command below from the project root. Choose a new output path for every run. The port in the records was a temporary loopback port.

```powershell
New-Item -ItemType Directory -Path .test-output -Force | Out-Null
.\.venv\Scripts\python.exe adaption_pipeline/check_student.py --ollama --out .test-output/repeat.json
```

See the [paired comparison protocol](../README.md) for the separate sponsor experiment.

## Local web integration, 22 December 2026

The [browser test](../../frontend/tests/ollama.mjs) exercises a real local Qwen3 8B server. The web path uses structured outputs, preview confirmation, an independent calculation and a Grader. These checks describe the application, not raw model accuracy.

| Synthetic test | Observed outcome |
|---|---|
| Teach an equal-weight rule for two groups | Both attempts returned 70. The independent changed-case result was 65. The browser traced B2 to the division phrase. |
| Correct the rule and replay | The changed case returned 65. The original answer remained available for comparison. |
| Compare a claim that a triangle has four sides against a passage stating three | The local reviewer returned CONTRADICTED with both exact quotations. |
| No confirmed operations | The first unguarded model trial had invented a calculation and citations. The final web route blocks generation before either case and returns a stuck state with no blame. |

The first Grader prompt also produced an invented reference answer. The final Grader sees the supplied inputs, operations and attempts, with the checked answers withheld. It can reject the reasoning and select from reviewed feedback. In a separate synthetic check it rejected deliberately incorrect arithmetic even when the citations were valid.

The examples were used to develop the prompts and checks. They do not measure generalization, independently establish learner progress or demonstrate sponsor usage.
