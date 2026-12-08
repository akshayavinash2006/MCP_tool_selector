import { lazy, Suspense } from 'react'
import { NavLink, Navigate, Route, Routes } from 'react-router-dom'
import Compare from './pages/Compare'
// charts + markdown are only needed on the results page
const ResultsPage = lazy(() => import('./pages/Results'))

function Tab({ to, children }: { to: string; children: React.ReactNode }) {
  return (
    <NavLink
      to={to}
      className={({ isActive }) => `brut-btn px-3 py-1.5 text-xs ${isActive ? 'bg-ink text-white' : 'bg-white'}`}
    >
      {children}
    </NavLink>
  )
}

export default function App() {
  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-10 border-b-[3px] border-ink bg-pop-yellow">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-4">
          <div className="flex items-center gap-3">
            <div aria-hidden className="grid h-11 w-11 shrink-0 place-items-center border-[3px] border-ink bg-pop-pink font-mono text-lg font-bold shadow-brut-sm">
              N→k
            </div>
            <div>
              <h1 className="text-xl leading-tight font-bold tracking-tight uppercase sm:text-2xl">Scalable Tool Retrieval for LLM Agents</h1>
              <p className="text-xs font-medium">
                All N tool schemas in the prompt vs. an agent that starts with only{' '}
                <code className="border-2 border-ink bg-white px-1 font-mono">search_tools</code> and{' '}
                <code className="border-2 border-ink bg-white px-1 font-mono">load_tool</code>
              </p>
            </div>
          </div>
          <nav className="flex gap-3">
            <Tab to="/compare">Compare agents</Tab>
            <Tab to="/results">Evaluation results</Tab>
          </nav>
        </div>
      </header>
      <main className="mx-auto max-w-7xl px-4 py-8">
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
