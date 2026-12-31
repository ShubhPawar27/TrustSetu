import { PageHeader } from '@/components/PageHeader'
import { useEffect, useState } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'
import {
  milestonesApi,
  projectsApi,
  reportsApi,
  type ProjectDetailDto,
  type ProjectMilestoneDto,
} from '@/lib/api'
import { useAuth } from '@/features/auth/AuthContext'
import { canManageNgoFinance, formatINR } from '@/lib/permissions'
import { Alert } from '@/components/Alert'
import { Badge } from '@/components/Badge'
import { Button } from '@/components/Button'
import { Card } from '@/components/Card'
import { DataTable, type TableColumn } from '@/components/DataTable'
import { ErrorPanel } from '@/components/ErrorPanel'
import { FinancialMetricTile } from '@/components/FinancialMetricTile'
import { Input, Select, Textarea } from '@/components/FormField'
import { LoadingSkeleton } from '@/components/LoadingSkeleton'
import { Modal } from '@/components/Modal'
import { EntityEvidenceSection } from '@/components/EntityEvidenceSection'

type ProjectAllocationRow = ProjectDetailDto['allocations'][number]

export function ProjectDetailPage() {
  const { organizationId, projectId } = useParams<{ organizationId: string; projectId: string }>()
  const location = useLocation()
  const { user } = useAuth()
  const orgId = organizationId || user?.organization_memberships?.[0]?.organization_id || ''
  const isReviewerRoute = location.pathname.startsWith('/review')
  const basePath = isReviewerRoute ? `/review/organizations/${orgId}` : `/dashboard/${orgId}`
  const canEdit = !isReviewerRoute && canManageNgoFinance(user, orgId)

  const [project, setProject] = useState<ProjectDetailDto | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [successMsg, setSuccessMsg] = useState<string | null>(null)

  const [showEdit, setShowEdit] = useState(false)
  const [saving, setSaving] = useState(false)
  const [editError, setEditError] = useState<string | null>(null)
  const [editForm, setEditForm] = useState({
    name: '',
    sector: '',
    operational_area: '',
    objectives: '',
    description: '',
    start_date: '',
    end_date: '',
    status: 'planned',
  })

  // P1 Project Milestones
  const [milestones, setMilestones] = useState<ProjectMilestoneDto[]>([])
  const [showAddMilestone, setShowAddMilestone] = useState(false)
  const [savingMilestone, setSavingMilestone] = useState(false)
  const [milestoneError, setMilestoneError] = useState<string | null>(null)
  const [milestoneForm, setMilestoneForm] = useState({
    title: '',
    description: '',
    planned_date: new Date().toISOString().slice(0, 10),
    status: 'planned',
    progress_percent: 0,
  })
  const [editingMilestone, setEditingMilestone] = useState<ProjectMilestoneDto | null>(null)
  const [editMilestoneForm, setEditMilestoneForm] = useState({
    status: 'in_progress',
    progress_percent: 50,
    actual_date: '',
    description: '',
  })

  useEffect(() => {
    if (!orgId || !projectId) {
      setError('Missing organization or project identifier.')
      setLoading(false)
      return
    }
    loadProject()
  }, [orgId, projectId])

  async function loadProject() {
    if (!orgId || !projectId) return
    setLoading(true)
    setError(null)
    try {
      const [res, msRes] = await Promise.all([
        projectsApi.get(orgId, projectId),
        milestonesApi.list(orgId, projectId).catch(() => ({ data: [] as ProjectMilestoneDto[] })),
      ])
      setProject(res.data)
      setMilestones(msRes.data)
      setEditForm({
        name: res.data.name,
        sector: res.data.sector,
        operational_area: res.data.operational_area || '',
        objectives: res.data.objectives || '',
        description: res.data.description || '',
        start_date: res.data.start_date,
        end_date: res.data.end_date || '',
        status: res.data.status,
      })
    } catch (err: any) {
      setError(err?.response?.data?.error?.message || 'Failed to load project details.')
    } finally {
      setLoading(false)
    }
  }

  async function handleSave(e: React.FormEvent) {
    e.preventDefault()
    if (!orgId || !projectId) return
    if (editForm.end_date && editForm.start_date && editForm.end_date < editForm.start_date) {
      setEditError('End date cannot be earlier than start date.')
      return
    }

    setSaving(true)
    setEditError(null)
    setSuccessMsg(null)
    try {
      await projectsApi.update(orgId, projectId, {
        name: editForm.name.trim(),
        sector: editForm.sector.trim(),
        operational_area: editForm.operational_area.trim(),
        objectives: editForm.objectives.trim(),
        description: editForm.description.trim(),
        start_date: editForm.start_date,
        end_date: editForm.end_date || null,
        status: editForm.status,
      })
      setShowEdit(false)
      setSuccessMsg('Project updated successfully.')
      await loadProject()
    } catch (err: any) {
      const detail = err?.response?.data?.error?.details?.[0]?.message
      setEditError(detail || err?.response?.data?.error?.message || 'Failed to update project.')
    } finally {
      setSaving(false)
    }
  }

  async function handleAddMilestone(e: React.FormEvent) {
    e.preventDefault()
    if (!orgId || !projectId) return
    setSavingMilestone(true)
    setMilestoneError(null)
    try {
      await milestonesApi.create(orgId, projectId, {
        title: milestoneForm.title.trim(),
        description: milestoneForm.description.trim() || null,
        planned_date: milestoneForm.planned_date,
        status: milestoneForm.status,
        progress_percent: Number(milestoneForm.progress_percent),
        progress_source_status: 'NGO_SUBMITTED',
      })
      setShowAddMilestone(false)
      setMilestoneForm({
        title: '',
        description: '',
        planned_date: new Date().toISOString().slice(0, 10),
        status: 'planned',
        progress_percent: 0,
      })
      setSuccessMsg('Project milestone recorded (tagged NGO_SUBMITTED).')
      await loadProject()
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { error?: { message?: string } } } })?.response?.data
        ?.error?.message
      setMilestoneError(msg || 'Failed to save milestone.')
    } finally {
      setSavingMilestone(false)
    }
  }

  async function handleUpdateMilestone(e: React.FormEvent) {
    e.preventDefault()
    if (!orgId || !projectId || !editingMilestone) return
    setSavingMilestone(true)
    setMilestoneError(null)
    try {
      await milestonesApi.update(orgId, projectId, editingMilestone.id, {
        status: editMilestoneForm.status,
        progress_percent: Number(editMilestoneForm.progress_percent),
        actual_date: editMilestoneForm.actual_date || null,
        description: editMilestoneForm.description.trim() || null,
      })
      setEditingMilestone(null)
      setSuccessMsg('Milestone progress updated.')
      await loadProject()
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { error?: { message?: string } } } })?.response?.data
        ?.error?.message
      setMilestoneError(msg || 'Failed to update milestone.')
    } finally {
      setSavingMilestone(false)
    }
  }

  if (loading) {
    return (
      <div className="page-layout space-y-4">
        <LoadingSkeleton className="h-10 w-72" />
        <LoadingSkeleton className="h-32" />
      </div>
    )
  }

  if (error && !project) {
    return (
      <div className="page-layout space-y-4">
        <Link to={`${basePath}/projects`} className="text-sm text-link hover:underline">
          ← Back to Projects
        </Link>
        <ErrorPanel message={error} />
      </div>
    )
  }

  if (!project) return null

  const allocColumns: Array<TableColumn<ProjectAllocationRow>> = [
    {
      key: 'grant',
      header: 'Grant Source',
      render: (row) => (
        <Link to={`${basePath}/grants/${row.grant_id}`} className="font-medium text-link hover:underline">
          {row.grant_name}
        </Link>
      ),
    },
    {
      key: 'category',
      header: 'Expenditure Category',
      render: (row) => <span className="font-medium">{row.category}</span>,
    },
    {
      key: 'effective_date',
      header: 'Effective Date',
      render: (row) => <span className="text-xs text-text-secondary">{row.effective_date}</span>,
    },
    {
      key: 'revision',
      header: 'Revision',
      render: (row) => <Badge label={`v${row.revision_number} CURRENT`} variant="info" />,
    },
    {
      key: 'amount',
      header: 'Allocated Amount (INR)',
      align: 'right',
      render: (row) => <span className="font-semibold">{formatINR(row.allocated_amount)}</span>,
    },
  ]

  return (
    <div className="page-layout space-y-6">
      <PageHeader className="flex flex-wrap items-start justify-between gap-4 border-b border-border-default pb-4">
        <div>
          <Link to={`${basePath}/projects`} className="text-xs font-medium text-link hover:underline">
            ← All Projects
          </Link>
          <div className="flex flex-wrap items-center gap-3 mt-1">
            <h1 className="text-h1 font-semibold text-text-primary">{project.name}</h1>
            <Badge
              label={project.status.toUpperCase()}
              variant={project.status === 'active' ? 'success' : 'info'}
            />
          </div>
          <p className="text-sm text-text-secondary mt-1">
            {project.sector}
            {project.operational_area ? ` · ${project.operational_area}` : ''} · {project.start_date} to{' '}
            {project.end_date ?? 'Ongoing'}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button
            variant="secondary"
            size="sm"
            onClick={() =>
              void reportsApi.downloadCsv(
                `/organizations/${orgId}/projects/${project.id}/export`,
                `project_${project.id}_report.csv`
              )
            }
          >
            Export Report (CSV)
          </Button>
          <Button
            variant="tertiary"
            size="sm"
            onClick={() =>
              void reportsApi.downloadJson(
                `/organizations/${orgId}/projects/${project.id}/export`,
                `project_${project.id}_report.json`
              )
            }
          >
            Export JSON
          </Button>
          {canEdit && (
            <Button variant="secondary" onClick={() => setShowEdit(true)}>
              Edit Project
            </Button>
          )}
        </div>
      </PageHeader>

      {successMsg && (
        <Alert variant="success" message={successMsg} onDismiss={() => setSuccessMsg(null)} />
      )}

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <FinancialMetricTile
          label="Total Current Allocated Budget"
          amount={project.total_allocated}
          subtitle="Sum of current grant allocations (INR)"
          emphasis="primary"
        />
        <FinancialMetricTile
          label="Linked Grants"
          countValue={project.grant_count}
          subtitle="Grants allocating funds to this project"
          emphasis="info"
        />
        <FinancialMetricTile
          label="Project Timeline"
          countValue={null}
          unavailableLabel={`${project.start_date} → ${project.end_date ?? 'Ongoing'}`}
          subtitle={`Last updated ${new Date(project.updated_at).toLocaleDateString('en-IN')}`}
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card title="Project Objectives">
          <p className="text-sm text-text-primary whitespace-pre-line">
            {project.objectives || 'No objectives recorded yet.'}
          </p>
        </Card>
        <Card title="Scope & Description">
          <p className="text-sm text-text-primary whitespace-pre-line">
            {project.description || 'No description recorded yet.'}
          </p>
        </Card>
      </div>

      <Card
        title="Grant Budget Allocations"
        subtitle="Current approved budget allocations linked to this project across grants"
      >
        <DataTable
          caption={`Current Allocations for ${project.name}`}
          unitLabel="INR (₹)"
          periodLabel={`${project.start_date} to ${project.end_date ?? 'Present'}`}
          columns={allocColumns}
          rows={project.allocations}
          keyExtractor={(r) => r.id}
          emptyMessage="No budget allocations have been assigned to this project yet. Open a Grant to allocate budget."
        />
      </Card>

      <Card
        title="Project Milestones &amp; Progress (P1)"
        subtitle="Self-reported NGO milestones are tagged NGO_SUBMITTED until independently reviewed"
        headerAction={
          canEdit ? (
            <Button size="sm" variant="primary" onClick={() => setShowAddMilestone(true)}>
              + Add Milestone
            </Button>
          ) : undefined
        }
      >
        {milestones.length === 0 ? (
          <p className="text-sm text-text-muted">No project milestones recorded yet.</p>
        ) : (
          <div className="space-y-3">
            {milestones.map((m) => (
              <div
                key={m.id}
                className="p-3.5 rounded-md border border-border-default bg-surface-subtle/30 flex flex-wrap items-center justify-between gap-3"
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-semibold text-sm text-text-primary">{m.title}</span>
                    <Badge
                      label={m.status.replace('_', ' ').toUpperCase()}
                      variant={m.status === 'completed' ? 'success' : m.status === 'delayed' ? 'warning' : 'info'}
                    />
                    <Badge label={m.progress_source_status} variant="default" />
                  </div>
                  {m.description && <p className="text-xs text-text-secondary">{m.description}</p>}
                  <p className="text-xs text-text-muted">
                    Planned: {m.planned_date}
                    {m.actual_date ? ` · Actual: ${m.actual_date}` : ''}
                  </p>
                </div>
                <div className="flex items-center gap-3">
                  <div className="text-right min-w-[110px]">
                    <span className="text-sm font-semibold text-text-primary">{m.progress_percent}%</span>
                    <div className="w-28 h-2 bg-border-default rounded-full overflow-hidden mt-1">
                      <div
                        className="h-full bg-brand-primary"
                        style={{ width: `${m.progress_percent}%` }}
                      />
                    </div>
                  </div>
                  {canEdit && (
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => {
                        setMilestoneError(null)
                        setEditingMilestone(m)
                        setEditMilestoneForm({
                          status: m.status,
                          progress_percent: m.progress_percent,
                          actual_date: m.actual_date || '',
                          description: m.description || '',
                        })
                      }}
                    >
                      Update
                    </Button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>

      <EntityEvidenceSection
        orgId={orgId}
        targetType="project"
        targetId={project.id}
        targetLabel={project.name}
        canEdit={canEdit}
        basePath={basePath}
      />

      <Modal
        isOpen={showAddMilestone}
        title="Add Project Milestone"
        onClose={() => setShowAddMilestone(false)}
      >
        <form onSubmit={handleAddMilestone} className="space-y-3">
          {milestoneError && <Alert variant="danger" message={milestoneError} />}
          <Input
            id="ms-title"
            label="Milestone Title"
            required
            value={milestoneForm.title}
            onChange={(e) => setMilestoneForm({ ...milestoneForm, title: e.target.value })}
          />
          <Textarea
            id="ms-desc"
            label="Description"
            value={milestoneForm.description}
            onChange={(e) => setMilestoneForm({ ...milestoneForm, description: e.target.value })}
          />
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            <Input
              id="ms-planned"
              label="Planned Date"
              type="date"
              required
              value={milestoneForm.planned_date}
              onChange={(e) => setMilestoneForm({ ...milestoneForm, planned_date: e.target.value })}
            />
            <Input
              id="ms-progress"
              label="Progress (%)"
              type="number"
              min={0}
              max={100}
              value={String(milestoneForm.progress_percent)}
              onChange={(e) =>
                setMilestoneForm({ ...milestoneForm, progress_percent: Number(e.target.value) || 0 })
              }
            />
          </div>
          <Select
            id="ms-status"
            label="Status"
            value={milestoneForm.status}
            onChange={(e) => setMilestoneForm({ ...milestoneForm, status: e.target.value })}
          >
            <option value="planned">Planned</option>
            <option value="in_progress">In Progress</option>
            <option value="completed">Completed</option>
            <option value="delayed">Delayed</option>
          </Select>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setShowAddMilestone(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" isLoading={savingMilestone}>
              Save Milestone
            </Button>
          </div>
        </form>
      </Modal>

      <Modal
        isOpen={showEdit}
        title="Edit Project"
        onClose={() => setShowEdit(false)}
        maxWidthClass="max-w-2xl"
      >
        <form onSubmit={handleSave} className="space-y-4">
          {editError && <Alert variant="danger" message={editError} />}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="md:col-span-2">
              <Input
                id="edit-project-name"
                label="Project Name"
                required
                value={editForm.name}
                onChange={(e) => setEditForm({ ...editForm, name: e.target.value })}
              />
            </div>
            <Input
              id="edit-project-sector"
              label="Sector"
              required
              value={editForm.sector}
              onChange={(e) => setEditForm({ ...editForm, sector: e.target.value })}
            />
            <Input
              id="edit-project-area"
              label="Operational Area"
              value={editForm.operational_area}
              onChange={(e) => setEditForm({ ...editForm, operational_area: e.target.value })}
            />
            <Input
              id="edit-project-start"
              label="Start Date"
              type="date"
              required
              value={editForm.start_date}
              onChange={(e) => setEditForm({ ...editForm, start_date: e.target.value })}
            />
            <Input
              id="edit-project-end"
              label="End Date"
              type="date"
              value={editForm.end_date}
              onChange={(e) => setEditForm({ ...editForm, end_date: e.target.value })}
            />
            <Select
              id="edit-project-status"
              label="Lifecycle Status"
              value={editForm.status}
              onChange={(e) => setEditForm({ ...editForm, status: e.target.value })}
            >
              <option value="planned">Planned</option>
              <option value="active">Active</option>
              <option value="suspended">Suspended</option>
              <option value="completed">Completed</option>
              <option value="closed">Closed</option>
            </Select>
            <div className="md:col-span-2">
              <Textarea
                id="edit-project-objectives"
                label="Objectives"
                value={editForm.objectives}
                onChange={(e) => setEditForm({ ...editForm, objectives: e.target.value })}
              />
            </div>
            <div className="md:col-span-2">
              <Textarea
                id="edit-project-description"
                label="Description"
                value={editForm.description}
                onChange={(e) => setEditForm({ ...editForm, description: e.target.value })}
              />
            </div>
          </div>
          <div className="flex justify-end gap-3 pt-4 border-t border-border-default">
            <Button variant="secondary" onClick={() => setShowEdit(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" isLoading={saving} loadingText="Saving…">
              Save Changes
            </Button>
          </div>
        </form>
      </Modal>

      <Modal
        isOpen={Boolean(editingMilestone)}
        onClose={() => setEditingMilestone(null)}
        title={`Update Milestone: ${editingMilestone?.title ?? ''}`}
        description="Record verified progress percentage, completion status, and actual completion date."
      >
        <form onSubmit={handleUpdateMilestone} className="space-y-4">
          {milestoneError && <Alert variant="danger" message={milestoneError} />}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <Select
              id="ms-edit-status"
              label="Milestone Status"
              value={editMilestoneForm.status}
              onChange={(e) => setEditMilestoneForm({ ...editMilestoneForm, status: e.target.value })}
            >
              <option value="planned">Planned</option>
              <option value="in_progress">In Progress</option>
              <option value="completed">Completed</option>
              <option value="delayed">Delayed</option>
              <option value="cancelled">Cancelled</option>
            </Select>
            <Input
              id="ms-edit-progress"
              label="Progress Percent (0–100)"
              type="number"
              min={0}
              max={100}
              required
              value={String(editMilestoneForm.progress_percent)}
              onChange={(e) =>
                setEditMilestoneForm({ ...editMilestoneForm, progress_percent: Number(e.target.value) })
              }
            />
            <Input
              id="ms-edit-actual-date"
              label="Actual Date (optional)"
              type="date"
              value={editMilestoneForm.actual_date}
              onChange={(e) =>
                setEditMilestoneForm({ ...editMilestoneForm, actual_date: e.target.value })
              }
            />
          </div>
          <Textarea
            id="ms-edit-desc"
            label="Progress Notes"
            value={editMilestoneForm.description}
            onChange={(e) =>
              setEditMilestoneForm({ ...editMilestoneForm, description: e.target.value })
            }
          />
          <div className="flex justify-end gap-3 pt-3 border-t border-border-default">
            <Button variant="secondary" type="button" onClick={() => setEditingMilestone(null)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" isLoading={savingMilestone}>
              Save Progress
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  )
}
