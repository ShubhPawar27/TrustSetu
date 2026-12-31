export const collections = {
  verifications: {
    title: 'Verifications',
    singular: 'verification',
    prefix: 'VER',
    statuses: ['Pending review', 'Reviewed', 'Needs clarification'],
  },
  organizations: {
    title: 'Organizations',
    singular: 'organization',
    prefix: 'ORG',
    statuses: ['Draft', 'Active', 'Archived'],
  },
  requests: {
    title: 'Requests',
    singular: 'request',
    prefix: 'REQ',
    statuses: ['Open', 'In progress', 'Closed'],
  },
} as const
export type Collection = keyof typeof collections
export interface DemoRecord {
  id: string
  name: string
  description: string
  status: string
}
export type RecordsByCollection = Record<Collection, DemoRecord[]>
export const initialRecords: RecordsByCollection = {
  verifications: [
    {
      id: 'VER-001',
      name: 'Learning centre disclosure',
      status: 'Pending review',
      description: 'Review the example disclosure for the fictional learning centre.',
    },
    {
      id: 'VER-002',
      name: 'Community library update',
      status: 'Reviewed',
      description: 'Illustrative review of a library project summary.',
    },
  ],
  organizations: [
    {
      id: 'ORG-001',
      name: 'Example Learning Collective',
      status: 'Active',
      description: 'Fictional organization used to explore the workspace.',
    },
  ],
  requests: [
    {
      id: 'REQ-001',
      name: 'Clarify reporting period',
      status: 'Open',
      description: 'Confirm which quarter the sample summary covers.',
    },
  ],
}
export const workspaceLinks = {
  dashboard: 'Overview',
  verifications: 'Verifications',
  organizations: 'Organizations',
  requests: 'Requests',
  documents: 'Documents',
  reports: 'Reports',
  users: 'Users',
  activity: 'Activity',
  notifications: 'Notifications',
  profile: 'Profile',
  settings: 'Settings',
}
export const dashboard = '/demo/dashboard'
