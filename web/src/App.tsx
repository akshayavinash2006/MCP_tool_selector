import { lazy, Suspense } from 'react'
import { NavLink, Navigate, Route, Routes } from 'react-router-dom'
import Compare from './pages/Compare'
// charts + markdown are only needed on the results page
const ResultsPage = lazy(() => import('./pages/Results'))

function Tab({ to, children }: { to: string; children: React.ReactNode }) {
  return (
    <NavLink
      to={to}
      className={({ isActive }) =>
        `rounded-lg px-3.5 py-2 text-sm font-medium transition-[box-shadow,background-color,color] duration-150 ${
          isActive ? 'bg-surface text-ink shadow-elev-2' : 'text-muted hover:text-ink'
        }`
      }
    >
      {children}
    </NavLink>
  )
}

export default function App() {
  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-20 px-4 pt-4">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 rounded-2xl border border-edge bg-surface/90 px-5 py-3.5 shadow-elev-3 backdrop-blur">
          <div className="flex items-center gap-4">
            <div
              aria-hidden
              className="ml-2 mt-2 grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-indigo-deep font-mono text-sm font-semibold text-white shadow-[-4px_-4px_0_#e0e7ff,-8px_-8px_0_#c7d2fe,0_4px_6px_-1px_rgba(0,0,0,0.1)]"
            >
              N→k
            </div>
            <div>
              <h1 className="text-lg leading-tight font-semibold tracking-tight sm:text-xl">Scalable Tool Retrieval for LLM Agents</h1>
              <p className="text-xs text-muted">
                All N tool schemas in the prompt vs. an agent that starts with only{' '}
                <code className="layer-code">search_tools</code> and <code className="layer-code">load_tool</code>
              </p>
            </div>
          </div>
          <nav className="flex gap-1 rounded-xl border border-edge bg-canvas p-1">
            <Tab to="/compare">Compare agents</Tab>
            <Tab to="/results">Evaluation results</Tab>
          </nav>
        </div>
      </header>
      <main className="mx-auto max-w-7xl px-4 py-10">
        <Routes>
          <Route path="/" element={<Navigate to="/compare" replace />} />
          <Route path="/compare" element={<Compare />} />
          <Route path="/results" element={<Suspense fallback={null}><ResultsPage /></Suspense>} />
          <Route path="*" element={<Navigate to="/compare" replace />} />
        </Routes>
      </main>
    </div>
  )
}
