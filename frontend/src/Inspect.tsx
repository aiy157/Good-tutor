import { useLayoutEffect, useState, useRef } from 'react'
import { BookOpen, Eye, Pencil, SlidersHorizontal } from 'lucide-react'
import { Filo } from './Filo'
import { Dialog, MapView } from './shared'
import { lessons, type Exam, type Topic } from './lesson'

// Anchor each end to the highlighted line, even when text wraps or scrolls.
function TraceLines() {
  const ref = useRef<SVGSVGElement>(null)
  const [path, setPath] = useState('')
  useLayoutEffect(() => {
    const svg = ref.current!
    const surface = svg.parentElement!
    const source = surface.querySelector('.quote')!
    const action = surface.querySelector('.step-list')!
    const concept = surface.querySelector('.node.red')!
    const update = () => {
      const rect = svg.getBoundingClientRect()
      if (!rect.width) return
      const center = (r: DOMRect) => (r.top + r.bottom) / 2 - rect.top
      const s = source.getBoundingClientRect()
      const a = action.getBoundingClientRect()
      const c = concept.getBoundingClientRect()
      const line = (host: Element, area: DOMRect) => {
        const mark = host.querySelector('.blame')?.getBoundingClientRect()
        return mark
          ? Math.max(area.top - rect.top + 8, Math.min(area.bottom - rect.top - 8, center(mark)))
          : center(area)
      }
      const curve = (x: number, y: number, end: number, z: number) => {
        const half = (x + end) / 2
        return ['M', x, y, 'C', half, y, half, z, end, z, 'm', -7, -5, 'l', 7, 5, -7, 5].join(' ')
      }
      setPath(
        curve(s.right - rect.left + 3, line(source, s), c.left - rect.left - 2, center(c)) +
          ' ' +
          curve(c.right - rect.left + 2, center(c), a.left - rect.left - 3, line(action, a)),
      )
    }
    const observer = new ResizeObserver(update)
    for (const el of [source, action, concept, surface]) observer.observe(el)
    surface.addEventListener('scroll', update, true)
    update()
    return () => {
      observer.disconnect()
      surface.removeEventListener('scroll', update, true)
    }
  }, [])
  return (
    <svg ref={ref} aria-hidden="true" className="connectors">
      <path d={path} />
    </svg>
  )
}

interface InspectProps {
  exam: Exam
  text: string
  topic: Topic
  prediction: number
  refTitle: string
  excerpt: string
  showSource: () => void
  edit: () => void
  turn: () => void
  gap: boolean
  classBSize: number
  tryAnotherSize: () => void
}

export function Inspect({
  exam,
  text,
  topic,
  prediction,
  refTitle,
  excerpt,
  showSource,
  edit,
  turn,
  gap,
  classBSize,
  tryAnotherSize,
}: InspectProps) {
  const lesson = lessons[topic]
  const [selected, setSelected] = useState(exam.blamedId ?? exam.beliefs[0]?.id)
  const [context, setContext] = useState(false)
  const [selectedCase, setSelectedCase] = useState(1)
  const [node, setNode] = useState<number>()
  const teaching = useRef<HTMLParagraphElement>(null)
  const belief = exam.beliefs.find((b) => b.id === selected)
  const quote = belief?.quote
  const start = quote ? text.indexOf(quote) : -1
  const stuck = exam.diagnosis === 'stuck'
  const correct = exam.diagnosis === 'verified'
  const issue = !!exam.blamedId && exam.blamedId === selected
  const current = exam.cases[1]
  const active = exam.cases[selectedCase]
  const picked = prediction === lesson.predictionIndex(current.expected)
  const equalSizes = topic === 'average' && classBSize === 10
  const rounded = ((800 + 60 * classBSize) * 100) % (10 + classBSize) !== 0
  function trace(id: string) {
    setSelected(id)
    requestAnimationFrame(() => {
      const el = teaching.current?.querySelector('mark') ?? teaching.current
      el?.scrollIntoView({ block: 'nearest', behavior: 'auto' })
      el?.focus({ preventScroll: true })
    })
  }
  return (
    <>
      <h1>
        {equalSizes && correct
          ? 'Both rules give 70 for equal classes.'
          : correct
            ? 'Filo solved both cases.'
            : stuck
              ? 'Where did Filo get stuck?'
              : topic === 'average'
                ? 'Why did Filo get 70?'
                : 'Where did the merge go wrong?'}
      </h1>
      <p className="sub">
        {lesson.change(classBSize)} You predicted <b>{lesson.options[prediction]}</b>.
      </p>
      {gap && (
        <p className="notice">
          Independent practice calculation · Your notes do not fully support this comparison.
        </p>
      )}
      <div className="panel inspector">
        <article>
          <h2>Your explanation</h2>
          <p className="paper quote" ref={teaching} tabIndex={-1}>
            {start >= 0 && quote ? (
              <>
                {text.slice(0, start)}
                <mark tabIndex={-1} className={issue ? 'blame' : ''}>
                  {quote}
                </mark>{' '}
                <b>[{selected}]</b>
                {text.slice(start + quote.length)}
              </>
            ) : (
              text
            )}
          </p>
          {belief && !quote && (
            <small>
              Confirmed rule [{belief.id}] · {belief.statement}
            </small>
          )}
          <div className="evidence">
            <h4>
              <BookOpen size={18} /> {refTitle}
            </h4>
            <p>{excerpt}</p>
            <button className="link" onClick={showSource}>
              View notes
            </button>
          </div>
        </article>
        <article className="map-pane">
          <h2>Concept map</h2>
          <MapView
            exam={exam}
            trace={(i) => {
              setNode(i)
              if (i === 1 && exam.blamedId) trace(exam.blamedId)
            }}
          />
          {node !== undefined && (
            <p className="node-info">
              {node === 1
                ? exam.feedback
                : node === 0
                  ? current.prompt
                  : 'Checked result for this case: ' + current.expected}
            </p>
          )}
        </article>
        <article className="attempt">
          <h2>Filo’s attempt</h2>
          <Filo pose={correct ? 'happy' : 'confused'} className="small-filo" />
          {stuck ? (
            <p>No complete rule was confirmed. I need one before I can try.</p>
          ) : (
            <div className="paper step-list">
              {current.steps.map((step, i) => (
                <div key={i}>
                  {step.text}{' '}
                  {step.ids.map((id) => (
                    <button
                      className={'cite ' + (id === selected ? (issue ? 'blame' : 'chosen') : '')}
                      key={id}
                      onClick={() => trace(id)}
                    >
                      [{id}]
                    </button>
                  ))}
                </div>
              ))}
            </div>
          )}
          <div className={'compare ' + (topic === 'merge' ? 'lists' : '')}>
            <span>
              <b className={correct ? 'good' : stuck ? '' : 'bad'}>{current.answer ?? 'Stuck'}</b>Filo
            </span>
            <span>
              <b className="good">{current.expected}</b>Checked result
            </span>
          </div>
          <button className="link" onClick={() => setContext(true)}>
            <Eye size={17} /> What Filo saw
          </button>
        </article>
        {issue && quote && <TraceLines />}
      </div>
      <div className="panel next row between">
        <div>
          <h3>
            {correct
              ? equalSizes
                ? 'Try unequal classes to test whether group size matters.'
                : 'Ready for a different situation?'
              : stuck
                ? 'What rule should Filo use next?'
                : picked
                  ? 'You saw it coming. Which detail did Filo miss?'
                  : lesson.nudge}
          </h3>
          {topic === 'average' && !stuck && (
            <p className="checked-sum">
              Checked average · (10 × 80 + {classBSize} × 60) ÷ {10 + classBSize}{' '}
              {rounded ? '≈' : '='} <b>{current.expected}</b>
            </p>
          )}
          <div className="inspect-options">
            {!correct && (
              <button className="link" onClick={turn}>
                Try it yourself
              </button>
            )}
            {correct && (
              <button className="link" onClick={edit}>
                Edit my rule
              </button>
            )}
            {topic === 'average' && (
              <button className="link" onClick={tryAnotherSize}>
                <SlidersHorizontal size={16} /> Try another class size
              </button>
            )}
          </div>
        </div>
        <button className="btn primary" onClick={correct ? turn : edit}>
          {!correct && <Pencil size={16} />}
          {correct ? 'Try it yourself' : 'Edit my rule'}
        </button>
      </div>
      {context && (
        <Dialog title="What Filo saw" close={() => setContext(false)}>
          <div className="actions">
            {exam.cases.map((_, i) => (
              <button
                key={i}
                className={'btn ' + (selectedCase === i ? 'primary' : '')}
                onClick={() => setSelectedCase(i)}
              >
                {i ? (equalSizes ? 'Same size' : 'Changed case') : 'Familiar case'}
              </button>
            ))}
          </div>
          <h4>Question</h4>
          <p>{active.prompt}</p>
          <h4>Confirmed teaching</h4>
          {exam.beliefs.map((b) => (
            <p key={b.id}>
              [{b.id}] {b.statement}
            </p>
          ))}
          {!exam.beliefs.length && <p>No supported rules were identified.</p>}
          <p className="muted">
            Filo receives this question and the confirmed rules. Files, reference answers and predictions
            stay separate.
          </p>
          <hr />
          <h4>Result after testing</h4>
          <p>
            {active.answer ?? 'Stuck'} · {active.passed ? 'Matches the calculation' : 'Needs review'}
          </p>
        </Dialog>
      )}
    </>
  )
}
