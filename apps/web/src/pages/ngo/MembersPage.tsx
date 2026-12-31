import { Modal } from '@/components/Modal'
import { PageHeader } from '@/components/PageHeader'
import { useState, useEffect } from 'react'
import { useParams } from 'react-router-dom'
import { organizationsApi, type OrganizationMemberDto } from '@/lib/api'
import { useAuth } from '@/features/auth/AuthContext'
import { isNgoAdmin } from '@/lib/permissions'
import { LoadingSkeleton } from '@/components/LoadingSkeleton'
import { Badge } from '@/components/Badge'
import { Alert } from '@/components/Alert'

export function MembersPage() {
  const { organizationId } = useParams<{ organizationId: string }>()
  const { user } = useAuth()
  const orgId = organizationId || user?.organization_memberships?.[0]?.organization_id

  const [members, setMembers] = useState<OrganizationMemberDto[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [successMsg, setSuccessMsg] = useState<string | null>(null)

  // Invite modal state
  const [showInviteModal, setShowInviteModal] = useState(false)
  const [inviteUserId, setInviteUserId] = useState('')
  const [inviteRole, setInviteRole] = useState<'NGO_ADMIN' | 'NGO_FINANCE'>('NGO_FINANCE')
  const [inviting, setInviting] = useState(false)
  const [inviteError, setInviteError] = useState<string | null>(null)

  // Revoke state
  const [revokingId, setRevokingId] = useState<string | null>(null)

  const canManage = orgId ? isNgoAdmin(user, orgId) : false

  useEffect(() => {
    if (!orgId) {
      setError('No organization specified.')
      setLoading(false)
      return
    }
    loadMembers(orgId)
  }, [orgId])

  async function loadMembers(id: string) {
    setLoading(true)
    setError(null)
    try {
      const res = await organizationsApi.listMembers(id)
      setMembers(res.data)
    } catch (err: any) {
      setError(err?.response?.data?.error?.message || 'Failed to load organization members.')
    } finally {
      setLoading(false)
    }
  }

  async function handleInvite(e: React.FormEvent) {
    e.preventDefault()
    if (!orgId || !inviteUserId.trim()) return
    setInviting(true)
    setInviteError(null)
    try {
      await organizationsApi.inviteMember(orgId, inviteUserId.trim(), inviteRole)
      setShowInviteModal(false)
      setInviteUserId('')
      setSuccessMsg('Team member added successfully.')
      await loadMembers(orgId)
    } catch (err: any) {
      setInviteError(err?.response?.data?.error?.message || 'Failed to add member.')
    } finally {
      setInviting(false)
    }
  }

  async function handleRevoke(membershipId: string, memberRole: string) {
    if (!orgId) return
    const adminCount = members.filter((m) => m.role === 'NGO_ADMIN').length
    if (memberRole === 'NGO_ADMIN' && adminCount <= 1) {
      setError('Cannot revoke the last NGO Administrator for this organization.')
      return
    }

    if (!confirm('Are you sure you want to revoke this member\'s access?')) return

    setRevokingId(membershipId)
    setError(null)
    setSuccessMsg(null)
    try {
      await organizationsApi.revokeMember(orgId, membershipId)
      setSuccessMsg('Member access revoked successfully.')
      await loadMembers(orgId)
    } catch (err: any) {
      setError(err?.response?.data?.error?.message || 'Failed to revoke membership.')
    } finally {
      setRevokingId(null)
    }
  }

  if (loading) {
    return (
      <div className="page-layout max-w-4xl">
        <LoadingSkeleton />
      </div>
    )
  }

  return (
    <div className="page-layout max-w-4xl">
      <PageHeader className="flex items-center justify-between border-b border-border-default pb-4 mb-6">
        <div>
          <h1 className="text-h1 font-semibold text-text-primary">Team &amp; Memberships</h1>
          <p className="text-sm text-text-secondary mt-1">
            Manage organization administrators and finance personnel.
          </p>
        </div>
        {canManage && (
          <button
            onClick={() => setShowInviteModal(true)}
            className="px-3 py-2 text-sm font-medium bg-brand-primary text-white rounded hover:bg-brand-primary/90"
          >
            + Add Member
          </button>
        )}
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

      <div className="bg-surface-card border border-border-default rounded-lg overflow-hidden">
        <table className="w-full text-left text-sm">
          <thead className="bg-surface-subtle border-b border-border-default text-xs font-semibold text-text-muted uppercase">
            <tr>
              <th className="px-6 py-3">Member</th>
              <th className="px-6 py-3">Role</th>
              <th className="px-6 py-3">Status</th>
              <th className="px-6 py-3">Assigned Date</th>
              {canManage && <th className="px-6 py-3 text-right">Actions</th>}
            </tr>
          </thead>
          <tbody className="divide-y divide-border-default">
            {members.length === 0 ? (
              <tr>
                <td colSpan={canManage ? 5 : 4} className="px-6 py-8 text-center text-text-muted">
                  No members found.
                </td>
              </tr>
            ) : (
              members.map((m) => (
                <tr key={m.id} className="hover:bg-surface-subtle/50 transition-colors">
                  <td className="px-6 py-4">
                    <p className="font-medium text-text-primary">
                      {m.user_display_name || 'Assigned User'}
                    </p>
                    <p className="text-xs text-text-muted mt-0.5">
                      {m.user_email || m.user_id}
                    </p>
                  </td>
                  <td className="px-6 py-4">
                    <Badge
                      label={m.role === 'NGO_ADMIN' ? 'Administrator' : 'Finance Officer'}
                      variant={m.role === 'NGO_ADMIN' ? 'info' : 'default'}
                    />
                  </td>
                  <td className="px-6 py-4">
                    <Badge
                      label={m.invitation_status}
                      variant={m.invitation_status === 'active' ? 'success' : 'default'}
                    />
                  </td>
                  <td className="px-6 py-4 text-xs text-text-secondary">
                    {new Date(m.created_at).toLocaleDateString()}
                  </td>
                  {canManage && (
                    <td className="px-6 py-4 text-right">
                      <button
                        onClick={() => handleRevoke(m.id, m.role)}
                        disabled={revokingId === m.id}
                        className="text-xs text-status-danger hover:underline disabled:opacity-50"
                      >
                        {revokingId === m.id ? 'Revoking...' : 'Revoke Access'}
                      </button>
                    </td>
                  )}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Invite Modal */}
      {showInviteModal && (
        <Modal isOpen title="Assign Team Member" onClose={() => setShowInviteModal(false)} maxWidthClass="max-w-md">
          <div className="space-y-4">
            <p className="text-xs text-text-secondary mb-4">
              Enter the unique User UUID of the provisioned user and select their organization role.
            </p>

            {inviteError && (
              <div className="p-3 mb-4 bg-status-danger/10 border border-status-danger text-status-danger rounded text-xs">
                {inviteError}
              </div>
            )}

            <form onSubmit={handleInvite} className="space-y-4">
              <div>
                <label htmlFor="memberspage-user-id-uuid-1" className="block text-xs font-semibold text-text-secondary uppercase mb-1">
                  User ID (UUID)
                </label>
                <input id="memberspage-user-id-uuid-1"
                  type="text"
                  required
                  placeholder="Enter internal user UUID provisioned by Platform Admin"
                  value={inviteUserId}
                  onChange={(e) => setInviteUserId(e.target.value)}
                  className="w-full px-3 py-2 bg-surface-card border border-border-default rounded text-sm text-text-primary focus:outline-brand-primary"
                />
              </div>

              <div>
                <label htmlFor="memberspage-organization-role-2" className="block text-xs font-semibold text-text-secondary uppercase mb-1">
                  Organization Role
                </label>
                <select id="memberspage-organization-role-2"
                  value={inviteRole}
                  onChange={(e) => setInviteRole(e.target.value as any)}
                  className="w-full px-3 py-2 bg-surface-card border border-border-default rounded text-sm text-text-primary focus:outline-brand-primary"
                >
                  <option value="NGO_FINANCE">NGO Finance (Expenditures &amp; Imports)</option>
                  <option value="NGO_ADMIN">NGO Admin (Full Org &amp; Team Management)</option>
                </select>
              </div>

              <div className="flex items-center justify-end gap-3 pt-4 border-t border-border-default mt-6">
                <button
                  type="button"
                  onClick={() => setShowInviteModal(false)}
                  className="px-4 py-2 text-sm border border-border-default rounded text-text-secondary hover:bg-surface-subtle"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={inviting}
                  className="px-4 py-2 text-sm bg-brand-primary text-white rounded hover:bg-brand-primary/90 disabled:opacity-50"
                >
                  {inviting ? 'Assigning...' : 'Assign Role'}
                </button>
              </div>
            </form>
          </div>
        </Modal>
      )}
    </div>
  )
}
