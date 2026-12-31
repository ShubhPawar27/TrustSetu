import { Component, type ReactNode } from 'react'

export class PageErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false }

  static getDerivedStateFromError() {
    return { failed: true }
  }

  render() {
    if (!this.state.failed) return this.props.children
    return (
      <main className="reading-page">
        <p className="section-label">TrustSetu</p>
        <h1>This page could not load</h1>
        <p className="intro">Check your connection and reload the page to try again.</p>
        <div className="hero-actions">
          <button className="portal-action" onClick={() => window.location.reload()}>Reload page</button>
          <a className="text-action" href="/">Public portal</a>
        </div>
      </main>
    )
  }
}
