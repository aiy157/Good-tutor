import { useEffect, useState } from 'react'
import {
  ArrowLeft,
  BookOpen,
  ChartNoAxesColumn,
  Check,
  ChevronRight,
  Clock3,
  NotebookPen,
  Play,
  Trash2,
  Upload,
} from 'lucide-react'
import { Filo, LessonArt } from './Filo'
import { Evidence } from './Evidence'
import { Notes, type Material } from './Notes'
import {
  lessons,
  modeLabels,
  practiceAvailableEvent,
  publicDemo,
  readProgress,
  storageKey,
  type Topic,
  type RecordItem,
  type Mode,
} from './lesson'
import { Session, Recall } from './Session'
import { Dialog } from './shared'

type Screen = 'library' | 'import' | 'lesson' | 'progress'
type Start = { topic: Topic; demo?: boolean; material?: Material; text?: string }

function Library({
  start,
  upload,
  mode,
}: {
  start: (s: Start) => void
  upload: () => void
  mode: Mode | null
}) {
  return (
    <>
      <section className="hero">
        <div className="hero-text">
          <h1>What will you teach me?</h1>
          <p>Explain one idea. See where it breaks.</p>
          <div className="actions">
            <button className="btn primary" onClick={() => start({ topic: 'average', demo: true })}>
              <Play size={17} fill="currentColor" />{' '}
              {mode === 'local_ollama' ? 'Try the Qwen3 demo' : 'Try a 60-second demo'}
            </button>
            <button className="btn" onClick={upload}>
              <Upload size={19} />
              Upload notes
            </button>
          </div>
        </div>
        <div className="hero-fig">
          <Filo pose="welcome" />
          <span className="speech">Hi, I’m Filo!</span>
        </div>
      </section>
      <section className="lesson-list">
        <div className="evidence-heading">
          <h2>Choose a lesson</h2>
          <Evidence />
        </div>
        {(Object.keys(lessons) as Topic[]).map((t) => (
          <button key={t} className="lesson" onClick={() => start({ topic: t })}>
            <LessonArt kind={t} className="lesson-art" />
            <span>
              <strong>{lessons[t].title}</strong>
              <small>{lessons[t].subject}</small>
            </span>
            <span className="duration">
              <Clock3 size={16} />
              {lessons[t].minutes} min
            </span>
            <ChevronRight className="arrow" />
          </button>
        ))}
      </section>
    </>
  )
}

function Progress({
  items,
  start,
  remove,
  home,
}: {
  items: RecordItem[]
  start: (s: Start) => void
  remove: (id: string) => void
  home: () => void
}) {
  const [pick, setPick] = useState(items[0]?.id)
  const [deleting, setDeleting] = useState(false)
  const selected = items.find((x) => x.id === pick) || items[0]
  return (
    <>
      <div className="row between progress-intro">
        <div>
          <h1>My progress</h1>
          <p className="sub">Saved lessons on this device</p>
        </div>
        <div className="row">
          <Filo pose="read" className="small-filo" />
          {selected && <span className="speech">I kept your notes.</span>}
        </div>
      </div>
      {!selected ? (
        <div className="panel empty">
          <NotebookPen size={35} />
          <h2>Your notebook is empty</h2>
          <p>Save a lesson after practice to see how your explanation changed.</p>
          <button className="btn primary" onClick={home}>
            Choose a lesson
          </button>
        </div>
      ) : (
        <div className="panel history">
          <div className="record">
            <b>Lesson</b>
            <b>Filo</b>
            <b>You</b>
          </div>
          {items.map((item) => (
            <button
              key={item.id}
              className={'record ' + (item.id === selected.id ? 'active' : '')}
              onClick={() => setPick(item.id)}
              aria-pressed={item.id === selected.id}
            >
              <span>
                <strong>{item.title}</strong>
                <small>
                  {new Date(item.date).toLocaleString('en', { dateStyle: 'medium', timeStyle: 'short' })}
                </small>
              </span>
              <span>{item.topic === 'recall' ? '—' : item.before + '/2 → ' + item.after + '/2'}</span>
              <span className="row">
                {item.result === 'Independent' && <Check size={18} />}
                {item.result}
              </span>
              <ChevronRight size={18} />
            </button>
          ))}
          <div className="saved-details">
            <div className="row between">
              <h3>{selected.title}</h3>
              <button className="link muted" onClick={() => setDeleting(true)}>
                <Trash2 size={16} />
                Remove
              </button>
            </div>
            <p className="muted">
              {selected.quality}
              {selected.assisted ? ' · Used help in practice' : ''}
            </p>
            {selected.original !== selected.revision && (
              <>
                <h4>First explanation</h4>
                <p className="quote">{selected.original}</p>
              </>
            )}
            <h4>{selected.original !== selected.revision ? 'Your revision' : 'Your explanation'}</h4>
            <p className="quote paper">{selected.revision}</p>
            {selected.topic !== 'recall' && (
              <button
                className="btn primary"
                onClick={() => start({ topic: selected.topic as Topic, text: selected.revision })}
              >
                Practice with this rule
              </button>
            )}
          </div>
        </div>
      )}
      {deleting && (
        <Dialog title="Remove saved lesson?" close={() => setDeleting(false)}>
          <p>The saved explanations and results for this attempt will be deleted from this device.</p>
          <div className="actions">
            <button className="btn" onClick={() => setDeleting(false)}>
              Cancel
            </button>
            <button
              className="btn primary"
              onClick={() => {
                remove(selected.id)
                setDeleting(false)
              }}
            >
              Remove lesson
            </button>
          </div>
        </Dialog>
      )}
    </>
  )
}

export default function App() {
  const [screen, setScreen] = useState<Screen>('library')
  const [session, setSession] = useState<Start>({ topic: 'average' })
  const [items, setItems] = useState(readProgress)
  const [error, setError] = useState('')
  const [destination, setDestination] = useState<Screen | null>(null)
  const [dirty, setDirty] = useState(false)
  const [info, setInfo] = useState(false)
  const [mode, setMode] = useState<Mode | null>(null)
  const [liveLimited, setLiveLimited] = useState(false)
  const practice = new URLSearchParams(window.location.search).getAll('practice').includes('1')
  const offerPractice =
    publicDemo && !practice && (mode === 'unavailable' || (mode === 'live_adaption' && liveLimited))
  useEffect(() => {
    const offer = () => setLiveLimited(true)
    window.addEventListener(practiceAvailableEvent, offer)
    return () => window.removeEventListener(practiceAvailableEvent, offer)
  }, [])
  useEffect(() => {
    const control = new AbortController()
    const timer = setTimeout(() => control.abort('timeout'), 10000)
    const healthPath = practice ? '/api/health?practice=1' : '/api/health'
    fetch(healthPath, { signal: control.signal, cache: 'no-store' })
      .then((r) => {
        if (!r.ok) throw new Error('Lesson mode unavailable')
        return r.json()
      })
      .then(({ status, mode, model }) => {
        if (control.signal.aborted) return
        const recognized =
          mode === 'mock' ||
          mode === 'live_adaption' ||
          (mode === 'local_ollama' && model === 'qwen3:8b')
        // Never submit teaching to a model from an explicit practice tab.
        setMode(status === 'ok' && recognized && (!practice || mode === 'mock') ? mode : 'unavailable')
      })
      .catch(() => {
        if (!control.signal.aborted || control.signal.reason === 'timeout') setMode('unavailable')
      })
      .finally(() => clearTimeout(timer))
    return () => control.abort()
  }, [practice])
  useEffect(() => {
    window.scrollTo(0, 0)
    setError('')
  }, [screen])
  useEffect(() => {
    const guard = (event: BeforeUnloadEvent) => {
      event.preventDefault()
      event.returnValue = true
    }
    if (dirty) window.addEventListener('beforeunload', guard)
    return () => window.removeEventListener('beforeunload', guard)
  }, [dirty])
  function go(s: Screen) {
    if (dirty && screen === 'lesson') {
      setDestination(s)
      return
    }
    setScreen(s)
    if (s !== 'lesson') setSession({ topic: 'average' })
  }
  const begin = (s: Start) => {
    setDirty(false)
    setSession(s)
    setScreen('lesson')
  }
  const upload = () => {
    setScreen('import')
  }
  function persist(list: RecordItem[]) {
    try {
      localStorage.setItem(storageKey, JSON.stringify(list))
      setItems(list)
      setError('')
      setDirty(false)
      return true
    } catch {
      setError('Saving on this device failed. Check your browser storage settings.')
      return false
    }
  }
  const save = (record: RecordItem) => persist([record, ...items.filter((i) => i.id !== record.id)])
  const progress = () => go('progress')
  return (
    <>
      <header className="site-header">
        <div className="wrap row between">
          <button className="brand" onClick={() => go('library')}>
            <img width="30" height="34" src="/page.svg" alt="" />
            BlankSlate
          </button>
          <nav aria-label="Main">
            <button
              aria-current={screen === 'library' || screen === 'import' ? 'page' : undefined}
              onClick={() => go('library')}
            >
              <BookOpen size={18} />
              Library
            </button>
            <button aria-current={screen === 'progress' ? 'page' : undefined} onClick={progress}>
              <ChartNoAxesColumn size={19} />
              My progress
            </button>
          </nav>
        </div>
      </header>
      {error && (
        <div role="alert" className="wrap notice">
          {error}
        </div>
      )}
      <main className="wrap">
        {screen === 'library' && <Library start={begin} upload={upload} mode={mode} />}
        {screen === 'progress' && (
          <Progress
            items={items}
            start={begin}
            home={() => go('library')}
            remove={(id) => persist(items.filter((i) => i.id !== id))}
          />
        )}
        {screen === 'import' && (
          <Notes
            initial={session.material}
            onBack={() => (session.material ? setScreen('lesson') : go('library'))}
            onStart={(material) =>
              begin({ topic: material.topic === 'merge' ? 'merge' : 'average', material })
            }
          />
        )}
        {screen === 'lesson' && mode && session.material?.topic === 'recall' && (
          <Recall
            mode={mode}
            material={session.material}
            save={save}
            progress={progress}
            dirty={setDirty}
          />
        )}
        {screen === 'lesson' && mode && session.material?.topic !== 'recall' && (
          <Session mode={mode} {...session} dirty={setDirty} save={save} progress={progress} />
        )}
      </main>
      <footer className="wrap row between" style={{ flexWrap: 'wrap' }}>
        {screen !== 'library' ? (
          <button className="link muted" onClick={() => go('library')}>
            <ArrowLeft size={15} />
            Library
          </button>
        ) : (
          <span>BlankSlate</span>
        )}
        {offerPractice && (
          <a className="link" href="/?practice=1" target="_blank" rel="noopener noreferrer">
            Practice (Mock, new tab)
          </a>
        )}
        <button className="link muted" onClick={() => setInfo(true)}>
          {mode ? modeLabels[mode] : 'Connecting'} · How this demo works
        </button>
      </footer>
      {info && (
        <Dialog title="How this demo works" close={() => setInfo(false)}>
          <p>
            {mode === 'live_adaption'
              ? 'Adaption analyzes your teaching and reviews the results. A language model plays Filo. Compare in Free recall sends only your explanation and selected text to Adaption.'
              : mode === 'local_ollama'
                ? 'Qwen3 8B runs locally with Ollama. It reads your teaching, plays Filo and reviews the results in separate requests. In Free recall, Compare checks your explanation against selected text on this computer.'
                : mode === 'mock'
                  ? 'Filo uses a rule-based simulator. Free recall is a self-review. No language model is connected.'
                  : 'Could not confirm the lesson mode. Reload to reconnect.'}
          </p>
          <p>
            Files are read in this browser. Your teaching goes to the lesson server. Filo sees only the
            question and confirmed rules. Lecture files, hints and your prediction stay outside the
            attempt.
          </p>
          <p>
            Other topics support ungraded recall. Saved explanations and results stay on this device
            until removed.
          </p>
        </Dialog>
      )}
      {destination && (
        <Dialog title="Leave this lesson?" close={() => setDestination(null)}>
          <p>Your unsaved work will be lost. Saved lessons will stay on this device.</p>
          <div className="actions">
            <button className="btn" onClick={() => setDestination(null)}>
              Keep learning
            </button>
            <button
              className="btn primary"
              onClick={() => {
                setDirty(false)
                setSession({ topic: 'average' })
                setScreen(destination)
                setDestination(null)
              }}
            >
              Leave lesson
            </button>
          </div>
        </Dialog>
      )}
    </>
  )
}
