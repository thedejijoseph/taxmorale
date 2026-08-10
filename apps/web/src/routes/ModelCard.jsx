import { Suspense, lazy } from 'react'

import { useApi } from '../api.js'

// Recharts is the bulk of the bundle and this section sits below the fold, so
// the page paints before it arrives.
const MoraleExplorer = lazy(() => import('../components/MoraleExplorer.jsx'))

const pct = (v) => `${(v * 100).toFixed(1)}%`

export default function ModelCard() {
  const info = useApi('/model-info')
  const results = useApi('/results/models')
  const importance = useApi('/features/importance?limit=10')
  const overview = useApi('/data/overview')

  if (info.loading) return <p className="muted">Loading model card…</p>
  if (info.error) return <p className="error">Could not load the model card: {info.error.message}</p>

  const m = info.data
  const served = m.served_model

  return (
    <article className="stack">
      <section>
        <h1>Predicting tax morale in Nigeria</h1>
        <p className="lede">
          A machine learning model of <strong>tax morale</strong> — the intrinsic
          motivation to pay taxes honestly — trained on a nationally representative
          survey of {overview.data ? overview.data.respondents.toLocaleString() : '15,043'} Nigerian
          households.
        </p>
      </section>

      <section className="callout">
        <h2>What this model does, and does not, tell you</h2>
        <p>{m.disclaimer}</p>
      </section>

      <section>
        <h2>The model</h2>
        <dl className="facts">
          <div><dt>Algorithm</dt><dd>{served.name}</dd></div>
          <div><dt>Accuracy</dt><dd>{pct(served.accuracy)}</dd></div>
          <div><dt>F1-score</dt><dd>{served.f1.toFixed(3)}</dd></div>
          <div><dt>ROC-AUC</dt><dd>{served.roc_auc.toFixed(3)}</dd></div>
          <div><dt>Precision</dt><dd>{served.precision.toFixed(3)}</dd></div>
          <div><dt>Recall</dt><dd>{served.recall.toFixed(3)}</dd></div>
        </dl>
        {served.caveat && <p className="note">{served.caveat}</p>}
      </section>

      <section>
        <h2>How it was trained</h2>
        <ul className="plain">
          <li>
            <strong>Data.</strong> {m.dataset.usable_rows.toLocaleString()} usable
            respondents, {m.dataset.n_features} engineered features. Household survey
            only — the firm survey was not modelled.
          </li>
          <li>
            <strong>Split.</strong> {Math.round((1 - m.split.test_size) * 100)}/
            {Math.round(m.split.test_size * 100)} stratified, seed {m.split.random_state}.
            SMOTE applied to the {m.split.smote}.
          </li>
          <li>
            <strong>Target.</strong> Derived from a single survey item (q34), on whether
            avoiding tax is wrong. It measures a stated attitude, not observed behaviour.
          </li>
          <li>
            <strong>Leakage.</strong> Imputation medians and scaling parameters are fitted
            on the training split only.
          </li>
        </ul>
      </section>

      <section>
        <h2>How the four models compared</h2>
        {results.error && <p className="error">{results.error.message}</p>}
        {results.data && (
          <div className="table-scroll">
            <table>
              <thead>
                <tr><th>Model</th><th>Accuracy</th><th>Precision</th><th>Recall</th><th>F1</th><th>ROC-AUC</th></tr>
              </thead>
              <tbody>
                {results.data.map((r) => (
                  <tr key={r.Model} className={r.Model === served.name ? 'is-served' : undefined}>
                    <td>{r.Model}{r.Model === served.name && <span className="badge">served</span>}</td>
                    <td>{pct(r.Accuracy)}</td>
                    <td>{r.Precision.toFixed(3)}</td>
                    <td>{r.Recall.toFixed(3)}</td>
                    <td>{r['F1-Score'].toFixed(3)}</td>
                    <td>{r['ROC-AUC'].toFixed(3)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section>
        <h2>What predicts tax morale</h2>
        {importance.data && (
          <ol className="ranked">
            {importance.data.map((f) => (
              <li key={f.feature}>
                <span className="rank-label">{f.label}</span>
                <span className="rank-bar" style={{ '--w': `${f.importance * 100}%` }} />
                <span className="rank-value">{(f.importance * 100).toFixed(1)}%</span>
              </li>
            ))}
          </ol>
        )}
      </section>

      <section>
        <h2>How tax morale varies across the survey</h2>
        <p className="note">
          Observed rates, not model predictions. Computed from respondents who
          actually answered — never from imputed values — with 95% Wilson
          confidence intervals.
        </p>
        <Suspense fallback={<p className="muted">Loading chart…</p>}>
          <MoraleExplorer />
        </Suspense>
      </section>

      <section>
        <h2>Data source and citation</h2>
        <p>
          Built on the <strong>NESG Nigeria Tax &amp; Subsidy Perception Survey
          (2018–2019)</strong>, openly available for academic research from the
          International Centre for Tax and Development, and funded by the Bill
          &amp; Melinda Gates Foundation.
        </p>
        <p className="note">
          Reusing this data — or the derived files published here — requires
          citing its creators:
        </p>
        <blockquote className="citation">
          McCulloch, N., &amp; Moerenhout, T. (2019). <em>Nigeria Tax and Subsidy
          Perception Survey Dataset</em> [Data set]. Nigerian Economic Summit
          Group (NESG) and International Centre for Tax and Development (ICTD),
          funded by the Bill &amp; Melinda Gates Foundation.{' '}
          <a href="https://www.ictd.ac/datasets/">ictd.ac/datasets</a>
        </blockquote>
        <p className="note">
          Code and model are MIT-licensed; the data keeps its own open-access
          research terms. Citing this site alone does not satisfy the attribution
          requirement.
        </p>
      </section>

      <section>
        <h2>Provenance</h2>
        <dl className="facts">
          <div><dt>Bundle</dt><dd>{m.bundle_version}</dd></div>
          <div><dt>Built</dt><dd>{new Date(m.generated_at).toISOString().slice(0, 10)}</dd></div>
          <div><dt>Source commit</dt><dd><code>{m.source_git_sha.slice(0, 10)}</code></dd></div>
          <div><dt>scikit-learn</dt><dd>{m.packages['scikit-learn']}</dd></div>
        </dl>
        <p className="note">{m.provenance_note}</p>
      </section>
    </article>
  )
}
