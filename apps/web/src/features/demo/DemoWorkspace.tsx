import { useState } from 'react'
import { Link, NavLink, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import { Button } from '@/components/Button'
import { BrandMark } from '@/components/BrandMark'
import { ThemeToggle } from '@/components/ThemeToggle'
import { DemoPublic, publicLinks } from './DemoPublic'
import { RecordEditor, RecordList } from './DemoRecords'
import {
  collections,
  dashboard,
  initialRecords,
  workspaceLinks,
  type Collection,
  type DemoRecord,
} from './model'

export default function DemoWorkspace() {
  const [records, setRecords] = useState(initialRecords)
  const [events, setEvents] = useState<string[]>([])
  const [profile, setProfile] = useState('Sample coordinator')
  const [notifications, setNotifications] = useState(true)
  const [unread, setUnread] = useState<string[]>(['The sample workspace is ready.'])
  const [documents, setDocuments] = useState(['Sample project summary'])
  const location = useLocation()
  const navigate = useNavigate()
  const privateView =
    location.pathname === dashboard || location.pathname.startsWith(dashboard + '/')
  function log(message: string) {
    setEvents((old) => [message, ...old])
    if (notifications) setUnread((old) => [message, ...old])
  }
  function save(kind: Collection, row: DemoRecord) {
    setRecords((old) => ({ ...old, [kind]: [row, ...old[kind].filter((r) => r.id !== row.id)] }))
    log('Saved ' + row.id + ' · ' + row.name)
  }
  const kinds = Object.keys(collections) as Collection[]
  const tiles = (
    <div className="demo-tiles">
      {kinds.map((k) => (
        <Link to={dashboard + '/' + k} key={k}>
          <span>{collections[k].title}</span>
          <strong>{records[k].length}</strong>
        </Link>
      ))}
    </div>
  )
  const activity = events.length ? (
    <ol className="demo-log">
      {events.map((event, i) => (
        <li key={i}>{event}</li>
      ))}
    </ol>
  ) : (
    <p>Your changes will appear here.</p>
  )
  const secondary: Record<string, React.ReactNode> = {
    activity: <>{activity}</>,
    reports: (
      <>
        {tiles}
        <h2>Verification breakdown</h2>
        {collections.verifications.statuses.map((s) => (
          <div className="demo-stat" key={s}>
            <span>{s}</span>
            <strong>{records.verifications.filter((r) => r.status === s).length}</strong>
          </div>
        ))}
      </>
    ),
    notifications: (
      <>
        <p role="status">{unread.length} unread updates</p>
        {unread.length > 0 && (
          <>
            <ul className="demo-log">
              {unread.map((v, i) => (
                <li key={i}>{v}</li>
              ))}
            </ul>
            <Button onClick={() => setUnread([])}>Mark all as read</Button>
          </>
        )}
      </>
    ),
    settings: (
      <label className="demo-check">
        <input
          type="checkbox"
          checked={notifications}
          onChange={(e) => setNotifications(e.target.checked)}
        />{' '}
        Receive session activity notifications
      </label>
    ),
    users: (
      <div className="demo-stat">
        <span>{profile}</span>
        <span>Demo participant</span>
      </div>
    ),
    profile: (
      <>
        <p>Current profile · {profile}</p>
        <Link className="text-action" to="/demo/register">
          Change demo profile
        </Link>
      </>
    ),
    documents: (
      <>
        <p>Explore the document register using generated sample titles.</p>
        <ul className="demo-log">
          {documents.map((d) => (
            <li key={d}>{d}</li>
          ))}
        </ul>
        <Button
          onClick={() => {
            const label = 'Sample document ' + (documents.length + 1)
            setDocuments((old) => [...old, label])
            log('Added ' + label)
          }}
        >
          Add sample document
        </Button>
      </>
    ),
  }
  const links = Object.entries(
    privateView ? workspaceLinks : { home: 'Overview', ...publicLinks }
  ).map(([key, label]) => ({
    label,
    path: privateView
      ? key === 'dashboard'
        ? dashboard
        : dashboard + '/' + key
      : key === 'home'
        ? '/demo'
        : '/demo/' + key,
    end: key === 'dashboard' || key === 'home',
  }))
  const selected = links.find(
    (link) =>
      location.pathname === link.path ||
      (!link.end && location.pathname.startsWith(link.path + '/'))
  )
  return (
    <div className="demo-shell">
      <a className="skip-link" href="#demo-content">
        Skip to main content
      </a>
      <header className="demo-bar">
        <Link className="portal-brand" to="/demo">
          <BrandMark size="sm" />
        </Link>
        <span className="demo-mode">Simulated workspace</span>
        <ThemeToggle />
        <Link className="text-action" to="/">
          Exit demo
        </Link>
      </header>
      <div className="demo-layout">
        <label className="demo-mobile-nav">
          Demo navigation
          <select value={selected?.path ?? ''} onChange={(e) => navigate(e.target.value)}>
            {!selected && <option value="">Select page</option>}
            <option value={privateView ? '/demo' : dashboard}>
              {privateView ? 'Demo guide' : 'Open workspace'}
            </option>
            {links.map((link) => (
              <option key={link.path} value={link.path}>
                {link.label}
              </option>
            ))}
          </select>
        </label>
        <nav aria-label="Demo navigation">
          <Link className="demo-section-link" to={privateView ? '/demo' : dashboard}>
            {privateView ? 'Demo guide' : 'Open workspace'}
          </Link>
          {links.map((link) => (
            <NavLink key={link.path} end={link.end} to={link.path}>
              {link.label}
            </NavLink>
          ))}
        </nav>
        <main id="demo-content" tabIndex={-1} key={location.pathname}>
          <Routes>
            {['home', ...Object.keys(publicLinks)].map((key) => (
              <Route
                key={key}
                path={key === 'home' ? '/' : key}
                element={
                  <DemoPublic
                    page={key}
                    records={records.verifications}
                    enter={(name) => {
                      setProfile(name)
                      navigate(dashboard)
                    }}
                  />
                }
              />
            ))}
            <Route
              path="dashboard"
              element={
                <>
                  <h1>Workspace overview</h1>
                  <p>Sample records for this demo session.</p>
                  {tiles}
                  <h2>Recent activity</h2>
                  {activity}
                </>
              }
            />
            {kinds.map((k) => (
              <Route
                key={k}
                path={'dashboard/' + k}
                element={<RecordList kind={k} rows={records[k]} />}
              />
            ))}
            {kinds.flatMap((k) =>
              ['new', ':id'].map((s) => (
                <Route
                  key={k + s}
                  path={'dashboard/' + k + '/' + s}
                  element={<RecordEditor kind={k} rows={records[k]} save={(row) => save(k, row)} />}
                />
              ))
            )}
            {Object.entries(secondary).map(([key, content]) => (
              <Route
                key={key}
                path={'dashboard/' + key}
                element={
                  <>
                    <h1>{workspaceLinks[key as keyof typeof workspaceLinks]}</h1>
                    {content}
                  </>
                }
              />
            ))}
            <Route
              path="*"
              element={<DemoPublic page="missing" records={[]} enter={() => navigate(dashboard)} />}
            />
          </Routes>
        </main>
      </div>
    </div>
  )
}
