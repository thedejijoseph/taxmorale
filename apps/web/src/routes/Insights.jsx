import { useState } from 'react'
import {
  Bar, BarChart, CartesianGrid, ErrorBar, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'

import { useApi } from '../api.js'

// Milestone 1 ships the demographic explorer only. The compliance map, model
// comparison and figure gallery panels land in milestone 2.
const GROUPINGS = [
  { value: 'region', label: 'Geopolitical zone' },
  { value: 'q7', label: 'Education level' },
  { value: 'gender', label: 'Gender' },
  { value: 'urbanization', label: 'Urban / rural' },
]

export default function Insights() {
  const [by, setBy] = useState('region')
  const { data, error, loading } = useApi(`/data/summary?by=${by}`)

  const chart = (data ?? []).map((g) => ({
    ...g,
    rate: g.morale_rate * 100,
    // Recharts ErrorBar takes distances from the value, not absolute bounds.
    err: [(g.morale_rate - g.ci_low) * 100, (g.ci_high - g.morale_rate) * 100],
  }))

  return (
    <article className="stack">
      <section>
        <h1>Insights</h1>
        <p className="lede">
          Observed tax morale across the survey population. Rates are computed from
          respondents who actually answered — never from imputed values — with 95%
          Wilson confidence intervals.
        </p>
      </section>

      <section>
        <div className="controls">
          <label htmlFor="grouping">Group by</label>
          <select id="grouping" value={by} onChange={(e) => setBy(e.target.value)}>
            {GROUPINGS.map((g) => (
              <option key={g.value} value={g.value}>{g.label}</option>
            ))}
          </select>
        </div>

        {loading && <p className="muted">Loading…</p>}
        {error && <p className="error">{error.message}</p>}

        {chart.length > 0 && (
          <>
            <div className="chart">
              <ResponsiveContainer width="100%" height={360}>
                <BarChart data={chart} margin={{ top: 8, right: 16, bottom: 8, left: 8 }}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="label" interval={0} angle={-20} textAnchor="end" height={70} />
                  <YAxis domain={[0, 100]} unit="%" />
                  <Tooltip
                    formatter={(v, name) => (name === 'rate' ? [`${v.toFixed(1)}%`, 'High morale'] : v)}
                    labelFormatter={(l) => l}
                  />
                  <Bar dataKey="rate" fill="#2f6f4e" radius={[3, 3, 0, 0]}>
                    <ErrorBar dataKey="err" width={4} strokeWidth={1.5} stroke="#1c3f2d" />
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>

            <div className="table-scroll">
              <table>
                <thead>
                  <tr><th>Group</th><th>High morale</th><th>95% CI</th><th>n</th></tr>
                </thead>
                <tbody>
                  {chart.map((g) => (
                    <tr key={g.label}>
                      <td>{g.label}</td>
                      <td>{g.rate.toFixed(1)}%</td>
                      <td className="muted">
                        {(g.ci_low * 100).toFixed(1)}–{(g.ci_high * 100).toFixed(1)}%
                      </td>
                      <td>{g.n.toLocaleString()}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </section>
    </article>
  )
}
