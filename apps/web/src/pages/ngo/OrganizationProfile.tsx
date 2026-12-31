import { PageHeader } from '@/components/PageHeader'
import { useState, useEffect } from 'react'
import { useParams, Link } from 'react-router-dom'
import {
  organizationsApi,
  type OrganizationDto,
  type OrganizationProfileSummaryDto,
} from '@/lib/api'
import { useAuth } from '@/features/auth/AuthContext'
import { formatINR, isNgoAdmin } from '@/lib/permissions'
import { LoadingSkeleton } from '@/components/LoadingSkeleton'
import { ErrorPanel } from '@/components/ErrorPanel'
import { Badge } from '@/components/Badge'
import { Alert } from '@/components/Alert'

export function OrganizationProfile() {
  const { organizationId } = useParams<{ organizationId: string }>()
  const { user } = useAuth()
  const orgId = organizationId || user?.organization_memberships?.[0]?.organization_id

  const [org, setOrg] = useState<OrganizationDto | null>(null)
  const [summary, setSummary] = useState<OrganizationProfileSummaryDto | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [editing, setEditing] = useState(false)
  const [saving, setSaving] = useState(false)
  const [successMsg, setSuccessMsg] = useState<string | null>(null)

  const [formData, setFormData] = useState({
    name: '',
    sector: '',
    state: '',
    district: '',
    description: '',
    contact_email: '',
    registration_reference: '',
    darpan_id: '',
    registration_number: '',
    registration_type: '',
    registration_date: '',
    fcra_status: '',
    fcra_registration_number: '',
    address_line: '',
    pincode: '',
  })

  const canEdit = orgId ? isNgoAdmin(user, orgId) : false

  useEffect(() => {
    if (!orgId) {
      setError('No organization selected.')
      setLoading(false)
      return
    }
    loadOrg(orgId)
  }, [orgId])

  async function loadOrg(id: string) {
    setLoading(true)
    setError(null)
    try {
      const [orgRes, summaryRes] = await Promise.all([
        organizationsApi.get(id),
        organizationsApi.getProfileSummary(id).catch(() => null),
      ])
      const o = orgRes.data
      setOrg(o)
      if (summaryRes?.data) setSummary(summaryRes.data)
      setFormData({
        name: o.name,
        sector: o.sector,
        state: o.state,
        district: o.district,
        description: o.description || '',
        contact_email: o.contact_email || '',
        registration_reference: o.registration_reference || '',
        darpan_id: o.darpan_id || '',
        registration_number: o.registration_number || '',
        registration_type: o.registration_type || '',
        registration_date: o.registration_date || '',
        fcra_status: o.fcra_status || '',
        fcra_registration_number: o.fcra_registration_number || '',
        address_line: o.address_line || '',
        pincode: o.pincode || '',
      })
    } catch (err: any) {
      setError(err?.response?.data?.error?.message || 'Failed to load organization profile.')
    } finally {
      setLoading(false)
    }
  }

  async function handleSave(e: React.FormEvent) {
    e.preventDefault()
    if (!orgId) return
    setSaving(true)
    setError(null)
    setSuccessMsg(null)
    try {
      const res = await organizationsApi.update(orgId, {
        description: formData.description,
        sector: formData.sector,
        state: formData.state,
        district: formData.district,
        contact_email: formData.contact_email || undefined,
        registration_reference: formData.registration_reference || undefined,
        darpan_id: formData.darpan_id || undefined,
        registration_number: formData.registration_number || undefined,
        registration_type: formData.registration_type || undefined,
        registration_date: formData.registration_date || undefined,
        fcra_status: formData.fcra_status || undefined,
        fcra_registration_number: formData.fcra_registration_number || undefined,
        address_line: formData.address_line || undefined,
        pincode: formData.pincode || undefined,
      })
      setOrg(res.data)
      setEditing(false)
      setSuccessMsg('Organization profile updated successfully.')
      void loadOrg(orgId)
    } catch (err: any) {
      setError(err?.response?.data?.error?.message || 'Failed to update profile.')
    } finally {
      setSaving(false)
    }
  }

  if (loading) {
    return (
      <div className="page-layout max-w-4xl">
        <LoadingSkeleton />
      </div>
    )
  }

  if (error && !org) {
    return (
      <div className="page-layout max-w-4xl">
        <ErrorPanel message={error} />
      </div>
    )
  }

  if (!org) return null

  return (
    <div className="page-layout max-w-4xl">
      <PageHeader className="flex items-center justify-between border-b border-border-default pb-4 mb-6">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="text-h1 font-semibold text-text-primary">{org.name}</h1>
            <Badge
              label={org.profile_status.toUpperCase()}
              variant={org.profile_status === 'submitted' ? 'success' : 'default'}
            />
          </div>
          <p className="text-sm text-text-secondary mt-1">
            {org.organization_type} &bull; {org.state}, {org.district} &bull; {org.sector}
          </p>
        </div>
        <div className="flex items-center gap-3">
          <Link
            to={`/dashboard/${org.id}/members`}
            className="px-3 py-2 text-sm font-medium border border-border-default text-text-primary rounded hover:bg-surface-subtle"
          >
            Manage Team
          </Link>
          {canEdit && !editing && (
            <button
              onClick={() => setEditing(true)}
              className="px-3 py-2 text-sm font-medium bg-brand-primary text-white rounded hover:bg-brand-primary/90"
            >
              Edit Profile
            </button>
          )}
        </div>
      </PageHeader>

      {successMsg && (
        <div className="mb-6">
          <Alert variant="success" message={successMsg} onDismiss={() => setSuccessMsg(null)} />
        </div>
      )}

      {error && (
        <div className="mb-6">
          <Alert variant="danger" message={error} onDismiss={() => setError(null)} />
        </div>
      )}

      {editing ? (
        <form onSubmit={handleSave} className="space-y-6 bg-surface-card p-6 rounded-lg border border-border-default">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label htmlFor="organizationprofile-organization-name-1" className="block text-sm font-medium text-text-secondary mb-1">Organization Name</label>
              <input id="organizationprofile-organization-name-1"
                type="text"
                disabled
                value={formData.name}
                className="w-full px-3 py-2 bg-surface-subtle border border-border-default rounded text-text-muted cursor-not-allowed text-sm"
              />
              <p className="text-xs text-text-muted mt-1">Contact Platform Admin to change official legal name.</p>
            </div>
            <div>
              <label htmlFor="organizationprofile-registration-reference-2" className="block text-sm font-medium text-text-secondary mb-1">Registration Reference</label>
              <input id="organizationprofile-registration-reference-2"
                type="text"
                value={formData.registration_reference}
                onChange={(e) => setFormData({ ...formData, registration_reference: e.target.value })}
                className="w-full px-3 py-2 bg-surface-card border border-border-default rounded text-text-primary text-sm focus:outline-brand-primary"
                placeholder="e.g. Society Reg No / DARPAN ID"
              />
            </div>
            <div>
              <label htmlFor="organizationprofile-darpan-id" className="block text-sm font-medium text-text-secondary mb-1">NGO DARPAN ID</label>
              <input id="organizationprofile-darpan-id"
                type="text"
                value={formData.darpan_id}
                onChange={(e) => setFormData({ ...formData, darpan_id: e.target.value })}
                className="w-full px-3 py-2 bg-surface-card border border-border-default rounded text-text-primary text-sm focus:outline-brand-primary"
                placeholder="e.g. MH/2021/0284910"
              />
            </div>
            <div>
              <label htmlFor="organizationprofile-reg-num" className="block text-sm font-medium text-text-secondary mb-1">Registration Number</label>
              <input id="organizationprofile-reg-num"
                type="text"
                value={formData.registration_number}
                onChange={(e) => setFormData({ ...formData, registration_number: e.target.value })}
                className="w-full px-3 py-2 bg-surface-card border border-border-default rounded text-text-primary text-sm focus:outline-brand-primary"
              />
            </div>
            <div>
              <label htmlFor="organizationprofile-reg-type" className="block text-sm font-medium text-text-secondary mb-1">Registration Type</label>
              <input id="organizationprofile-reg-type"
                type="text"
                value={formData.registration_type}
                onChange={(e) => setFormData({ ...formData, registration_type: e.target.value })}
                className="w-full px-3 py-2 bg-surface-card border border-border-default rounded text-text-primary text-sm focus:outline-brand-primary"
                placeholder="Trust / Society / Section-8"
              />
            </div>
            <div>
              <label htmlFor="organizationprofile-reg-date" className="block text-sm font-medium text-text-secondary mb-1">Registration Date</label>
              <input id="organizationprofile-reg-date"
                type="date"
                value={formData.registration_date}
                onChange={(e) => setFormData({ ...formData, registration_date: e.target.value })}
                className="w-full px-3 py-2 bg-surface-card border border-border-default rounded text-text-primary text-sm focus:outline-brand-primary"
              />
            </div>
            <div>
              <label htmlFor="organizationprofile-fcra-status" className="block text-sm font-medium text-text-secondary mb-1">Source-reported FCRA Status</label>
              <select id="organizationprofile-fcra-status"
                value={formData.fcra_status}
                onChange={(e) => setFormData({ ...formData, fcra_status: e.target.value })}
                className="w-full px-3 py-2 bg-surface-card border border-border-default rounded text-text-primary text-sm focus:outline-brand-primary"
              >
                <option value="">Verification Pending / Not Specified</option>
                <option value="active">Active</option>
                <option value="prior_permission">Prior Permission</option>
                <option value="not_applicable">Not Applicable</option>
                <option value="expired">Expired</option>
                <option value="verification_pending">Verification Pending</option>
              </select>
            </div>
            <div>
              <label htmlFor="organizationprofile-fcra-num" className="block text-sm font-medium text-text-secondary mb-1">FCRA Registration Number</label>
              <input id="organizationprofile-fcra-num"
                type="text"
                value={formData.fcra_registration_number}
                onChange={(e) => setFormData({ ...formData, fcra_registration_number: e.target.value })}
                className="w-full px-3 py-2 bg-surface-card border border-border-default rounded text-text-primary text-sm focus:outline-brand-primary"
              />
            </div>
            <div>
              <label htmlFor="organizationprofile-sector-3" className="block text-sm font-medium text-text-secondary mb-1">Sector</label>
              <input id="organizationprofile-sector-3"
                type="text"
                value={formData.sector}
                onChange={(e) => setFormData({ ...formData, sector: e.target.value })}
                className="w-full px-3 py-2 bg-surface-card border border-border-default rounded text-text-primary text-sm focus:outline-brand-primary"
              />
            </div>
            <div>
              <label htmlFor="organizationprofile-state-field" className="block text-sm font-medium text-text-secondary mb-1">State</label>
              <input id="organizationprofile-state-field"
                type="text"
                value={formData.state}
                onChange={(e) => setFormData({ ...formData, state: e.target.value })}
                className="w-full px-3 py-2 bg-surface-card border border-border-default rounded text-text-primary text-sm focus:outline-brand-primary"
              />
            </div>
            <div>
              <label htmlFor="organizationprofile-district-4" className="block text-sm font-medium text-text-secondary mb-1">District</label>
              <input id="organizationprofile-district-4"
                type="text"
                value={formData.district}
                onChange={(e) => setFormData({ ...formData, district: e.target.value })}
                className="w-full px-3 py-2 bg-surface-card border border-border-default rounded text-text-primary text-sm focus:outline-brand-primary"
              />
            </div>
            <div>
              <label htmlFor="organizationprofile-pincode" className="block text-sm font-medium text-text-secondary mb-1">Pincode</label>
              <input id="organizationprofile-pincode"
                type="text"
                value={formData.pincode}
                onChange={(e) => setFormData({ ...formData, pincode: e.target.value })}
                className="w-full px-3 py-2 bg-surface-card border border-border-default rounded text-text-primary text-sm focus:outline-brand-primary"
              />
            </div>
            <div className="md:col-span-2">
              <label htmlFor="organizationprofile-address-line" className="block text-sm font-medium text-text-secondary mb-1">Registered Address</label>
              <input id="organizationprofile-address-line"
                type="text"
                value={formData.address_line}
                onChange={(e) => setFormData({ ...formData, address_line: e.target.value })}
                className="w-full px-3 py-2 bg-surface-card border border-border-default rounded text-text-primary text-sm focus:outline-brand-primary"
              />
            </div>
            <div className="md:col-span-2">
              <label htmlFor="organizationprofile-contact-email-5" className="block text-sm font-medium text-text-secondary mb-1">Contact Email</label>
              <input id="organizationprofile-contact-email-5"
                type="email"
                value={formData.contact_email}
                onChange={(e) => setFormData({ ...formData, contact_email: e.target.value })}
                className="w-full px-3 py-2 bg-surface-card border border-border-default rounded text-text-primary text-sm focus:outline-brand-primary"
              />
            </div>
            <div className="md:col-span-2">
              <label htmlFor="organizationprofile-mission-amp-description-6" className="block text-sm font-medium text-text-secondary mb-1">Mission &amp; Description</label>
              <textarea id="organizationprofile-mission-amp-description-6"
                rows={4}
                value={formData.description}
                onChange={(e) => setFormData({ ...formData, description: e.target.value })}
                className="w-full px-3 py-2 bg-surface-card border border-border-default rounded text-text-primary text-sm focus:outline-brand-primary"
                placeholder="Overview of organization mission, projects, and activities..."
              />
            </div>
          </div>

          <div className="flex items-center justify-end gap-3 pt-4 border-t border-border-default">
            <button
              type="button"
              onClick={() => setEditing(false)}
              className="px-4 py-2 text-sm border border-border-default rounded text-text-secondary hover:bg-surface-subtle"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving}
              className="px-4 py-2 text-sm bg-brand-primary text-white rounded hover:bg-brand-primary/90 disabled:opacity-50"
            >
              {saving ? 'Saving...' : 'Save Changes'}
            </button>
          </div>
        </form>
      ) : (
        <div className="space-y-6">
          <div className="bg-surface-card rounded-lg border border-border-default p-6 space-y-6">
            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
              <div>
                <p className="text-xs font-semibold text-text-muted uppercase">Legal Organization Name</p>
                <p className="text-sm font-medium text-text-primary mt-1">{org.name}</p>
              </div>
              <div>
                <p className="text-xs font-semibold text-text-muted uppercase">DARPAN ID</p>
                <p className="text-sm font-medium text-text-primary mt-1">{org.darpan_id || 'Not Available'}</p>
              </div>
              <div>
                <p className="text-xs font-semibold text-text-muted uppercase">Registration Number</p>
                <p className="text-sm font-medium text-text-primary mt-1">{org.registration_number || org.registration_reference || 'Not Available'}</p>
              </div>
              <div>
                <p className="text-xs font-semibold text-text-muted uppercase">Registration Type</p>
                <p className="text-sm font-medium text-text-primary mt-1">{org.registration_type || org.organization_type || 'Not Available'}</p>
              </div>
              <div>
                <p className="text-xs font-semibold text-text-muted uppercase">Registration Date</p>
                <p className="text-sm font-medium text-text-primary mt-1">{org.registration_date || 'Not Available'}</p>
              </div>
              <div>
                <p className="text-xs font-semibold text-text-muted uppercase">Source-reported FCRA Status</p>
                <p className="text-sm font-medium text-text-primary mt-1">
                  {org.fcra_status ? `${org.fcra_status}${org.fcra_registration_number ? ` (${org.fcra_registration_number})` : ''}` : 'Verification Pending'}
                </p>
              </div>
              <div>
                <p className="text-xs font-semibold text-text-muted uppercase">State &amp; District</p>
                <p className="text-sm font-medium text-text-primary mt-1">{org.district}, {org.state}</p>
              </div>
              <div>
                <p className="text-xs font-semibold text-text-muted uppercase">Operating Sector</p>
                <p className="text-sm font-medium text-text-primary mt-1">{org.sector}</p>
              </div>
              <div>
                <p className="text-xs font-semibold text-text-muted uppercase">Last Verification Date</p>
                <p className="text-sm font-medium text-text-primary mt-1">
                  {org.last_verified_at ? new Date(org.last_verified_at).toLocaleDateString('en-IN') : 'Verification Pending'}
                </p>
              </div>
              <div className="md:col-span-2">
                <p className="text-xs font-semibold text-text-muted uppercase">Address</p>
                <p className="text-sm font-medium text-text-primary mt-1">
                  {org.address_line ? `${org.address_line}${org.pincode ? ` - ${org.pincode}` : ''}` : 'Not Available'}
                </p>
              </div>
              <div>
                <p className="text-xs font-semibold text-text-muted uppercase">Contact Email</p>
                <p className="text-sm font-medium text-text-primary mt-1">{org.contact_email || 'Not Available'}</p>
              </div>
            </div>

            <div className="pt-4 border-t border-border-default">
              <p className="text-xs font-semibold text-text-muted uppercase">Organization Description</p>
              <p className="text-sm text-text-secondary mt-2 leading-relaxed">
                {org.description || 'Not Available'}
              </p>
            </div>
          </div>

          {summary && (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
              <div className="bg-surface-card rounded-lg border border-border-default p-4">
                <p className="text-xs font-semibold text-text-muted uppercase">Funding Received</p>
                <p className="text-lg font-bold text-text-primary mt-1">{formatINR(summary.funding_overview.total_received)}</p>
                <p className="text-xs text-text-muted mt-1">Awarded: {formatINR(summary.funding_overview.total_awarded)}</p>
              </div>
              <div className="bg-surface-card rounded-lg border border-border-default p-4">
                <p className="text-xs font-semibold text-text-muted uppercase">Projects Overview</p>
                <p className="text-lg font-bold text-text-primary mt-1">{summary.counts.active_projects} Active</p>
                <p className="text-xs text-text-muted mt-1">{summary.counts.completed_projects} Completed</p>
              </div>
              <div className="bg-surface-card rounded-lg border border-border-default p-4">
                <p className="text-xs font-semibold text-text-muted uppercase">Evidence Documents</p>
                <p className="text-lg font-bold text-text-primary mt-1">{summary.counts.evidence_documents}</p>
                <Link to={`/dashboard/${org.id}/documents`} className="text-xs text-link hover:underline mt-1 inline-block">View Documents →</Link>
              </div>
              <div className="bg-surface-card rounded-lg border border-border-default p-4">
                <p className="text-xs font-semibold text-text-muted uppercase">Source Provenance</p>
                <p className="text-lg font-bold text-text-primary mt-1">{summary.counts.source_provenance}</p>
                <Link to={`/dashboard/${org.id}/sources`} className="text-xs text-link hover:underline mt-1 inline-block">Inspect Provenance →</Link>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
