/**
 * API client for TrustSetu360 × JANVISHWAS.
 *
 * Security rules:
 * - Backend is authoritative for all permissions; this client just calls it.
 * - CSRF token is read from response header after login and sent on mutations.
 * - Financial amounts are always decimal strings — never converted to float.
 * - Never store session tokens in localStorage (cookie-only).
 */

import axios, { type AxiosInstance, type AxiosResponse } from 'axios'

// ---------------------------------------------------------------------------
// Types matching API.md contracts
// ---------------------------------------------------------------------------

export interface ApiError {
  code: string
  message: string
  details?: Array<{ field?: string; code: string; message: string }>
}

export interface ApiResponse<T> {
  data: T
  request_id: string
  meta?: {
    page: number
    page_size: number
    total: number
    total_pages: number
  }
}

// ---------------------------------------------------------------------------
// Client setup
// ---------------------------------------------------------------------------

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? ''

let csrfToken: string | null = null

export function setCsrfToken(token: string): void {
  csrfToken = token
}

const client: AxiosInstance = axios.create({
  baseURL: `${API_BASE}/api/v1`,
  withCredentials: true, // send session cookie
  headers: {
    'Content-Type': 'application/json',
  },
})

// Attach CSRF token on state-changing requests
client.interceptors.request.use((config) => {
  const method = config.method?.toUpperCase()
  if (method && ['POST', 'PATCH', 'PUT', 'DELETE'].includes(method) && csrfToken) {
    config.headers['X-CSRF-Token'] = csrfToken
  }
  return config
})

// Extract CSRF token from login response header
client.interceptors.response.use((response: AxiosResponse) => {
  const newCsrf = response.headers['x-csrf-token']
  if (newCsrf) setCsrfToken(newCsrf)
  return response
})

// ---------------------------------------------------------------------------
// Auth API
// ---------------------------------------------------------------------------

export interface UserIdentity {
  id: string
  email: string
  display_name: string
  platform_roles: string[]
  organization_memberships: Array<{
    organization_id: string
    organization_name: string
    role: string
  }>
  reviewer_assignments: Array<{
    organization_id: string
    scope_type: string
    grant_id: string | null
    project_id: string | null
  }>
}

export const authApi = {
  login: async (email: string, password: string): Promise<ApiResponse<UserIdentity>> => {
    const res = await client.post<ApiResponse<UserIdentity>>('/auth/login', { email, password })
    return res.data
  },

  logout: async (): Promise<void> => {
    await client.post('/auth/logout')
    csrfToken = null
  },

  me: async (): Promise<ApiResponse<UserIdentity>> => {
    const res = await client.get<ApiResponse<UserIdentity>>('/auth/me')
    return res.data
  },
}

// ---------------------------------------------------------------------------
// Public JANVISHWAS API (no auth required)
// ---------------------------------------------------------------------------

export interface PublicNgoSummary {
  organization_id: string
  public_name: string
  public_state: string
  public_district: string
  public_sector: string
  public_description: string | null
  published_at: string
}

export interface PublicNgoDetail {
  organization: {
    id: string
    public_name: string
    public_state: string
    public_district: string
    public_sector: string
    public_description: string | null
  }
  publication: {
    version_number: number
    published_at: string
    reporting_period_start: string | null
    reporting_period_end: string | null
  }
  funding: Array<{
    item_type: string
    label: string
    amount_value: string | null  // decimal string, null = not available
    text_value: string | null
    currency: string | null
    source_status: string
    source_name: string
    source_date: string
  }>
  expenditure: Array<{
    item_type: string
    label: string
    amount_value: string | null
    currency: string | null
    source_status: string
  }>
  projects: Array<{
    label: string
    text_value: string | null
  }>
  transparency_indicators: Array<{
    label: string
    text_value: string
  }>
}

export interface PublicSearchParams {
  search?: string
  state?: string
  district?: string
  sector?: string
  page?: number
  page_size?: number
}

export const publicApi = {
  searchNgos: async (params: PublicSearchParams): Promise<ApiResponse<PublicNgoSummary[]>> => {
    const res = await client.get<ApiResponse<PublicNgoSummary[]>>('/public/ngos', { params })
    return res.data
  },

  getNgoProfile: async (organizationId: string): Promise<ApiResponse<PublicNgoDetail>> => {
    const res = await client.get<ApiResponse<PublicNgoDetail>>(`/public/ngos/${organizationId}`)
    return res.data
  },
}

export default client
