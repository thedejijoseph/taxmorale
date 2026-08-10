import { Link } from 'react-router-dom'

/**
 * Placeholder.
 *
 * The demographic explorer that used to live here has moved onto the model
 * card, where it sits alongside the feature-importance ranking it explains.
 * This page is being rebuilt around interactive tools rather than a second
 * reading of the same aggregates.
 */
export default function Insights() {
  return (
    <article className="stack">
      <section>
        <h1>Insights</h1>
        <p className="lede">
          Interactive tools for exploring the model are being built here.
        </p>
      </section>

      <section>
        <p>
          The breakdown of observed tax morale by region, education, gender and
          urbanisation now sits on the <Link to="/">model card</Link>, next to
          the feature-importance ranking it helps explain.
        </p>
        <p className="note">
          Everything shown on this site is already available from the{' '}
          <a href="/api/docs">API</a> if you want to work with it directly.
        </p>
      </section>
    </article>
  )
}
