import { useParams } from "react-router-dom"
import { useAuth } from "@/features/auth/AuthContext"
import { EmptyState } from "@/components/EmptyState"

export function NgoDashboard() {
  const { organizationId } = useParams<{ organizationId: string }>()
  const { user } = useAuth()

  const membership = user?.organization_memberships.find(
    m => m.organization_id === organizationId
  )

  if (!membership) {
    return <EmptyState title="Organization not found" description="You do not have access to this organization." />
  }

  return (
    <div className="p-6">
      <h1 className="text-h1 font-semibold text-text-primary">{membership.organization_name}</h1>
      <p className="mt-1 text-sm text-text-secondary">Role: {membership.role}</p>
      <div className="mt-6 bg-surface-card rounded-lg border border-border-default p-5">
        <p className="text-sm text-text-muted">
          Dashboard content will be implemented in Phase 5 (NGO Profile) through Phase 10 (Reconciliation).
          See TASKS.md for the implementation plan.
        </p>
      </div>
    </div>
  )
}
