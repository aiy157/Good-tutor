# SPECS.md — BlankSlate (Good-tutor)

**AI Evidence · 27 December 2026.** Label the deployed Student as base Gemma. Link to the [training report and access check](adaption_pipeline/evidence/gemma-sft.md) from the training card. An unavailable adapter has no test score. Keep historical validation, internal training comparisons and the pending paired test separate. Only Adaption serves live lessons.

> **v0.6 · Challenge Filo and AI Evidence within the existing nine views**
> [Hybrid Learning](project_detail_blueprint.md) combines two curated lessons with Custom Notes. [Playful Academic](design/ux-v1/README.md) is the visual reference. The adjustments below take precedence over details in the static mockups.

## 1. Product Goal
Help learners test an explanation by changing one condition, predicting the result and comparing it with an AI student. Support repair and a separate independent transfer task. Show the exact words behind an evidenced mistake. A missing rule has no sentence to highlight.

### Assessment and companion

**Agreed behavior.** Report three outcomes separately. A single overall score would obscure who succeeded.

| Dimension | Evidence shown to the learner |
|---|---|
| Explanation Quality | Which rules were clear, missing or incorrect, with a passage or teaching quote when available. |
| Student Performance | The AI Student's verified results on the same cases before and after teaching changes. |
| Independent Understanding | The learner's result on a fresh task, including whether they used assistance on that task. |

On the Concept Map, green means the AI Student successfully used the rule in a verified case. A distinct ✓ records independent learner success on a fresh task for that concept. Replaying a case or using a hint on the assessed task cannot earn the ✓. An uncertain source or model failure gets a separate notice. Preserve the separate outcomes even when they disagree.

The academic workspace includes an expressive AI Student companion. Its short reactions should reflect the learner's actual teaching or an observed attempt. The Learning Coach handles guidance separately. The companion must never signal the expected answer before a prediction.

### Playful Academic desktop experience

The [visual walkthrough](design/ux-v1/README.md) shows nine views and two optional help states. Use Filo, the expressive folded-paper student, throughout the lesson. Use thinner strokes, slightly smaller type and more space in Inspect. Show the step strip only during the lesson. Use a consistent character silhouette and brief state-driven reactions. Respect reduced motion and keyboard focus. Never rely on color alone. The map checkmark is read-only. Coach illustrations must match their example.

| View | Main interaction |
|---|---|
| Library | Try a demonstration, pick a lesson, import notes or inspect recorded tests in AI Evidence. |
| Choose a topic | Check the extracted material and choose the passage to study. |
| Teach | Read the Student's interpretation, edit it or confirm the rule. |
| Predict | Keep Filo's answer sealed. In Weighted average offer Challenge Filo before the prediction. |
| Inspect | Select a cited step to trace the teaching phrase, concept and action together. Keep references and Coach help separate. |
| Repair and replay | Revise the rule in context and compare both attempts. Skip repair if unnecessary. |
| Your turn | Clear the worked solution and companion from view while the learner answers a new question and explains it. |
| Summary | Show all three outcomes, any assistance and a legend for Student and learner evidence. |
| My progress | Revisit saved explanations and outcomes. Display a previous rule only if that lesson was saved. |

### Controlled Hybrid

**Agreed behavior.** Begin each session in `Strict Notes`. When the selected material lacks evidence for a specific point, tell the learner what is missing and offer an optional explanation. Only the learner can request the extra explanation. Show it under the visible label `Beyond Your Lecture`. Keep it separate from the course excerpts and the AI Student's knowledge.

**Interactions**

| Situation | What the learner sees |
|---|---|
| The lecture explains the rule but the Student is stuck | Check the teaching and the Student's use of it. Offer a relevant page or hint after the attempt. A Student error or `STUCK` alone never triggers outside help. |
| The selected pages give examples without the needed condition | Show `Insufficient Evidence` for that claim. Offer `Add pages`, `Explain beyond my lecture` and `Keep practicing`. Keep supported parts of the lesson available. |
| A formula is unreadable or two pages disagree | Show the affected pages and invite correction or clarification. Preserve any conflict. An optional background explanation cannot settle which version the instructor intended. |
| The learner requests help | Open one card for the current gap. Explain the principle with a different example. Show its source or disclose that the AI explanation has no independently checked source. Preserve the lecture verdict. |
| The learner closes the card | Return to the lesson. Invite them to teach in their own words. Only their confirmed teaching can change a Student rule. New gaps require a fresh request. |

**Progress reporting.** Preserve any prediction already submitted. Record help when the learner actually views it. Mark a response or repair made with help on the same case as `Assisted`. An offer, a declined request or a failed request has no effect on scoring. A replay measures the revised teaching. For the learner, use a fresh transfer problem without the card or hints and record any help opened during that problem. Keep earlier coaching visible in the history. If the course still lacks evidence, withhold a course grade for that claim. A separately labeled calculation can still report an independently checked result.

### Custom Notes review

**Challenge Filo.** Keep Class A at 10 students averaging 80 and Class B averaging 60. Choose 10, 30 (default), 90, 190 or enter an integer from 1 to 200 for Class B. A new prediction retests the confirmed teaching. At 10 the rules agree, so show no blame and leave Group Size untested. At 90 the shortcut yields 70 versus 62. Preserve the chosen size through repair and keep the independent transfer task separate. Merge sort stays fixed.

**AI Evidence.** The library opens recorded Student tests without making a paid request. Display the wording change, strict and fence-removed scores, prompt comparison, source reports and dated training status. Distinguish the public base model, trainer metrics and independent learning outcomes.

**Competition scope.** Uploaded material provides a potential course reference. Page detection is heuristic. The app cannot certify every formula, diagram or conflicting passage.

On curated lessons, a placeholder action such as “calculation” cannot support a diagnosis. Preserve the explanation for another attempt when model evidence fails validation.

For other subjects use the existing Free recall action. In `MOCK_MODE` it reveals the text for self-review. In `LOCAL_OLLAMA_MODE`, **Compare with Qwen3** sends only the explanation and selected text to the local model. In `LIVE_ADAPTION_MODE`, **Compare with Adaption** sends those fields to the hosted model. Disclose the destination before comparison. No automatic upload occurs. Longer selections remain available for self-review. Keep the full source unchanged.

| Mode shown | Explanation limit | Selection limit for AI review |
|---|---|---|
| Local Qwen3 8B | 2,000 characters | 2,000 characters |
| Live Adaption | 5,000 characters | 12,000 characters |

The Local button is **Try the Qwen3 demo**. Inference may take minutes on the first request. Distinguish an in-progress evaluation from an offline Ollama service. Keep entered text on failure. After a server mode change, require a reload before the active work can reach the other provider. The Grader reviews the use of confirmed rules and selects reviewed feedback. Only the independent solver supplies the checked answer.

The response checks one original claim against the selected passage. Show the two exact quotations for `SUPPORTED` or `CONTRADICTED`. Show `INSUFFICIENT` for uncertain or missing evidence. The result applies only to the original claim, including after the learner edits it. It earns no map checkmark, transfer credit or course grade. A failed request preserves the learner's work.

**Learning flow**

1. **Import and preview.** Allow pasted text, a PDF or lecture slides. Start with selectable PDF text and visible PPTX slide text. Preserve page or slide numbers. Preview the extracted text next to the selected material. Flag unreadable equations, image-only pages and ambiguous tables. Let learners select another passage or supply a transcription, labeled separately from the original source.
2. **Choose a concept.** Focus on one passage and its conditions or exceptions. A worked example alone may be insufficient to justify a general rule. Apply [Controlled Hybrid](#controlled-hybrid) to any missing condition.
3. **Teach from memory.** Collapse the source. Extract rules only from the learner's explanation. Show the interpretation for correction before testing, without adding missing course content. If the learner reopens the reference, label the attempt as assisted.
4. **Predict and reveal.** Try a familiar case, then change one condition when the evidence supports it. Capture the learner's prediction of the actual outcome before revealing the student's answer. Keep their prediction out of the student's context.
5. **Inspect the evidence.** Offer “What the student saw” with the exact public question and teaching snapshot. Show the taught phrase and the student's first unsupported or divergent step. Display agreement with the notes separately from any independent calculation. If the source conflicts with the calculation, show both and withhold an overall verdict.
6. **Repair and transfer.** Ask a guiding question, then offer the source excerpt. Only a new learner explanation updates the student's rules. Replay the same cases and have the learner solve a fresh case independently. Keep these outcomes separate.

| Observation | Feedback |
|---|---|
| The student follows a confirmed rule that contradicts evidence under the same conditions | Highlight the precise phrase and show the conflicting evidence. Ask the learner to check the condition. |
| No complete rule has been confirmed | Stop before sending questions to a model. Explain that a rule is needed, invite re-teaching and show no invented quote or blame. |
| The student adds an unsupported step or ignores a supplied rule | Flag the student response for review. Do not mark the learner wrong. |
| The reference is incomplete or contradictory | Show `Insufficient Evidence` or `Conflicting Evidence` with the relevant pages. Follow the source policy above. |
| The learner succeeds but the student's attempt fails | Check interpretation and rule application before asking for a clearer explanation. |

See the [information boundaries](technical_architecture.md#custom-notes-isolation).

## 2. Concept Map
Use red > orange > green > yellow > gray for an evidenced misconception, a confirmed missing rule, verified Student use, unverified teaching and unexplored concepts. Keep the learner's independent check separate. An AI mistake, unsupported claim or unreadable slide receives an explicit notice. On edits, show only current evidence and keep before/after attempts available for comparison.

## 3. Implementation boundaries
Keep Filo, layout, parser, progress and screens at v0.2. Bind existing actions to the [backend mode](technical_architecture.md). Show the current mode and disclose external processing before user-authored text is sent. Both AI modes use an Extractor, two isolated Student attempts and a Grader. The learner can override the interpretation. An override must never attribute its wording to the original text. A stale preview requires re-confirmation. Invalid model output, timeout and budget exhaustion cannot silently produce a simulated answer. Never award independent credit from a replay, a mere citation, a viewed answer or a self-rating.

The [hosted pilot](technical_architecture.md#hosted-adaption-pilot) uses the existing Live Adaption experience. Access checks and synthetic tests run outside the learner session and earn no progress. The [22 December 2026 smoke test](adaption_pipeline/evidence/adaption-web-20261222.md) passed extraction, two Student cases with blame tracing, grading and one Free recall contradiction check in five calls to hosted `gemma-4-31b-it`. This tested the base model only.

The [raw Student benchmark](adaption_pipeline/README.md#base-model-benchmark) tests withheld rules outside the lesson UI. A model refusing a complete rule is a reliability failure. It must never count as a learner omission. When an answer cannot be validated, withhold blame and preserve the learner's explanation. Keep raw abstentions, product-enforced stops and invalid responses separate in any demo.

The [diagnostic follow-up](adaption_pipeline/evidence/base-findings.md) found six false stops on named tasks using the web schema. Neutral wording with identical teaching succeeded on all six. Treat this as a hypothesis for a new wording experiment. The existing learner-facing lessons, prompts and scoring are unchanged.

The [new prompt comparison](adaption_pipeline/README.md#prompt-comparison-before-training) tests whether Filo can apply a complete learner-defined procedure even when a familiar term suggests another operation. It also checks abstention on incomplete teaching. This offline report is for evaluation only. Learner sessions retain the approved prompt and existing citation checks. No new learner control or score is added.

In the [completed comparison](adaption_pipeline/evidence/prompt-ab-findings.md), the candidate stopped on a Thai merge case where the original followed the taught concatenation rule. This regression stays in the evaluation record. Unverified results must continue to withhold learner blame.

**Release on 26 December.** The [public lesson](https://blankslate-filo.vercel.app) uses Live Adaption when enabled. The [explicit practice tab](https://blankslate-filo.vercel.app/?practice=1) always requires Mock. The two corrections use explicit instructions for both steps. Keep the original wording visible when the Extractor splits a compound instruction into adjacent fragments. Distinguish Filo's repaired answer of 65 from the learner's independent answer of 15 minutes per order. See the [recorded session](adaption_pipeline/evidence/live-browser-20261226.md).

The hosted lesson allows 12 paid actions per network per fixed ten-minute window, with a shared 100-action limit per UTC day. One repair and replay takes four actions. If a limit is reached, preserve the learner's work, show the retry time and offer a new Practice tab. If Live fails, never silently label a simulation as a model response.

**Validation evidence.** AI Evidence reports [base Gemma](adaption_pipeline/evidence/gemma-base-20261227.json) on 60 English and Thai cases. It passed all three conditions in 7/20 groups. A separate [DeepSeek V4.1 Flash report](adaption_pipeline/evidence/deepseek-v41-validation-20261224.json) records 11/20 groups on the same cases. Neither test used the trained adapter. Count unusable responses separately from a justified STUCK. These tests award no learner credit. [The 27 December production check](adaption_pipeline/evidence/live-evidence-20261227.json) verified that switching the recorded example consumes no model request. The training card shows the 80% target and explains why the separate paired test requires a hosted adapter.

**Model in use.** Production uses base Gemma and Prompt A. [AutoScientist completed one LoRA iteration](adaption_pipeline/evidence/gemma-result.json) on 27 December 2026 at 01:54:19 ICT using [synthetic teaching](adaption_pipeline/evidence/gemma-sft.md). The adapter is downloadable. Label 53.83% as AutoScientist’s internal best win rate only. Keep claims about Filo accuracy or learning gains separate. Before a model change, require a [matched parent and adapter evaluation](adaption_pipeline/README.md#gemma-evaluation-gate) and review Thai merge and weighted-average cases.
