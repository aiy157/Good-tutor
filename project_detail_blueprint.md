# BlankSlate (Good-tutor) — Project Detail & Strategy Blueprint

> **v0.6 · Challenge Filo, AI Evidence and Gemma Student training**
> Keep the approved v0.2 experience. Work now focuses on Student fidelity, evidence, evaluation and deployment. See the [screen flow](product_functional_specifications.md) and [technical plan](technical_architecture.md).

## 1. Project Identity
- **Project Name:** BlankSlate (Repo: `aiy157/Good-tutor`)
- **Tagline:** Debug your understanding. Teach a rule, change one condition and see where the rule breaks.
- **Hackathon:** ForgeHacks December 2026 (Solo Entry)
- **Primary Track:** AI + Education
- **Target Cash Prizes:**
  - Best Use of Adaption ($100)
  - The Adaption Prize ($100)

The [event page](https://forgehacks-december-2026.devpost.com/) lists two separate Adaption awards. The [completed Gemma run](adaption_pipeline/evidence/gemma-result.json) records one iteration. Its final cost remains unconfirmed. Check pricing and remaining credits before any additional training.

## 2. Problem Statement & Core Insight
Students preparing for logic-heavy exams (Algorithms, Statistics, Discrete Math) frequently suffer from the **Illusion of Competence**: reading slides feels like understanding, until a trick exam question exposes missing steps or flawed assumptions.

A correct answer on a familiar example can hide an incomplete rule. An AI student may also fill a gap from prior knowledge. BlankSlate compares what the learner taught, what they independently predicted and what their AI student actually did.

## 3. Core Solution & Technical Moat
1. **Contrastive cases.** Start with a familiar case and vary one meaningful condition. Help learners identify when their rule works and when it fails.
2. **Separate evidence.** The learner teaches the AI student. Course materials inform the examiner and verifier. The product must distinguish a flawed rule, an incomplete explanation, an unsupported model answer and insufficient course evidence.
3. **Independent transfer.** A fresh problem for the learner provides evidence of application. Replaying the AI's exam measures the effect of editing the explanation.

### Controlled Hybrid

Every session starts in `Strict Notes`. Use the selected lesson or lecture material as the course reference. When the available material cannot support a claim, identify the gap and offer the learner the option to request a supplemental explanation. Only show that explanation on request and label it `Beyond Your Lecture`.

The Learning Coach helps the learner. The AI Student still receives only the neutral problem and confirmed teaching. Supplemental explanations carry no authority to change what the course says or how the original attempt was assessed.

### Assessment and companion decisions

Report three dimensions separately, with no combined score.

- **Explanation Quality** covers which rules the learner explained clearly, omitted or misstated.
- **Student Performance** records how the AI Student applied the taught rules before and after a revision.
- **Independent Understanding** records how the learner applied the concept to a fresh problem without help.

On the Concept Map, green means the AI Student successfully applied the taught rule in a verified case. A separate checkmark appears only when the learner independently passes a transfer task for that concept.

The academic workspace includes an expressive AI Student companion. Brief reactions and short remarks reflect what the Student learned or where it got stuck. The Learning Coach provides guidance separately.

The [desktop design review](design/ux-v1/README.md) defines Filo, a paper student with a blue folded corner and a pencil. Keep the academic workspace calm. Filo listens, takes notes, seals a prediction and reacts to verified results. The learner gets an uncluttered workspace for independent transfer.

## 4. End-to-End User Journey
1. **Choose.** Start with a curated lesson or select a concept from Custom Notes.
2. **Teach.** Explain from memory and check how the student interpreted the explanation.
3. **Predict.** Try a familiar case. Change one condition and ask the learner for their own prediction before revealing the student's response.
4. **Inspect.** Compare the prediction, the student's use of the taught rules and independent evidence. Trace supported discrepancies to the learner's words and the relevant page or slide. If source evidence is missing, follow [Controlled Hybrid](#controlled-hybrid).
5. **Repair and replay.** Revise a rule and retry the same cases. Skip repair when the explanation already works.
6. **Transfer.** Give the learner a fresh problem without showing the student's work. Report student performance and independent learner performance separately.

## 5. Solo scope and demo
Keep the nine views, Filo, Coach, PDF and PPTX parsers. In Predict, **Challenge Filo** lets learners vary only Class B's size. At 10 students both rules agree. At 90 the shortcut still returns 70 while the independent calculation gives 62. Use this contrast to test an explanation before repairing it. **AI Evidence** in the library shows a real recorded refusal, paired wording change and links to the measurements. Neither feature adds a required demo step. Weighted average and Merge sort have independent solvers. Other subjects support one-claim comparison against selected text in AI modes or self-review in Mock.

Use `python serve.py --mode adaption` for the supervised hosted pilot. The default 14-call limit covers a successful teach, test, repair and replay (eight calls) plus Free recall (one call). Keep `--mode local` and **Try the Qwen3 demo** for local practice with Qwen3 8B. Both modes use the same lesson actions and independent arithmetic checks. Restart and reload to switch. Keep Ollama on the development computer and label local and hosted evidence separately.

| Video | Public demo sequence |
|---|---|
| 0–13 s | Open on Filo's 70 versus the checked 65 and ask which words caused the mistake. |
| 13–54 s | Show Live Adaption, teach both steps and predict what happens when the second class grows. |
| 54–100 s | Click B2, inspect the Student input and explain which steps the model and Python handle. |
| 100–122 s | Weight each class by size. Replay the same questions to see the second answer change to 65. |
| 122–127 s | Set Class B to 90 and show the repaired answer of 62. |
| 127–140 s | Show the recorded refusal, bilingual checks and AutoScientist training results separately. |
| 140–177.8 s | Solve the order-time problem independently and close on the three separate outcomes. |

## 6. Adaption evidence
Distinguish the application's citation guard from the raw Student benchmark. Empty confirmed teaching prevents an exam from reaching either model. The benchmark deliberately sends missing-rule examples to both targets and measures their actual replies. Always report which path produced an observed `STUCK`.

The [original English baseline](adaption_pipeline/evidence/base-findings.md) found 0/40 answers with missing rules and 10/40 false stops under complete counterfactual teaching. The training objective was to reduce false stops on unfamiliar rules while preserving strict abstention. Keep this diagnostic set separate from bilingual validation.

The [paired prompt comparison](adaption_pipeline/README.md#prompt-comparison-before-training) used 32 fresh bilingual groups before training. Prioritize complete three-condition success under the web schema, then inspect regressions, unsupported answers, false stops and citation errors. An A/B difference between instructions on one hosted checkpoint cannot establish a fine-tuning effect. Keep these evaluation cases outside AutoScientist training.

The [24 December result](adaption_pipeline/evidence/prompt-ab-findings.md) was 17/32 for A and 19/32 for B with structured output. Only four groups changed outcome. Keep A for the demo while planning a separate, matched training evaluation. Both prompts achieved 6/8 across the two lesson families.

The [22 December 2026 Adaption pilot](adaption_pipeline/evidence/adaption-web-20261222.md) completed all five calls on hosted `gemma-4-31b-it` in one synthetic app run. This verifies integration only. The [local Qwen3 log](adaption_pipeline/evidence/README.md) illustrates why the app checks both calculation and citations.

**Hosted validation.** [Base Gemma](adaption_pipeline/evidence/gemma-base-20261227.json) passed 44/60 checks and 7/20 complete groups. [DeepSeek V4.1 Flash](adaption_pipeline/evidence/deepseek-v41-validation-20261224.json) passed 51/60 and 11/20 groups on the same inputs. Base Gemma answered four incomplete lessons and stopped on ten complete ones. Neither validation run used the adapter.

**Training result.** On 27 December 2026 at 01:54:19 ICT AutoScientist completed one LoRA iteration on Gemma 4 31B Instruct using [10,800 synthetic examples](adaption_pipeline/evidence/gemma-sft.md). The adapter is downloadable. The 53.83% best win rate measures AutoScientist’s internal evaluation only. The public demo uses base Gemma and Prompt A.

1. Run `python serve.py --mode adaption --check` to verify model access without generation. Then use `python serve.py --mode adaption --smoke` for up to five billable calls on synthetic data through the lesson and notes routes. Review the [hosted pilot](technical_architecture.md#hosted-adaption-pilot) report in `.test-output/` before sharing any results. Record a silent correction of deliberately wrong teaching as a Student failure and withhold the learner diagnosis.
2. Keep this release on Adaption only. The [27 December access check](adaption_pipeline/evidence/gemma-access-20261227.json) found nine models. Both API routes returned 200 for base Gemma and 404 for the training name. Follow the [runbook](adaption_pipeline/autoscientist-pilot.md) if a direct serving ID for this checkpoint becomes available. Preserve the final questions until validation passes.
3. Use the [paired protocol](adaption_pipeline/README.md#gemma-evaluation-gate) under equivalent templates and serving conditions. Report valid solving, obedience to explicitly wrong teaching, abstention, false stops, citation errors and unusable outputs together. Withhold claims of improvement until the paired evaluation is complete.
4. Use [Live Adaption](https://blankslate-filo.vercel.app) on Vercel Production with shared quotas of 12 paid actions per network per ten minutes and 100 per UTC day across the app. Keep a separate [Mock practice link](https://blankslate-filo.vercel.app/?practice=1) when Live is busy. The video shows a supervised run with the same hosted Gemma 4 31B model.

## 7. Delivery plan
Web release verified Saturday 26 December 2026 ICT. Reserve Sunday 27 December for the public demo video and Devpost submission. Aim to submit by 20:00 ICT, ahead of the [official deadline](https://forgehacks-december-2026.devpost.com/rules) at 00:00 ICT on 28 December.

- [x] Run [public browser checks](frontend/tests/flows.mjs) for both lessons, PDF/PPTX imports and mobile layouts.
- [x] Verify a changed condition, repair, replay, fresh independent task and saved progress with three separate outcomes.
- [x] Verify insufficient evidence, optional Coach help and exclusion of private notes from the Student input.
- [x] Include [redacted evidence of real Adaption inference](adaption_pipeline/evidence/live-browser-20261226.md). Report a training effect only after a matched paired run.
- [x] Publish [source and README](https://github.com/aiy157/Good-tutor) and an [architecture diagram](submission/architecture.svg).
- [x] Verify the [public evidence panel and 90-student challenge](adaption_pipeline/evidence/live-evidence-20261227.json). Prepare a 177.8-second narrated demo with English captions.
- [ ] Publish a demo video of at most three minutes and submit the reviewed Devpost entry.
