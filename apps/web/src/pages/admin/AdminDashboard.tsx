import { Modal } from '@/components/Modal'
import { PageHeader } from '@/components/PageHeader'
import { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'
import {
  adminApi,
  adminReviewCasesApi,
  dataSourcesApi,
  organizationsApi,
  type AdminReviewCaseDto,
  type AdminSummaryDto,
  type AdminUserDto,
  type DataSourceDto,
  type OrganizationDto,
  type ReviewerAssignmentDto,
} from '@/lib/api'
import { LoadingSkeleton } from '@/components/LoadingSkeleton'
import { Badge } from '@/components/Badge'
import { useAuth } from '@/features/auth/AuthContext'

type AdminTab = 'overview' | 'users' | 'onboarding' | 'platform_roles' | 'reviewers'

export function AdminDashboard() {
  const { user: currentUser } = useAuth()
  const [activeTab, setActiveTab] = useState<AdminTab>('users')

  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [successMsg, setSuccessMsg] = useState<string | null>(null)

  // Users Tab State
  const [users, setUsers] = useState<AdminUserDto[]>([])
  const [adminSummary, setAdminSummary] = useState<AdminSummaryDto | null>(null)
  const [adminMetrics, setAdminMetrics] = useState<Record<string, unknown> | null>(null)
  const [dataSources, setDataSources] = useState<DataSourceDto[]>([])
  const [showProvisionModal, setShowProvisionModal] = useState(false)
  const [provisionEmail, setProvisionEmail] = useState('')
  const [provisionName, setProvisionName] = useState('')
  const [provisionPassword, setProvisionPassword] = useState('')
  const [provisioning, setProvisioning] = useState(false)

  // NGO Onboarding State
  const [orgs, setOrgs] = useState<OrganizationDto[]>([])
  const [onboardingForm, setOnboardingForm] = useState({
    name: '',
    organization_type: 'Society',
    state: '',
    district: '',
    sector: '',
    description: '',
    contact_email: '',
    admin_user_id: '',
  })
  const [creatingOrg, setCreatingOrg] = useState(false)

  // Reviewers & Case Assignments State
  const [reviewerAssignments, setReviewerAssignments] = useState<ReviewerAssignmentDto[]>([])
  const [adminCases, setAdminCases] = useState<AdminReviewCaseDto[]>([])
  const [caseAssigneeSelections, setCaseAssigneeSelections] = useState<Record<string, string>>({})
  const [assigningCaseId, setAssigningCaseId] = useState<string | null>(null)
  const [showAssignReviewerModal, setShowAssignReviewerModal] = useState(false)
  const [reviewerUserId, setReviewerUserId] = useState('')
  const [reviewerOrgId, setReviewerOrgId] = useState('')
  const [reviewerScope, setReviewerScope] = useState<'organization' | 'grant' | 'project'>('organization')
  const [assigningReviewer, setAssigningReviewer] = useState(false)

  // Platform Roles State
  const [selectedUserId, setSelectedUserId] = useState('')
  const [roleToAssign, setRoleToAssign] = useState<'PLATFORM_ADMIN' | 'PUBLICATION_MODERATOR'>('PUBLICATION_MODERATOR')
  const [assigningRole, setAssigningRole] = useState(false)

  useEffect(() => {
    loadTabData(activeTab)
  }, [activeTab])

  async function loadTabData(tab: AdminTab) {
    setLoading(true)
    setError(null)
    try {
      if (tab === 'overview') {
        const [sumRes, metRes, dsRes] = await Promise.all([
          adminApi.getSummary?.().catch(() => null) ?? Promise.resolve(null),
          adminApi.getMetrics?.().catch(() => null) ?? Promise.resolve(null),
          dataSourcesApi.list?.().catch(() => null) ?? Promise.resolve(null),
        ])
        setAdminSummary(sumRes?.data ?? null)
        setAdminMetrics(metRes?.data ?? null)
        setDataSources(dsRes?.data ?? [])
      } else if (tab === 'users' || tab === 'platform_roles') {
        const res = await adminApi.listUsers()
        setUsers(res.data)
      } else if (tab === 'onboarding') {
        const [orgsRes, usersRes] = await Promise.all([
          organizationsApi.list(),
          adminApi.listUsers(),
        ])
        setOrgs(orgsRes.data)
        setUsers(usersRes.data)
      } else if (tab === 'reviewers') {
        const [revRes, orgsRes, usersRes, casesRes] = await Promise.all([
          adminApi.listReviewerAssignments(),
          organizationsApi.list(),
          adminApi.listUsers(),
          adminReviewCasesApi.list({ page: 1, page_size: 50 }),
        ])
        setReviewerAssignments(revRes.data)
        setOrgs(orgsRes.data)
        setUsers(usersRes.data)
        setAdminCases(casesRes.data)
        const initialSel: Record<string, string> = {}
        casesRes.data.forEach((c) => {
          if (c.assigned_reviewer_user_id) initialSel[c.id] = c.assigned_reviewer_user_id
        })
        setCaseAssigneeSelections(initialSel)
      }
    } catch (err: any) {
      setError(err?.response?.data?.error?.message || 'Failed to load administration data.')
    } finally {
      setLoading(false)
    }
  }

  // Provision User
  async function handleProvisionUser(e: React.FormEvent) {
    e.preventDefault()
    setProvisioning(true)
    setError(null)
    setSuccessMsg(null)
    try {
      await adminApi.provisionUser(
        provisionEmail.trim(),
        provisionName.trim(),
        provisionPassword.trim() || undefined
      )
      setShowProvisionModal(false)
      setProvisionEmail('')
      setProvisionName('')
      setProvisionPassword('')
      setSuccessMsg('User provisioned successfully.')
      await loadTabData('users')
    } catch (err: any) {
      setError(err?.response?.data?.error?.message || 'Failed to provision user.')
    } finally {
      setProvisioning(false)
    }
  }

  // Toggle user active status
  async function handleToggleStatus(userId: string, currentStatus: string) {
    const newStatus = currentStatus === 'active' ? 'disabled' : 'active'
    setError(null)
    setSuccessMsg(null)
    try {
      await adminApi.updateUserStatus(userId, newStatus)
      setSuccessMsg(`User status updated to ${newStatus}.`)
      await loadTabData('users')
    } catch (err: any) {
      setError(err?.response?.data?.error?.message || 'Failed to update user status.')
    }
  }

  // Create NGO
  async function handleCreateOrg(e: React.FormEvent) {
    e.preventDefault()
    setCreatingOrg(true)
    setError(null)
    setSuccessMsg(null)
    try {
      await organizationsApi.create({
        ...onboardingForm,
        name: onboardingForm.name.trim(),
        state: onboardingForm.state.trim(),
        district: onboardingForm.district.trim(),
        sector: onboardingForm.sector.trim(),
      })
      setOnboardingForm({
        name: '',
        organization_type: 'Society',
        state: '',
        district: '',
        sector: '',
        description: '',
        contact_email: '',
        admin_user_id: '',
      })
      setSuccessMsg('NGO onboarded successfully with initial administrator assigned.')
      await loadTabData('onboarding')
    } catch (err: any) {
      setError(err?.response?.data?.error?.message || 'Failed to onboard NGO.')
    } finally {
      setCreatingOrg(false)
    }
  }

  // Assign Reviewer
  async function handleAssignReviewer(e: React.FormEvent) {
    e.preventDefault()
    if (!reviewerUserId || !reviewerOrgId) return
    setAssigningReviewer(true)
    setError(null)
    setSuccessMsg(null)
    try {
      await adminApi.createReviewerAssignment({
        reviewer_user_id: reviewerUserId,
        organization_id: reviewerOrgId,
        scope_type: reviewerScope,
      })
      setShowAssignReviewerModal(false)
      setReviewerUserId('')
      setReviewerOrgId('')
      setSuccessMsg('Reviewer scope assignment created.')
      await loadTabData('reviewers')
    } catch (err: any) {
      setError(err?.response?.data?.error?.message || 'Failed to create reviewer assignment.')
    } finally {
      setAssigningReviewer(false)
    }
  }

  // Revoke Reviewer Assignment
  async function handleRevokeReviewer(assignmentId: string) {
    if (!confirm('Revoke this reviewer assignment?')) return
    setError(null)
    setSuccessMsg(null)
    try {
      await adminApi.revokeReviewerAssignment(assignmentId)
      setSuccessMsg('Reviewer assignment revoked.')
      await loadTabData('reviewers')
    } catch (err: any) {
      setError(err?.response?.data?.error?.message || 'Failed to revoke assignment.')
    }
  }

  // Assign Reviewer to Review Case
  async function handleAssignCaseReviewer(caseId: string) {
    const targetReviewer = caseAssigneeSelections[caseId]
    if (!targetReviewer) return
    setAssigningCaseId(caseId)
    setError(null)
    setSuccessMsg(null)
    try {
      await adminReviewCasesApi.assign(caseId, { reviewer_user_id: targetReviewer })
      setSuccessMsg('Scoped reviewer assigned to review case.')
      await loadTabData('reviewers')
    } catch (err: any) {
      setError(err?.response?.data?.error?.message || 'Failed to assign reviewer to case.')
    } finally {
      setAssigningCaseId(null)
    }
  }

  // Assign Platform Role
  async function handleAssignPlatformRole(e: React.FormEvent) {
    e.preventDefault()
    if (!selectedUserId) return
    setAssigningRole(true)
    setError(null)
    setSuccessMsg(null)
    try {
      await adminApi.assignPlatformRole(selectedUserId, roleToAssign)
      setSuccessMsg(`Platform role ${roleToAssign} assigned.`)
      setSelectedUserId('')
      await loadTabData('platform_roles')
    } catch (err: any) {
      setError(err?.response?.data?.error?.message || 'Failed to assign platform role.')
    } finally {
      setAssigningRole(false)
    }
  }

  return (
    <div className="page-layout max-w-6xl">
      <PageHeader className="border-b border-border-default pb-4 mb-6">
        <h1 className="text-h1 font-semibold text-text-primary">Platform Administration</h1>
        <p className="text-sm text-text-secondary mt-1">
          Authorized control plane for user provisioning, NGO onboarding, and governance.
        </p>

        {/* Tab Navigation */}
        <div role="group" aria-label="Administration sections" className="flex flex-wrap gap-2 mt-6">
          {(
            [
              ['overview', 'Platform Overview'],
              ['users', 'Users & Accounts'],
              ['onboarding', 'NGO Onboarding'],
              ['platform_roles', 'Platform Roles'],
              ['reviewers', 'Reviewer Assignments'],
            ] as const
          ).map(([key, label]) => (
            <button
              key={key}
              aria-pressed={activeTab === key}
                onClick={() => setActiveTab(key)}
              className={`pb-2 px-1 text-sm font-medium border-b-2 transition-colors ${
                activeTab === key
                  ? 'border-brand-primary text-brand-primary'
                  : 'border-transparent text-text-muted hover:text-text-primary'
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </PageHeader>

      {successMsg && (
        <div role="status" className="p-4 mb-6 bg-status-success/10 border border-status-success text-status-success rounded text-sm">
          {successMsg}
        </div>
      )}

      {error && (
        <div role="alert" className="p-4 mb-6 bg-status-danger/10 border border-status-danger text-status-danger rounded text-sm">
          {error}
        </div>
      )}

      {loading ? (
        <LoadingSkeleton />
      ) : activeTab === 'overview' ? (
        <div className="space-y-6">
          {adminSummary ? (
            <>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                <div className="p-4 rounded-lg bg-surface-card border border-border-default">
                  <p className="text-xs font-semibold text-text-muted uppercase">Accounts</p>
                  <p className="text-h2 font-semibold text-text-primary mt-1">{adminSummary.users.total}</p>
                  <p className="text-xs text-text-secondary mt-1">
                    Active: {adminSummary.users.active} · Disabled: {adminSummary.users.disabled}
                  </p>
                </div>
                <div className="p-4 rounded-lg bg-surface-card border border-border-default">
                  <p className="text-xs font-semibold text-text-muted uppercase">Organizations</p>
                  <p className="text-h2 font-semibold text-text-primary mt-1">{adminSummary.organizations.total}</p>
                  <p className="text-xs text-text-secondary mt-1">
                    Real-World: {adminSummary.organizations.real_world} · Synthetic Demo: {adminSummary.organizations.synthetic_demo}
                  </p>
                </div>
                <div className="p-4 rounded-lg bg-surface-card border border-border-default">
                  <p className="text-xs font-semibold text-text-muted uppercase">Review Governance</p>
                  <p className="text-h2 font-semibold text-text-primary mt-1">{adminSummary.review_cases.total}</p>
                  <p className="text-xs text-text-secondary mt-1">
                    Active Assignments: {adminSummary.reviewer_assignments.active} · Open/Clarification:{' '}
                    {adminSummary.review_cases.open + adminSummary.review_cases.clarification_requested}
                  </p>
                </div>
                <div className="p-4 rounded-lg bg-surface-card border border-border-default">
                  <p className="text-xs font-semibold text-text-muted uppercase">JANVISHWAS &amp; Data Sources</p>
                  <p className="text-h2 font-semibold text-text-primary mt-1">{adminSummary.public_disclosures.published}</p>
                  <p className="text-xs text-text-secondary mt-1">
                    Published Disclosures · Active Sources: {adminSummary.data_sources.active}/{adminSummary.data_sources.total}
                  </p>
                </div>
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                <div className="bg-surface-card border border-border-default rounded-lg p-5 space-y-3">
                  <div className="flex items-center justify-between">
                    <h2 className="text-sm font-semibold text-text-primary">External Data Sources Health</h2>
                    <Link to="/admin/integrations" className="text-xs text-link hover:underline">
                      Open Integrations →
                    </Link>
                  </div>
                  {dataSources.length === 0 ? (
                    <p className="text-xs text-text-muted">No data sources registered.</p>
                  ) : (
                    <div className="divide-y divide-border-default text-xs">
                      {dataSources.slice(0, 8).map((ds) => (
                        <div key={ds.source_key} className="py-2 flex items-center justify-between gap-2">
                          <div>
                            <p className="font-medium text-text-primary">{ds.display_name}</p>
                            <p className="text-text-muted">{ds.category} · {ds.data_origin}</p>
                          </div>
                          <Badge
                            label={ds.status}
                            variant={ds.status === 'active' ? 'success' : 'warning'}
                          />
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                <div className="bg-surface-card border border-border-default rounded-lg p-5 space-y-3">
                  <div className="flex items-center justify-between">
                    <h2 className="text-sm font-semibold text-text-primary">Recent Governance Audit Trail</h2>
                    <Link to="/admin/ai-ops" className="text-xs text-link hover:underline">
                      AI Operations →
                    </Link>
                  </div>
                  {adminSummary.recent_governance_events.length === 0 ? (
                    <p className="text-xs text-text-muted">No governance audit events recorded yet.</p>
                  ) : (
                    <div className="divide-y divide-border-default text-xs">
                      {adminSummary.recent_governance_events.map((ev) => (
                        <div key={ev.id} className="py-2 flex items-center justify-between gap-2">
                          <div>
                            <span className="font-medium text-text-primary">{ev.event_type}</span>
                            <span className="text-text-muted ml-2">({ev.entity_type})</span>
                          </div>
                          <span className="text-text-muted">{new Date(ev.created_at).toLocaleString()}</span>
                        </div>
                      ))}
                    </div>
                  )}
                  {adminMetrics && (
                    <div className="pt-2 border-t border-border-default text-[11px] text-text-muted">
                      Process telemetry loaded · Keys: {Object.keys(adminMetrics).join(', ') || 'active'}
                    </div>
                  )}
                </div>
              </div>
            </>
          ) : (
            <p className="text-sm text-text-muted">Platform governance overview unavailable.</p>
          )}
        </div>
      ) : activeTab === 'users' ? (
        <div>
          <div className="flex justify-between items-center mb-4">
            <p className="text-sm text-text-secondary">All registered platform and organization users.</p>
            <button
              onClick={() => setShowProvisionModal(true)}
              className="px-3 py-2 text-sm font-medium bg-brand-primary text-white rounded hover:bg-brand-primary/90"
            >
              + Provision User Account
            </button>
          </div>

          <div className="bg-surface-card border border-border-default rounded-lg overflow-hidden">
            <table className="w-full text-left text-sm">
              <thead className="bg-surface-subtle border-b border-border-default text-xs font-semibold text-text-muted uppercase">
                <tr>
                  <th className="px-6 py-3">Display Name &amp; Email</th>
                  <th className="px-6 py-3">Status</th>
                  <th className="px-6 py-3">Last Sign-In</th>
                  <th className="px-6 py-3">Created</th>
                  <th className="px-6 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border-default">
                {users.map((u) => (
                  <tr key={u.id} className="hover:bg-surface-subtle/50 transition-colors">
                    <td className="px-6 py-4">
                      <p className="font-medium text-text-primary">{u.display_name}</p>
                      <p className="text-xs text-text-muted mt-0.5">{u.email}</p>
                      <p className="text-[10px] text-text-muted font-mono">{u.id}</p>
                    </td>
                    <td className="px-6 py-4">
                      <Badge
                        label={u.status}
                        variant={u.status === 'active' ? 'success' : 'danger'}
                      />
                    </td>
                    <td className="px-6 py-4 text-xs text-text-secondary">
                      {u.last_login_at ? new Date(u.last_login_at).toLocaleString() : 'Never'}
                    </td>
                    <td className="px-6 py-4 text-xs text-text-secondary">
                      {new Date(u.created_at).toLocaleDateString()}
                    </td>
                    <td className="px-6 py-4 text-right">
                      {u.id !== currentUser?.id && (
                        <button
                          onClick={() => handleToggleStatus(u.id, u.status)}
                          className={`text-xs hover:underline ${
                            u.status === 'active' ? 'text-status-danger' : 'text-status-success'
                          }`}
                        >
                          {u.status === 'active' ? 'Disable Account' : 'Activate Account'}
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : activeTab === 'onboarding' ? (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
          <div className="lg:col-span-1 bg-surface-card border border-border-default rounded-lg p-6">
            <h2 className="text-h3 font-semibold text-text-primary mb-2">Onboard New NGO</h2>
            <p className="text-xs text-text-secondary mb-6">
              Create an official NGO entity and immediately bind its primary NGO Administrator.
            </p>

            <form onSubmit={handleCreateOrg} className="space-y-4">
              <div>
                <label htmlFor="admindashboard-legal-organization-name-1" className="block text-xs font-semibold text-text-secondary uppercase mb-1">
                  Legal Organization Name
                </label>
                <input id="admindashboard-legal-organization-name-1"
                  type="text"
                  required
                  value={onboardingForm.name}
                  onChange={(e) => setOnboardingForm({ ...onboardingForm, name: e.target.value })}
                  placeholder="e.g. Grameen Kalyan Foundation"
                  className="w-full px-3 py-2 bg-surface-card border border-border-default rounded text-sm text-text-primary focus:outline-brand-primary"
                />
              </div>

              <div>
                <label htmlFor="admindashboard-entity-type-2" className="block text-xs font-semibold text-text-secondary uppercase mb-1">
                  Entity Type
                </label>
                <select id="admindashboard-entity-type-2"
                  value={onboardingForm.organization_type}
                  onChange={(e) => setOnboardingForm({ ...onboardingForm, organization_type: e.target.value })}
                  className="w-full px-3 py-2 bg-surface-card border border-border-default rounded text-sm text-text-primary focus:outline-brand-primary"
                >
                  <option value="Society">Society</option>
                  <option value="Trust">Trust</option>
                  <option value="Section 8 Company">Section 8 Company</option>
                </select>
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label htmlFor="admindashboard-state-3" className="block text-xs font-semibold text-text-secondary uppercase mb-1">State</label>
                  <input id="admindashboard-state-3"
                    type="text"
                    required
                    value={onboardingForm.state}
                    onChange={(e) => setOnboardingForm({ ...onboardingForm, state: e.target.value })}
                    placeholder="e.g. Odisha"
                    className="w-full px-3 py-2 bg-surface-card border border-border-default rounded text-sm text-text-primary focus:outline-brand-primary"
                  />
                </div>
                <div>
                  <label htmlFor="admindashboard-district-4" className="block text-xs font-semibold text-text-secondary uppercase mb-1">District</label>
                  <input id="admindashboard-district-4"
                    type="text"
                    required
                    value={onboardingForm.district}
                    onChange={(e) => setOnboardingForm({ ...onboardingForm, district: e.target.value })}
                    placeholder="e.g. Mayurbhanj"
                    className="w-full px-3 py-2 bg-surface-card border border-border-default rounded text-sm text-text-primary focus:outline-brand-primary"
                  />
                </div>
              </div>

              <div>
                <label htmlFor="admindashboard-sector-5" className="block text-xs font-semibold text-text-secondary uppercase mb-1">Sector</label>
                <input id="admindashboard-sector-5"
                  type="text"
                  required
                  value={onboardingForm.sector}
                  onChange={(e) => setOnboardingForm({ ...onboardingForm, sector: e.target.value })}
                  placeholder="e.g. Livelihoods & Sanitation"
                  className="w-full px-3 py-2 bg-surface-card border border-border-default rounded text-sm text-text-primary focus:outline-brand-primary"
                />
              </div>

              <div>
                <label htmlFor="admindashboard-first-ngo-administrator-user-6" className="block text-xs font-semibold text-text-secondary uppercase mb-1">
                  First NGO Administrator (User)
                </label>
                <select id="admindashboard-first-ngo-administrator-user-6"
                  required
                  value={onboardingForm.admin_user_id}
                  onChange={(e) => setOnboardingForm({ ...onboardingForm, admin_user_id: e.target.value })}
                  className="w-full px-3 py-2 bg-surface-card border border-border-default rounded text-sm text-text-primary focus:outline-brand-primary"
                >
                  <option value="">Select provisioned user...</option>
                  {users.map((u) => (
                    <option key={u.id} value={u.id}>
                      {u.display_name} ({u.email})
                    </option>
                  ))}
                </select>
              </div>

              <button
                type="submit"
                disabled={creatingOrg}
                className="w-full mt-4 py-2 px-4 bg-brand-primary text-white text-sm font-medium rounded hover:bg-brand-primary/90 disabled:opacity-50"
              >
                {creatingOrg ? 'Onboarding...' : 'Onboard Organization'}
              </button>
            </form>
          </div>

          <div className="lg:col-span-2">
            <h2 className="text-h3 font-semibold text-text-primary mb-4">Registered Organizations ({orgs.length})</h2>
            <div className="bg-surface-card border border-border-default rounded-lg overflow-hidden">
              <table className="w-full text-left text-sm">
                <thead className="bg-surface-subtle border-b border-border-default text-xs font-semibold text-text-muted uppercase">
                  <tr>
                    <th className="px-6 py-3">Organization</th>
                    <th className="px-6 py-3">Location</th>
                    <th className="px-6 py-3">Sector</th>
                    <th className="px-6 py-3">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border-default">
                  {orgs.map((o) => (
                    <tr key={o.id} className="hover:bg-surface-subtle/50 transition-colors">
                      <td className="px-6 py-4">
                        <p className="font-medium text-text-primary">{o.name}</p>
                        <p className="text-xs text-text-muted">{o.organization_type}</p>
                      </td>
                      <td className="px-6 py-4 text-xs text-text-secondary">
                        {o.district}, {o.state}
                      </td>
                      <td className="px-6 py-4 text-xs text-text-secondary">{o.sector}</td>
                      <td className="px-6 py-4">
                        <Badge
                          label={o.profile_status}
                          variant={o.profile_status === 'submitted' ? 'success' : 'default'}
                        />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      ) : activeTab === 'platform_roles' ? (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
          <div className="bg-surface-card border border-border-default rounded-lg p-6">
            <h2 className="text-h3 font-semibold text-text-primary mb-2">Assign Platform Role</h2>
            <p className="text-xs text-text-secondary mb-6">
              Grant privileged administrative or moderation rights.
            </p>

            <form onSubmit={handleAssignPlatformRole} className="space-y-4">
              <div>
                <label htmlFor="admindashboard-target-user-7" className="block text-xs font-semibold text-text-secondary uppercase mb-1">
                  Target User
                </label>
                <select id="admindashboard-target-user-7"
                  required
                  value={selectedUserId}
                  onChange={(e) => setSelectedUserId(e.target.value)}
                  className="w-full px-3 py-2 bg-surface-card border border-border-default rounded text-sm text-text-primary focus:outline-brand-primary"
                >
                  <option value="">Select user...</option>
                  {users.map((u) => (
                    <option key={u.id} value={u.id}>
                      {u.display_name} ({u.email})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="admindashboard-platform-role-8" className="block text-xs font-semibold text-text-secondary uppercase mb-1">
                  Platform Role
                </label>
                <select id="admindashboard-platform-role-8"
                  value={roleToAssign}
                  onChange={(e) => setRoleToAssign(e.target.value as any)}
                  className="w-full px-3 py-2 bg-surface-card border border-border-default rounded text-sm text-text-primary focus:outline-brand-primary"
                >
                  <option value="PUBLICATION_MODERATOR">PUBLICATION_MODERATOR (Reviews &amp; Public Disclosures)</option>
                  <option value="PLATFORM_ADMIN">PLATFORM_ADMIN (Full Platform Management)</option>
                </select>
              </div>

              <button
                type="submit"
                disabled={assigningRole}
                className="w-full mt-4 py-2 px-4 bg-brand-primary text-white text-sm font-medium rounded hover:bg-brand-primary/90 disabled:opacity-50"
              >
                {assigningRole ? 'Assigning...' : 'Assign Role'}
              </button>
            </form>
          </div>
        </div>
      ) : (
        <div>
          <div className="flex justify-between items-center mb-4">
            <p className="text-sm text-text-secondary">Authorized external and institutional reviewers.</p>
            <button
              onClick={() => setShowAssignReviewerModal(true)}
              className="px-3 py-2 text-sm font-medium bg-brand-primary text-white rounded hover:bg-brand-primary/90"
            >
              + Create Reviewer Assignment
            </button>
          </div>

          <div className="bg-surface-card border border-border-default rounded-lg overflow-hidden">
            <table className="w-full text-left text-sm">
              <thead className="bg-surface-subtle border-b border-border-default text-xs font-semibold text-text-muted uppercase">
                <tr>
                  <th className="px-6 py-3">Reviewer User ID</th>
                  <th className="px-6 py-3">Target Organization ID</th>
                  <th className="px-6 py-3">Scope Type</th>
                  <th className="px-6 py-3">Assigned Date</th>
                  <th className="px-6 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border-default">
                {reviewerAssignments.length === 0 ? (
                  <tr>
                    <td colSpan={5} className="px-6 py-8 text-center text-text-muted">
                      No reviewer assignments found.
                    </td>
                  </tr>
                ) : (
                  reviewerAssignments.map((ra) => (
                    <tr key={ra.id} className="hover:bg-surface-subtle/50 transition-colors">
                      <td className="px-6 py-4 font-mono text-xs">{ra.reviewer_user_id}</td>
                      <td className="px-6 py-4 font-mono text-xs">{ra.organization_id}</td>
                      <td className="px-6 py-4">
                        <Badge label={ra.scope_type.toUpperCase()} variant="info" />
                      </td>
                      <td className="px-6 py-4 text-xs text-text-secondary">
                        {new Date(ra.created_at).toLocaleDateString()}
                      </td>
                      <td className="px-6 py-4 text-right">
                        {!ra.revoked_at ? (
                          <button
                            onClick={() => handleRevokeReviewer(ra.id)}
                            className="text-xs text-status-danger hover:underline"
                          >
                            Revoke Assignment
                          </button>
                        ) : (
                          <span className="text-xs text-text-muted">Revoked</span>
                        )}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>

          {/* Review Case Assignment Governance Panel (Non-financial metadata only) */}
          <div className="mt-8 space-y-3">
            <div>
              <h2 className="text-h3 font-semibold text-text-primary">
                Review Case Assignments ({adminCases.length})
              </h2>
              <p className="text-xs text-text-secondary">
                Assign open GrantTrace review cases to active reviewers holding covering scope
                (Platform Admins cannot view private financial amounts or evidence).
              </p>
            </div>
            <div className="bg-surface-card border border-border-default rounded-lg overflow-hidden">
              <table className="w-full text-left text-sm">
                <thead className="bg-surface-subtle border-b border-border-default text-xs font-semibold text-text-muted uppercase">
                  <tr>
                    <th className="px-4 py-3">Organization &amp; Grant</th>
                    <th className="px-4 py-3">Rule / Scope Req.</th>
                    <th className="px-4 py-3">Case Status</th>
                    <th className="px-4 py-3">Current Assignee</th>
                    <th className="px-4 py-3 text-right">Assign Scoped Reviewer</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border-default">
                  {adminCases.length === 0 ? (
                    <tr>
                      <td colSpan={5} className="px-4 py-8 text-center text-text-muted">
                        No review cases opened yet.
                      </td>
                    </tr>
                  ) : (
                    adminCases.map((c) => {
                      const isClosed = Boolean(c.closed_at)
                      const eligibleReviewers = reviewerAssignments.filter(
                        (ra) =>
                          !ra.revoked_at &&
                          ra.organization_id === c.organization_id &&
                          (ra.scope_type === 'organization' ||
                            (ra.scope_type === 'grant' && ra.grant_id === c.grant_id) ||
                            (!c.requires_grant_or_org_scope &&
                              ra.scope_type === 'project' &&
                              Boolean(ra.project_id) &&
                              c.project_ids.includes(ra.project_id!)))
                      )
                      const distinctReviewerIds = Array.from(
                        new Set(eligibleReviewers.map((r) => r.reviewer_user_id))
                      )
                      const userLookup = Object.fromEntries(users.map((u) => [u.id, u]))
                      return (
                        <tr key={c.id} className="hover:bg-surface-subtle/50">
                          <td className="px-4 py-3">
                            <p className="font-medium text-text-primary">{c.organization_name}</p>
                            <p className="text-xs text-text-secondary">{c.grant_name}</p>
                          </td>
                          <td className="px-4 py-3">
                            <Badge label={c.rule_code} variant="warning" />
                            <p className="text-[11px] text-text-muted mt-1">
                              {c.requires_grant_or_org_scope ? 'Requires Grant/Org scope' : 'Project scope eligible'}
                            </p>
                          </td>
                          <td className="px-4 py-3">
                            <Badge label={c.status.toUpperCase()} variant="info" />
                          </td>
                          <td className="px-4 py-3 text-xs text-text-secondary">
                            {c.assigned_reviewer_name || 'Unassigned'}
                          </td>
                          <td className="px-4 py-3 text-right">
                            {isClosed ? (
                              <span className="text-xs text-text-muted">Finalized</span>
                            ) : (
                              <div className="inline-flex items-center gap-2">
                                <select
                                  aria-label={`Select reviewer for case ${c.id}`}
                                  value={caseAssigneeSelections[c.id] || ''}
                                  onChange={(e) =>
                                    setCaseAssigneeSelections((prev) => ({
                                      ...prev,
                                      [c.id]: e.target.value,
                                    }))
                                  }
                                  className="px-2 py-1 text-xs border border-border-default rounded bg-surface-card text-text-primary"
                                >
                                  <option value="">Select eligible reviewer...</option>
                                  {distinctReviewerIds.map((uid) => {
                                    const u = userLookup[uid]
                                    return (
                                      <option key={uid} value={uid}>
                                        {u ? `${u.display_name} (${u.email})` : uid}
                                      </option>
                                    )
                                  })}
                                </select>
                                <button
                                  type="button"
                                  disabled={
                                    assigningCaseId === c.id || !caseAssigneeSelections[c.id]
                                  }
                                  onClick={() => void handleAssignCaseReviewer(c.id)}
                                  className="px-2.5 py-1 text-xs font-medium bg-brand-primary text-white rounded hover:bg-brand-primary/90 disabled:opacity-50"
                                >
                                  {assigningCaseId === c.id ? 'Assigning...' : 'Assign'}
                                </button>
                              </div>
                            )}
                          </td>
                        </tr>
                      )
                    })
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* Provision User Modal */}
      {showProvisionModal && (
        <Modal isOpen title="Provision User Account" onClose={() => setShowProvisionModal(false)} maxWidthClass="max-w-md">
          <div className="space-y-4">
            <p className="text-xs text-text-secondary mb-4">
              Authorized provisioning. No public self-registration is permitted.
            </p>

            <form onSubmit={handleProvisionUser} className="space-y-4">
              <div>
                <label htmlFor="admindashboard-full-name-display-name-9" className="block text-xs font-semibold text-text-secondary uppercase mb-1">
                  Full Name / Display Name
                </label>
                <input id="admindashboard-full-name-display-name-9"
                  type="text"
                  required
                  placeholder="e.g. Dr. Rajesh Mehra"
                  value={provisionName}
                  onChange={(e) => setProvisionName(e.target.value)}
                  className="w-full px-3 py-2 bg-surface-card border border-border-default rounded text-sm text-text-primary focus:outline-brand-primary"
                />
              </div>

              <div>
                <label htmlFor="admindashboard-official-email-address-10" className="block text-xs font-semibold text-text-secondary uppercase mb-1">
                  Official Email Address
                </label>
                <input id="admindashboard-official-email-address-10"
                  type="email"
                  required
                  placeholder="name@organization.org"
                  value={provisionEmail}
                  onChange={(e) => setProvisionEmail(e.target.value)}
                  className="w-full px-3 py-2 bg-surface-card border border-border-default rounded text-sm text-text-primary focus:outline-brand-primary"
                />
              </div>

              <div>
                <label htmlFor="admindashboard-initial-password-optional-11" className="block text-xs font-semibold text-text-secondary uppercase mb-1">
                  Initial Password (Optional)
                </label>
                <input id="admindashboard-initial-password-optional-11"
                  type="password"
                  placeholder="Leave empty to generate secure random"
                  value={provisionPassword}
                  onChange={(e) => setProvisionPassword(e.target.value)}
                  className="w-full px-3 py-2 bg-surface-card border border-border-default rounded text-sm text-text-primary focus:outline-brand-primary"
                />
              </div>

              <div className="flex items-center justify-end gap-3 pt-4 border-t border-border-default mt-6">
                <button
                  type="button"
                  onClick={() => setShowProvisionModal(false)}
                  className="px-4 py-2 text-sm border border-border-default rounded text-text-secondary hover:bg-surface-subtle"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={provisioning}
                  className="px-4 py-2 text-sm bg-brand-primary text-white rounded hover:bg-brand-primary/90 disabled:opacity-50"
                >
                  {provisioning ? 'Provisioning...' : 'Provision Account'}
                </button>
              </div>
            </form>
          </div>
        </Modal>
      )}

      {/* Reviewer Modal */}
      {showAssignReviewerModal && (
        <Modal isOpen title="Assign Reviewer Scope" onClose={() => setShowAssignReviewerModal(false)} maxWidthClass="max-w-md">
          <div className="space-y-4">
            <form onSubmit={handleAssignReviewer} className="space-y-4">
              <div>
                <label htmlFor="admindashboard-reviewer-user-12" className="block text-xs font-semibold text-text-secondary uppercase mb-1">
                  Reviewer User
                </label>
                <select id="admindashboard-reviewer-user-12"
                  required
                  value={reviewerUserId}
                  onChange={(e) => setReviewerUserId(e.target.value)}
                  className="w-full px-3 py-2 bg-surface-card border border-border-default rounded text-sm text-text-primary focus:outline-brand-primary"
                >
                  <option value="">Select reviewer user...</option>
                  {users.map((u) => (
                    <option key={u.id} value={u.id}>
                      {u.display_name} ({u.email})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="admindashboard-target-organization-13" className="block text-xs font-semibold text-text-secondary uppercase mb-1">
                  Target Organization
                </label>
                <select id="admindashboard-target-organization-13"
                  required
                  value={reviewerOrgId}
                  onChange={(e) => setReviewerOrgId(e.target.value)}
                  className="w-full px-3 py-2 bg-surface-card border border-border-default rounded text-sm text-text-primary focus:outline-brand-primary"
                >
                  <option value="">Select organization...</option>
                  {orgs.map((o) => (
                    <option key={o.id} value={o.id}>
                      {o.name} ({o.state})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="admindashboard-scope-14" className="block text-xs font-semibold text-text-secondary uppercase mb-1">Scope</label>
                <select id="admindashboard-scope-14"
                  value={reviewerScope}
                  onChange={(e) => setReviewerScope(e.target.value as any)}
                  className="w-full px-3 py-2 bg-surface-card border border-border-default rounded text-sm text-text-primary focus:outline-brand-primary"
                >
                  <option value="organization">Organization-wide Scope</option>
                </select>
              </div>

              <div className="flex items-center justify-end gap-3 pt-4 border-t border-border-default mt-6">
                <button
                  type="button"
                  onClick={() => setShowAssignReviewerModal(false)}
                  className="px-4 py-2 text-sm border border-border-default rounded text-text-secondary hover:bg-surface-subtle"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={assigningReviewer}
                  className="px-4 py-2 text-sm bg-brand-primary text-white rounded hover:bg-brand-primary/90 disabled:opacity-50"
                >
                  {assigningReviewer ? 'Assigning...' : 'Assign Reviewer'}
                </button>
              </div>
            </form>
          </div>
        </Modal>
      )}
    </div>
  )
}
