import type { Material } from './Notes'

export type Topic = 'average' | 'merge'
export type Rule = 'equal' | 'weighted' | 'concat' | 'compare' | 'unknown'
export type Interpretation = {
  rule: Rule
  proof?: string
  beliefs: { id: string; statement: string; quote: string }[]
}
export type Exam = Interpretation & {
  cases: {
    prompt: string
    answer: string | null
    expected: string
    passed: boolean
    steps: { text: string; ids: string[] }[]
  }[]
  nodes: { label: string; status: 'red' | 'orange' | 'green' | 'gray' | 'yellow' }[]
  blamedId: string | null
  diagnosis: 'misconception' | 'stuck' | 'verified'
  feedback: string
}

export type Result = 'Independent' | 'Assisted' | 'Retry' | 'Unverified'
export type RecordItem = {
  id: string
  title: string
  topic: Material['topic']
  date: number
  result: Result
  original: string
  revision: string
  before: number
  after: number
  assisted: boolean
  quality: string
  verified: boolean
}

export const classBLabel = (size: number) => 'Class B · ' + size + (size === 1 ? ' student' : ' students')

export const lessons = {
  average: {
    title: 'Weighted average',
    subject: 'Statistics',
    minutes: 3,
    question: 'How do you find the average score of everyone in two classes?',
    example: 'Add both class averages, then divide by two.',
    fixed:
      'Multiply each average by its class size. Add the products and divide by the total number of students.',
    prediction: (size: number) =>
      size === 10
        ? 'What if both classes stay the same size?'
        : size < 10
          ? 'What changes when one class shrinks?'
          : 'What changes when one class grows?',
    familiar: 'Both classes had 10 students. The average was 70.',
    predictQuestion: 'What is the new overall average?',
    options: ['Below 70', 'Exactly 70', 'Above 70', 'Unsure'],
    predictionIndex: (expected: string) => Math.sign(Number(expected) - 70) + 1,
    change: (size: number) =>
      size === 10
        ? 'Both classes still have 10 students.'
        : 'Class B went from 10 to ' + size + (size === 1 ? ' student.' : ' students.'),
    nudge: 'Should both classes count equally?',
    success: (size: number) => 'I counted all ' + (10 + size) + ' students this time!',
    reference:
      'Each student counts equally. Multiply each class average by its size, add those totals and divide by the total number of students.',
    gap: 'The selection does not establish how to combine groups of different sizes.',
    coaching:
      'Two notebooks cost $10 each. Eight cost $20 each. Which price should count more? Each notebook counts once, so the larger stack has more influence.',
    quality: 'Group size accounted for',
    target: 'Group size',
    rules: ['equal', 'weighted', 'unknown'] as Rule[],
  },
  merge: {
    title: 'Merge sort',
    subject: 'Algorithms',
    minutes: 5,
    question: 'How do you merge two sorted lists into a single sorted list?',
    example: 'Concatenate left then right.',
    fixed: 'Compare the first remaining items and take the smaller one each time. Append the remaining items when one list is empty.',
    prediction: () => 'What happens when the lists overlap?',
    familiar: 'The first pair was [1, 2] and [3, 4]. Together they made [1, 2, 3, 4].',
    predictQuestion: 'What should the combined list look like?',
    options: ['1, 4, 2, 3', '2, 3, 1, 4', '1, 2, 3, 4', 'Unsure'],
    predictionIndex: () => 2,
    change: () => 'Now the values of the two lists interleave.',
    nudge: 'Which value should follow 1?',
    success: () => 'I compared the next two values each time!',
    reference:
      'Compare the first remaining values, take the smaller value and repeat. If one side is empty, append the other side. Keep both copies of equal values.',
    gap: 'The selection does not explain how to pick the next item from two sorted lists.',
    coaching:
      'Imagine two queues arranged by arrival time. Compare the people at the front and serve the earlier arrival. Repeat until a queue empties, then finish the other queue.',
    quality: 'Next values compared',
    target: 'Compare heads',
    rules: ['concat', 'compare', 'unknown'] as Rule[],
  },
}

export const ruleLabel: Record<Rule, string> = {
  equal: 'Add the two averages and divide by two.',
  weighted: 'Use group sizes, then divide the combined total by the number of people.',
  concat: 'Join the entire left list to the front of the right list.',
  compare: 'Compare the two front values, take the smaller each time, then append what remains.',
  unknown: 'I need another rule before I can finish.',
}

export const score = (exam: Exam) => exam.cases.filter((c) => c.passed).length
export const storageKey = 'blankslate:progress:v1'

export function readProgress(): RecordItem[] {
  try {
    const data: unknown = JSON.parse(localStorage.getItem(storageKey) || '[]')
    return Array.isArray(data)
      ? data.filter(
          (r) =>
            r &&
            typeof r.title === 'string' &&
            typeof r.original === 'string' &&
            ['average', 'merge', 'recall'].includes(r.topic) &&
            Number.isFinite(r.date),
        )
      : []
  } catch {
    return []
  }
}

export type Mode = 'mock' | 'live_adaption' | 'local_ollama' | 'unavailable'
export const modeLabels: Record<Mode, string> = {
  mock: 'Mock',
  live_adaption: 'Live Adaption',
  local_ollama: 'Local Qwen3 8B',
  unavailable: 'Service unavailable',
}
// The server uses Unicode code point counts, unlike textarea.maxLength.
export const localTooLong = (value: string) => Array.from(value).length > 2000
export const localLengthWarning = 'Shorten your explanation to 2,000 characters for local Qwen3.'
export type NotesReview = {
  verdict: 'SUPPORTED' | 'CONTRADICTED' | 'INSUFFICIENT'
  source_quote: string
  learner_quote: string
}

export const publicDemo = window.location.origin === 'https://blankslate-filo.vercel.app'
export const practiceAvailableEvent = 'blankslate:live-unavailable'

function retryHint(header: string | null) {
  if (!header || !/^[1-9]\d{0,6}$/.test(header)) return ''
  const seconds = Number(header)
  const amount = seconds < 120 ? seconds : Math.ceil(seconds / 60)
  const unit = seconds < 120 ? 'second' : 'minute'
  return ' Try again in ' + amount + ' ' + unit + (amount === 1 ? '.' : 's.')
}

export class LessonError extends Error {
  constructor(
    readonly status: number,
    mode?: Mode,
    retryAfter: string | null = null,
  ) {
    const practiceHint =
      publicDemo && mode === 'live_adaption' ? ' Open Practice (Mock) in the footer to start a new tab.' : ''
    super(
      (
        {
          409: 'Review your explanation again. If the mode changed, reload this page.',
          422: 'Check your explanation and the length of your selection.',
          429:
            mode === 'local_ollama'
              ? 'Qwen3 is busy. Wait a moment and try again.'
              : 'Live demo limit reached. Your work is still here.' + retryHint(retryAfter) + practiceHint,
          502: 'The model response could not be verified. No result was recorded.',
          503:
            mode === 'local_ollama'
              ? 'Local Qwen3 is unavailable. Check that Ollama is running with qwen3:8b installed, then try again. Your work is still here.'
              : 'Lesson service unavailable. Your work is still here.' + practiceHint,
        } as Record<number, string>
      )[status] || 'Request failed. Please try again.',
    )
  }
}

export async function request<T>(
  path: 'interpret' | 'exam' | 'notes/review',
  data:
    | { topic: Topic; text: string; rule?: Rule; proof?: string; class_b_size?: number }
    | { text: string; passage: string },
  signal: AbortSignal,
  mode: Mode,
): Promise<T> {
  if (mode === 'unavailable') throw new LessonError(503)
  const signalUnavailable = () => {
    if (publicDemo && mode === 'live_adaption') window.dispatchEvent(new Event(practiceAvailableEvent))
  }
  const response = await fetch('/api/' + path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Lesson-Mode': mode },
    body: JSON.stringify(data),
    signal,
  }).catch((error) => {
    if (!signal.aborted || signal.reason === 'timeout') signalUnavailable()
    throw error
  })
  if (!response.ok) {
    if (response.status === 429 || response.status >= 500) signalUnavailable()
    throw new LessonError(response.status, mode, response.headers.get('Retry-After'))
  }
  return response.json()
}

export function transfer(topic: Topic, index: number) {
  if (topic === 'average') {
    const extra = index * 4
    const low = 10 + extra
    const high = 30 + extra
    const first = index % 2 === 0 ? 3 : 1
    const second = 4 - first
    const prompt =
      index === 0
        ? 'Three orders took 10 minutes each. One order took 30 minutes. What was the average time per order?'
        : first +
          ' ticket' +
          (first === 1 ? ' cost ' : 's cost ') +
          '$' +
          low +
          (first === 1 ? '' : ' each') +
          '. Another ' +
          second +
          ' cost $' +
          high +
          (second === 1 ? '' : ' each') +
          '. What was the average price per ticket?'
    const answers = [
      'Count each item once.',
      'Give each group the same weight.',
      'Use the largest value alone.',
    ]
    return {
      prompt,
      value: String((first * low + second * high) / 4),
      unit: index === 0 ? 'minutes' : 'dollars',
      hint: 'Start with the total for all four items. What will you divide it by?',
      reason: 'Which method did you use?',
      answers,
      correct: 0,
      explain: '(' + first + ' × ' + low + ' + ' + second + ' × ' + high + ') ÷ 4',
    }
  }
  const a = 1 + index * 2
  const b = a + 1
  const c = a + 3
  const d = a + 6
  return {
    prompt:
      'You are merging [' +
      a +
      ', ' +
      d +
      '] and [' +
      b +
      ', ' +
      c +
      ', ' +
      (d - 1) +
      ']. You took ' +
      a +
      ' first. Which number comes next?',
    value: String(b),
    unit: '',
    hint: 'Look at the first unused value in each list. Which is smaller?',
    reason: 'Why that number?',
    answers: [
      'Empty the left list first.',
      'Take the largest value.',
      'Compare the two remaining front values.',
    ],
    correct: 2,
    explain: 'The next candidates are ' + d + ' and ' + b + '. Take the smaller value.',
  }
}
