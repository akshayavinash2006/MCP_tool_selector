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
        `rounded-md px-3 py-1.5 text-sm font-medium transition ${
          isActive
            ? 'bg-slate-900 text-white dark:bg-white dark:text-slate-900'
            : 'text-slate-600 hover:bg-slate-200 dark:text-slate-300 dark:hover:bg-slate-800'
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
      <header className="sticky top-0 z-10 border-b border-slate-200 bg-white/80 backdrop-blur dark:border-slate-800 dark:bg-slate-950/80">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3">
          <div>
            <h1 className="text-lg font-semibold">Scalable Tool Retrieval for LLM Agents</h1>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              All N tool schemas in the prompt vs. an agent that starts with only <code>search_tools</code> and{' '}
              <code>load_tool</code>
            </p>
          </div>
          <nav className="flex gap-1">
            <Tab to="/compare">Compare agents</Tab>
            <Tab to="/results">Evaluation results</Tab>
          </nav>
        </div>
      </header>
      <main className="mx-auto max-w-7xl px-4 py-6">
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
