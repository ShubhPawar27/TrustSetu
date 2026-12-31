import { useState, type FormEvent } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom'
import { Badge } from '@/components/Badge'
import { Button } from '@/components/Button'
import { Pagination } from '@/components/Pagination'
import { DataTable } from '@/components/DataTable'
import { Input, Select, Textarea } from '@/components/FormField'
import { collections, dashboard, type Collection, type DemoRecord } from './model'

interface Props {
  kind: Collection
  rows: DemoRecord[]
  save: (row: DemoRecord) => void
}
export function RecordList({ kind, rows }: Omit<Props, 'save'>) {
  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState('')
  const [page, setPage] = useState(1)
  const pageSize = 10
  const [sort, setSort] = useState('recent')
  const info = collections[kind]
  const matches = rows.filter(
    (row) =>
      (!filter || row.status === filter) &&
      (row.id + ' ' + row.name).toLowerCase().includes(search.trim().toLowerCase())
  )
  if (sort === 'name') matches.sort((a, b) => a.name.localeCompare(b.name))
  return (
    <>
      <div className="demo-heading">
        <h1>{info.title}</h1>
        <Link className="portal-action" to={dashboard + '/' + kind + '/new'}>
          New {info.singular}
        </Link>
      </div>
      <div className="demo-filters">
        <Input
          id="record-search"
          label="Search by name or ID"
          type="search"
          value={search}
          onChange={(e) => {
            setSearch(e.target.value)
            setPage(1)
          }}
        />
        <Select
          id="record-status"
          label="Status"
          value={filter}
          onChange={(e) => {
            setFilter(e.target.value)
            setPage(1)
          }}
        >
          <option value="">All statuses</option>
          {info.statuses.map((s) => (
            <option key={s}>{s}</option>
          ))}
        </Select>
        <Select
          id="record-sort"
          label="Order"
          value={sort}
          onChange={(e) => {
            setSort(e.target.value)
            setPage(1)
          }}
        >
          <option value="recent">Recently updated</option>
          <option value="name">Name A–Z</option>
        </Select>
      </div>
      <p role="status">{matches.length} matching records</p>
      <DataTable
        caption={info.title}
        rows={matches.slice((page - 1) * pageSize, page * pageSize)}
        keyExtractor={(r) => r.id}
        emptyMessage="No matching records. Adjust your search or create a record."
        columns={[
          {
            key: 'name',
            header: 'Name',
            render: (r) => (
              <Link className="text-action" to={dashboard + '/' + kind + '/' + r.id}>
                {r.name}
              </Link>
            ),
          },
          { key: 'id', header: 'Reference', render: (r) => r.id },
          {
            key: 'status',
            header: 'Status',
            render: (r) => <Badge label={r.status} variant="info" />,
          },
        ]}
      />
      {matches.length > pageSize && (
        <Pagination
          page={page}
          pageSize={pageSize}
          total={matches.length}
          totalPages={Math.ceil(matches.length / pageSize)}
          onPageChange={setPage}
        />
      )}
    </>
  )
}

export function RecordEditor({ kind, rows, save }: Props) {
  const { id } = useParams()
  const item = rows.find((r) => r.id === id)
  const info = collections[kind]
  const [name, setName] = useState(item?.name ?? '')
  const [description, setDescription] = useState(item?.description ?? '')
  const [status, setStatus] = useState<string>(item?.status ?? info.statuses[0])
  const location = useLocation()
  const [message, setMessage] = useState(
    location.state?.saved === true ? 'Saved in this demo session.' : ''
  )
  const navigate = useNavigate()
  if (id && !item)
    return (
      <>
        <h1>Record unavailable</h1>
        <Link className="text-action" to={dashboard + '/' + kind}>
          Back to {info.title.toLowerCase()}
        </Link>
      </>
    )
  function submit(event: FormEvent) {
    event.preventDefault()
    if (!name.trim()) {
      setMessage('Enter a record name.')
      return
    }
    const recordId = id ?? info.prefix + '-' + String(rows.length + 1).padStart(3, '0')
    save({ id: recordId, name: name.trim(), description: description.trim(), status })
    setMessage('Saved in this demo session.')
    navigate(dashboard + '/' + kind + '/' + recordId, { replace: !id, state: { saved: true } })
  }
  return (
    <>
      <Link className="text-action" to={dashboard + '/' + kind}>
        {info.title}
      </Link>
      <h1>{item?.name ?? 'New ' + info.singular}</h1>
      {item && <p>Reference {item.id}</p>}
      <form className="demo-form" onSubmit={submit}>
        <Input
          id="demo-name"
          label="Record name"
          maxLength={100}
          required
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
        <Textarea
          id="demo-description"
          label="Description"
          maxLength={600}
          value={description}
          onChange={(e) => setDescription(e.target.value)}
        />
        <Select
          id="demo-status"
          label="Status"
          value={status}
          onChange={(e) => setStatus(e.target.value)}
        >
          {info.statuses.map((s) => (
            <option key={s}>{s}</option>
          ))}
        </Select>
        <div className="flex items-center gap-4">
          <Button type="submit">Save {info.singular}</Button>
          <Link to={dashboard + '/' + kind}>Cancel</Link>
        </div>
        <p role="status">{message}</p>
      </form>
    </>
  )
}
