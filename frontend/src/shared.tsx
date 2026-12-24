import { useEffect, useId, useRef, type ReactNode } from 'react'
import { Check, X } from 'lucide-react'
import type { Exam } from './lesson'

export function Dialog({
  title,
  close,
  children,
  side = false,
}: {
  title: string
  close: () => void
  children: ReactNode
  side?: boolean
}) {
  const ref = useRef<HTMLDialogElement>(null)
  const id = useId()
  useEffect(() => {
    const dialog = ref.current!
    dialog.showModal()
    return () => dialog.close()
  }, [])
  return (
    <dialog
      className={side ? 'coach' : undefined}
      ref={ref}
      aria-labelledby={id}
      onCancel={close}
      onClick={(e) => {
        if (e.target !== e.currentTarget) return
        const rect = e.currentTarget.getBoundingClientRect()
        if (
          e.clientX < rect.left ||
          e.clientX > rect.right ||
          e.clientY < rect.top ||
          e.clientY > rect.bottom
        )
          close()
      }}
    >
      <div className="dialog-body">
        <div className="row between">
          <h2 id={id}>{title}</h2>
          <button aria-label="Close" className="icon-button" onClick={close}>
            <X size={22} />
          </button>
        </div>
        {children}
      </div>
    </dialog>
  )
}

const labels = {
  green: 'Verified for Filo',
  red: 'Rule needs revision',
  orange: 'Missing rule',
  gray: 'Unexplored',
  yellow: 'Unverified',
}

export function MapView({
  exam,
  passed,
  trace,
}: {
  exam: Exam
  passed?: boolean
  trace?: (i: number) => void
}) {
  return (
    <div className={'graph ' + (trace ? 'vertical' : 'horizontal')}>
      {exam.nodes.map(({ label, status }, index) => {
        const tick = passed && index === 1
        const desc = labels[status]
        const content = (
          <>
            <span className={'node-dot ' + status} aria-hidden="true">
              {status === 'red' ? '!' : status === 'orange' ? '?' : ''}
            </span>
            <span>
              {label}
              {trace && <small>{desc}</small>}
            </span>
            {tick && (
              <Check size={20} strokeWidth={3} className="tick" aria-label="Applied independently" />
            )}
          </>
        )
        return trace ? (
          <button key={label} className={'node ' + status} onClick={() => trace(index)}>
            {content}
          </button>
        ) : (
          <span className={'node ' + status} key={label} title={desc}>
            {content}
            <span className="sr">{desc}</span>
          </span>
        )
      })}
    </div>
  )
}
