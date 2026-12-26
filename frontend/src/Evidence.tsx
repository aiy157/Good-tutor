import { useRef, useState } from 'react'
import { ArrowUpRight, FlaskConical } from 'lucide-react'
import { Filo } from './Filo'
import { Dialog } from './shared'
import { baseline, sources, trainingStatus } from './evidenceData'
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

function StudentEvidence() {
  return (
    <div className="study-record">
      <p className="study-intro">
        Recorded tests of Gemma 4 31B on Adaption. Switching examples uses no credits.
      </p>
      <WordingTest />
      <section>
        <h3>How often did Filo follow the lesson?</h3>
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
      </section>
      <details>
        <summary>Did changing the prompt help?</summary>
        <p>
          On 32 fresh English and Thai questions with structured output, the current prompt passed
          all three conditions on <b>17/32</b>. The alternative passed <b>19/32</b> but lost a Thai
          merge case. Both stopped on all 32 missing rules. We kept the current prompt.
        </p>
        <Report href={sources.prompts}>Prompt comparison</Report>
      </details>
      <section className="study-training">
        <h3>AutoScientist</h3>
        <p>{trainingStatus.description}</p>
        {trainingStatus.report && <Report href={trainingStatus.report}>Training report</Report>}
      </section>
      <p className="study-note">
        These tests measure model behavior. Student learning gains remain unmeasured.
      </p>
      <div className="study-sources">
        <Report href={sources.probe}>Recorded answers</Report>
        <Report href={sources.baseline}>Base model report</Report>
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
