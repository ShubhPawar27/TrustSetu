import { Link } from 'react-router-dom'
import { SourceStatusLabel } from '@/features/janvishwas/components/SourceStatusLabel'

export function PortalGuide() {
  return <article className="reading-page">
    <p className="section-label">JANVISHWAS / Reader’s guide</p>
    <h1>Reading a public disclosure</h1>
    <p className="intro">Start with the organization, check the reporting period, then follow the source behind each figure.</p>
    <h2>From NGO records to a public profile</h2>
    <ol><li>An NGO prepares a disclosure from its records and submits it for review.</li><li>A publication moderator checks the proposed public snapshot.</li><li>The directory lists the current approved snapshot. Open a profile to explore its funding, spending, projects and sources.</li></ol>
    <h2>Source labels explained</h2>
    <dl>{([
      ['NGO_SUBMITTED', 'The NGO supplied this information.'],
      ['REVIEWED_FOR_CONSISTENCY', 'A reviewer checked the information against supporting records.'],
      ['EXTERNAL_SOURCE_OBSERVED', 'The disclosure cites an external registry or public document.'],
      ['NOT_ASSESSED', 'The source has yet to be assessed.'],
    ] as const).map(([status, description]) => <div key={status}><dt><SourceStatusLabel status={status} /></dt><dd>{description}</dd></div>)}</dl>
    <h2>Frequently asked questions</h2>
    <details><summary>Why is a figure unavailable?</summary><p>The approved snapshot may omit an amount. A reported zero means the source explicitly records zero for that period.</p></details>
    <details><summary>How do awards differ from funds received?</summary><p>An award records the amount granted. Funds received records the amount actually disbursed to the NGO. Compare figures for the same reporting period.</p></details>
    <details><summary>How do I access my workspace?</summary><p>Your platform administrator provisions your account and assigns your role. Use <Link to="/login">workspace sign in</Link> or <Link to="/reset-password">password recovery</Link>.</p></details>
    <Link className="portal-action" to="/ngos">Explore NGOs</Link>
  </article>
}

export function DisclosurePrivacy() {
  return <article className="reading-page"><p className="section-label">JANVISHWAS / Privacy</p><h1>Public disclosure privacy</h1>
    <p className="intro">The directory draws on approved public snapshots. Each snapshot defines the information available for one NGO and reporting period.</p>
    <h2>What you can see</h2><p>A profile can include approved identity details, financial summaries, project updates and citations. Check the source label and publication date when using a figure.</p>
    <h2>What stays private</h2><p>Private ledgers, invoices, beneficiary details, document storage paths and reviewer notes stay within authorized workflows.</p>
    <h2>When a disclosure changes</h2><p>New approved versions replace older snapshots. Retraction removes a disclosure from active public search. Copies downloaded earlier and external caches may persist.</p>
    <Link className="portal-action" to="/guide">Read the guide</Link></article>
}

export function NotFoundPage() {
  return <section className="reading-page"><p className="section-label">Error 404</p><h1>Page not found</h1>
    <p className="intro">Check the address or use the directory to find a published NGO profile.</p>
    <Link className="portal-action" to="/ngos">Open the directory</Link></section>
}
