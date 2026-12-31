import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Input, Select } from '@/components/FormField'
import { Button } from '@/components/Button'
import { collections, dashboard, type DemoRecord } from './model'

const articles = {
  about: [
    'About the demo',
    'Explore how a governance team might track fictional organizations, reviews and requests.',
  ],
  features: [
    'Workspace features',
    'Create records, filter queues, change statuses and inspect the session activity log.',
  ],
  'how-it-works': [
    'How it works',
    'Open the workspace, choose a sample record and update its status. The activity view records your changes for this visit.',
  ],
  services: [
    'Sample services',
    'Explore organization registration, verification tracking and clarification requests.',
  ],
  privacy: [
    'Demo privacy',
    'Use fictional details. Demo records stay in browser memory and clear when you reload or leave the demo.',
  ],
  terms: [
    'Demo terms',
    'The examples are for product exploration. A simulated review represents no official approval.',
  ],
} as const
export const publicLinks = {
  ...Object.fromEntries(Object.entries(articles).map(([key, [title]]) => [key, title])),
  verify: 'Look up a verification',
  contact: 'Contact',
  faq: 'FAQ',
  login: 'Demo access',
  register: 'Create demo profile',
  'forgot-password': 'Password help',
}

export function DemoPublic({
  page,
  records,
  enter,
}: {
  page: string
  records: DemoRecord[]
  enter: (name: string) => void
}) {
  const [value, setValue] = useState('')
  const [result, setResult] = useState('')
  const article = Object.entries(articles).find(([k]) => k === page)?.[1]
  if (article)
    return (
      <>
        <h1>{article[0]}</h1>
        <p>{article[1]}</p>
        <Link className="text-action" to={dashboard}>
          Explore workspace
        </Link>
      </>
    )
  switch (page) {
    case 'home':
      return (
        <>
          <h1>Explore the simulated workspace</h1>
          <p>
            Work through a fictional review from organization registration to a recorded decision.
          </p>
          <Link className="portal-action" to={dashboard}>
            Open workspace
          </Link>
          <div className="demo-tiles">
            {Object.entries(collections).map(([key, info]) => (
              <Link key={key} to={dashboard + '/' + key}>
                {info.title}
              </Link>
            ))}
          </div>
        </>
      )
    case 'verify':
      return (
        <>
          <h1>Verification lookup</h1>
          <form
            className="demo-form"
            onSubmit={(e) => {
              e.preventDefault()
              const row = records.find((r) => r.id === value.trim().toUpperCase())
              setResult(row ? row.name + ' · ' + row.status : 'No matching demo verification.')
            }}
          >
            <Input
              id="demo-reference"
              label="Verification ID"
              hint="Try VER-001."
              required
              value={value}
              onChange={(e) => setValue(e.target.value)}
            />
            <Button type="submit">Look up record</Button>
            <p role="status">{result}</p>
          </form>
        </>
      )
    case 'login':
    case 'register':
      return (
        <>
          <h1>{page === 'login' ? 'Enter the demo' : 'Create a demo profile'}</h1>
          <p>Choose a fictional profile for this session. No credentials are required.</p>
          <form
            className="demo-form"
            onSubmit={(e) => {
              e.preventDefault()
              enter(value || 'Sample coordinator')
            }}
          >
            <Select
              label="Demo profile"
              id="demo-persona"
              value={value}
              onChange={(e) => setValue(e.target.value)}
            >
              <option value="">Sample coordinator</option>
              <option>Sample analyst</option>
            </Select>
            <Button type="submit">Open demo workspace</Button>
          </form>
        </>
      )
    case 'forgot-password':
      return (
        <>
          <h1>Demo password help</h1>
          <p>The simulation uses fictional profiles and requires no password or recovery email.</p>
          <Link className="text-action" to="/demo/login">
            Choose a demo profile
          </Link>
        </>
      )
    case 'contact':
      return (
        <>
          <h1>Contact simulation</h1>
          <form
            className="demo-form"
            onSubmit={(e) => {
              e.preventDefault()
              setResult('Message preview ready. No message has been sent.')
            }}
          >
            <Input
              label="Fictional message"
              id="demo-contact"
              required
              maxLength={240}
              value={value}
              onChange={(e) => {
                setValue(e.target.value)
                setResult('')
              }}
            />
            <Button type="submit">Preview message</Button>
            {result && (
              <p role="status">
                {result} {value}
              </p>
            )}
          </form>
        </>
      )
    case 'faq':
      return (
        <>
          <h1>Demo questions</h1>
          <details>
            <summary>How long do my changes last?</summary>
            <p>Changes last until you reload the page or leave the demo.</p>
          </details>
          <details>
            <summary>Where can I find published NGO disclosures?</summary>
            <Link className="text-action" to="/ngos">
              Visit the JANVISHWAS directory
            </Link>
          </details>
        </>
      )
    default:
      return (
        <>
          <h1>Demo page unavailable</h1>
          <Link to="/demo">Return to demo overview</Link>
        </>
      )
  }
}
