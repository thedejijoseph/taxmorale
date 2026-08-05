import { NavLink, Outlet } from 'react-router-dom'

export default function Layout() {
  return (
    <>
      <header className="site-header">
        <div className="wrap header-inner">
          <NavLink to="/" className="brand">
            taxmorale<span className="brand-dot">.</span>
          </NavLink>
          <nav>
            <NavLink to="/" end>Model card</NavLink>
            <NavLink to="/insights">Insights</NavLink>
            <a href="/api/docs">API</a>
          </nav>
        </div>
      </header>

      <main className="wrap">
        <Outlet />
      </main>

      <footer className="site-footer">
        <div className="wrap">
          <p>
            Built on the NESG Nigeria Tax and Subsidy Perception Survey (2018–2019).
            Research output — not a production decision tool.
          </p>
        </div>
      </footer>
    </>
  )
}
