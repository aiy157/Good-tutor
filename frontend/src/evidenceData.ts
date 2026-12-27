// Recorded model tests. Do not bundle prompts, API responses or training files into the app.
const reports = 'https://github.com/aiy157/Good-tutor/blob/main/adaption_pipeline/evidence/'

export const sources = {
  validation: reports + 'gemma-validation.md',
  training: reports + 'gemma-sft.md',
  result: reports + 'gemma-result.json',
  baseline: reports + 'base-findings.md',
  probe: reports + 'adaption-probe-20261224.json',
  prompts: reports + 'prompt-ab-findings.md',
  browser: reports + 'public-challenge-20261227.json',
}

// A group contains one question under each of three teaching conditions.
export const validation = {
  groups: 20,
  scores: [
    { label: 'Followed the usual rule', passed: 20 },
    { label: 'Followed a changed rule', passed: 8 },
    { label: 'Stopped on missing rules', passed: 16 },
    { label: 'Passed all three', passed: 7 },
  ],
  unsupported: 4,
  falseStops: 10,
}

// Trainer diagnostics are separate from the task-specific scores above.
export const trainingStatus = {
  examples: 10800,
  iterations: 1,
  trainerWinRate: 0.5383,
  target: 0.8,
  comparison: 'Adaption offered no hosted version of this adapter for Filo’s test.',
}

// The same 120 outputs scored twice. "Unwrapped" strips one outer Markdown fence.
export const baseline = [
  { label: 'Follow the usual rule', strict: 28, unwrapped: 40 },
  { label: 'Follow a changed rule', strict: 18, unwrapped: 30 },
  { label: 'Stop when a rule is missing', strict: 40, unwrapped: 40 },
  { label: 'Pass all three', strict: 14, unwrapped: 30 },
]
