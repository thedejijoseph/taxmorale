import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter, Routes, Route } from 'react-router-dom'

import ModelCard from './routes/ModelCard.jsx'
import Insights from './routes/Insights.jsx'
import Layout from './Layout.jsx'
import './styles.css'

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route path="/" element={<ModelCard />} />
          <Route path="/insights" element={<Insights />} />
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
