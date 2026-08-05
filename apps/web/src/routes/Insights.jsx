import {
  Bar, BarChart, CartesianGrid, ErrorBar, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { useSearchParams } from 'react-router-dom'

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
  // Kept in the URL so a particular view can be linked to and shared.
  const [params, setParams] = useSearchParams()
  const by = GROUPINGS.some((g) => g.value === params.get('by'))
    ? params.get('by')
    : 'region'

  const { data, error, loading } = useApi(`/data/summary?by=${by}`)

  const chart = (data ?? []).map((g) => ({
    ...g,
    rate: g.morale_rate * 100,
    // Recharts ErrorBar takes distances from the value, not absolute bounds.
    err: [(g.morale_rate - g.ci_low) * 100, (g.ci_high - g.morale_rate) * 100],
  }))

  // Horizontal bars: education has 11 categories with labels long enough that
  // an angled x-axis collides with itself. Reading categories down the y-axis
  // scales to any label length.
  const height = Math.max(240, chart.length * 44 + 40)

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
          <select
            id="grouping"
            value={by}
            onChange={(e) => setParams({ by: e.target.value })}
          >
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
              <ResponsiveContainer width="100%" height={height}>
                <BarChart
                  data={chart}
                  layout="vertical"
                  margin={{ top: 8, right: 24, bottom: 8, left: 8 }}
                >
                  <CartesianGrid strokeDasharray="3 3" horizontal={false} />
                  <XAxis type="number" domain={[0, 100]} unit="%" />
                  <YAxis
                    type="category"
                    dataKey="label"
                    width={190}
                    interval={0}
                    tick={{ fontSize: 12 }}
                  />
                  <Tooltip
                    cursor={{ fill: 'rgba(127,127,127,0.12)' }}
                    formatter={(v) => [`${v.toFixed(1)}%`, 'High morale']}
                  />
                  {/* Animation off: React 18's StrictMode double-mount strands
                      Recharts' enter animation, leaving bars at zero length.
                      A static chart is also the right call for reference data. */}
                  <Bar
                    dataKey="rate"
                    fill="#2f6f4e"
                    radius={[0, 3, 3, 0]}
                    isAnimationActive={false}
                    barSize={22}
                  >
                    <ErrorBar
                      dataKey="err"
                      direction="x"
                      width={4}
                      strokeWidth={1.5}
                      stroke="#8fd3ae"
                    />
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
                      <td className="wrap-cell">{g.label}</td>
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
