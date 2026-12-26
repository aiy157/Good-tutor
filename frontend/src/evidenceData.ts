// Historical Student-only tests. Never bundle raw prompts or model traces into the app.
const reports = 'https://github.com/aiy157/Good-tutor/blob/main/adaption_pipeline/evidence/'

export const sources = {
  baseline: reports + 'base-findings.md',
  probe: reports + 'adaption-probe-20261224.json',
  prompts: reports + 'prompt-ab-findings.md',
  browser: reports + 'live-browser-20261226.md',
}

// The same 120 outputs scored twice. "Unwrapped" strips one outer Markdown fence.
export const baseline = [
  { label: 'Follow the usual rule', strict: 28, unwrapped: 40 },
  { label: 'Follow a changed rule', strict: 18, unwrapped: 30 },
  { label: 'Stop when a rule is missing', strict: 40, unwrapped: 40 },
  { label: 'Pass all three', strict: 14, unwrapped: 30 },
]

// The matched scoring set is distinct from the baseline and prompt test.
type TrainingStatus = {
  description: string
  report?: string
}

export const trainingStatus: TrainingStatus = {
  report: reports + 'gemma-sft.md',
  description:
    'At 01:21 ICT on 27 Dec 2026, AutoScientist was training Gemma 4 31B Instruct on 10,800 synthetic examples in one LoRA SFT iteration. The public app uses the base model. A matched comparison is pending.',
}
