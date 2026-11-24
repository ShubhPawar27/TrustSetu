/**
 * Client-side permission helpers.
 *
 * IMPORTANT: These are DISPLAY-ONLY helpers. The backend is the source of
 * truth for all authorization. Never use these to gate actual data access.
 */

import type { UserIdentity } from './api'

export function isPlatformAdmin(user: UserIdentity | null): boolean {
  return user?.platform_roles.includes('PLATFORM_ADMIN') ?? false
}

export function isPublicationModerator(user: UserIdentity | null): boolean {
  return user?.platform_roles.includes('PUBLICATION_MODERATOR') ?? false
}

export function getNgoMemberships(user: UserIdentity | null) {
  return user?.organization_memberships ?? []
}

export function isNgoAdmin(user: UserIdentity | null, organizationId: string): boolean {
  return user?.organization_memberships.some(
    (m) => m.organization_id === organizationId && m.role === 'NGO_ADMIN'
  ) ?? false
}

export function isNgoFinance(user: UserIdentity | null, organizationId: string): boolean {
  return user?.organization_memberships.some(
    (m) => m.organization_id === organizationId && m.role === 'NGO_FINANCE'
  ) ?? false
}

export function isReviewer(user: UserIdentity | null): boolean {
  return (user?.reviewer_assignments.length ?? 0) > 0
}

export function hasAnyNgoRole(user: UserIdentity | null): boolean {
  return (user?.organization_memberships.length ?? 0) > 0
}

/**
 * Format a decimal string amount as Indian Rupee display format.
 * Input: "760000.00" → Output: "₹7,60,000.00"
 * Never converts to float for calculation — display only.
 */
export function formatINR(decimalString: string | null | undefined): string {
  if (decimalString == null) return 'Not available'
  try {
    const num = parseFloat(decimalString)
    if (isNaN(num)) return 'Not available'
    return new Intl.NumberFormat('en-IN', {
      style: 'currency',
      currency: 'INR',
      minimumFractionDigits: 2,
    }).format(num)
  } catch {
    return 'Not available'
  }
}

/**
 * Map source_status codes to human-readable display labels.
 * From DESIGN.md §8 — these labels must not be inflated.
 */
export const SOURCE_STATUS_LABELS: Record<string, string> = {
  NGO_SUBMITTED: 'NGO submitted',
  REVIEWED_FOR_CONSISTENCY: 'Reviewed for consistency',
  EXTERNAL_SOURCE_OBSERVED: 'External source observed',
  NOT_ASSESSED: 'Not assessed',
  NOT_APPLICABLE: 'Not applicable',
}

export function getSourceStatusLabel(status: string): string {
  return SOURCE_STATUS_LABELS[status] ?? status
}
