import { useEffect, useMemo, useState } from 'react'

import { post, useApi } from '../api.js'

const TOP_N = 10
const pct = (v) => `${(v * 100).toFixed(1)}%`

const BAND_TEXT = {
  low: 'Low risk of low tax morale',
  moderate: 'Moderate risk of low tax morale',
  elevated: 'Elevated risk of low tax morale',
  high: 'High risk of low tax morale',
}

/** One survey input, with its importance shown so the weight is visible up front. */
function Field({ spec, value, onChange }) {
  return (
    <div className="field">
      <label htmlFor={spec.feature}>
        <span className="field-label">{spec.label}</span>
        <span className="field-weight" title="Share of the model's total feature importance">
          {(spec.importance * 100).toFixed(1)}%
        </span>
      </label>
      <select
        id={spec.feature}
        value={value ?? ''}
        onChange={(e) => onChange(spec.feature, e.target.value)}
      >
        <option value="">Typical answer</option>
        {spec.choices.map((c) => (
          <option key={c.value} value={c.value}>{c.label}</option>
        ))}
      </select>
      {spec.question && <p className="field-help">{spec.question}</p>}
    </div>
  )
}

export default function PredictionForm() {
  const features = useApi('/features')
  const geography = useApi('/geography')

  const [state, setState] = useState('')
  const [answers, setAnswers] = useState({})
  const [showAll, setShowAll] = useState(false)
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  // Region is driven by the state picker, so it is not offered as a field.
  const ranked = useMemo(() => {
    const all = (features.data ?? [])
      .filter((f) => f.feature !== 'region' && f.choices.length > 0)
      .sort((a, b) => b.importance - a.importance)
    return { top: all.slice(0, TOP_N), rest: all.slice(TOP_N) }
  }, [features.data])

  const selectedState = (geography.data?.states ?? []).find((s) => s.name === state)

  // A stale result would sit there looking like it described the new inputs.
  useEffect(() => { setResult(null) }, [state, answers])

  const set = (feature, raw) =>
    setAnswers((prev) => {
      const next = { ...prev }
      if (raw === '') delete next[feature]
      else next[feature] = Number(raw)
      return next
    })

  const reset = () => { setState(''); setAnswers({}); setResult(null); setError(null) }

  async function submit(e) {
    e.preventDefault()
    setBusy(true); setError(null)
    try {
      const responses = { ...answers }
      if (selectedState) responses.region = selectedState.region_id
      setResult(await post('/predict', { responses }))
    } catch (err) {
      setError(err)
    } finally {
      setBusy(false)
    }
  }

  if (features.loading || geography.loading) return <p className="muted">Loading…</p>
  if (features.error) return <p className="error">{features.error.message}</p>
  if (geography.error) return <p className="error">{geography.error.message}</p>

  return (
    <form onSubmit={submit} className="predict">
      <div className="field field-state">
        <label htmlFor="state"><span className="field-label">State</span></label>
        <select id="state" value={state} onChange={(e) => setState(e.target.value)}>
          <option value="">Anywhere in Nigeria</option>
          {geography.data.states.map((s) => (
            <option key={s.name} value={s.name}>{s.name}</option>
          ))}
        </select>
        <p className="field-help">
          {selectedState
            ? `Sets the zone to ${selectedState.region_name}, which is what the model reads.`
            : 'Optional. Selecting a state sets the zone the model reads.'}
        </p>
      </div>

      <div className="fields">
        {ranked.top.map((spec) => (
          <Field key={spec.feature} spec={spec} value={answers[spec.feature]} onChange={set} />
        ))}
      </div>

      {ranked.rest.length > 0 && (
        <>
          <button type="button" className="linkish" onClick={() => setShowAll((v) => !v)}>
            {showAll
              ? 'Hide the remaining inputs'
              : `Add any of the other ${ranked.rest.length} inputs`}
          </button>
          {showAll && (
            <div className="fields">
              {ranked.rest.map((spec) => (
                <Field key={spec.feature} spec={spec} value={answers[spec.feature]} onChange={set} />
              ))}
            </div>
          )}
        </>
      )}

      <div className="actions">
        <button type="submit" className="btn-primary" disabled={busy}>
          {busy ? 'Predicting…' : 'Predict'}
        </button>
        <button type="button" className="linkish" onClick={reset}>Reset</button>
        <span className="muted small">
          {/* Count the state-derived region too: it is one of the 62 inputs the
              model receives, so excluding it here would contradict the result. */}
          {Object.keys(answers).length + (selectedState ? 1 : 0)} of{' '}
          {ranked.top.length + ranked.rest.length + 1} answered
          {' · '}the rest use typical values
        </span>
      </div>

      {error && <p className="error">{error.message}</p>}

      {result && (
        <div className="result">
          <div className={`result-band band-${result.risk_band}`}>
            {BAND_TEXT[result.risk_band]}
          </div>
          <dl className="facts">
            <div>
              <dt>Low morale</dt>
              <dd>{pct(result.low_morale_probability)}</dd>
            </div>
            <div>
              <dt>High morale</dt>
              <dd>{pct(result.high_morale_probability)}</dd>
            </div>
            <div>
              <dt>Answered</dt>
              <dd>
                {result.features_supplied}
                <small>{result.features_defaulted} left typical</small>
              </dd>
            </div>
            {selectedState && (
              <div>
                <dt>{selectedState.name} observed</dt>
                <dd>
                  {pct(selectedState.morale_rate)}
                  <small>n = {selectedState.n.toLocaleString()}</small>
                </dd>
              </div>
            )}
          </dl>
          {selectedState && (
            <p className="note">
              The prediction is for {selectedState.region_name}; the observed rate is
              what the survey actually recorded in {selectedState.name}.
            </p>
          )}
          <p className="note">{result.disclaimer}</p>
        </div>
      )}
    </form>
  )
}
