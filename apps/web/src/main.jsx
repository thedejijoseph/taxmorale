import React, { Suspense, lazy } from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter, Routes, Route } from 'react-router-dom'

import ModelCard from './routes/ModelCard.jsx'
import Layout from './Layout.jsx'
import './styles.css'

// Recharts is the bulk of the bundle and only /insights needs it, so the model
// card — the page most people land on — does not pay for it.
const Insights = lazy(() => import('./routes/Insights.jsx'))

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route path="/" element={<ModelCard />} />
          <Route
            path="/insights"
            element={
              <Suspense fallback={<p className="muted">Loading charts…</p>}>
                <Insights />
              </Suspense>
            }
          />
          <Route path="*" element={<NotFound />} />
        </Route>
      </Routes>
    </BrowserRouter>
  </React.StrictMode>,
)

function NotFound() {
  return (
    <article className="stack">
      <h1>Page not found</h1>
      <p className="lede">
        That page does not exist. Try the <a href="/">model card</a> or{' '}
        <a href="/insights">insights</a>.
      </p>
    </article>
  )
}
