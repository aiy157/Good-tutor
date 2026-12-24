/// <reference types="vite/client" />
import { useRef, useState } from 'react'
import {
  ArrowLeft,
  BookOpen,
  ChevronLeft,
  ChevronRight,
  FileText,
  Info,
  TriangleAlert,
  Upload,
} from 'lucide-react'
import workerUrl from 'pdfjs-dist/build/pdf.worker.min.mjs?url'
import './notes.css'

type Page = { number: number; text: string; warning?: string }
export type Material = {
  title: string
  topic: 'average' | 'merge' | 'recall'
  file: string
  location: string
  excerpt: string
  evidence: 'supported' | 'insufficient' | 'conflicting'
  pages: Page[]
  selected?: number[]
}
type Topic = Material['topic']
const topics: Record<Topic, string> = {
  average: 'Weighted average',
  merge: 'Merge sort',
  recall: 'Free recall',
}
const maxPages = 100
const maxText = 250_000
const tooLong = 'Try a smaller selection of up to 100 pages and 250,000 characters.'

async function pdfPages(data: Uint8Array) {
  const pdf = await import('pdfjs-dist')
  pdf.GlobalWorkerOptions.workerSrc = workerUrl
  const task = pdf.getDocument({ data, isEvalSupported: false })
  try {
    const doc = await task.promise
    if (doc.numPages > maxPages) throw new Error(tooLong)
    const pages: Page[] = []
    let length = 0
    for (let number = 1; number <= doc.numPages; number++) {
      const page = await doc.getPage(number)
      const content = await page.getTextContent()
      const text = content.items
        .map((item) => ('str' in item ? item.str + (item.hasEOL ? '\n' : ' ') : ''))
        .join('')
        .trim()
      pages.push({ number, text })
      page.cleanup()
      length += text.length
      if (length > maxText) throw new Error(tooLong)
    }
    return pages
  } finally {
    await task.destroy()
  }
}

async function slidePages(data: Uint8Array) {
  const { unzipSync, strFromU8 } = await import('fflate')
  const manifest = 'ppt/presentation.xml'
  const relations = 'ppt/_rels/presentation.xml.rels'
  let bytes = 0
  const slides: string[] = []
  const files = unzipSync(data, {
    filter({ name, originalSize }) {
      if (/^ppt\/slides\/slide\d+\.xml$/.test(name)) slides.push(name)
      else if (name !== manifest && name !== relations) return false
      bytes += originalSize
      if (slides.length > maxPages || bytes > 12 * 1024 * 1024) throw new Error(tooLong)
      return true
    },
  })
  const parser = new DOMParser()
  function read(name: string) {
    const xml = strFromU8(files[name])
    if (/<!DOCTYPE/i.test(xml)) throw new Error('Unsupported slide structure.')
    const doc = parser.parseFromString(xml, 'application/xml')
    if (doc.querySelector('parsererror')) throw new Error('Invalid slide.')
    return doc
  }
  // Slide numbers in filenames need not match the presentation order.
  let order = slides.sort((a, b) => a.localeCompare(b, 'en', { numeric: true }))
  if (files[manifest] && files[relations]) {
    const targets = new Map(
      Array.from(
        read(relations).getElementsByTagNameNS('*', 'Relationship'),
        (rel) =>
          [
            rel.getAttribute('Id'),
            rel.getAttribute('Target')?.replace(/^\/?(?:ppt\/)?/, 'ppt/'),
          ] as const,
      ),
    )
    const listed = Array.from(read(manifest).getElementsByTagNameNS('*', 'sldId'), (id) =>
      targets.get(id.getAttribute('r:id')),
    )
    if (listed.length > maxPages) throw new Error(tooLong)
    if (listed.length && listed.every((name) => name && slides.includes(name)))
      order = listed as string[]
  }
  return order.map((name, i) => {
    const doc = read(name)
    const number = i + 1
    if (/^(0|false)$/i.test(doc.documentElement.getAttribute('show') ?? '')) {
      return { number, text: '', warning: 'Hidden slide' }
    }
    const text = Array.from(doc.getElementsByTagNameNS('*', 'p'), (p) =>
      Array.from(p.getElementsByTagNameNS('*', 't'), (run) => run.textContent).join(''),
    )
      .join('\n')
      .trim()
    const warning =
      doc.getElementsByTagNameNS('*', 'tbl').length || doc.getElementsByTagNameNS('*', 'oMath').length
        ? 'Check the extracted table or formula.'
        : undefined
    return { number, text, warning }
  })
}

function cleanPages(pages: Page[]) {
  if (pages.length > maxPages || pages.reduce((sum, p) => sum + p.text.length, 0) > maxText)
    throw new Error(tooLong)
  return pages.map((page) => {
    const text = page.text.trim()
    let warning = page.warning
    if (!text) warning ??= 'No readable text. Scans need a transcription.'
    else if (/[\ufffd∑∫√]|\b\d+\s+\d+\s+\d+\b/u.test(text))
      warning ??= 'Check the extracted table or formula.'
    return { ...page, text, warning }
  })
}

function related(topic: Topic, text: string) {
  if (topic === 'average')
    return /\b(averages?|(?:arithmetic|group|weighted|class) means?|mean (?:of|score))\b|เฉลี่ย|ถ่วงน้ำหนัก/i.test(
      text,
    )
  if (topic === 'merge')
    return /merg(?:e|ing)\s*[- ]?(?:sort|two|list|array)|sorted (lists|arrays)|เมิร์จ|เรียงลำดับแบบผสาน|รวม(?:อาร์เรย์|ลิสต์)/i.test(
      text,
    )
  return true
}

// Only explicit statements of the supported operation can enable a reference check.
// Topic words and examples by themselves are insufficient.
function evidence(topic: Topic, pages: Page[]): Material['evidence'] {
  if (topic === 'recall') return 'insufficient'
  let supported = false
  for (const page of pages) {
    const text = page.text.toLowerCase().replace(/\s+/g, ' ')
    if (/\b(?:never|not|incorrect|wrong)\b|ห้าม|ไม่ควร/.test(text)) return 'insufficient'
    if (topic === 'average') {
      if (/always divide by (two|2)|divide by (two|2) regardless|หาร(?:ด้วย)? ?(?:สอง|2)เสมอ/.test(text))
        return 'conflicting'
      if (
        /weight(?:ed)? (?:each |the )?(?:group |class )?(?:mean|average)s? by (?:its |the )?(?:group |class )?size|ถ่วงน้ำหนัก(?:ตาม|ด้วย)จำนวน(?:คน|นักเรียน|สมาชิก)/.test(
          text,
        ) ||
        (/multipl(?:y|ied).{0,55}(?:its size|class size|group size|number of students)|คูณ.{0,35}จำนวน/.test(
          text,
        ) &&
          /divid(?:e|ed).{0,20}(?:total (?:number|size|count|students)|number of students)|หาร.{0,20}จำนวน.{0,15}ทั้งหมด/.test(
            text,
          ))
      )
        supported = true
    } else {
      if (
        /always concatenate|concatenate (?:the )?(?:two )?(?:lists|arrays) without comparing|ต่อกันเสมอ/.test(
          text,
        )
      )
        return 'conflicting'
      if (
        /compar(?:e|ing).{0,60}(?:first|front|head)|เปรียบเทียบ.{0,20}(?:หน้า|แรก)/.test(text) &&
        /(?:take|pick|choose|append|move).{0,22}(?:smaller|smallest|lesser)|(?:เลือก|หยิบ).{0,18}น้อย/.test(
          text,
        )
      )
        supported = true
    }
  }
  return supported && pages.every((p) => !p.warning) ? 'supported' : 'insufficient'
}

function pageLabel(unit: string, pages: Page[]) {
  if (!pages.length) return 'Select pages'
  const ranges: string[] = []
  for (let i = 0; i < pages.length; i++) {
    const first = pages[i].number
    while (pages[i + 1]?.number === pages[i].number + 1) i++
    ranges.push(first === pages[i].number ? String(first) : first + '–' + pages[i].number)
  }
  return unit + (pages.length === 1 ? ' ' : 's ') + ranges.join(', ')
}

type NotesProps = { onStart: (m: Material) => void; onBack: () => void; initial?: Material }
export function Notes({ onStart, onBack, initial }: NotesProps) {
  const upload = useRef<HTMLInputElement>(null)
  const [file, setFile] = useState(initial?.file ?? '')
  const [pages, setPages] = useState<Page[]>(initial?.pages ?? [])
  const [selected, setSelected] = useState<number[]>(
    initial?.selected ?? initial?.pages.map((p) => p.number) ?? [],
  )
  const [preview, setPreview] = useState(selected[0] ?? 1)
  const [topic, setTopic] = useState<Topic>(initial?.topic ?? 'recall')
  const [pasting, setPasting] = useState(false)
  const [draft, setDraft] = useState('')
  const [dragging, setDragging] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const unit = /\.pptx$/i.test(file) ? 'Slide' : /\.pdf$/i.test(file) ? 'Page' : 'Passage'
  const current = pages[preview - 1]
  const included = pages.filter((p) => p.text && selected.includes(p.number))
  const verdict = evidence(topic, included)
  const warningPage = pages.find((p) => p.warning)

  function choose(next: Topic, source: Page[] = pages) {
    const matches = source.filter((p) => p.text && related(next, p.text))
    const numbers = (matches.length ? matches : source.filter((p) => p.text).slice(0, 1)).map(
      (p) => p.number,
    )
    setTopic(next)
    setSelected(numbers)
    setPreview(numbers[0] ?? 1)
  }
  function load(name: string, source: Page[]) {
    const clean = cleanPages(source)
    if (!clean.some((p) => p.text)) {
      setError('No readable text found. Paste a transcription or choose a file with selectable text.')
      return
    }
    const next = (['average', 'merge'] as const).find((kind) => clean.some((p) => related(kind, p.text)))
    setError('')
    setFile(name)
    setPasting(false)
    setDraft('')
    setPages(clean)
    choose(next ?? 'recall', clean)
  }
  async function importFile(input?: File) {
    if (!input || busy) return
    if (!/\.(pdf|pptx|txt)$/i.test(input.name)) return setError('Choose a PDF, PPTX or TXT file.')
    if (input.size > 15 * 1024 * 1024) return setError('Choose a file smaller than 15 MB.')
    setBusy(true)
    setError('')
    try {
      const data = new Uint8Array(await input.arrayBuffer())
      if (/\.pdf$/i.test(input.name)) load(input.name, await pdfPages(data))
      else if (/\.pptx$/i.test(input.name)) load(input.name, await slidePages(data))
      else
        load(
          input.name,
          new TextDecoder()
            .decode(data)
            .split('\f')
            .map((text, i) => ({ number: i + 1, text })),
        )
    } catch (e) {
      setError(
        e instanceof Error && e.message === tooLong
          ? tooLong
          : 'Could not read this file. Check the format and password protection, or paste the text instead.',
      )
    } finally {
      setBusy(false)
    }
  }
  function start() {
    if (!included.length || busy) return
    onStart({
      title: topics[topic],
      topic,
      file,
      location: pageLabel(unit, included),
      excerpt: included
        .map((p) => (included.length === 1 ? p.text : unit + ' ' + p.number + '\n' + p.text))
        .join('\n\n'),
      pages,
      selected,
      evidence: verdict,
    })
  }

  return (
    <section className="notes" aria-busy={busy}>
      <button className="link nt-back" onClick={onBack}>
        <ArrowLeft size={17} /> {initial ? 'Back to lesson' : 'Library'}
      </button>
      <h1>{current && !pasting ? 'Choose a topic' : 'Bring your own notes'}</h1>
      <div className="nt-layout">
        <div className="nt-column">
          <div
            className={
              'nt-drop' + (dragging ? ' is-over' : '') + (current && !pasting ? ' is-small' : '')
            }
            onDragOver={(event) => {
              event.preventDefault()
              setDragging(true)
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={(event) => {
              event.preventDefault()
              setDragging(false)
              void importFile(event.dataTransfer.files[0])
            }}
          >
            <input
              ref={upload}
              hidden
              type="file"
              accept=".pdf,.pptx,.txt"
              onChange={(event) => {
                void importFile(event.target.files?.[0])
                event.target.value = ''
              }}
            />
            <button className="nt-upload" onClick={() => upload.current?.click()} disabled={busy}>
              <Upload size={current ? 24 : 34} strokeWidth={1.8} />
              {busy ? 'Reading your notes…' : current ? 'Replace file' : 'Upload PDF or PPTX'}
            </button>
            {current && !pasting ? (
              <button
                className="link"
                disabled={busy}
                onClick={() => {
                  setError('')
                  setPasting(true)
                }}
              >
                Paste text
              </button>
            ) : (
              <span>
                Drop a PDF, PPTX or TXT file here.
                <br />
                Up to 15 MB and 100 pages.
              </span>
            )}
          </div>
          {error && (
            <p className="nt-error" role="alert">
              {error}
            </p>
          )}
          {current && !pasting ? (
            <div className="nt-preview">
              <div className="nt-file">
                <FileText size={20} />
                <strong title={file}>{file}</strong>
              </div>
              <div className="nt-pages">
                <button
                  aria-label="Previous page"
                  disabled={preview <= 1}
                  onClick={() => setPreview(preview - 1)}
                >
                  <ChevronLeft />
                </button>
                <span>
                  {unit} {preview} of {pages.length}
                </span>
                <button
                  aria-label="Next page"
                  disabled={preview >= pages.length}
                  onClick={() => setPreview(preview + 1)}
                >
                  <ChevronRight />
                </button>
              </div>
              {current.warning && (
                <p className="nt-warning">
                  <TriangleAlert size={16} />
                  {current.warning}
                </p>
              )}
              <div key={preview} className="nt-paper" tabIndex={0} aria-label="Extracted text">
                {current.text || 'No text on this page.'}
              </div>
            </div>
          ) : (
            <p className="nt-info">
              <Info size={17} /> Files are read in your browser. Copy any formulas or text on scanned
              pages into the text box.
            </p>
          )}
        </div>
        {!current || pasting ? (
          <div className="nt-column nt-paste">
            <label htmlFor="nt-text">Paste text</label>
            <textarea
              id="nt-text"
              value={draft}
              placeholder="Paste your lecture notes or type a transcription…"
              onChange={(e) => setDraft(e.target.value)}
            />
            {draft.length > maxText && (
              <p role="alert" className="nt-error">
                {tooLong}
              </p>
            )}
            <div className="nt-actions">
              {current && (
                <button className="link" onClick={() => setPasting(false)}>
                  Cancel
                </button>
              )}
              <button
                className="btn primary"
                onClick={() => load('Pasted notes', [{ number: 1, text: draft }])}
                disabled={busy || !draft.trim() || draft.length > maxText}
              >
                Use these notes
              </button>
            </div>
          </div>
        ) : (
          <div className="nt-column nt-choices">
            <fieldset>
              <legend>Lesson</legend>
              {(Object.keys(topics) as Topic[]).map((kind) => {
                const matches = pages.filter((p) => p.text && related(kind, p.text))
                return (
                  <label key={kind} className={topic === kind ? 'is-picked' : ''}>
                    <input
                      type="radio"
                      name="topic"
                      checked={topic === kind}
                      onChange={() => choose(kind)}
                    />
                    <strong>{topics[kind]}</strong>
                    <span>
                      {kind === 'recall'
                        ? 'Any subject'
                        : matches.length
                          ? pageLabel(unit, matches)
                          : 'Manual'}
                    </span>
                  </label>
                )
              })}
            </fieldset>
            <div className="nt-select">
              <strong>Include in this lesson</strong>
              <div className="nt-numbers">
                {pages.map((page) => (
                  <button
                    key={page.number}
                    aria-label={unit + ' ' + page.number}
                    aria-pressed={selected.includes(page.number)}
                    aria-disabled={!page.text}
                    onClick={() => {
                      setPreview(page.number)
                      if (page.text)
                        setSelected(
                          selected.includes(page.number)
                            ? selected.filter((n) => n !== page.number)
                            : [...selected, page.number],
                        )
                    }}
                  >
                    {page.number}
                  </button>
                ))}
              </div>
              {warningPage && (
                <button className="nt-warning" onClick={() => setPreview(warningPage.number)}>
                  <TriangleAlert size={17} /> Check {unit.toLowerCase()} {warningPage.number} before
                  starting.
                </button>
              )}
            </div>
            <p className="nt-info" aria-live="polite">
              <BookOpen size={18} />
              {!included.length
                ? 'Select at least one readable page.'
                : topic === 'recall'
                  ? 'Practice in your own words and compare with your notes. This lesson is ungraded.'
                  : verdict === 'supported'
                    ? 'A possible rule was found. Check the original wording in the preview.'
                    : verdict === 'conflicting'
                      ? 'These notes may conflict with the calculation. We’ll keep the results separate.'
                      : 'The selected text may lack a complete rule. You can still practice with a separate worked example.'}
            </p>
            <button className="btn primary nt-start" disabled={busy || !included.length} onClick={start}>
              Start teaching
            </button>
          </div>
        )}
      </div>
    </section>
  )
}
