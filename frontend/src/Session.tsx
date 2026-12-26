import { useEffect, useRef, useState } from 'react'
import {
  AlertTriangle,
  ArrowLeft,
  BookOpen,
  Check,
  ChevronRight,
  Lightbulb,
  Notebook,
  Pencil,
  RotateCcw,
  ShieldCheck,
  SlidersHorizontal,
} from 'lucide-react'
import { Filo, LessonArt } from './Filo'
import { Notes, type Material } from './Notes'
import { Dialog, MapView } from './shared'
import {
  classBLabel,
  lessons,
  localLengthWarning,
  localTooLong,
  ruleLabel,
  score,
  request,
  LessonError,
  transfer,
  type Mode,
  type NotesReview,
  type Topic,
  type Interpretation,
  type Rule,
  type Exam,
  type RecordItem,
  type Result,
} from './lesson'
import { Inspect } from './Inspect'
import './challenge.css'

type Common = {
  mode: Mode
  dirty: (v: boolean) => void
  save: (r: RecordItem) => boolean
  progress: () => void
}
type SessionProps = Common & { topic: Topic; demo?: boolean; material?: Material; text?: string }
type Stage = 'teach' | 'predict' | 'inspect' | 'repair' | 'replay' | 'transfer' | 'summary'
const stages: Record<Stage, number> = {
  teach: 0,
  predict: 1,
  inspect: 2,
  repair: 2,
  replay: 2,
  transfer: 3,
  summary: 4,
}

const localTimeout = 450000
const localExamTimeout = 660000
const localWait = 'Qwen3 is working locally. Loading the model can take a few minutes.'
const localExamWait =
  'Qwen3 is working through both cases and checking its steps. This can take a few minutes.'
const localTimedOut = 'Local Qwen3 took too long. Check Ollama and try again. Your work is still here.'

function Save({
  record,
  save,
  progress,
}: {
  record: RecordItem
  save: Common['save']
  progress: () => void
}) {
  const [saved, setSaved] = useState(false)
  return (
    <div className="row between save">
      <small>{saved ? 'Saved on this device.' : 'Save your words and results on this device.'}</small>
      {saved ? (
        <button onClick={progress} className="btn primary">
          View my progress <ChevronRight size={18} />
        </button>
      ) : (
        <button className="btn primary" onClick={() => setSaved(save(record))}>
          Save for review
        </button>
      )}
    </div>
  )
}

export function Recall({ mode, material, save, progress, dirty }: Common & { material: Material }) {
  const [text, setText] = useState('')
  const [first, setFirst] = useState('')
  const [review, setReview] = useState<NotesReview>()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const pending = useRef<AbortController | null>(null)
  useEffect(() => () => pending.current?.abort(), [])
  const local = mode === 'local_ollama'
  const live = mode === 'live_adaption' || local
  const tooLong = local ? localTooLong(material.excerpt) : Array.from(material.excerpt).length > 12000
  const send = live && !tooLong
  const overLimit = local && send && localTooLong(text)
  const compareLabel = send
    ? local
      ? 'Compare with Qwen3'
      : 'Compare with Adaption'
    : 'Compare with my notes'
  function recallHelp() {
    if (overLimit) return localLengthWarning
    if (busy && local) return localWait
    if (error) return error
    if (send)
      return local
        ? 'Compare checks one claim against your selected text using Qwen3 on this computer.'
        : 'Compare sends your explanation and selected text to Adaption for one claim check. Leave out private material.'
    if (live)
      return (
        'Over ' +
        (local ? '2,000' : '12,000') +
        ' characters selected. Self-review only. Select fewer pages for AI comparison.'
      )
    return 'Explain the idea first. Then check it against your passage and revise what you missed.'
  }
  async function compare() {
    if (overLimit) return
    if (!send) return setFirst(text)
    const controller = new AbortController()
    pending.current = controller
    setBusy(true)
    setError('')
    const timer = setTimeout(() => controller.abort('timeout'), local ? localTimeout : 35000)
    try {
      const result = await request<NotesReview>(
        'notes/review',
        { text, passage: material.excerpt },
        controller.signal,
        mode,
      )
      if (controller.signal.aborted) return
      setReview(result)
      setFirst(text)
    } catch (e) {
      if (!controller.signal.aborted || controller.signal.reason === 'timeout')
        setError(
          local && controller.signal.reason === 'timeout'
            ? localTimedOut
            : e instanceof LessonError
              ? e.message
              : 'Review unavailable. Your work is still here.',
        )
    } finally {
      clearTimeout(timer)
      setBusy(false)
    }
  }
  const [id] = useState(() => crypto.randomUUID())
  return (
    <section className="stage">
      <h1>Recall it in your own words</h1>
      <p className="sub">
        Free recall · {send ? 'AI comparison with' : 'Ungraded practice with'} {material.file}
      </p>
      <div className="panel split">
        <div>
          <h3>Your explanation</h3>
          <textarea
            aria-label="Your explanation"
            className="paper"
            placeholder="What do you remember?"
            disabled={busy}
            maxLength={5000}
            value={text}
            onChange={(e) => {
              setText(e.target.value)
              setError('')
              dirty(true)
            }}
          />
          {!first && (
            <button
              className="btn primary"
              disabled={busy || overLimit || !text.trim()}
              onClick={compare}
            >
              {busy ? 'Checking…' : compareLabel}
            </button>
          )}
        </div>
        <div>
          {!first ? (
            <>
              <Filo pose="listen" className="medium-filo" />
              <p aria-live="polite">{recallHelp()}</p>
            </>
          ) : (
            <>
              <h3>{material.location}</h3>
              {review && (
                <p>
                  {review.verdict === 'INSUFFICIENT' ? (
                    'AI review · Insufficient evidence in the selected passage.'
                  ) : (
                    <>
                      AI review · Your original claim “{review.learner_quote}”{' '}
                      {review.verdict === 'SUPPORTED' ? 'is supported by' : 'conflicts with'} “
                      {review.source_quote}”.
                    </>
                  )}
                </p>
              )}
              <p className="excerpt">{material.excerpt}</p>
            </>
          )}
        </div>
      </div>
      {first && text.trim() && (
        <Save
          key={text}
          save={save}
          progress={progress}
          record={{
            id,
            title: 'Free recall',
            topic: 'recall',
            date: Date.now(),
            original: first,
            revision: text,
            before: 0,
            after: 0,
            quality: review
              ? 'AI review of original claim · ' + review.verdict
              : 'Self-review with notes',
            result: 'Unverified',
            assisted: true,
            verified: false,
          }}
        />
      )}
    </section>
  )
}

export function Session({
  mode,
  topic,
  demo,
  material,
  text: previous,
  save,
  progress,
  dirty,
}: SessionProps) {
  const lesson = lessons[topic]
  const [text, setText] = useState(previous || (demo ? lesson.example : ''))
  const local = mode === 'local_ollama'
  const overLimit = local && localTooLong(text)
  const [stage, setStage] = useState<Stage>('teach')
  const [interpretation, setInterpretation] = useState<Interpretation>()
  const [rule, setRule] = useState<Rule>('unknown')
  const [override, setOverride] = useState(false)
  const [prediction, setPrediction] = useState(-1)
  const [sizeText, setSizeText] = useState('30')
  const classBSize = Number(sizeText)
  const validSize = /^\d{1,3}$/.test(sizeText) && classBSize >= 1 && classBSize <= 200
  const equalSizes = topic === 'average' && classBSize === 10
  const customSize = topic === 'average' && classBSize !== 30
  const [history, setHistory] = useState<
    { text: string; exam: Exam; interpretation: Interpretation; classBSize: number }[]
  >([])
  const [assisted, setAssisted] = useState(Boolean(demo))
  const [popup, setPopup] = useState<'source' | 'coach' | 'pages' | 'restart' | null>(null)
  const [evidence, setEvidence] = useState(material)
  const [newMaterial, setNewMaterial] = useState<Material>()
  const [result, setResult] = useState<Result>()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [id] = useState(() => crypto.randomUUID())
  const pending = useRef<AbortController | null>(null)
  const last = history.at(-1)
  const exam = last?.exam
  const gap = !!evidence && evidence.evidence !== 'supported'
  const refTitle = evidence
    ? evidence.file + ' · ' + evidence.location
    : lesson.title + ' · Lesson notes'
  const excerpt = evidence?.excerpt || lesson.reference
  const index = stages[stage]
  const [freshKey, setFreshKey] = useState(0)
  const [earlierHelp, setEarlierHelp] = useState(false)

  useEffect(() => {
    window.scrollTo(0, 0)
  }, [stage])
  useEffect(() => {
    const timer = demo ? setTimeout(readRule, 0) : undefined
    return () => {
      clearTimeout(timer)
      pending.current?.abort()
    }
  }, [])
  function go(next: Stage) {
    setStage(next)
    setError('')
  }
  async function execute<T>(
    localWaitMs: number,
    fn: (signal: AbortSignal) => Promise<T>,
    done: (value: T) => void,
  ) {
    if (overLimit) return
    pending.current?.abort()
    const controller = new AbortController()
    pending.current = controller
    setBusy(true)
    setError('')
    const timeout = setTimeout(
      () => controller.abort('timeout'),
      local ? localWaitMs : mode === 'live_adaption' ? 70000 : 12000,
    )
    try {
      const response = await fn(controller.signal)
      if (!controller.signal.aborted) done(response)
    } catch (e) {
      if (controller.signal.reason === 'timeout' || !controller.signal.aborted) {
        if (e instanceof LessonError && e.status === 409) {
          setInterpretation(undefined)
          setStage(stage === 'repair' ? 'repair' : 'teach')
        }
        setError(
          local && controller.signal.reason === 'timeout'
            ? localTimedOut
            : e instanceof LessonError
              ? e.message
              : 'Could not reach the lesson service. Your work is still here. Try again.',
        )
      }
    } finally {
      clearTimeout(timeout)
      if (pending.current === controller) setBusy(false)
    }
  }
  function readRule() {
    return execute(
      localTimeout,
      (signal) => request<Interpretation>('interpret', { topic, text }, signal, mode),
      (data) => {
        setInterpretation(data)
        setRule(data.rule)
        setOverride(false)
      },
    )
  }
  function test(value: number) {
    if (!interpretation || (topic === 'average' && !validSize)) return
    const payload = {
      topic,
      text,
      rule,
      proof: interpretation.proof,
      ...(customSize ? { class_b_size: classBSize } : {}),
    }
    return execute(
      localExamTimeout,
      (signal) => request<Exam>('exam', payload, signal, mode),
      (data) => {
        // Compare rule edits at the same size only. Keep the old result until a new test succeeds.
        const attempt = { text, exam: data, interpretation, classBSize }
        setHistory((h) => (stage === 'repair' ? [...h, attempt] : [attempt]))
        dirty(true)
        setPrediction(value)
        go(stage === 'repair' ? 'replay' : 'inspect')
      },
    )
  }
  function tryAnotherSize() {
    if (!last || topic !== 'average') return
    // Reuse the confirmed interpretation, even after a cancelled revision.
    setText(last.text)
    setRule(last.exam.rule)
    setInterpretation(last.interpretation)
    setOverride(last.exam.rule !== last.interpretation.rule)
    go('predict')
  }
  function changeText(s: string) {
    setText(s)
    setInterpretation(undefined)
    setOverride(false)
    dirty(true)
    setError('')
  }
  function edit() {
    if (last) {
      changeText(last.text)
      setRule(last.exam.rule)
    }
    go('repair')
  }
  function showSource() {
    if (stage === 'teach' || stage === 'repair' || stage === 'predict') setAssisted(true)
    setPopup('source')
  }
  function showCoach() {
    setAssisted(true)
    setPopup('coach')
  }
  function turn() {
    setResult(undefined)
    go('transfer')
  }
  function seeReport(outcome: Result, next: number, usedHelp: boolean) {
    setFreshKey(next)
    if (usedHelp) setEarlierHelp(true)
    setResult(outcome)
    go('summary')
  }
  const quality = !exam
    ? ''
    : exam.diagnosis === 'verified'
      ? equalSizes
        ? 'Equal sizes only · Weighting untested'
        : lesson.quality
      : exam.diagnosis === 'stuck'
        ? 'Rule incomplete'
        : lesson.target + ' needs review'
  const passed = exam?.diagnosis === 'verified' && !equalSizes

  if (popup === 'pages')
    return (
      <Notes
        initial={evidence}
        onBack={() => setPopup(null)}
        onStart={(m) => {
          if (m.topic !== topic) {
            setError(
              'Choose the same lesson to add pages. Start a new lesson from Library to change topics.',
            )
            setPopup(null)
            return
          }
          setNewMaterial(m)
          setPopup('restart')
        }}
      />
    )
  return (
    <>
      {stage !== 'summary' && (
        <div className="steps">
          <ol>
            {['Teach', 'Predict', 'Inspect', 'Your turn'].map((name, i) => (
              <li key={name} aria-current={index === i ? 'step' : undefined}>
                {name}
              </li>
            ))}
          </ol>
          {stage === 'transfer' || stage === 'predict' ? (
            <span className="row">
              <ShieldCheck size={17} /> Strict Notes
            </span>
          ) : (
            <button className="link" onClick={showSource} disabled={busy}>
              <BookOpen size={18} /> Strict Notes
            </button>
          )}
        </div>
      )}
      <section className="stage" key={stage}>
        {(stage === 'teach' || stage === 'repair') && (
          <>
            <h1>
              {stage === 'repair'
                ? 'Revise your explanation'
                : topic === 'average'
                  ? 'Teach Filo about averages'
                  : 'Teach Filo how to merge'}
            </h1>
            <p className="sub" aria-live="polite">
              {lesson.question}
              {mode === 'live_adaption' && ' · Teaching sends your explanation to Adaption.'}
              {local &&
                ' · ' +
                  (overLimit
                    ? localLengthWarning
                    : busy
                      ? interpretation
                        ? localExamWait
                        : localWait
                      : 'Qwen3 reads your explanation on this computer.')}
            </p>
            <div className="panel split teach">
              <div>
                <label className="sr" htmlFor="teaching">
                  Your explanation
                </label>
                <textarea
                  id="teaching"
                  className="paper"
                  disabled={busy}
                  placeholder="Explain it in your own words…"
                  value={text}
                  maxLength={5000}
                  onChange={(e) => changeText(e.target.value)}
                />
                <div className="row between">
                  {stage === 'repair' ? (
                    <button
                      disabled={busy}
                      className="link"
                      onClick={() => {
                        setText(last!.text)
                        go('inspect')
                      }}
                    >
                      <ArrowLeft size={16} />
                      Cancel
                    </button>
                  ) : (
                    <small>{demo ? 'Demo · Edit the example freely' : 'English or Thai'}</small>
                  )}
                  {!interpretation && (
                    <button
                      className="btn primary"
                      disabled={busy || overLimit || !text.trim()}
                      onClick={readRule}
                    >
                      {busy ? 'Reading…' : 'Teach Filo'}
                    </button>
                  )}
                  {interpretation && (
                    <button
                      className="link"
                      disabled={busy}
                      onClick={() => document.getElementById('teaching')?.focus()}
                    >
                      <Pencil size={16} /> Edit
                    </button>
                  )}
                </div>
                {stage === 'repair' && demo && (
                  <button
                    className="link example"
                    onClick={() => {
                      changeText(lesson.fixed)
                      setAssisted(true)
                    }}
                    disabled={busy}
                  >
                    Use the demo correction
                  </button>
                )}
              </div>
              <div className="listening">
                <h2>{interpretation ? 'Did I get this right?' : 'I’m listening!'}</h2>
                <Filo pose="listen" className="medium-filo" />
                {!interpretation ? (
                  <p className="muted">I’ll show you what I heard before we test your rule.</p>
                ) : (
                  <>
                    {override ? (
                      <fieldset className="choices" disabled={busy}>
                        <legend>Which rule do you mean?</legend>
                        {lesson.rules.map((r) => (
                          <label key={r}>
                            <input
                              type="radio"
                              name="rule"
                              checked={r === rule}
                              onChange={() => {
                                setRule(r)
                                setAssisted(true)
                              }}
                            />
                            {ruleLabel[r]}
                          </label>
                        ))}
                      </fieldset>
                    ) : (
                      <>
                        <ol>
                          {interpretation.beliefs.map((b) => (
                            <li key={b.id}>{b.statement}</li>
                          ))}
                        </ol>
                        {rule === 'unknown' && (
                          <p>
                            I couldn’t identify a complete rule. You can edit, choose a rule, or test
                            what I heard.
                          </p>
                        )}
                      </>
                    )}
                    <button
                      className="link"
                      disabled={busy}
                      onClick={() => {
                        if (override) setRule(interpretation.rule)
                        else setAssisted(true)
                        setOverride(!override)
                      }}
                    >
                      {override ? 'Use original interpretation' : 'Choose another interpretation'}
                    </button>
                    <button
                      disabled={busy}
                      className="btn primary"
                      onClick={() => (stage === 'repair' ? test(prediction) : go('predict'))}
                    >
                      {busy
                        ? 'Testing…'
                        : stage === 'repair'
                          ? 'Replay both cases'
                          : 'Yes, test my rule'}
                    </button>
                  </>
                )}
              </div>
            </div>
          </>
        )}
        {stage === 'predict' && (
          <>
            <h1>{validSize ? lesson.prediction(classBSize) : 'How big is Class B?'}</h1>
            <p className="sub">{lesson.familiar}</p>
            <div className="panel predict">
              <div className="case-view">
                {topic === 'average' ? (
                  <div className="challenge-case">
                    <table>
                      <thead>
                        <tr>
                          <th>Class</th>
                          <th>Students</th>
                          <th>Average score</th>
                        </tr>
                      </thead>
                      <tbody>
                        <tr>
                          <td>A</td>
                          <td>10</td>
                          <td>80</td>
                        </tr>
                        <tr>
                          <td>B</td>
                          <td>
                            {!equalSizes && '10 → '}
                            <mark>{validSize ? classBSize : '—'}</mark>
                          </td>
                          <td>60</td>
                        </tr>
                      </tbody>
                    </table>
                    <fieldset className="challenge" disabled={busy} aria-label="Challenge Filo">
                      <strong>
                        <SlidersHorizontal size={17} /> Challenge Filo
                      </strong>
                      <label>
                        Class B size
                        <input
                          type="number"
                          inputMode="numeric"
                          min={1}
                          max={200}
                          step={1}
                          required
                          value={sizeText}
                          aria-invalid={!validSize}
                          aria-describedby={validSize ? undefined : 'size-error'}
                          onChange={(e) => setSizeText(e.target.value)}
                        />
                      </label>
                      <div className="size-presets">
                        {[10, 30, 90, 190].map((size) => (
                          <button
                            key={size}
                            type="button"
                            aria-pressed={validSize && classBSize === size}
                            onClick={() => setSizeText(String(size))}
                          >
                            {size}
                          </button>
                        ))}
                      </div>
                      {!validSize && (
                        <small role="alert" id="size-error">
                          Enter a whole number from 1 to 200.
                        </small>
                      )}
                    </fieldset>
                  </div>
                ) : (
                  <table>
                    <thead>
                      <tr>
                        <th>Left list</th>
                        <th>Right list</th>
                      </tr>
                    </thead>
                    <tbody>
                      <tr>
                        <td>[1, 4]</td>
                        <td>[2, 3]</td>
                      </tr>
                    </tbody>
                  </table>
                )}
                <Filo pose="sealed" className="medium-filo" />
              </div>
              <h2 aria-live="polite">
                {busy && local
                  ? localExamWait
                  : busy && mode === 'live_adaption'
                    ? 'Filo is testing your rule…'
                    : equalSizes
                      ? 'What is the overall average?'
                      : lesson.predictQuestion}
              </h2>
              <div className="option-row">
                {lesson.options.map((option, i) => (
                  <button
                    key={option}
                    disabled={busy || !validSize}
                    className="btn"
                    onClick={() => test(i)}
                  >
                    {option}
                  </button>
                ))}
              </div>
              <button
                className="link back"
                disabled={busy}
                onClick={() => {
                  if (!last) return go('teach')
                  setText(last.text)
                  setSizeText(String(last.classBSize))
                  go('inspect')
                }}
              >
                <ArrowLeft size={16} />
                {last ? 'Back to results' : 'Back to your rule'}
              </button>
            </div>
          </>
        )}
        {stage === 'inspect' && exam && (
          <Inspect
            {...{ exam, topic, prediction, text, edit, turn, refTitle, excerpt, showSource, gap }}
            classBSize={classBSize}
            tryAnotherSize={tryAnotherSize}
          />
        )}
        {stage === 'replay' && exam && (
          <>
            <h1>What changed for Filo?</h1>
            <p className="sub">
              {customSize && <b>{classBLabel(classBSize)} · </b>}
              {exam.feedback}
            </p>
            <div className="panel split replay">
              <div className="paper">
                <h4>Before</h4>
                <p className="old">{history.at(-2)!.text}</p>
                <h4>Your new rule</h4>
                <p>{text}</p>
                {exam.rule !== 'unknown' && <small>Confirmed · {ruleLabel[exam.rule]}</small>}
              </div>
              <div>
                <div className="row">
                  <Filo pose={passed ? 'happy' : 'confused'} className="medium-filo" />
                  <b className="speech">
                    {passed
                      ? lesson.success(classBSize)
                      : equalSizes && exam.diagnosis === 'verified'
                        ? 'Can we try different class sizes?'
                        : exam.diagnosis === 'stuck'
                          ? 'I still need a rule.'
                          : 'Can we look at that step?'}
                  </b>
                </div>
                <div className="compare">
                  <span>
                    Before<b>{history.at(-2)!.exam.cases[1].answer ?? 'Stuck'}</b>
                  </span>
                  <span>
                    After
                    <b className={exam.cases[1].passed ? 'good' : 'bad'}>
                      {exam.cases[1].answer ?? 'Stuck'}
                    </b>
                  </span>
                </div>
                <button className="link" onClick={() => go('inspect')}>
                  Inspect this attempt
                </button>
              </div>
            </div>
            <div className="row between below">
              <button className="link" onClick={edit}>
                Edit again
              </button>
              <button className="btn primary" onClick={turn}>
                Try it yourself
              </button>
            </div>
          </>
        )}
        {gap && ['inspect', 'replay'].includes(stage) && (
          <div className="notice source-gap">
            <h3>
              <AlertTriangle size={20} />
              {evidence?.evidence === 'conflicting' ? 'Conflicting evidence' : 'Insufficient evidence'}
            </h3>
            <p>
              {evidence?.evidence === 'conflicting'
                ? 'The notes may disagree with this calculation. Check your original passage.'
                : lesson.gap}{' '}
              Results apply to the separate practice example. No lecture grade was assigned.
            </p>
            <div className="actions">
              <button className="btn" onClick={() => setPopup('pages')}>
                Add pages
              </button>
              <button className="btn" onClick={showCoach}>
                Explain beyond my lecture
              </button>
              <button className="link" onClick={turn}>
                Keep practicing
              </button>
            </div>
          </div>
        )}
        {stage === 'transfer' && <Transfer topic={topic} initial={freshKey} finish={seeReport} />}
        {stage === 'summary' && exam && result && (
          <>
            <div className="row between">
              <div>
                <h1>
                  {passed
                    ? history.length > 1
                      ? 'You taught Filo a better rule.'
                      : 'Your rule worked in both cases.'
                    : 'Your learning summary'}
                </h1>
                <p className="sub">
                  {lesson.title}
                  {customSize && ' · ' + classBLabel(classBSize)}
                  {gap ? ' · Separate practice results' : ''}
                </p>
              </div>
              <Filo pose={passed ? 'happy' : 'read'} className="small-filo" />
            </div>
            <div className="panel split summary">
              <div className="summary-lines">
                <div>
                  <strong>Your explanation</strong>
                  <span>{quality}</span>
                </div>
                <div>
                  <strong>Filo’s results</strong>
                  <b>
                    {history.length > 1 && score(history[0].exam) + '/2 → '}
                    {score(exam)}/2
                  </b>
                </div>
                <div>
                  <strong>Your new problem</strong>
                  <b className={result === 'Independent' ? 'good' : ''}>
                    {result === 'Independent'
                      ? 'Passed independently'
                      : result === 'Assisted'
                        ? 'Passed with help'
                        : 'Needs practice'}
                  </b>
                </div>
                <small>
                  {assisted ? 'Teaching included an example or help. ' : ''}
                  {earlierHelp ? 'A hint was used in transfer practice. ' : ''}
                  {gap ? 'Lecture evidence unresolved.' : ''}
                </small>
              </div>
              <div>
                <h2>Concept map</h2>
                <MapView exam={exam} passed={result === 'Independent'} />
                <div className="legend">
                  <span>
                    <i className="node-dot green" /> Filo used this rule
                  </span>
                  <span>
                    <Check size={17} /> You applied it independently
                  </span>
                </div>
              </div>
            </div>
            {result !== 'Independent' && (
              <button
                className="link below"
                onClick={() => {
                  dirty(true)
                  turn()
                }}
              >
                Try a fresh problem
              </button>
            )}
            <Save
              save={save}
              progress={progress}
              record={{
                id,
                title: lesson.title,
                date: Date.now(),
                original: history[0].text,
                revision: last.text,
                topic,
                before: score(history[0].exam),
                after: score(exam),
                assisted: assisted || earlierHelp,
                quality:
                  quality +
                  (customSize ? ' · ' + classBLabel(classBSize) : '') +
                  (gap ? ' · Practice only' : ''),
                result,
                verified: passed,
              }}
            />
          </>
        )}
        {error && (
          <p className="notice" role="alert">
            {error}
          </p>
        )}
      </section>
      {popup === 'source' && (
        <Dialog title={refTitle} close={() => setPopup(null)}>
          <p className="excerpt paper">{excerpt}</p>
          {evidence && (
            <button className="link" onClick={() => setPopup('pages')}>
              Review selected pages
            </button>
          )}
        </Dialog>
      )}
      {popup === 'coach' && (
        <Dialog title="Learning Coach" side close={() => setPopup(null)}>
          <strong className="beyond">Beyond Your Lecture</strong>
          {topic === 'average' ? (
            <Notebook className="notebooks" size={72} strokeWidth={1.25} />
          ) : (
            <LessonArt kind="merge" className="transfer-art" />
          )}
          <h3>A different example</h3>
          <p>{lesson.coaching}</p>
          <p className="muted">
            Prepared example outside your lecture. Filo cannot see this explanation.
          </p>
          <button
            className="btn primary"
            onClick={() => {
              setPopup(null)
              edit()
            }}
          >
            Teach it in my words
          </button>
        </Dialog>
      )}
      {popup === 'restart' && newMaterial && (
        <Dialog title="Start a new comparison?" close={() => setPopup(null)}>
          <p>Changing the pages resets this comparison. Your explanation stays in the editor.</p>
          <button
            className="btn primary"
            onClick={() => {
              setEvidence(newMaterial)
              setPopup(null)
              setHistory([])
              setSizeText('30')
              setPrediction(-1)
              setResult(undefined)
              setAssisted(true)
              setInterpretation(undefined)
              go('teach')
            }}
          >
            Use selected pages
          </button>
        </Dialog>
      )}
    </>
  )
}

function Transfer({
  topic,
  initial,
  finish,
}: {
  topic: Topic
  initial: number
  finish: (r: Result, next: number, usedHelp: boolean) => void
}) {
  const [index, setIndex] = useState(initial)
  const [answer, setAnswer] = useState('')
  const [why, setWhy] = useState(-1)
  const [help, setHelp] = useState(false)
  const [usedHelp, setUsedHelp] = useState(false)
  const [checked, setChecked] = useState(false)
  const task = transfer(topic, index)
  const correct = Number(answer) === Number(task.value) && why === task.correct
  function retry() {
    setIndex((i) => i + 1)
    setHelp(false)
    setAnswer('')
    setWhy(-1)
    setChecked(false)
  }
  return (
    <>
      <h1>Your turn</h1>
      <p className="sub">Try a new situation on your own.</p>
      <form
        className="panel transfer"
        onSubmit={(e) => {
          e.preventDefault()
          if (answer.trim() && why >= 0) setChecked(true)
        }}
      >
        <div className="row between">
          <h2>{task.prompt}</h2>
          <LessonArt
            kind={topic === 'merge' ? 'merge' : index === 0 ? 'orders' : 'average'}
            className="transfer-art"
          />
        </div>
        <label className="row">
          <input
            type="number"
            aria-label="Your answer"
            value={answer}
            step="any"
            onChange={(e) => setAnswer(e.target.value)}
            required
            disabled={checked}
          />{' '}
          {task.unit}
        </label>
        <fieldset className="choices" disabled={checked}>
          <legend>{task.reason}</legend>
          {task.answers.map((a, i) => (
            <label key={a}>
              <input
                required
                name="method"
                type="radio"
                onChange={() => setWhy(i)}
                checked={why === i}
              />
              {a}
            </label>
          ))}
        </fieldset>
        {help && <p className="notice">Assisted · {task.hint}</p>}
        {!checked ? (
          <div className="row between">
            <button
              type="button"
              className="link"
              disabled={help}
              onClick={() => {
                setHelp(true)
                setUsedHelp(true)
              }}
            >
              <Lightbulb size={17} /> Get a hint
            </button>
            <button className="btn primary" disabled={!answer.trim() || why < 0}>
              Check my answer
            </button>
          </div>
        ) : (
          <>
            <p className={'notice ' + (correct ? 'correct' : '')} role="status">
              {correct
                ? 'That’s right. '
                : Number(answer) === Number(task.value)
                  ? 'Your number is right. Review the method. '
                  : 'Review the calculation. '}
              {task.explain}
              {topic === 'merge' ? ' The next value is ' : ' = '}
              {task.value}
              {task.unit ? ' ' + task.unit : ''}.
            </p>
            <div className="row between">
              {(!correct || help) && (
                <button type="button" className="link" onClick={retry}>
                  <RotateCcw size={16} />
                  Try a new question
                </button>
              )}
              <button
                type="button"
                className="btn primary"
                onClick={() =>
                  finish(!correct ? 'Retry' : help ? 'Assisted' : 'Independent', index + 1, usedHelp)
                }
              >
                See my summary
              </button>
            </div>
          </>
        )}
      </form>
    </>
  )
}
