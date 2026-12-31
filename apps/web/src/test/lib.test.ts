import { describe, it, expect } from 'vitest'
import {
  formatINR,
  getSourceStatusLabel,
  isPlatformAdmin,
  isPublicationModerator,
  isNgoAdmin,
  isNgoFinance,
  isReviewer,
  hasAnyNgoRole,
} from '@/lib/permissions'
import type { UserIdentity } from '@/lib/api'

describe('formatINR helper', () => {
  it('formats valid decimal strings in Indian numbering system', () => {
    expect(formatINR('1200000.00')).toMatch(/12,00,000/)
    expect(formatINR('760000.00')).toMatch(/7,60,000/)
    expect(formatINR('1000.50')).toMatch(/1,000\.50/)
  })

  it('handles null, undefined or invalid strings gracefully', () => {
    expect(formatINR(null)).toBe('Not available')
    expect(formatINR(undefined)).toBe('Not available')
    expect(formatINR('invalid')).toBe('Not available')
  })
})

describe('getSourceStatusLabel helper', () => {
  it('maps known source statuses to user-friendly neutral labels', () => {
    expect(getSourceStatusLabel('NGO_SUBMITTED')).toBe('NGO submitted')
    expect(getSourceStatusLabel('REVIEWED_FOR_CONSISTENCY')).toBe('Reviewed for consistency')
    expect(getSourceStatusLabel('EXTERNAL_SOURCE_OBSERVED')).toBe('External source observed')
    expect(getSourceStatusLabel('NOT_ASSESSED')).toBe('Not assessed')
  })

  it('falls back to raw string for unexpected status', () => {
    expect(getSourceStatusLabel('UNKNOWN_STATUS')).toBe('UNKNOWN_STATUS')
  })
})

describe('Permission display helpers', () => {
  const dummyUser: UserIdentity = {
    id: 'user-1',
    email: 'admin@ngo.org',
    display_name: 'Test Admin',
    platform_roles: ['PLATFORM_ADMIN'],
    organization_memberships: [
      {
        organization_id: 'org-1',
        organization_name: 'Test NGO',
        role: 'NGO_ADMIN',
      },
    ],
    reviewer_assignments: [
      {
        organization_id: 'org-2',
        scope_type: 'organization',
        grant_id: null,
        project_id: null,
      },
    ],
  }

  it('correctly checks platform admin', () => {
    expect(isPlatformAdmin(dummyUser)).toBe(true)
    expect(isPublicationModerator(dummyUser)).toBe(false)
  })

  it('correctly checks organization roles', () => {
    expect(hasAnyNgoRole(dummyUser)).toBe(true)
    expect(isNgoAdmin(dummyUser, 'org-1')).toBe(true)
    expect(isNgoFinance(dummyUser, 'org-1')).toBe(false)
    expect(isNgoAdmin(dummyUser, 'org-999')).toBe(false)
  })

  it('correctly checks finance and moderator roles', () => {
    const finUser: UserIdentity = {
      ...dummyUser,
      platform_roles: ['PUBLICATION_MODERATOR'],
      organization_memberships: [
        { organization_id: 'org-1', organization_name: 'Test NGO', role: 'NGO_FINANCE' },
      ],
    }
    expect(isPlatformAdmin(finUser)).toBe(false)
    expect(isPublicationModerator(finUser)).toBe(true)
    expect(isNgoAdmin(finUser, 'org-1')).toBe(false)
    expect(isNgoFinance(finUser, 'org-1')).toBe(true)
  })

  it('correctly checks reviewer assignments', () => {
    expect(isReviewer(dummyUser)).toBe(true)
    expect(isReviewer({ ...dummyUser, reviewer_assignments: [] })).toBe(false)
  })
})
