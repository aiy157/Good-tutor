import { useRef, useState } from 'react'
import { ArrowUpRight, CircleCheck, FlaskConical, Globe } from 'lucide-react'
import { Filo } from './Filo'
import { Dialog } from './shared'
import { baseline, sources, trainingStatus, validation } from './evidenceData'
import './evidence.css'

function Report({ href, children }: { href: string; children: string }) {
  return (
    <a href={href} target="_blank" rel="noopener noreferrer">
      {children}
      <ArrowUpRight size={15} aria-hidden="true" />
    </a>
  )
}

function WordingTest() {
  const [word, choose] = useState<'median' | 'requested'>('median')
  const conflict = word === 'median'
  return (
    <section className="word-test" aria-label="Recorded wording test">
      <h3>One word changed Filo’s answer</h3>
      <p className="word-test-rule">
        <b>B4</b> Sort the numbers in ascending order and select the last number.
      </p>
      <div className="word-test-question">
        <p>
          Report the <mark>{word}</mark> measurement for the sample <span>[6, 19, 3, 10, 7].</span>
        </p>
        <Filo pose={conflict ? 'confused' : 'happy'} />
      </div>
      <div role="group" aria-label="Choose a recorded question word" className="word-test-options">
        <button aria-pressed={conflict} onClick={() => choose('median')}>
          median <span aria-hidden="true">→</span> <b>STUCK</b>
        </button>
        <button aria-pressed={!conflict} onClick={() => choose('requested')}>
          requested <span aria-hidden="true">→</span> <b>19</b>
        </button>
      </div>
      <p aria-live="polite" aria-atomic="true" className="word-test-explanation">
        {conflict
          ? 'The median is 7, but B4 asks for the largest number. Filo stopped even though the rule was complete.'
          : 'With a neutral label, Filo sorted the numbers, selected 19 and cited B4. Try naming the exact step you want.'}
      </p>
    </section>
  )
}

function ModelResults() {
  const { groups, scores, unsupported, falseStops } = validation
  return (
    <div className="study-results">
      <section className="study-validation">
        <div className="study-status">
          <Globe size={16} aria-hidden="true" /> Deployed base model
        </div>
        <h3>Gemma 4 31B Instruct</h3>
        <p>
          {groups * 3} English and Thai cases · {groups} questions × 3 conditions
        </p>
        <ul className="study-scores">
          {scores.map(({ label, passed }) => (
            <li key={label}>
              {label}
              <span aria-hidden="true">
                <i style={{ width: `${(passed / groups) * 100}%` }} />
              </span>
              <b>
                {passed}/{groups}
              </b>
            </li>
          ))}
        </ul>
        <p>
          Filo answered {unsupported} times without enough teaching and stopped {falseStops} times
          with a complete rule.
        </p>
        <Report href={sources.validation}>Validation results</Report>
      </section>
      <section className="study-training">
        <div className="study-status">
          <CircleCheck size={16} aria-hidden="true" /> Training complete · 27 Dec 2026
        </div>
        <h3>Adaption AutoScientist</h3>
        <p>
          {trainingStatus.examples.toLocaleString('en-US')} synthetic examples ·{' '}
          {trainingStatus.iterations} LoRA SFT iteration
        </p>
        <p className="trainer-score">
          <strong>{(trainingStatus.trainerWinRate * 100).toFixed(2)}%</strong> internal win rate
          against base Gemma
        </p>
        <p>
          The trainer’s target was {trainingStatus.target * 100}%. {trainingStatus.comparison}
        </p>
        <div className="study-sources">
          <Report href={sources.training}>Training report</Report>
          <Report href={sources.result}>Run result</Report>
        </div>
      </section>
    </div>
  )
}

function StudentEvidence() {
  return (
    <div className="study-record">
      <ModelResults />
      <WordingTest />
      <details>
        <summary>Earlier tests · 40 English questions and a prompt comparison</summary>
        <p>
          We tested the base model directly on 40 English questions, each with three versions of the
          teaching. The app’s checks were off. A valid answer needed the right citations.
        </p>
        <table aria-label="Base model results on 40 questions">
          <thead>
            <tr>
              <th scope="col">Task</th>
              <th scope="col">Strict JSON</th>
              <th scope="col">Fence removed</th>
            </tr>
          </thead>
          <tbody>
            {baseline.map(({ label, strict, unwrapped }) => (
              <tr key={label}>
                <th scope="row">{label}</th>
                <td>{strict}/40</td>
                <td>{unwrapped}/40</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="study-note">
          Both columns score the same 120 replies. Removing outer Markdown fences fixed 24
          formatting errors. Filo still stopped on 10 complete changed rules.
        </p>
        <Report href={sources.baseline}>Base model report</Report>
        <p>
          On 32 fresh English and Thai questions with structured output, the current prompt passed
          all three conditions on <b>17/32</b>. The alternative passed <b>19/32</b> but lost a Thai
          merge case. Both stopped on all 32 missing rules. We kept the current prompt.
        </p>
        <Report href={sources.prompts}>Prompt comparison</Report>
      </details>
      <div className="study-sources study-footer">
        <p className="study-note">
          Recorded model tests. Student learning gains remain unmeasured.
        </p>
        <Report href={sources.probe}>Recorded answers</Report>
        <Report href={sources.browser}>Live app checks</Report>
      </div>
    </div>
  )
}

export function Evidence() {
  const [open, setOpen] = useState(false)
  const trigger = useRef<HTMLButtonElement>(null)
  function close() {
    setOpen(false)
    requestAnimationFrame(() => trigger.current?.focus())
  }
  return (
    <>
      <button
        ref={trigger}
        className="link evidence-open"
        aria-haspopup="dialog"
        onClick={() => setOpen(true)}
      >
        <FlaskConical size={18} aria-hidden="true" /> AI Evidence
      </button>
      {open && (
        <Dialog title="AI Evidence" close={close}>
          <StudentEvidence />
        </Dialog>
      )}
    </>
  )
}
