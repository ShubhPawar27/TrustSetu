import { PageHeader } from '@/components/PageHeader'
import { useEffect, useState } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'
import { projectsApi, type ProjectDto } from '@/lib/api'
import { useAuth } from '@/features/auth/AuthContext'
import { canManageNgoFinance, formatINR } from '@/lib/permissions'
import { Alert } from '@/components/Alert'
import { Badge } from '@/components/Badge'
import { Button } from '@/components/Button'
import { DataTable, type TableColumn } from '@/components/DataTable'
import { EmptyState } from '@/components/EmptyState'
import { ErrorPanel } from '@/components/ErrorPanel'
import { Input, Select, Textarea } from '@/components/FormField'
import { LoadingSkeleton } from '@/components/LoadingSkeleton'
import { Modal } from '@/components/Modal'
import { Pagination } from '@/components/Pagination'

function statusBadgeVariant(status: string): 'default' | 'success' | 'warning' | 'danger' | 'info' {
  switch (status) {
    case 'active':
      return 'success'
    case 'planned':
      return 'info'
    case 'suspended':
      return 'warning'
    case 'completed':
      return 'default'
    case 'closed':
      return 'danger'
    default:
      return 'default'
  }
}

export function ProjectsPage() {
  const { organizationId } = useParams<{ organizationId: string }>()
  const location = useLocation()
  const { user } = useAuth()
  const orgId = organizationId || user?.organization_memberships?.[0]?.organization_id || ''
  const isReviewerRoute = location.pathname.startsWith('/review')
  const basePath = isReviewerRoute ? `/review/organizations/${orgId}` : `/dashboard/${orgId}`
  const canEdit = !isReviewerRoute && canManageNgoFinance(user, orgId)

  const [projects, setProjects] = useState<ProjectDto[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [successMsg, setSuccessMsg] = useState<string | null>(null)

  // Filters & pagination
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [sectorFilter, setSectorFilter] = useState('')
  const [page, setPage] = useState(1)
  const [meta, setMeta] = useState({ page: 1, page_size: 20, total: 0, total_pages: 0 })

  // Create modal state
  const [showCreate, setShowCreate] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)
  const [form, setForm] = useState({
    name: '',
    sector: '',
    operational_area: '',
    objectives: '',
    description: '',
    start_date: '',
    end_date: '',
    status: 'planned' as 'planned' | 'active',
  })

  useEffect(() => {
    if (!orgId) {
      setError('No organization context available.')
      setLoading(false)
      return
    }
    loadProjects()
  }, [orgId, page, statusFilter, sectorFilter, search])

  async function loadProjects() {
    setLoading(true)
    setError(null)
    try {
      const res = await projectsApi.list(orgId, {
        search: search.trim() || undefined,
        status: statusFilter || undefined,
        sector: sectorFilter.trim() || undefined,
        page,
        page_size: 20,
      })
      setProjects(res.data)
      if (res.meta) setMeta(res.meta)
    } catch (err: any) {
      setError(err?.response?.data?.error?.message || 'Could not load projects.')
    } finally {
      setLoading(false)
    }
  }

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault()
    if (!orgId) return
    if (form.end_date && form.start_date && form.end_date < form.start_date) {
      setFormError('End date cannot be earlier than start date.')
      return
    }

    setSubmitting(true)
    setFormError(null)
    setSuccessMsg(null)
    try {
      await projectsApi.create(orgId, {
        name: form.name.trim(),
        sector: form.sector.trim(),
        operational_area: form.operational_area.trim() || undefined,
        objectives: form.objectives.trim() || undefined,
        description: form.description.trim() || undefined,
        start_date: form.start_date,
        end_date: form.end_date || null,
        status: form.status,
      })
      setShowCreate(false)
      setForm({
        name: '',
        sector: '',
        operational_area: '',
        objectives: '',
        description: '',
        start_date: '',
        end_date: '',
        status: 'planned',
      })
      setSuccessMsg('Project created successfully.')
      setPage(1)
      await loadProjects()
    } catch (err: any) {
      const detailMsg = err?.response?.data?.error?.details?.[0]?.message
      setFormError(detailMsg || err?.response?.data?.error?.message || 'Failed to create project.')
    } finally {
      setSubmitting(false)
    }
  }

  const columns: Array<TableColumn<ProjectDto>> = [
    {
      key: 'name',
      header: 'Project',
      render: (p) => (
        <div>
          <Link
            to={`${basePath}/projects/${p.id}`}
            className="font-medium text-link hover:underline"
          >
            {p.name}
          </Link>
          {p.operational_area && (
            <p className="text-xs text-text-muted mt-0.5">{p.operational_area}</p>
          )}
        </div>
      ),
    },
    {
      key: 'sector',
      header: 'Sector',
      render: (p) => <span className="text-text-secondary">{p.sector}</span>,
    },
    {
      key: 'period',
      header: 'Period',
      render: (p) => (
        <span className="text-xs text-text-secondary whitespace-nowrap">
          {p.start_date} {p.end_date ? `to ${p.end_date}` : '(Ongoing)'}
        </span>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      render: (p) => <Badge label={p.status.toUpperCase()} variant={statusBadgeVariant(p.status)} />,
    },
    {
      key: 'allocated',
      header: 'Allocated Budget (INR)',
      align: 'right',
      render: (p) => (
        <div>
          <span className="font-medium">{formatINR(p.total_allocated)}</span>
          <p className="text-[11px] text-text-muted">
            {p.grant_count} {p.grant_count === 1 ? 'grant' : 'grants'}
          </p>
        </div>
      ),
    },
    {
      key: 'actions',
      header: 'Details',
      align: 'right',
      render: (p) => (
        <Link
          to={`${basePath}/projects/${p.id}`}
          className="text-xs font-medium text-link hover:underline"
        >
          View →
        </Link>
      ),
    },
  ]

  return (
    <div className="page-layout space-y-6">
      <PageHeader className="flex flex-wrap items-center justify-between gap-4 border-b border-border-default pb-4">
        <div>
          <h1 className="text-h1 font-semibold text-text-primary">Projects</h1>
          <p className="mt-1 text-sm text-text-secondary">
            Manage operational projects, timelines, sectors, and linked grant budget allocations.
          </p>
        </div>
        {canEdit && (
          <Button variant="primary" onClick={() => setShowCreate(true)}>
            + Create Project
          </Button>
        )}
      </PageHeader>

      {successMsg && (
        <Alert variant="success" message={successMsg} onDismiss={() => setSuccessMsg(null)} />
      )}
      {error && <ErrorPanel message={error} />}

      {/* Search & Filters */}
      <div className="bg-surface-card border border-border-default rounded-lg p-4 grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-3">
        <Input
          id="project-search"
          label="Search projects"
          placeholder="Name, sector, or area…"
          value={search}
          onChange={(e) => {
            setPage(1)
            setSearch(e.target.value)
          }}
        />
        <Input
          id="project-sector-filter"
          label="Sector filter"
          placeholder="e.g. Water, Education"
          value={sectorFilter}
          onChange={(e) => {
            setPage(1)
            setSectorFilter(e.target.value)
          }}
        />
        <Select
          id="project-status-filter"
          label="Status"
          value={statusFilter}
          onChange={(e) => {
            setPage(1)
            setStatusFilter(e.target.value)
          }}
        >
          <option value="">All statuses</option>
          <option value="planned">Planned</option>
          <option value="active">Active</option>
          <option value="suspended">Suspended</option>
          <option value="completed">Completed</option>
          <option value="closed">Closed</option>
        </Select>
        <div className="flex items-end">
          <Button
            variant="secondary"
            className="w-full"
            onClick={() => {
              setSearch('')
              setSectorFilter('')
              setStatusFilter('')
              setPage(1)
            }}
          >
            Reset Filters
          </Button>
        </div>
      </div>

      {/* Table / Loading / Empty */}
      {loading ? (
        <div className="space-y-3">
          <LoadingSkeleton className="h-12" />
          <LoadingSkeleton className="h-12" />
          <LoadingSkeleton className="h-12" />
        </div>
      ) : error && projects.length === 0 ? null : projects.length === 0 ? (
        <div className="bg-surface-card border border-border-default rounded-lg">
          <EmptyState
            title="No projects found"
            description={
              search || statusFilter || sectorFilter
                ? 'No projects match your current filters.'
                : 'No projects added yet. Create a project to link grant allocations.'
            }
          />
        </div>
      ) : (
        <div className="space-y-4">
          <DataTable
            caption="Organization Projects"
            unitLabel="INR (₹)"
            columns={columns}
            rows={projects}
            keyExtractor={(p) => p.id}
          />
          <Pagination
            page={meta.page}
            pageSize={meta.page_size}
            total={meta.total}
            totalPages={meta.total_pages}
            onPageChange={setPage}
          />
        </div>
      )}

      {/* Create Project Modal */}
      <Modal
        isOpen={showCreate}
        title="Create Project"
        description="Enter project details, sector, operational area, and reporting timeline."
        onClose={() => setShowCreate(false)}
        maxWidthClass="max-w-2xl"
      >
        <form onSubmit={handleCreate} className="space-y-4">
          {formError && <Alert variant="danger" message={formError} />}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="md:col-span-2">
              <Input
                id="create-project-name"
                label="Project Name"
                required
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                placeholder="e.g. Clean Drinking Water Access Program"
              />
            </div>
            <Input
              id="create-project-sector"
              label="Sector"
              required
              value={form.sector}
              onChange={(e) => setForm({ ...form, sector: e.target.value })}
              placeholder="e.g. Rural Water & Sanitation"
            />
            <Input
              id="create-project-area"
              label="Operational Area"
              value={form.operational_area}
              onChange={(e) => setForm({ ...form, operational_area: e.target.value })}
              placeholder="e.g. Amravati District (10 Villages)"
            />
            <Input
              id="create-project-start"
              label="Start Date"
              type="date"
              required
              value={form.start_date}
              onChange={(e) => setForm({ ...form, start_date: e.target.value })}
            />
            <Input
              id="create-project-end"
              label="End Date"
              type="date"
              value={form.end_date}
              onChange={(e) => setForm({ ...form, end_date: e.target.value })}
            />
            <Select
              id="create-project-status"
              label="Initial Status"
              value={form.status}
              onChange={(e) => setForm({ ...form, status: e.target.value as 'planned' | 'active' })}
            >
              <option value="planned">Planned</option>
              <option value="active">Active</option>
            </Select>
            <div className="md:col-span-2">
              <Textarea
                id="create-project-objectives"
                label="Project Objectives"
                value={form.objectives}
                onChange={(e) => setForm({ ...form, objectives: e.target.value })}
                placeholder="Key measurable objectives and target beneficiaries..."
              />
            </div>
            <div className="md:col-span-2">
              <Textarea
                id="create-project-description"
                label="Description"
                value={form.description}
                onChange={(e) => setForm({ ...form, description: e.target.value })}
                placeholder="Detailed scope of project activities..."
              />
            </div>
          </div>
          <div className="flex justify-end gap-3 pt-4 border-t border-border-default">
            <Button variant="secondary" onClick={() => setShowCreate(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" isLoading={submitting} loadingText="Creating…">
              Create Project
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  )
}
