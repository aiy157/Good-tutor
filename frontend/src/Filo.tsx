import './filo.css'

type Pose = 'welcome' | 'listen' | 'sealed' | 'confused' | 'happy' | 'read'
type Lesson = 'average' | 'merge' | 'orders'

const ink = '#111e46'
const fold = '#154bff'
const gold = '#ffc42b'

function Pencil({ raised }: { raised: boolean }) {
  return (
    <g transform={raised ? 'translate(23 87) rotate(-15)' : 'translate(33 113) rotate(-32)'}>
      <g className="filo-pencil" strokeWidth="3.8">
        <path d="M-7 6v-42l7-15 7 15V6Z" fill={gold} />
        <path d="M-3-33v31" stroke="#ffe279" strokeWidth="2.5" />
        <path d="M-7-36 0-51 7-36Z" fill="#fff6df" />
        <path d="m-3-44 3-7 3 7Z" fill={ink} stroke="none" />
        <path d="M-7 0H7v8a2 2 0 0 1-2 2H-5a2 2 0 0 1-2-2Z" fill="#acbee4" />
      </g>
      <ellipse cx="-6" cy="-3" rx="7" ry="8" fill="white" />
    </g>
  )
}

function Face({ pose }: { pose: Pose }) {
  if (pose === 'happy') {
    return (
      <g>
        <path d="M69 74c1-14 19-14 20 0m25 0c1-14 19-14 20 0" />
        <path d="M89 86h24c-1 19-23 19-24 0Z" fill="white" />
      </g>
    )
  }

  const curious = pose === 'confused'
  return (
    <g transform={pose === 'listen' ? 'translate(-3 0)' : undefined}>
      <g className="filo-eyes" fill={ink} stroke="none">
        <ellipse cx="79" cy="71" rx="7" ry="11.5" />
        <ellipse cx="119" cy="71" rx="7" ry="11.5" />
      </g>
      {curious && <path d="M64 52q12 0 17-9m36 2q4 8 16 9M92 100q7-8 14 0" />}
      {pose === 'welcome' && <path d="M67 47q7-8 15-3m33-1q10-3 14 6M86 95h25c-1 21-24 21-25 0Z" />}
      {pose === 'read' && <path d="M67 48q7-8 15-4m33 0q9-3 15 5M92 89q6 7 14 0" />}
    </g>
  )
}

function Letter() {
  return (
    <g className="filo-letter">
      <rect x="57" y="96" width="83" height="53" rx="4" fill="white" />
      <path d="m60 100 33 24q5 4 11 0l33-24" />
      <path d="M37 108c-19 14-4 18 20 17m105-16c19 13 6 19-22 16" strokeWidth="5" />
      <g fill={ink} stroke="none">
        <circle cx="57" cy="125" r="8.5" />
        <circle cx="140" cy="125" r="8.5" />
      </g>
    </g>
  )
}

function Notebook({ blue }: { blue: boolean }) {
  return (
    <g>
      <path d="M163 111c26 14 16 26-18 26" strokeWidth="5" />
      <g transform={blue ? 'rotate(16 118 140)' : 'rotate(8 118 140)'}>
        <rect x="92" y="111" width="50" height="54" rx="3" fill={blue ? '#8cbcff' : 'white'} />
        {blue ? (
          <>
            <path
              d="M95 119h-5a3 3 0 0 0 0 6h5m0 6h-5a3 3 0 0 0 0 6h5m0 6h-5a3 3 0 0 0 0 6h5"
              strokeWidth="3.8"
            />
            <path d="M106 123h24" stroke="white" />
          </>
        ) : (
          <>
            <path d="M100 116c-7-14 8-14 7-5m7 5c-7-14 8-14 7-5m7 5c-7-14 8-14 7-5" strokeWidth="4" />
            <path d="M103 128h28m-28 11h28m-28 11h18" strokeWidth="3" />
          </>
        )}
      </g>
      <circle cx="143" cy="137" r="6" fill={ink} />
    </g>
  )
}

function OpenBook() {
  return (
    <g>
      <path d="M100 121Q70 92 31 99l-8 70q43-4 77 21 27-26 75-22l-7-68q-36-9-68 21Z" fill="#fffbf1" />
      <path d="M100 128q-31-23-72-23l-7 69q47 2 79 18 27-18 78-18l-7-69q-40 0-71 23Z" fill="#ee7057" />
      <path d="M95 127v62m10-62v62" strokeWidth="3" />
      <path d="M43 129q24 3 37 12M42 139q22 2 33 9" stroke="#ffab8c" strokeWidth="3.5" />
      <path d="M27 118q-31 23-1 25m146-25q31 23 2 25" strokeWidth="5" />
      <circle cx="26" cy="143" r="6" fill={ink} />
      <circle cx="174" cy="143" r="6" fill={ink} />
    </g>
  )
}

function PaperStudent({ pose }: { pose: Pose }) {
  const happy = pose === 'happy'
  return (
    <g strokeWidth="4.5" className={`filo-character filo-${pose}`}>
      {pose !== 'read' && (
        <path
          d="M75 161v23c-15-2-22 4-12 4h12q3 0 3-4v-23m47 0v23q0 4 3 4h12c10 0 3-6-12-4v-23"
          fill={ink}
          strokeWidth="2.8"
        />
      )}
      <path d="M41 25q.5-12 12-12h84l32 31-11 112q-.5 8-9 8H41q-6 0-6-6Z" fill="white" />
      <path d="m136 15-1 22q0 8 8 8l23 1Z" fill={fold} stroke="none" />
      <path d="m135 13h2l32 31v2" />
      <Face pose={pose} />

      {pose === 'sealed' ? (
        <Letter />
      ) : pose === 'read' ? (
        <OpenBook />
      ) : (
        <>
          <path d={happy ? 'M37 114Q19 111 22 86' : 'M38 93c-22 2-34 27-11 22'} strokeWidth="5" />
          <Pencil raised={happy} />
          {pose === 'welcome' && (
            <g className="filo-wave">
              <path d="M162 111q27-8 29-36" strokeWidth="5" />
              <ellipse cx="191" cy="69" rx="6.5" ry="8" fill="white" />
            </g>
          )}
          {pose === 'confused' && (
            <>
              <path d="M161 126q28-8-3-21m4 20-19-9" strokeWidth="5" />
              <path d="M113 118q0-12 12-11 15-1 20 14 0 9-10 9m-9-10 4 3" fill="white" strokeWidth="4" />
              <path d="M11 45l12 4M21 24l9 10" />
              <g className="filo-question" fill="none" strokeWidth="5">
                <path d="M164 18c-1-15 23-18 23-4 0 11-11 9-11 20" />
                <circle cx="176" cy="43" r="1" />
              </g>
            </>
          )}
          {(pose === 'listen' || happy) && (
            <>
              <Notebook blue={happy} />
              <path
                d={happy ? 'M7 19l10 8M26 8l5 12' : 'M6 45l14 4m-5-28 10 11M30 8l4 11'}
                strokeWidth="4"
              />
            </>
          )}
          {happy && (
            <path
              className="filo-star"
              d="M186 48q2 13 12 15-10 2-12 15-2-13-12-15 10-2 12-15Z"
              fill={gold}
              strokeWidth="3"
            />
          )}
        </>
      )}
    </g>
  )
}

function LibraryArt() {
  return (
    <>
      <g stroke="#6e9ef8" strokeWidth="2.4">
        <path d="M49 69 66 87m-16 0 15-19m4-7c3-8 12-3 6 2l-6 5h9M89 79h17m-9-9v18m18-19 9 16m7-17-11 22q-2 6-8 4m22-34c4-8 12-3 7 2l-7 5h10" />
        <g transform="rotate(-10 94 138)">
          <path d="M102 115c-17-6-20 23-5 14l6-12m-1-2-2 15M78 138h39m-25 6-4 25c16 5 21-18 8-13l-6 6" />
        </g>
        <path d="m359 55-18-3 10 14-13 9 18 5" />
        <path d="M375 176V97l-5 8m5-8 5 8m-44 54h78l-6-5m6 5-6 5M341 127q35 83 67-23" />
        <path d="M180 54l-6-12m-2 21-11-5m166 41 4-11m9 18 10-4" strokeWidth="3" stroke={ink} />
      </g>
      <ellipse cx="245" cy="229" rx="78" ry="5" fill="#dce8ff" stroke="none" />
      <g strokeWidth="2.5">
        <path fill="#94b8ff" d="m34 197-26 26 72 12 74-9-21-30-50 6Z" />
        <path fill="white" d="M82 206q-11-14-43-13l-25 27q37 0 66 12 28-14 69-9l-19-29q-27-3-48 12Z" />
        <path d="m82 206-2 26" />
        <path
          d="M41 200q23 2 31 8m-37-2q25 1 35 7m-41-1q25 1 38 6m27-11q14-9 31-6m-32 11q15-8 37-5m-36 11q20-9 41-5"
          stroke="#9ebef5"
          strokeWidth="1.9"
        />
      </g>
      <g transform="translate(147 46) scale(.96)">
        <PaperStudent pose="welcome" />
      </g>
    </>
  )
}

export function Filo({ pose, className = '' }: { pose: Pose; className?: string }) {
  return (
    <svg
      className={`filo-art ${className}`}
      viewBox={pose === 'welcome' ? '0 0 420 240' : '0 0 200 200'}
      fill="none"
      stroke={ink}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {pose === 'welcome' ? <LibraryArt /> : <PaperStudent key={pose} pose={pose} />}
    </svg>
  )
}

export function LessonArt({ kind, className = '' }: { kind: Lesson; className?: string }) {
  return (
    <svg
      className={`filo-art ${className}`}
      viewBox={kind === 'orders' ? '0 0 176 112' : '0 0 140 78'}
      fill="none"
      stroke={ink}
      strokeWidth="3.5"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {kind === 'average' && (
        <>
          <path d="M70 6v61m-21 4 41-1M22 18l96-5" strokeWidth="5" />
          <path d="m13 45 14-27 14 27m56-4 15-28 14 28" strokeWidth="3" />
          <path fill="#20b583" d="M7 45h40a20 17 0 0 1-40 0Z" />
          <path fill="#f36d57" d="M91 41h42a21 17 0 0 1-42 0Z" />
          <circle cx="70" cy="16" r="6.5" fill={gold} />
          <path d="M56 70q14-20 28 0Z" fill={ink} />
        </>
      )}
      {kind === 'merge' && (
        <>
          <rect x="5" y="20" width="37" height="40" rx="7" fill="#dbfaf0" stroke="#14835c" />
          <rect x="52" y="20" width="37" height="40" rx="7" fill="#e9efff" stroke={fold} />
          <rect x="99" y="20" width="37" height="40" rx="7" fill="#ffebe7" stroke="#db5945" />
          <path
            d="m19 36 5-6v20m40-14c0-10 17-7 11 2l-11 12h13m42-20-9 13h15m-5-10v17"
            strokeWidth="4.2"
          />
        </>
      )}
      {kind === 'orders' && (
        <>
          <circle cx="129" cy="45" r="39" fill="white" />
          <path d="M129 13v4m0 56v4m-32-32h4m56 0h4m-9-23-3 3m0 40 3 3m-46-46 3 3M118 37l11 8 15-17" />
          <circle cx="129" cy="45" r="2" fill={ink} />
          <circle cx="66" cy="44" r="7" fill={gold} />
          <path d="M18 89C22 34 107 34 113 89" fill="#f3f7ff" />
          <path d="M8 90h115l-14 10H22Z" fill="#e4edff" />
          <path d="M35 78q5-10 18-14" stroke="#83a3f6" />
          <path d="m10 51 10 3m2-22 6 9m14-18 2 10" />
        </>
      )}
    </svg>
  )
}
