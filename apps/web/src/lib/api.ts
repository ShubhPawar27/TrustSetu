/**
 * API client for TrustSetu (JANVISHWAS Transparency Platform).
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

// Attach CSRF token on state-changing requests and ensure FormData uses multipart boundary
client.interceptors.request.use((config) => {
  const method = config.method?.toUpperCase()
  if (method && ['POST', 'PATCH', 'PUT', 'DELETE'].includes(method) && csrfToken) {
    config.headers['X-CSRF-Token'] = csrfToken
  }
  if (config.data instanceof FormData && config.headers) {
    delete config.headers['Content-Type']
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
    organization_name?: string
    scope_type: string
    grant_id: string | null
    grant_name?: string | null
    project_id: string | null
    project_name?: string | null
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

  changePassword: async (current_password: string, new_password: string): Promise<ApiResponse<{ message: string }>> => {
    const res = await client.post<ApiResponse<{ message: string }>>('/auth/change-password', {
      current_password,
      new_password,
    })
    return res.data
  },

  requestPasswordReset: async (email: string): Promise<ApiResponse<{ message: string }>> => {
    const res = await client.post<ApiResponse<{ message: string }>>('/auth/request-password-reset', { email })
    return res.data
  },

  resetPassword: async (token: string, new_password: string): Promise<ApiResponse<{ message: string }>> => {
    const res = await client.post<ApiResponse<{ message: string }>>('/auth/reset-password', {
      token,
      new_password,
    })
    return res.data
  },
}

// ---------------------------------------------------------------------------
// Organizations & Memberships API (Phase 2)
// ---------------------------------------------------------------------------

export interface OrganizationDto {
  id: string
  name: string
  organization_type: string
  registration_reference: string | null
  darpan_id?: string | null
  registration_number?: string | null
  registration_type?: string | null
  registration_date?: string | null
  fcra_status?: string | null
  fcra_registration_number?: string | null
  address_line?: string | null
  pincode?: string | null
  environment_scope?: 'real_world' | 'synthetic_demo'
  last_verified_at?: string | null
  state: string
  district: string
  sector: string
  description: string | null
  contact_email: string | null
  profile_status: string
  created_at: string
}

export interface OrganizationProfileSummaryDto {
  organization: OrganizationDto
  registrations: Array<{
    id: string
    registration_authority: string
    registration_type: string
    registration_number: string
    registration_date: string | null
    valid_until: string | null
    status: string
  }>
  addresses: Array<{
    id: string
    address_type: string
    address_line: string | null
    city: string | null
    district: string | null
    state: string
    pincode: string | null
    country_code: string
    is_primary: boolean
  }>
  counts: {
    active_projects: number
    completed_projects: number
    evidence_documents: number
    source_provenance: number
  }
  funding_overview: OrgFinancialSummaryDto
}

export interface OrganizationMemberDto {
  id: string
  organization_id: string
  user_id: string
  user_email?: string
  user_display_name?: string
  role: string
  invitation_status: string
  created_at: string
  revoked_at: string | null
}

export interface CreateOrganizationParams {
  name: string
  organization_type: string
  state: string
  district: string
  sector: string
  registration_reference?: string
  description?: string
  contact_email?: string
  admin_user_id: string
}

export interface UpdateOrganizationParams {
  name?: string
  description?: string
  contact_email?: string
  state?: string
  district?: string
  sector?: string
  registration_reference?: string
  darpan_id?: string
  registration_number?: string
  registration_type?: string
  registration_date?: string
  fcra_status?: string
  fcra_registration_number?: string
  address_line?: string
  pincode?: string
}

export interface ComplianceCheckItemDto {
  key: string
  label: string
  category: string
  status: 'ready' | 'attention_required' | 'incomplete' | 'not_assessed'
  count: number
  detail: string
  action_path: string
}

export interface ComplianceReadinessDto {
  organization_id: string
  organization_name: string
  environment_scope: 'real_world' | 'synthetic_demo'
  evaluated_at: string
  summary_counts: {
    ready: number
    attention_required: number
    incomplete: number
    not_assessed: number
  }
  checks: ComplianceCheckItemDto[]
  disclaimer: string
}

export const organizationsApi = {
  create: async (params: CreateOrganizationParams): Promise<ApiResponse<OrganizationDto>> => {
    const res = await client.post<ApiResponse<OrganizationDto>>('/organizations', params)
    return res.data
  },

  list: async (params?: {
    environment_scope?: string
    search?: string
    page?: number
    page_size?: number
  }): Promise<ApiResponse<OrganizationDto[]> & { count: number }> => {
    const res = await client.get<ApiResponse<OrganizationDto[]> & { count: number }>('/organizations', {
      params,
    })
    return res.data
  },

  get: async (orgId: string): Promise<ApiResponse<OrganizationDto>> => {
    const res = await client.get<ApiResponse<OrganizationDto>>(`/organizations/${orgId}`)
    return res.data
  },

  getProfileSummary: async (orgId: string): Promise<ApiResponse<OrganizationProfileSummaryDto>> => {
    const res = await client.get<ApiResponse<OrganizationProfileSummaryDto>>(
      `/organizations/${orgId}/profile-summary`
    )
    return res.data
  },

  update: async (orgId: string, params: UpdateOrganizationParams): Promise<ApiResponse<OrganizationDto>> => {
    const res = await client.patch<ApiResponse<OrganizationDto>>(`/organizations/${orgId}`, params)
    return res.data
  },

  listMembers: async (orgId: string): Promise<ApiResponse<OrganizationMemberDto[]> & { count: number }> => {
    const res = await client.get<ApiResponse<OrganizationMemberDto[]> & { count: number }>(`/organizations/${orgId}/members`)
    return res.data
  },

  inviteMember: async (orgId: string, userId: string, role: string): Promise<ApiResponse<OrganizationMemberDto>> => {
    const res = await client.post<ApiResponse<OrganizationMemberDto>>(`/organizations/${orgId}/members`, {
      user_id: userId,
      role,
    })
    return res.data
  },

  revokeMember: async (orgId: string, membershipId: string): Promise<{ message: string }> => {
    const res = await client.delete<{ message: string }>(`/organizations/${orgId}/members/${membershipId}`)
    return res.data
  },

  financialSummary: async (
    orgId: string,
    params?: { reporting_period?: string; start_date?: string; end_date?: string }
  ): Promise<ApiResponse<OrgFinancialSummaryDto>> => {
    const res = await client.get<ApiResponse<OrgFinancialSummaryDto>>(
      `/organizations/${orgId}/financial-summary`,
      { params }
    )
    return res.data
  },

  listAuditEvents: async (
    orgId: string,
    params?: { entity_type?: string; page?: number; page_size?: number }
  ): Promise<ApiResponse<AuditEventDto[]>> => {
    const res = await client.get<ApiResponse<AuditEventDto[]>>(
      `/organizations/${orgId}/audit-events`,
      { params }
    )
    return res.data
  },

  getComplianceReadiness: async (orgId: string): Promise<ApiResponse<ComplianceReadinessDto>> => {
    const res = await client.get<ApiResponse<ComplianceReadinessDto>>(
      `/organizations/${orgId}/compliance-readiness`
    )
    return res.data
  },
}

// ---------------------------------------------------------------------------
// Projects, Grants, Funding Receipts & Budget Allocations API (Phase 6)
// ---------------------------------------------------------------------------

export interface ProjectDto {
  id: string
  organization_id: string
  name: string
  sector: string
  operational_area: string | null
  objectives: string | null
  description: string | null
  start_date: string
  end_date: string | null
  status: string
  total_allocated: string
  grant_count: number
  currency: string
  created_by: string
  created_at: string
  updated_at: string
}

export interface ProjectDetailDto extends ProjectDto {
  allocations: Array<{
    id: string
    grant_id: string
    grant_name: string
    category: string
    allocated_amount: string
    effective_date: string
    revision_number: number
    is_current: boolean
    created_at: string
  }>
}

export interface CreateProjectParams {
  name: string
  sector: string
  operational_area?: string
  objectives?: string
  description?: string
  start_date: string
  end_date?: string | null
  status?: 'planned' | 'active'
}

export interface UpdateProjectParams {
  name?: string
  sector?: string
  operational_area?: string
  objectives?: string
  description?: string
  start_date?: string
  end_date?: string | null
  status?: string
}

export const projectsApi = {
  list: async (
    orgId: string,
    params?: { search?: string; status?: string; sector?: string; page?: number; page_size?: number }
  ): Promise<ApiResponse<ProjectDto[]>> => {
    const res = await client.get<ApiResponse<ProjectDto[]>>(`/organizations/${orgId}/projects`, { params })
    return res.data
  },

  create: async (orgId: string, params: CreateProjectParams): Promise<ApiResponse<ProjectDto>> => {
    const res = await client.post<ApiResponse<ProjectDto>>(`/organizations/${orgId}/projects`, params)
    return res.data
  },

  get: async (orgId: string, projectId: string): Promise<ApiResponse<ProjectDetailDto>> => {
    const res = await client.get<ApiResponse<ProjectDetailDto>>(`/organizations/${orgId}/projects/${projectId}`)
    return res.data
  },

  update: async (orgId: string, projectId: string, params: UpdateProjectParams): Promise<ApiResponse<ProjectDto>> => {
    const res = await client.patch<ApiResponse<ProjectDto>>(`/organizations/${orgId}/projects/${projectId}`, params)
    return res.data
  },
}

export interface GrantFinancialSummaryDto {
  currency: string
  award_amount: string
  funds_received: string
  total_allocated: string
  undisbursed_award: string
  unallocated_award: string
  recognized_expenditure: string | null
  remaining_award: string | null
  remaining_received_funds: string | null
  sanctioned_amount?: string | null
  released_amount?: string | null
  disbursement_gap?: string | null
  budget_variance?: string | null
  unspent_balance?: string | null
  evidence_coverage_pct?: string | null
  award_utilization_pct?: string | null
  received_utilization_pct?: string | null
  receipt_count: number
  allocation_count: number
  posted_expenditure_count?: number
  expenditure_status: string
}

export interface GrantDto {
  id: string
  organization_id: string
  grant_name: string
  funding_source: string
  sanction_reference: string | null
  reporting_period: string | null
  description: string | null
  award_amount: string
  currency: string
  start_date: string
  end_date: string | null
  status: string
  funding_category?: string
  financial_year?: string | null
  sanctioned_amount?: string | null
  released_amount?: string | null
  opening_balance?: string
  refunds_amount?: string
  other_inflows?: string
  other_outflows?: string
  inr_conversion_rate?: string | null
  grant_conditions?: string | null
  environment_scope?: 'real_world' | 'synthetic_demo'
  data_origin?: string
  funds_received?: string
  total_allocated?: string
  undisbursed_award?: string
  created_by: string
  created_at: string
  updated_at: string
}

export interface GrantDetailDto extends GrantDto {
  financial_summary: GrantFinancialSummaryDto
  period: {
    start_date: string
    end_date: string | null
    reporting_period: string | null
  }
}

export interface GrantInstallmentDto {
  id: string
  grant_id: string
  installment_number: number
  tranche_reference: string | null
  financial_year: string | null
  sanctioned_amount: string
  released_amount: string | null
  currency: string
  release_date: string | null
  status: string
  created_at: string
}

export interface CreateGrantParams {
  grant_name: string
  funding_source: string
  sanction_reference?: string
  reporting_period?: string
  description?: string
  award_amount: string
  currency?: string
  start_date: string
  end_date?: string | null
  status?: 'draft' | 'active'
  funding_category?: string
  financial_year?: string
  sanctioned_amount?: string
  released_amount?: string
  inr_conversion_rate?: string
  grant_conditions?: string
}

export interface UpdateGrantParams {
  grant_name?: string
  funding_source?: string
  sanction_reference?: string
  reporting_period?: string
  description?: string
  award_amount?: string
  start_date?: string
  end_date?: string | null
  status?: string
  funding_category?: string
  financial_year?: string
  sanctioned_amount?: string
  released_amount?: string
  grant_conditions?: string
}

export const grantsApi = {
  list: async (
    orgId: string,
    params?: {
      search?: string
      status?: string
      reporting_period?: string
      funding_source?: string
      funding_category?: string
      financial_year?: string
      page?: number
      page_size?: number
    }
  ): Promise<ApiResponse<GrantDto[]>> => {
    const res = await client.get<ApiResponse<GrantDto[]>>(`/organizations/${orgId}/grants`, { params })
    return res.data
  },

  create: async (orgId: string, params: CreateGrantParams): Promise<ApiResponse<GrantDetailDto>> => {
    const res = await client.post<ApiResponse<GrantDetailDto>>(`/organizations/${orgId}/grants`, params)
    return res.data
  },

  get: async (orgId: string, grantId: string): Promise<ApiResponse<GrantDetailDto>> => {
    const res = await client.get<ApiResponse<GrantDetailDto>>(`/organizations/${orgId}/grants/${grantId}`)
    return res.data
  },

  update: async (orgId: string, grantId: string, params: UpdateGrantParams): Promise<ApiResponse<GrantDetailDto>> => {
    const res = await client.patch<ApiResponse<GrantDetailDto>>(`/organizations/${orgId}/grants/${grantId}`, params)
    return res.data
  },

  listInstallments: async (orgId: string, grantId: string): Promise<ApiResponse<GrantInstallmentDto[]>> => {
    const res = await client.get<ApiResponse<GrantInstallmentDto[]>>(
      `/organizations/${orgId}/grants/${grantId}/installments`
    )
    return res.data
  },

  createInstallment: async (
    orgId: string,
    grantId: string,
    params: {
      installment_number: number
      tranche_reference?: string
      financial_year?: string
      sanctioned_amount: string
      released_amount?: string
      release_date?: string
      status?: string
    }
  ): Promise<ApiResponse<GrantInstallmentDto>> => {
    const res = await client.post<ApiResponse<GrantInstallmentDto>>(
      `/organizations/${orgId}/grants/${grantId}/installments`,
      params
    )
    return res.data
  },
}

export interface FundingReceiptDto {
  id: string
  organization_id: string
  grant_id: string
  amount: string
  currency: string
  received_date: string
  reference_number: string | null
  funding_source_reference: string | null
  description: string | null
  idempotency_key: string | null
  created_by: string
  created_at: string
}

export interface CreateReceiptParams {
  amount: string
  received_date: string
  reference_number?: string
  funding_source_reference?: string
  description?: string
  idempotency_key?: string
}

export const receiptsApi = {
  list: async (
    orgId: string,
    grantId: string,
    params?: { page?: number; page_size?: number }
  ): Promise<ApiResponse<FundingReceiptDto[]> & { summary: GrantFinancialSummaryDto }> => {
    const res = await client.get<ApiResponse<FundingReceiptDto[]> & { summary: GrantFinancialSummaryDto }>(
      `/organizations/${orgId}/grants/${grantId}/receipts`,
      { params }
    )
    return res.data
  },

  create: async (
    orgId: string,
    grantId: string,
    params: CreateReceiptParams
  ): Promise<ApiResponse<FundingReceiptDto> & { summary: GrantFinancialSummaryDto }> => {
    const res = await client.post<ApiResponse<FundingReceiptDto> & { summary: GrantFinancialSummaryDto }>(
      `/organizations/${orgId}/grants/${grantId}/receipts`,
      params
    )
    return res.data
  },
}

export interface BudgetAllocationDto {
  id: string
  organization_id: string
  grant_id: string
  project_id: string
  project_name?: string
  category: string
  allocated_amount: string
  currency: string
  effective_date: string
  notes: string | null
  revision_number: number
  supersedes_allocation_id: string | null
  is_current: boolean
  created_by: string
  created_at: string
}

export interface AllocationSummaryDto {
  currency: string
  award_amount: string
  total_allocated: string
  unallocated_award: string
  by_category: Array<{ category: string; allocated_amount: string }>
}

export interface CreateAllocationParams {
  project_id: string
  category: string
  allocated_amount: string
  effective_date?: string
  notes?: string
}

export interface ReviseAllocationParams {
  allocated_amount: string
  effective_date?: string
  notes?: string
}

export const allocationsApi = {
  listForGrant: async (
    orgId: string,
    grantId: string,
    params?: { include_history?: boolean; project_id?: string; category?: string }
  ): Promise<ApiResponse<BudgetAllocationDto[]> & { summary: AllocationSummaryDto }> => {
    const res = await client.get<ApiResponse<BudgetAllocationDto[]> & { summary: AllocationSummaryDto }>(
      `/organizations/${orgId}/grants/${grantId}/allocations`,
      { params }
    )
    return res.data
  },

  create: async (
    orgId: string,
    grantId: string,
    params: CreateAllocationParams
  ): Promise<ApiResponse<BudgetAllocationDto>> => {
    const res = await client.post<ApiResponse<BudgetAllocationDto>>(
      `/organizations/${orgId}/grants/${grantId}/allocations`,
      params
    )
    return res.data
  },

  history: async (orgId: string, allocationId: string): Promise<ApiResponse<BudgetAllocationDto[]>> => {
    const res = await client.get<ApiResponse<BudgetAllocationDto[]>>(
      `/organizations/${orgId}/allocations/${allocationId}/history`
    )
    return res.data
  },

  revise: async (
    orgId: string,
    allocationId: string,
    params: ReviseAllocationParams
  ): Promise<ApiResponse<BudgetAllocationDto>> => {
    const res = await client.post<ApiResponse<BudgetAllocationDto>>(
      `/organizations/${orgId}/allocations/${allocationId}/revisions`,
      params
    )
    return res.data
  },
}

export interface OrgFinancialSummaryDto {
  currency: string
  total_projects: number
  active_projects: number
  total_grants: number
  active_grants: number
  total_awarded: string
  total_received: string
  total_allocated: string
  undisbursed_award: string
  unallocated_award: string
  recognized_expenditure: string | null
  remaining_award: string | null
  remaining_received_funds: string | null
  award_utilization_pct?: string | null
  received_utilization_pct?: string | null
  expenditure_status: string
  posted_expenditure_count: number
  grant_breakdown: Array<{
    grant_id: string
    grant_name: string
    funding_source: string
    reporting_period: string | null
    status: string
    award_amount: string
    funds_received: string
    total_allocated: string
    undisbursed_award: string
    recognized_expenditure: string | null
    remaining_award: string | null
    remaining_received_funds: string | null
    award_utilization_pct?: string | null
    receipt_count: number
    posted_expenditure_count: number
  }>
  project_breakdown: Array<{
    project_id: string
    project_name: string
    total_allocated: string
    recognized_expenditure: string | null
    posted_expenditure_count: number
  }>
  category_allocations: Array<{
    category: string
    allocated_amount: string
    allocation_count: number
    recognized_expenditure: string | null
    posted_expenditure_count: number
  }>
}

// ---------------------------------------------------------------------------
// Expenditures & Historical Corrections API (Phase 8)
// ---------------------------------------------------------------------------

export type ExpenditureStatus = 'draft' | 'posted' | 'superseded' | 'void'

export interface ExpenditureDto {
  id: string
  organization_id: string
  grant_id: string
  project_id: string
  grant_name?: string
  project_name?: string
  transaction_reference: string
  invoice_reference: string | null
  expense_date: string
  description: string
  category: string
  amount: string
  currency: string
  status: ExpenditureStatus
  payment_method?: string | null
  financial_year?: string | null
  budget_category?: string | null
  data_origin?: string
  import_batch_id: string | null
  source_row_number: number | null
  import_batch_filename?: string | null
  import_committed_at?: string | null
  origin_import_batch_id?: string | null
  origin_source_row_number?: number | null
  origin_import_filename?: string | null
  origin_import_committed_at?: string | null
  supersedes_expenditure_id: string | null
  replaced_by_expenditure_id: string | null
  correction_reason: string | null
  created_by: string
  created_at: string
  updated_at: string
  evidence_count: number
}

export interface ExpenditureLedgerSummaryDto {
  currency: string
  recognized_expenditure: string | null
  posted_count: number
  draft_count: number
  superseded_count: number
  void_count: number
}

export interface ExpenditureDetailResponseDto {
  data: ExpenditureDto
  linked_evidence: EvidenceLinkDto[]
  correction_chain: ExpenditureDto[]
  grant_summary: GrantFinancialSummaryDto | null
  request_id: string
}

export interface CreateExpenditureParams {
  grant_id: string
  project_id: string
  transaction_reference: string
  invoice_reference?: string | null
  expense_date: string
  description: string
  category: string
  amount: string
  currency?: string
  payment_method?: string | null
  financial_year?: string | null
  budget_category?: string | null
  data_origin?: string
  status?: 'draft' | 'posted'
  idempotency_key?: string
}

export interface UpdateDraftExpenditureParams {
  grant_id?: string
  project_id?: string
  transaction_reference?: string
  invoice_reference?: string | null
  expense_date?: string
  description?: string
  category?: string
  amount?: string
  currency?: string
  status?: 'draft' | 'posted' | 'void'
}

export interface CorrectExpenditureParams {
  grant_id?: string
  project_id?: string
  transaction_reference?: string
  invoice_reference?: string | null
  expense_date?: string
  description?: string
  category?: string
  amount?: string
  currency?: string
  correction_reason: string
  carry_forward_evidence?: boolean
  idempotency_key?: string
}

export const expendituresApi = {
  list: async (
    orgId: string,
    params?: {
      search?: string
      grant_id?: string
      project_id?: string
      category?: string
      status?: string
      financial_year?: string
      payment_method?: string
      currency?: string
      data_origin?: string
      sort_by?: 'expense_date_desc' | 'expense_date_asc' | 'amount_desc' | 'amount_asc'
      start_date?: string
      end_date?: string
      page?: number
      page_size?: number
    }
  ): Promise<ApiResponse<ExpenditureDto[]> & { summary: ExpenditureLedgerSummaryDto }> => {
    const res = await client.get<
      ApiResponse<ExpenditureDto[]> & { summary: ExpenditureLedgerSummaryDto }
    >(`/organizations/${orgId}/expenditures`, { params })
    return res.data
  },

  exportCsv: async (
    orgId: string,
    params?: { grant_id?: string; financial_year?: string; status?: string }
  ): Promise<Blob> => {
    const res = await client.get<Blob>(`/organizations/${orgId}/expenditures/export`, {
      params: { ...params, format: 'csv' },
      responseType: 'blob',
    })
    return res.data
  },

  create: async (
    orgId: string,
    params: CreateExpenditureParams
  ): Promise<
    ApiResponse<ExpenditureDto> & {
      grant_summary: GrantFinancialSummaryDto
      idempotent_replay?: boolean
    }
  > => {
    const res = await client.post<
      ApiResponse<ExpenditureDto> & {
        grant_summary: GrantFinancialSummaryDto
        idempotent_replay?: boolean
      }
    >(`/organizations/${orgId}/expenditures`, params)
    return res.data
  },

  get: async (orgId: string, expenditureId: string): Promise<ExpenditureDetailResponseDto> => {
    const res = await client.get<ExpenditureDetailResponseDto>(
      `/organizations/${orgId}/expenditures/${expenditureId}`
    )
    return res.data
  },

  updateDraft: async (
    orgId: string,
    expenditureId: string,
    params: UpdateDraftExpenditureParams
  ): Promise<ApiResponse<ExpenditureDto> & { grant_summary: GrantFinancialSummaryDto }> => {
    const res = await client.patch<
      ApiResponse<ExpenditureDto> & { grant_summary: GrantFinancialSummaryDto }
    >(`/organizations/${orgId}/expenditures/${expenditureId}`, params)
    return res.data
  },

  correct: async (
    orgId: string,
    expenditureId: string,
    params: CorrectExpenditureParams
  ): Promise<
    ApiResponse<{ original: ExpenditureDto; replacement: ExpenditureDto }> & {
      grant_summary: GrantFinancialSummaryDto
      idempotent_replay?: boolean
    }
  > => {
    const res = await client.post<
      ApiResponse<{ original: ExpenditureDto; replacement: ExpenditureDto }> & {
        grant_summary: GrantFinancialSummaryDto
        idempotent_replay?: boolean
      }
    >(`/organizations/${orgId}/expenditures/${expenditureId}/corrections`, params)
    return res.data
  },
}

// ---------------------------------------------------------------------------
// CSV Bulk Expenditure Import API (Phase 9)
// ---------------------------------------------------------------------------

export type ImportBatchStatus = 'uploaded' | 'validating' | 'validated' | 'committed' | 'failed'

export interface CsvValidationErrorDto {
  row_number: number
  field: string
  code: string
  message: string
}

export interface ImportBatchDto {
  id: string
  organization_id: string
  uploaded_by: string
  uploaded_by_name?: string | null
  original_filename: string
  file_sha256: string
  idempotency_key: string
  status: ImportBatchStatus
  total_rows: number | null
  valid_rows: number | null
  invalid_rows: number | null
  mapped_columns: string[]
  total_error_count: number
  errors_truncated: boolean
  validation_errors: CsvValidationErrorDto[]
  committed_expenditure_count: number
  created_at: string
  committed_at: string | null
}

export interface ImportPreviewRowDto {
  source_row_number: number
  grant_id: string
  project_id: string
  transaction_reference: string
  invoice_reference: string
  expense_date: string
  description: string
  category: string
  amount: string
  currency: string
}

export interface ImportPreviewDto {
  is_validated: boolean
  raw_headers: string[]
  column_mapping: Record<string, string>
  mapped_columns: string[]
  structural_errors: CsvValidationErrorDto[]
  total_detected_rows: number
  rows: ImportPreviewRowDto[]
  meta: {
    page: number
    page_size: number
    total: number
    total_pages: number
  }
}

export interface ImportContractDto {
  template_columns: string[]
  required_columns: string[]
  optional_columns: string[]
  column_aliases: Record<string, string>
  date_format: string
  currency: string
  amount_format: string
  limits: {
    max_file_size_bytes: number
    max_rows: number
    max_field_length: number
    max_validation_errors_stored: number
  }
  imported_status_policy: string
  row_numbering_rule: string
  available_grants: Array<{
    id: string
    grant_name: string
    sanction_reference: string | null
  }>
  available_projects: Array<{
    id: string
    name: string
  }>
}

export interface ImportValidationSummaryDto {
  currency: string
  total_rows: number
  valid_rows: number
  invalid_rows: number
  total_valid_amount: string
  total_error_count: number
  errors_truncated: boolean
  can_commit: boolean
  imported_status_policy: string
}

export const importsApi = {
  getContract: async (orgId: string): Promise<ApiResponse<ImportContractDto>> => {
    const res = await client.get<ApiResponse<ImportContractDto>>(`/organizations/${orgId}/imports/contract`)
    return res.data
  },

  downloadTemplate: async (orgId: string): Promise<Blob> => {
    const res = await client.get<Blob>(`/organizations/${orgId}/imports/template`, {
      responseType: 'blob',
    })
    return res.data
  },

  upload: async (
    orgId: string,
    params: { file: File; idempotency_key: string },
    onProgress?: (percent: number) => void
  ): Promise<ApiResponse<ImportBatchDto> & { idempotent_replay?: boolean }> => {
    const form = new FormData()
    form.append('file', params.file)
    form.append('idempotency_key', params.idempotency_key)
    const res = await client.post<ApiResponse<ImportBatchDto> & { idempotent_replay?: boolean }>(
      `/organizations/${orgId}/imports`,
      form,
      {
        onUploadProgress: (evt) => {
          if (onProgress && evt.total && evt.total > 0) {
            onProgress(Math.min(100, Math.round((evt.loaded * 100) / evt.total)))
          }
        },
      }
    )
    return res.data
  },

  list: async (
    orgId: string,
    params?: { status?: string; search?: string; page?: number; page_size?: number }
  ): Promise<ApiResponse<ImportBatchDto[]>> => {
    const res = await client.get<ApiResponse<ImportBatchDto[]>>(`/organizations/${orgId}/imports`, {
      params,
    })
    return res.data
  },

  get: async (
    orgId: string,
    importId: string,
    params?: { include_preview?: boolean; preview_page?: number; preview_page_size?: number }
  ): Promise<ApiResponse<ImportBatchDto> & { preview: ImportPreviewDto | null }> => {
    const res = await client.get<ApiResponse<ImportBatchDto> & { preview: ImportPreviewDto | null }>(
      `/organizations/${orgId}/imports/${importId}`,
      { params }
    )
    return res.data
  },

  validate: async (
    orgId: string,
    importId: string
  ): Promise<ApiResponse<ImportBatchDto> & { validation_summary: ImportValidationSummaryDto }> => {
    const res = await client.post<
      ApiResponse<ImportBatchDto> & { validation_summary: ImportValidationSummaryDto }
    >(`/organizations/${orgId}/imports/${importId}/validate`, {})
    return res.data
  },

  commit: async (
    orgId: string,
    importId: string,
    confirm = true
  ): Promise<
    ApiResponse<ImportBatchDto> & {
      committed_count: number
      committed_total_amount: string
      idempotent_replay?: boolean
    }
  > => {
    const res = await client.post<
      ApiResponse<ImportBatchDto> & {
        committed_count: number
        committed_total_amount: string
        idempotent_replay?: boolean
      }
    >(`/organizations/${orgId}/imports/${importId}/commit`, { confirm })
    return res.data
  },

  exportErrorsCsv: async (orgId: string, importId: string): Promise<Blob> => {
    const res = await client.get<Blob>(`/organizations/${orgId}/imports/${importId}/errors/export`, {
      responseType: 'blob',
    })
    return res.data
  },
}

export interface AuditEventDto {
  id: string
  organization_id: string | null
  actor_user_id: string | null
  actor_display_name: string | null
  event_type: string
  entity_type: string
  entity_id: string
  change_summary: Record<string, unknown> | null
  request_id: string | null
  created_at: string
}

// ---------------------------------------------------------------------------
// Platform Administration API (Phase 2)
// ---------------------------------------------------------------------------

export interface AdminUserDto {
  id: string
  email: string
  display_name: string
  status: string
  last_login_at: string | null
  created_at: string
  updated_at: string
}

export interface AdminUserDetailDto extends AdminUserDto {
  platform_roles: Array<{
    id: string
    user_id: string
    role: string
    assigned_by: string | null
    assigned_at: string
    revoked_at: string | null
  }>
  organization_memberships: Array<{
    id: string
    organization_id: string
    organization_name: string
    role: string
    invitation_status: string
    revoked_at: string | null
  }>
}

export interface ReviewerAssignmentDto {
  id: string
  reviewer_user_id: string
  organization_id: string
  scope_type: string
  grant_id: string | null
  project_id: string | null
  assigned_by: string
  created_at: string
  revoked_at: string | null
}

export interface AdminSummaryDto {
  users: { total: number; active: number; disabled: number }
  organizations: { total: number; real_world: number; synthetic_demo: number }
  reviewer_assignments: { active: number }
  review_cases: {
    total: number
    open: number
    clarification_requested: number
    escalated: number
    closed: number
  }
  public_disclosures: { published: number }
  data_sources: { total: number; active: number; by_status: Record<string, number> }
  integration_providers: { total: number; by_classification: Record<string, number> }
  notifications: { total: number; by_status: Record<string, number> }
  recent_governance_events: Array<{
    id: string
    event_type: string
    entity_type: string
    request_id: string | null
    created_at: string
  }>
}

export const adminApi = {
  listUsers: async (): Promise<ApiResponse<AdminUserDto[]> & { count: number }> => {
    const res = await client.get<ApiResponse<AdminUserDto[]> & { count: number }>('/admin/users')
    return res.data
  },

  provisionUser: async (email: string, displayName: string, initialPassword?: string): Promise<ApiResponse<AdminUserDto>> => {
    const res = await client.post<ApiResponse<AdminUserDto>>('/admin/users', {
      email,
      display_name: displayName,
      initial_password: initialPassword,
    })
    return res.data
  },

  getUser: async (userId: string): Promise<ApiResponse<AdminUserDetailDto>> => {
    const res = await client.get<ApiResponse<AdminUserDetailDto>>(`/admin/users/${userId}`)
    return res.data
  },

  updateUserStatus: async (userId: string, status: 'active' | 'disabled'): Promise<ApiResponse<AdminUserDto>> => {
    const res = await client.patch<ApiResponse<AdminUserDto>>(`/admin/users/${userId}/status`, { status })
    return res.data
  },

  assignPlatformRole: async (userId: string, role: string): Promise<ApiResponse<unknown>> => {
    const res = await client.post<ApiResponse<unknown>>(`/admin/users/${userId}/platform-roles`, { role })
    return res.data
  },

  revokePlatformRole: async (userId: string, roleId: string): Promise<{ message: string }> => {
    const res = await client.delete<{ message: string }>(`/admin/users/${userId}/platform-roles/${roleId}`)
    return res.data
  },

  listReviewerAssignments: async (): Promise<ApiResponse<ReviewerAssignmentDto[]> & { count: number }> => {
    const res = await client.get<ApiResponse<ReviewerAssignmentDto[]> & { count: number }>('/admin/reviewer-assignments')
    return res.data
  },

  createReviewerAssignment: async (params: {
    reviewer_user_id: string
    organization_id: string
    scope_type: string
    grant_id?: string
    project_id?: string
  }): Promise<ApiResponse<ReviewerAssignmentDto>> => {
    const res = await client.post<ApiResponse<ReviewerAssignmentDto>>('/admin/reviewer-assignments', params)
    return res.data
  },

  revokeReviewerAssignment: async (assignmentId: string): Promise<{ message: string }> => {
    const res = await client.delete<{ message: string }>(`/admin/reviewer-assignments/${assignmentId}`)
    return res.data
  },

  getSummary: async (): Promise<ApiResponse<AdminSummaryDto>> => {
    const res = await client.get<ApiResponse<AdminSummaryDto>>('/admin/summary')
    return res.data
  },

  getMetrics: async (): Promise<ApiResponse<Record<string, unknown>>> => {
    const res = await client.get<ApiResponse<Record<string, unknown>>>('/admin/metrics')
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
  reporting_period_start?: string | null
  reporting_period_end?: string | null
}

export interface PublicSnapshotItemView {
  item_type: string
  label: string
  amount_value: string | null  // decimal string, null = not available
  text_value: string | null
  currency: string | null
  source_status: string
  source_name: string
  source_date: string
  source_url?: string | null
}

export interface PublicReportingPeriod {
  start_date: string | null
  end_date: string | null
  label: string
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
    snapshot_id?: string
    version_number: number
    published_at: string
    reporting_period_start: string | null
    reporting_period_end: string | null
    status?: string
    submitted_at?: string | null
  }
  reporting_period?: PublicReportingPeriod
  funding: PublicSnapshotItemView[]
  expenditure: PublicSnapshotItemView[]
  projects: PublicSnapshotItemView[]
  transparency_indicators: PublicSnapshotItemView[]
  registrations?: PublicSnapshotItemView[]
  sources?: Array<{
    source_name: string
    source_status: string
    source_date: string
    source_url?: string | null
  }>
}

export interface PublicSearchParams {
  search?: string
  state?: string
  district?: string
  sector?: string
  financial_year?: string
  funding_type?: string
  sort?: 'recent' | 'name_asc'
  page?: number
  page_size?: number
}

export interface PublicFacetsData {
  published_ngos_count: number
  states: string[]
  sectors: string[]
  districts_by_state: Record<string, string[]>
  financial_years?: string[]
  funding_types?: string[]
}

export interface PublicAnalyticsData {
  published_ngos: number
  by_state: Array<{ state: string; count: number }>
  by_sector: Array<{ sector: string; count: number }>
  disclosed_totals_by_currency: Record<
    string,
    {
      funding_award: string
      funding_receipt: string
      expenditure_total: string
    }
  >
  last_updated_at: string | null
}

export const publicApi = {
  searchNgos: async (
    params: PublicSearchParams,
    options?: { signal?: AbortSignal }
  ): Promise<ApiResponse<PublicNgoSummary[]>> => {
    const res = await client.get<ApiResponse<PublicNgoSummary[]>>('/public/ngos', {
      params,
      signal: options?.signal,
    })
    return res.data
  },

  getFacets: async (options?: { signal?: AbortSignal }): Promise<ApiResponse<PublicFacetsData>> => {
    const res = await client.get<ApiResponse<PublicFacetsData>>('/public/ngos/facets', {
      signal: options?.signal,
    })
    return res.data
  },

  getNgoProfile: async (
    organizationId: string,
    options?: { signal?: AbortSignal }
  ): Promise<ApiResponse<PublicNgoDetail>> => {
    const res = await client.get<ApiResponse<PublicNgoDetail>>(`/public/ngos/${organizationId}`, {
      signal: options?.signal,
    })
    return res.data
  },

  getAnalytics: async (options?: { signal?: AbortSignal }): Promise<ApiResponse<PublicAnalyticsData>> => {
    const res = await client.get<ApiResponse<PublicAnalyticsData>>('/public/analytics', {
      signal: options?.signal,
    })
    return res.data
  },
}

// ---------------------------------------------------------------------------
// Documents, Immutable Versions, Evidence Links & Sources API (Phase 7)
// ---------------------------------------------------------------------------

export type DocumentType =
  | 'registration'
  | 'invoice'
  | 'voucher'
  | 'receipt'
  | 'grant_agreement'
  | 'sanction_letter'
  | 'utilization_certificate'
  | 'audited_financials'
  | 'progress_report'
  | 'annual_report'
  | 'bank_statement'
  | 'project_evidence'
  | 'report'
  | 'other'

export type DocumentProcessingStatus = 'uploaded' | 'scanning' | 'ready' | 'quarantined' | 'failed'
export type DocumentScanStatus = 'pending' | 'clean' | 'infected' | 'scan_failed' | 'not_scanned'
export type SourceStatus =
  | 'NGO_SUBMITTED'
  | 'REVIEWED_FOR_CONSISTENCY'
  | 'EXTERNAL_SOURCE_OBSERVED'
  | 'API_RETRIEVED'
  | 'NOT_ASSESSED'
  | 'NOT_APPLICABLE'

export const DOCUMENT_TYPE_LABELS: Record<string, string> = {
  registration: 'Registration Certificate',
  invoice: 'Vendor Invoice',
  voucher: 'Payment Voucher',
  receipt: 'Receipt',
  grant_agreement: 'Grant Agreement',
  sanction_letter: 'Sanction Letter',
  utilization_certificate: 'Utilization Certificate (UC)',
  audited_financials: 'Audited Financials',
  progress_report: 'Progress Report',
  annual_report: 'Annual Report',
  bank_statement: 'Bank Statement',
  project_evidence: 'Project Evidence',
  report: 'Activity / Audit Report',
  other: 'Other Supporting Document',
}

export function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes < 0) return '—'
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

export interface DocumentVersionDto {
  id: string
  organization_id: string
  document_id: string
  version_number: number
  original_filename: string
  mime_type: string
  size_bytes: number
  sha256_checksum: string
  processing_status: DocumentProcessingStatus
  scan_status: DocumentScanStatus
  scanned_at: string | null
  uploaded_by: string
  uploaded_at: string
}

export interface DocumentDto {
  id: string
  organization_id: string
  title: string
  document_type: DocumentType
  is_synthetic_demo?: boolean
  created_by: string
  created_at: string
  version_count: number
  evidence_link_count: number
  latest_version?: DocumentVersionDto
}

export interface EvidenceLinkDto {
  id: string
  organization_id: string
  document_version_id: string
  grant_id: string | null
  funding_receipt_id: string | null
  project_id: string | null
  expenditure_id: string | null
  review_case_id: string | null
  target_type: 'grant' | 'funding_receipt' | 'project' | 'expenditure' | 'review_case'
  target_id: string
  target_label: string | null
  linked_by: string
  created_at: string
  document_id?: string
  document_title?: string
  document_type?: DocumentType
  version_number?: number
  original_filename?: string
  mime_type?: string
  size_bytes?: number
  sha256_checksum?: string
  processing_status?: DocumentProcessingStatus
  scan_status?: DocumentScanStatus
}

export interface SourceRecordDto {
  id: string
  organization_id: string
  source_type: string
  source_name: string
  source_url: string | null
  document_version_id: string | null
  source_status: SourceStatus
  observed_at: string
  reporting_period_start: string | null
  reporting_period_end: string | null
  notes: string | null
  dataset_identifier?: string | null
  external_record_id?: string | null
  publication_date?: string | null
  import_batch_id?: string | null
  file_checksum?: string | null
  license_info?: string | null
  data_origin?: string
  human_review_status?: 'pending_review' | 'verified_match' | 'discrepancy_noted' | 'not_verified' | 'unreviewed'
  recorded_by: string
  created_at: string
}

export interface DocumentDetailDto {
  document: DocumentDto
  versions: DocumentVersionDto[]
  evidence_links: EvidenceLinkDto[]
  sources: SourceRecordDto[]
}

export const documentsApi = {
  list: async (
    orgId: string,
    params?: {
      document_type?: string
      search?: string
      grant_id?: string
      project_id?: string
      funding_receipt_id?: string
      page?: number
      page_size?: number
    }
  ): Promise<ApiResponse<DocumentDto[]>> => {
    const res = await client.get<ApiResponse<DocumentDto[]>>(`/organizations/${orgId}/documents`, { params })
    return res.data
  },

  get: async (orgId: string, documentId: string): Promise<ApiResponse<DocumentDetailDto>> => {
    const res = await client.get<ApiResponse<DocumentDetailDto>>(
      `/organizations/${orgId}/documents/${documentId}`
    )
    return res.data
  },

  upload: async (
    orgId: string,
    params: { title: string; document_type: string; file: File },
    onProgress?: (percent: number) => void
  ): Promise<ApiResponse<{ document: DocumentDto; version: DocumentVersionDto }>> => {
    const form = new FormData()
    form.append('title', params.title)
    form.append('document_type', params.document_type)
    form.append('file', params.file)
    const res = await client.post<ApiResponse<{ document: DocumentDto; version: DocumentVersionDto }>>(
      `/organizations/${orgId}/documents`,
      form,
      {
        onUploadProgress: (evt) => {
          if (onProgress && evt.total && evt.total > 0) {
            onProgress(Math.min(100, Math.round((evt.loaded * 100) / evt.total)))
          }
        },
      }
    )
    return res.data
  },

  listVersions: async (
    orgId: string,
    documentId: string,
    params?: { page?: number; page_size?: number }
  ): Promise<ApiResponse<DocumentVersionDto[]>> => {
    const res = await client.get<ApiResponse<DocumentVersionDto[]>>(
      `/organizations/${orgId}/documents/${documentId}/versions`,
      { params }
    )
    return res.data
  },

  uploadVersion: async (
    orgId: string,
    documentId: string,
    file: File,
    onProgress?: (percent: number) => void
  ): Promise<ApiResponse<DocumentVersionDto>> => {
    const form = new FormData()
    form.append('file', file)
    const res = await client.post<ApiResponse<DocumentVersionDto>>(
      `/organizations/${orgId}/documents/${documentId}/versions`,
      form,
      {
        onUploadProgress: (evt) => {
          if (onProgress && evt.total && evt.total > 0) {
            onProgress(Math.min(100, Math.round((evt.loaded * 100) / evt.total)))
          }
        },
      }
    )
    return res.data
  },

  fetchBlob: async (
    orgId: string,
    documentId: string,
    versionId: string,
    disposition: 'inline' | 'attachment' = 'inline'
  ): Promise<{ blob: Blob; contentType: string; sha256: string | null }> => {
    const res = await client.get<Blob>(
      `/organizations/${orgId}/documents/${documentId}/versions/${versionId}/download`,
      {
        params: { disposition },
        responseType: 'blob',
      }
    )
    return {
      blob: res.data,
      contentType: String(res.headers['content-type'] || 'application/octet-stream'),
      sha256: res.headers['x-document-sha256'] ? String(res.headers['x-document-sha256']) : null,
    }
  },
}

export const evidenceLinksApi = {
  list: async (
    orgId: string,
    params?: {
      document_id?: string
      document_version_id?: string
      grant_id?: string
      funding_receipt_id?: string
      project_id?: string
      expenditure_id?: string
      review_case_id?: string
      page?: number
      page_size?: number
    }
  ): Promise<ApiResponse<EvidenceLinkDto[]>> => {
    const res = await client.get<ApiResponse<EvidenceLinkDto[]>>(
      `/organizations/${orgId}/evidence-links`,
      { params }
    )
    return res.data
  },

  create: async (
    orgId: string,
    params: {
      document_version_id: string
      grant_id?: string
      funding_receipt_id?: string
      project_id?: string
      expenditure_id?: string
      review_case_id?: string
    }
  ): Promise<ApiResponse<EvidenceLinkDto>> => {
    const res = await client.post<ApiResponse<EvidenceLinkDto>>(
      `/organizations/${orgId}/evidence-links`,
      params
    )
    return res.data
  },
}

export const sourcesApi = {
  list: async (
    orgId: string,
    params?: {
      source_status?: string
      source_type?: string
      document_version_id?: string
      page?: number
      page_size?: number
    }
  ): Promise<ApiResponse<SourceRecordDto[]>> => {
    const res = await client.get<ApiResponse<SourceRecordDto[]>>(`/organizations/${orgId}/sources`, {
      params,
    })
    return res.data
  },

  create: async (
    orgId: string,
    params: {
      source_type: string
      source_name: string
      source_url?: string | null
      document_version_id?: string | null
      source_status: SourceStatus
      observed_at: string
      reporting_period_start?: string | null
      reporting_period_end?: string | null
      notes?: string | null
    }
  ): Promise<ApiResponse<SourceRecordDto>> => {
    const res = await client.post<ApiResponse<SourceRecordDto>>(
      `/organizations/${orgId}/sources`,
      params
    )
    return res.data
  },

  get: async (orgId: string, sourceId: string): Promise<ApiResponse<SourceRecordDto>> => {
    const res = await client.get<ApiResponse<SourceRecordDto>>(
      `/organizations/${orgId}/sources/${sourceId}`
    )
    return res.data
  },

  review: async (
    orgId: string,
    sourceId: string,
    body: {
      human_review_status: 'pending_review' | 'verified_match' | 'discrepancy_noted' | 'not_verified'
      notes?: string
    }
  ): Promise<ApiResponse<SourceRecordDto>> => {
    const res = await client.patch<ApiResponse<SourceRecordDto>>(
      `/organizations/${orgId}/sources/${sourceId}/review`,
      body
    )
    return res.data
  },
}

// ---------------------------------------------------------------------------
// GrantTrace Deterministic Reconciliation API (Phase 10)
// ---------------------------------------------------------------------------

export interface FindingRecordDetailDto {
  type: 'expenditure' | 'budget_allocation' | 'funding_receipt' | 'document_version'
  transaction_reference?: string
  invoice_reference?: string | null
  expense_date?: string
  category?: string
  amount?: string
  allocated_amount?: string
  currency?: string
  status?: string
  description?: string
  revision_number?: number
  is_current?: boolean
  received_date?: string
  reference_number?: string | null
  document_id?: string
  document_title?: string
  version_number?: number
  original_filename?: string
  processing_status?: string
  sha256_checksum?: string
}

export interface FindingRecordDto {
  id: string
  record_role: 'subject' | 'comparison' | 'supporting'
  expenditure_id: string | null
  funding_receipt_id: string | null
  budget_allocation_id: string | null
  document_version_id: string | null
  record_detail: FindingRecordDetailDto | null
}

export interface FindingDto {
  id: string
  rule_run_id: string
  organization_id: string
  grant_id: string | null
  finding_fingerprint: string
  rule_code: string
  rule_version: string
  summary: string
  observed_amount: string | null
  expected_amount: string | null
  difference_amount: string | null
  calculation_details: Record<string, unknown>
  created_at: string
  finding_records_count: number
  review_case_id?: string | null
  review_case_status?: string | null
}

export interface FindingDetailDto extends FindingDto {
  finding_records: FindingRecordDto[]
}

export interface ReconciliationRunDto {
  id: string
  organization_id: string
  grant_id: string
  ruleset_version: string
  input_fingerprint: string
  status: 'running' | 'completed' | 'failed'
  initiated_by: string | null
  started_at: string
  completed_at: string | null
  finding_count: number
  findings_by_rule: Record<string, number>
  is_stale: boolean
  reused: boolean
  financial_summary?: GrantFinancialSummaryDto | null
}

export interface GrantReconciliationSummaryDto {
  grant_id: string
  latest_run_id: string | null
  latest_run_status: 'running' | 'completed' | 'failed' | null
  ruleset_version: string | null
  completed_at: string | null
  started_at: string | null
  finding_count: number
  findings_by_rule: Record<string, number>
  is_stale: boolean
}

export interface ReportedBalanceDto {
  id: string
  organization_id: string
  grant_id: string
  balance_type:
    | 'remaining_award'
    | 'remaining_received_funds'
    | 'recognized_expenditure'
    | 'funds_received'
    | 'undisbursed_award'
  reported_amount: string
  reporting_period_start: string | null
  reporting_period_end: string | null
  source_description: string | null
  created_by: string | null
  created_at: string
}

export interface ReconciliationListResponse extends ApiResponse<ReconciliationRunDto[]> {
  current_input_fingerprint?: string
  ruleset_version?: string
}

export const reconciliationApi = {
  initiate: async (
    orgId: string,
    grantId: string,
    params?: {
      reporting_period_start?: string | null
      reporting_period_end?: string | null
      evidence_required_above_amount?: string | null
      required_evidence_categories?: string[] | null
    }
  ): Promise<ApiResponse<ReconciliationRunDto>> => {
    const res = await client.post<ApiResponse<ReconciliationRunDto>>(
      `/organizations/${orgId}/grants/${grantId}/reconciliations`,
      params ?? {}
    )
    return res.data
  },

  listForGrant: async (
    orgId: string,
    grantId: string,
    params?: { page?: number; page_size?: number }
  ): Promise<ReconciliationListResponse> => {
    const res = await client.get<ReconciliationListResponse>(
      `/organizations/${orgId}/grants/${grantId}/reconciliations`,
      { params }
    )
    return res.data
  },

  getOrgSummary: async (
    orgId: string
  ): Promise<ApiResponse<GrantReconciliationSummaryDto[]>> => {
    const res = await client.get<ApiResponse<GrantReconciliationSummaryDto[]>>(
      `/organizations/${orgId}/reconciliations/summary`
    )
    return res.data
  },

  getRun: async (
    orgId: string,
    runId: string
  ): Promise<ApiResponse<ReconciliationRunDto>> => {
    const res = await client.get<ApiResponse<ReconciliationRunDto>>(
      `/organizations/${orgId}/reconciliations/${runId}`
    )
    return res.data
  },

  listFindings: async (
    orgId: string,
    runId: string,
    params?: { rule_code?: string; page?: number; page_size?: number }
  ): Promise<ApiResponse<FindingDto[]>> => {
    const res = await client.get<ApiResponse<FindingDto[]>>(
      `/organizations/${orgId}/reconciliations/${runId}/findings`,
      { params }
    )
    return res.data
  },

  getFinding: async (
    orgId: string,
    findingId: string
  ): Promise<ApiResponse<FindingDetailDto>> => {
    const res = await client.get<ApiResponse<FindingDetailDto>>(
      `/organizations/${orgId}/findings/${findingId}`
    )
    return res.data
  },

  listReportedBalances: async (
    orgId: string,
    grantId: string,
    params?: { page?: number; page_size?: number }
  ): Promise<ApiResponse<ReportedBalanceDto[]>> => {
    const res = await client.get<ApiResponse<ReportedBalanceDto[]>>(
      `/organizations/${orgId}/grants/${grantId}/reported-balances`,
      { params }
    )
    return res.data
  },

  createReportedBalance: async (
    orgId: string,
    grantId: string,
    body: {
      balance_type:
        | 'remaining_award'
        | 'remaining_received_funds'
        | 'recognized_expenditure'
        | 'funds_received'
        | 'undisbursed_award'
      reported_amount: string
      reporting_period_start?: string | null
      reporting_period_end?: string | null
      source_description?: string | null
    }
  ): Promise<ApiResponse<ReportedBalanceDto>> => {
    const res = await client.post<ApiResponse<ReportedBalanceDto>>(
      `/organizations/${orgId}/grants/${grantId}/reported-balances`,
      body
    )
    return res.data
  },

  createCaseForFinding: async (
    orgId: string,
    findingId: string
  ): Promise<ApiResponse<ReviewCaseSummaryDto>> => {
    const res = await client.post<ApiResponse<ReviewCaseSummaryDto>>(
      `/organizations/${orgId}/findings/${findingId}/review-case`
    )
    return res.data
  },
}

// ============================================================================
// Phase 11: Reviewer Cases & NGO Clarification
// ============================================================================

export type ReviewCaseStatus =
  | 'new'
  | 'under_review'
  | 'clarification_requested'
  | 'response_received'
  | 'resolved'
  | 'unsubstantiated'
  | 'escalated'

export type ReviewerCaseActionType =
  | 'start_review'
  | 'request_clarification'
  | 'resolve'
  | 'mark_unsubstantiated'
  | 'escalate'
  | 'add_note'

export interface ReviewCaseSummaryDto {
  id: string
  organization_id: string
  finding_id: string
  assigned_reviewer_user_id: string | null
  status: ReviewCaseStatus
  version: number
  created_at: string
  updated_at: string
  closed_at: string | null
  created?: boolean
}

export interface ReviewEventDto {
  id: string
  organization_id: string
  review_case_id: string
  actor_user_id: string
  actor_display_name: string | null
  actor_role_label: string | null
  event_type: string
  previous_status: string | null
  new_status: string | null
  message: string | null
  document_version_id: string | null
  document_id: string | null
  document_title: string | null
  document_filename: string | null
  document_processing_status: string | null
  parent_event_id: string | null
  created_at: string
}

export interface ReviewCaseListItemDto {
  id: string
  organization_id: string
  organization_name: string
  finding_id: string
  rule_run_id: string
  grant_id: string
  grant_name: string
  project_ids: string[]
  rule_code: string
  rule_version: string
  ruleset_version: string
  finding_summary: string
  observed_amount: string | null
  expected_amount: string | null
  difference_amount: string | null
  assigned_reviewer_user_id: string | null
  assigned_reviewer_name: string | null
  status: ReviewCaseStatus
  version: number
  clarification_rounds: number
  latest_clarification_message: string | null
  latest_clarification_at: string | null
  created_at: string
  updated_at: string
  closed_at: string | null
}

export interface ReviewCaseSupportingRecordDto {
  id: string
  record_role: 'subject' | 'comparison' | 'supporting'
  expenditure_id: string | null
  funding_receipt_id: string | null
  budget_allocation_id: string | null
  document_version_id: string | null
  detail: Record<string, unknown>
}

export interface ReviewCaseEvidenceLinkDto {
  id: string
  organization_id: string
  target_type: 'review_case' | 'expenditure' | 'grant' | 'project' | 'funding_receipt'
  target_id: string
  document_version_id: string
  document_id: string
  document_title: string
  document_type: string
  version_number: number
  original_filename: string
  mime_type: string
  size_bytes: number
  sha256_checksum: string
  processing_status: string
  scan_status: string
  uploaded_at: string | null
  created_at: string | null
}

export interface ReviewCaseSourceObservationDto {
  id: string
  document_version_id: string | null
  source_type: string
  source_name: string
  source_url: string | null
  source_status: string
  observed_at: string | null
  reporting_period_start: string | null
  reporting_period_end: string | null
  notes: string | null
}

export interface ReviewCaseDetailDto extends ReviewCaseListItemDto {
  reconciliation_started_at: string
  reconciliation_completed_at: string | null
  input_fingerprint: string
  finding_fingerprint: string
  calculation_details: Record<string, unknown>
  supporting_records: ReviewCaseSupportingRecordDto[]
  case_evidence_links: ReviewCaseEvidenceLinkDto[]
  source_observations: ReviewCaseSourceObservationDto[]
  events: ReviewEventDto[]
  available_actions: string[]
  disclaimer: string
}

export interface ReviewQueueWorkloadDto {
  total_assigned: number
  counts_by_status: Record<string, number>
  recent_events: ReviewEventDto[]
  assigned_organizations_count?: number
  total_grants_under_review?: number
  open_findings_count?: number
  missing_evidence_count?: number
  data_completeness_pct?: number | null
  upcoming_deadlines_count?: number
  assigned_organizations?: Array<{
    organization_id: string
    organization_name: string
    grants_count: number
  }>
}

export interface AdminReviewCaseDto {
  id: string
  organization_id: string
  organization_name: string
  finding_id: string
  grant_id: string
  grant_name: string
  rule_code: string
  status: ReviewCaseStatus
  version: number
  assigned_reviewer_user_id: string | null
  assigned_reviewer_name: string | null
  requires_grant_or_org_scope: boolean
  project_ids: string[]
  created_at: string
  updated_at: string
  closed_at: string | null
}

export const reviewCasesApi = {
  getWorkload: async (): Promise<ApiResponse<ReviewQueueWorkloadDto>> => {
    const res = await client.get<ApiResponse<ReviewQueueWorkloadDto>>('/review/workload')
    return res.data
  },

  list: async (params?: {
    status?: string
    organization_id?: string
    grant_id?: string
    rule_code?: string
    page?: number
    page_size?: number
  }): Promise<ApiResponse<ReviewCaseListItemDto[]>> => {
    const res = await client.get<ApiResponse<ReviewCaseListItemDto[]>>('/review/cases', { params })
    return res.data
  },

  getDetail: async (caseId: string): Promise<ApiResponse<ReviewCaseDetailDto>> => {
    const res = await client.get<ApiResponse<ReviewCaseDetailDto>>(`/review/cases/${caseId}`)
    return res.data
  },

  executeAction: async (
    caseId: string,
    body: {
      action: ReviewerCaseActionType
      message?: string | null
      document_version_id?: string | null
      expected_version?: number
    }
  ): Promise<ApiResponse<ReviewCaseDetailDto>> => {
    const res = await client.post<ApiResponse<ReviewCaseDetailDto>>(
      `/review/cases/${caseId}/actions`,
      body
    )
    return res.data
  },

  listEvents: async (caseId: string): Promise<ApiResponse<ReviewEventDto[]>> => {
    const res = await client.get<ApiResponse<ReviewEventDto[]>>(`/review/cases/${caseId}/events`)
    return res.data
  },

  create: async (body: {
    finding_id: string
    organization_id?: string
    assigned_reviewer_user_id?: string
  }): Promise<ApiResponse<ReviewCaseSummaryDto>> => {
    const res = await client.post<ApiResponse<ReviewCaseSummaryDto>>('/review/cases', body)
    return res.data
  },
}

export const ngoClarificationsApi = {
  list: async (
    orgId: string,
    params?: { status?: string; grant_id?: string; page?: number; page_size?: number }
  ): Promise<ApiResponse<ReviewCaseListItemDto[]>> => {
    const res = await client.get<ApiResponse<ReviewCaseListItemDto[]>>(
      `/organizations/${orgId}/review-cases`,
      { params }
    )
    return res.data
  },

  getDetail: async (orgId: string, caseId: string): Promise<ApiResponse<ReviewCaseDetailDto>> => {
    const res = await client.get<ApiResponse<ReviewCaseDetailDto>>(
      `/organizations/${orgId}/review-cases/${caseId}`
    )
    return res.data
  },

  submitResponse: async (
    orgId: string,
    caseId: string,
    body: {
      message: string
      document_version_id?: string | null
      clarification_event_id?: string | null
      expected_version?: number
    }
  ): Promise<ApiResponse<ReviewCaseDetailDto>> => {
    const res = await client.post<ApiResponse<ReviewCaseDetailDto>>(
      `/organizations/${orgId}/review-cases/${caseId}/responses`,
      body
    )
    return res.data
  },
}

export const adminReviewCasesApi = {
  list: async (params?: {
    organization_id?: string
    status?: string
    unassigned_only?: boolean
    page?: number
    page_size?: number
  }): Promise<ApiResponse<AdminReviewCaseDto[]>> => {
    const res = await client.get<ApiResponse<AdminReviewCaseDto[]>>('/admin/review-cases', { params })
    return res.data
  },

  assign: async (
    caseId: string,
    body: { reviewer_user_id: string; note?: string | null }
  ): Promise<ApiResponse<ReviewCaseSummaryDto>> => {
    const res = await client.post<ApiResponse<ReviewCaseSummaryDto>>(
      `/review/cases/${caseId}/assign`,
      body
    )
    return res.data
  },
}

// ---------------------------------------------------------------------------
// Controlled Disclosure & Publication Moderation API (Phase 12)
// ---------------------------------------------------------------------------

export type DisclosureStatus =
  | 'draft'
  | 'submitted'
  | 'returned'
  | 'published'
  | 'superseded'
  | 'retracted'

export type AllowedDisclosureItemType =
  | 'funding_award'
  | 'funding_receipt'
  | 'expenditure_total'
  | 'expenditure_category'
  | 'project_summary'
  | 'registration_reference'
  | 'fcra_reference'
  | 'disclosure_availability'
  | 'transparency_indicator'

export interface DisclosureItemDto {
  id: string
  organization_id: string
  snapshot_id: string
  item_type: AllowedDisclosureItemType
  label: string
  amount_value: string | null
  text_value: string | null
  currency: string | null
  source_record_id: string
  public_source_name: string
  public_source_status: SourceStatus
  public_source_date: string
  public_source_url: string | null
  created_at: string
}

export interface DisclosureListItemDto {
  id: string
  organization_id: string
  organization_name: string
  version_number: number
  version: number
  status: DisclosureStatus
  public_name: string
  public_state: string
  public_district: string
  public_sector: string
  reporting_period_start: string | null
  reporting_period_end: string | null
  item_count: number
  source_completeness_summary: Record<string, number>
  moderation_reason: string | null
  submitted_at: string | null
  approved_at: string | null
  published_at: string | null
  retracted_at: string | null
  created_at: string
  updated_at: string
}

export interface PrivacyCheckResultDto {
  check_id: string
  label: string
  passed: boolean
  details: string[]
}

export interface SnapshotDiffComparisonDto {
  current_published_snapshot_id: string
  current_published_version_number: number
  current_published_at: string | null
  period_changed: boolean
  identity_changed: boolean
  added_items: Array<{
    item_type: string
    label: string
    amount_value: string | null
    text_value: string | null
    source_status?: string
  }>
  removed_items: Array<{ item_type: string; label: string; amount_value: string | null; text_value: string | null }>
  changed_items: Array<{
    item_type: string
    label: string
    previous_amount: string | null
    proposed_amount: string | null
    previous_text: string | null
    proposed_text: string | null
    previous_source_status: string
    proposed_source_status: string
  }>
  unchanged_count: number
}

export interface DisclosureDetailDto extends DisclosureListItemDto {
  public_description: string | null
  submitted_by: string | null
  approved_by: string | null
  retracted_by: string | null
  items: DisclosureItemDto[]
  public_preview: PublicNgoDetail
  privacy_checks: PrivacyCheckResultDto[]
  current_published_comparison: SnapshotDiffComparisonDto | null
  available_actions: string[]
}

export interface EligibleFactsCatalogDto {
  organization_defaults: {
    public_name: string
    public_state: string
    public_district: string
    public_sector: string
    public_description: string | null
    registration_reference: string | null
  }
  financial_summary: OrgFinancialSummaryDto
  projects: Array<{
    id: string
    name: string
    sector: string
    operational_area: string | null
    status: string
    start_date: string
    end_date: string | null
  }>
  source_records: Array<{
    id: string
    source_type: string
    source_name: string
    source_status: SourceStatus
    observed_at: string
    reporting_period_start: string | null
    reporting_period_end: string | null
    source_url: string | null
  }>
}

export interface CreateDisclosureParams {
  public_name?: string | null
  public_state?: string | null
  public_district?: string | null
  public_sector?: string | null
  public_description?: string | null
  reporting_period_start?: string | null
  reporting_period_end?: string | null
}

export interface UpdateDisclosureParams extends CreateDisclosureParams {
  expected_version?: number
}

export interface CreateDisclosureItemParams {
  item_type: AllowedDisclosureItemType
  label: string
  amount_value?: string | null
  text_value?: string | null
  currency?: string | null
  source_record_id: string
  public_source_name?: string | null
  public_source_status?: SourceStatus | null
  public_source_url?: string | null
}

export type UpdateDisclosureItemParams = Partial<CreateDisclosureItemParams>

export const disclosuresApi = {
  list: async (
    orgId: string,
    params?: { status?: DisclosureStatus; page?: number; page_size?: number }
  ): Promise<ApiResponse<DisclosureListItemDto[]>> => {
    const res = await client.get<ApiResponse<DisclosureListItemDto[]>>(
      `/organizations/${orgId}/disclosures`,
      { params }
    )
    return res.data
  },

  getEligibleFacts: async (
    orgId: string,
    params?: { period_start?: string; period_end?: string }
  ): Promise<ApiResponse<EligibleFactsCatalogDto>> => {
    const res = await client.get<ApiResponse<EligibleFactsCatalogDto>>(
      `/organizations/${orgId}/disclosures/eligible-facts`,
      { params }
    )
    return res.data
  },

  create: async (
    orgId: string,
    body: CreateDisclosureParams
  ): Promise<ApiResponse<DisclosureDetailDto>> => {
    const res = await client.post<ApiResponse<DisclosureDetailDto>>(
      `/organizations/${orgId}/disclosures`,
      body
    )
    return res.data
  },

  getDetail: async (
    orgId: string,
    snapshotId: string
  ): Promise<ApiResponse<DisclosureDetailDto>> => {
    const res = await client.get<ApiResponse<DisclosureDetailDto>>(
      `/organizations/${orgId}/disclosures/${snapshotId}`
    )
    return res.data
  },

  update: async (
    orgId: string,
    snapshotId: string,
    body: UpdateDisclosureParams
  ): Promise<ApiResponse<DisclosureDetailDto>> => {
    const res = await client.patch<ApiResponse<DisclosureDetailDto>>(
      `/organizations/${orgId}/disclosures/${snapshotId}`,
      body
    )
    return res.data
  },

  addItem: async (
    orgId: string,
    snapshotId: string,
    body: CreateDisclosureItemParams
  ): Promise<ApiResponse<DisclosureItemDto>> => {
    const res = await client.post<ApiResponse<DisclosureItemDto>>(
      `/organizations/${orgId}/disclosures/${snapshotId}/items`,
      body
    )
    return res.data
  },

  updateItem: async (
    orgId: string,
    snapshotId: string,
    itemId: string,
    body: UpdateDisclosureItemParams
  ): Promise<ApiResponse<DisclosureItemDto>> => {
    const res = await client.patch<ApiResponse<DisclosureItemDto>>(
      `/organizations/${orgId}/disclosures/${snapshotId}/items/${itemId}`,
      body
    )
    return res.data
  },

  deleteItem: async (
    orgId: string,
    snapshotId: string,
    itemId: string
  ): Promise<ApiResponse<{ deleted: boolean; item_id: string }>> => {
    const res = await client.delete<ApiResponse<{ deleted: boolean; item_id: string }>>(
      `/organizations/${orgId}/disclosures/${snapshotId}/items/${itemId}`
    )
    return res.data
  },

  submit: async (
    orgId: string,
    snapshotId: string,
    body?: { confirm?: boolean; expected_version?: number }
  ): Promise<ApiResponse<DisclosureDetailDto>> => {
    const res = await client.post<ApiResponse<DisclosureDetailDto>>(
      `/organizations/${orgId}/disclosures/${snapshotId}/submit`,
      body ?? { confirm: true }
    )
    return res.data
  },
}

export interface ModerationQueueMeta {
  page: number
  page_size: number
  total: number
  total_pages: number
  counts_by_status: Record<string, number>
}

export const moderationApi = {
  list: async (params?: {
    status?: Exclude<DisclosureStatus, 'draft'>
    organization_id?: string
    search?: string
    page?: number
    page_size?: number
  }): Promise<{ data: DisclosureListItemDto[]; meta: ModerationQueueMeta; request_id: string }> => {
    const res = await client.get<{
      data: DisclosureListItemDto[]
      meta: ModerationQueueMeta
      request_id: string
    }>('/moderation/disclosures', { params })
    return res.data
  },

  getDetail: async (snapshotId: string): Promise<ApiResponse<DisclosureDetailDto>> => {
    const res = await client.get<ApiResponse<DisclosureDetailDto>>(
      `/moderation/disclosures/${snapshotId}`
    )
    return res.data
  },

  approve: async (
    snapshotId: string,
    body?: { confirm?: boolean; expected_version?: number }
  ): Promise<ApiResponse<DisclosureDetailDto>> => {
    const res = await client.post<ApiResponse<DisclosureDetailDto>>(
      `/moderation/disclosures/${snapshotId}/approve`,
      body ?? { confirm: true }
    )
    return res.data
  },

  returnSnapshot: async (
    snapshotId: string,
    body: { reason: string; confirm?: boolean; expected_version?: number }
  ): Promise<ApiResponse<DisclosureDetailDto>> => {
    const res = await client.post<ApiResponse<DisclosureDetailDto>>(
      `/moderation/disclosures/${snapshotId}/return`,
      body
    )
    return res.data
  },

  retract: async (
    snapshotId: string,
    body: { reason: string; confirm?: boolean; expected_version?: number }
  ): Promise<ApiResponse<DisclosureDetailDto>> => {
    const res = await client.post<ApiResponse<DisclosureDetailDto>>(
      `/moderation/disclosures/${snapshotId}/retract`,
      body
    )
    return res.data
  },
}

export interface ProofExtractFieldDto {
  field_name: string
  raw_text: string | null
  normalized_value: string | null
  page_number: number | null
  bbox: { page: number; x0: number; y0: number; x1: number; y1: number; coord_space: string } | null
  method: string
  ocr_engine_confidence: number | null
  heuristic_confidence: number | null
  confidence_calibrated: boolean
  validation_status: string
  human_confirmed: boolean
  warnings: string[]
  alternatives: Array<{
    raw_text: string
    normalized_value: string | null
    page_number: number
    heuristic_score: number
  }>
}

export interface DocumentExtractionDto {
  id: string
  organization_id: string
  document_id: string
  document_version_id: string
  input_sha256: string
  status: string
  committed: boolean
  engine_name: string | null
  engine_version: string | null
  model_version: string | null
  pipeline_version: string
  preprocessing_profile: string
  extracted_fields: ProofExtractFieldDto[]
  reviewed_fields: Record<
    string,
    { action: string; value: string | null; original_value: string | null; reviewed_at: string }
  > | null
  arithmetic_consistency: {
    checked: boolean
    consistent: boolean | null
    expected_total: string | null
    observed_total: string | null
    delta: string | null
    reason: string
  } | null
  abstention_reasons: string[]
  warnings: string[]
  page_classifications: Array<{ page_number: number; route: string; native_char_count: number; reason: string }>
  raw_text_preview: string | null
  error_code: string | null
  error_message: string | null
  requested_by: string
  confirmed_by: string | null
  confirmed_at: string | null
  prefilled_expenditure_id: string | null
  created_at: string
  updated_at: string
  reused: boolean
  limitations: string[]
  corrections: Array<{
    id: string
    field_name: string
    action: string
    original_value: string | null
    corrected_value: string | null
    rationale: string | null
    actor_id: string
    created_at: string
  }>
}

export const proofextractApi = {
  initiate: async (
    orgId: string,
    documentId: string,
    versionId: string,
    body?: {
      preprocess_profile?: 'raw' | 'light_normalize' | 'contrast_deskew' | 'binarize_clean'
      idempotency_key?: string
      force_reprocess?: boolean
    }
  ): Promise<ApiResponse<DocumentExtractionDto>> => {
    const res = await client.post<ApiResponse<DocumentExtractionDto>>(
      `/organizations/${orgId}/documents/${documentId}/versions/${versionId}/extractions`,
      body ?? {}
    )
    return res.data
  },

  listByVersion: async (
    orgId: string,
    documentId: string,
    versionId: string
  ): Promise<ApiResponse<DocumentExtractionDto[]>> => {
    const res = await client.get<ApiResponse<DocumentExtractionDto[]>>(
      `/organizations/${orgId}/documents/${documentId}/versions/${versionId}/extractions`
    )
    return res.data
  },

  getDetail: async (orgId: string, extractionId: string): Promise<ApiResponse<DocumentExtractionDto>> => {
    const res = await client.get<ApiResponse<DocumentExtractionDto>>(
      `/organizations/${orgId}/extractions/${extractionId}`
    )
    return res.data
  },

  review: async (
    orgId: string,
    extractionId: string,
    body: {
      decision: 'save_edits' | 'confirm' | 'reject_extraction'
      field_actions: Array<{
        field_name: string
        action: 'accept' | 'correct' | 'reject' | 'mark_unavailable'
        corrected_value?: string | null
        rationale?: string | null
      }>
      rationale?: string
    }
  ): Promise<ApiResponse<DocumentExtractionDto>> => {
    const res = await client.post<ApiResponse<DocumentExtractionDto>>(
      `/organizations/${orgId}/extractions/${extractionId}/review`,
      body
    )
    return res.data
  },

  createDraftExpenditure: async (
    orgId: string,
    extractionId: string,
    body: {
      grant_id: string
      project_id: string
      transaction_reference: string
      invoice_reference?: string | null
      expense_date: string
      category: string
      amount: string
      currency: 'INR'
      description: string
      idempotency_key?: string
    }
  ): Promise<
    ApiResponse<{
      expenditure_id: string
      status: string
      amount: string
      evidence_link_id: string
    }>
  > => {
    const res = await client.post<
      ApiResponse<{
        expenditure_id: string
        status: string
        amount: string
        evidence_link_id: string
      }>
    >(`/organizations/${orgId}/extractions/${extractionId}/create-expenditure-draft`, body)
    return res.data
  },
}

// ============================================================================
// Phase 15.3 — ExplainMyAlert Evidence-Grounded Explanations
// ============================================================================

export type ExplainLanguage = 'en' | 'hi' | 'mr'

export interface CalculationOperandDto {
  name: string
  label: string
  value: string | null
  unit: string | null
  is_missing: boolean
}

export interface FinancialCalculationBreakdownDto {
  currency: string
  observed_amount: string | null
  expected_amount: string | null
  difference_amount: string | null
  difference_sign_convention: string | null
  formula: string
  operands: CalculationOperandDto[]
}

export interface ExplanationSupportingRecordDto {
  citation_id: string
  record_role: string
  record_type: string
  record_id: string
  transaction_reference: string | null
  invoice_reference: string | null
  category: string | null
  record_date: string | null
  amount_inr: string | null
  status: string | null
  summary_label: string
  navigate_path: string | null
}

export interface ExplanationEvidenceCitationDto {
  citation_id: string
  document_version_id: string
  document_id: string | null
  document_title: string | null
  original_filename: string | null
  version_number: number | null
  processing_status: string | null
  scan_status: string | null
  sha256_prefix: string | null
  proofextract_state: string | null
  proofextract_extraction_id: string | null
  proofextract_pipeline_version: string | null
  proofextract_summary: string | null
}

export interface ExplanationSourceCitationDto {
  citation_id: string
  source_record_id: string | null
  source_name: string
  source_type: string
  source_status: string
  observation_date: string | null
}

export interface ExplanationVersionMetaDto {
  id: string
  finding_id: string
  organization_id: string
  version_number: number
  context_fingerprint: string
  rule_code: string
  rule_version: string
  ruleset_version: string
  template_version: string
  prompt_version: string | null
  language: ExplainLanguage
  generation_method: string
  provider_name: string
  model_version: string | null
  validation_status: string
  fallback_reason: string | null
  is_stale_at_generation: boolean
  created_at: string
}

export interface FindingExplanationDto {
  id: string
  explanation_id: string
  finding_id: string
  organization_id: string
  grant_id: string
  version_number: number
  context_fingerprint: string
  rule_code: string
  rule_version: string
  ruleset_version: string
  generation_method: string
  explanation_version: string
  template_version: string
  prompt_version: string | null
  language: ExplainLanguage
  summary: string
  reason_for_finding: string
  financial_calculation: FinancialCalculationBreakdownDto
  supporting_records: ExplanationSupportingRecordDto[]
  evidence_references: ExplanationEvidenceCitationDto[]
  source_references: ExplanationSourceCitationDto[]
  limitations: string[]
  suggested_review_questions: string[]
  citation_ids_used: string[]
  evaluation_timestamp: string
  is_stale: boolean
  is_stale_at_generation: boolean
  stale_warning: string | null
  current_financial_note: string | null
  validation_status: string
  fallback_reason: string | null
  provider_name: string
  model_version: string | null
  disclaimer: string
  reused: boolean
  created_at: string
}

export interface InvalidInputExplanationDto {
  rule_code: string
  error_code: string
  field_name: string | null
  source_row_number: number | null
  summary: string
  reason_for_rejection: string
  remediation_steps: string[]
  disclaimer: string
}

export const explainmyalertApi = {
  getExplanation: async (
    orgId: string,
    findingId: string,
    language: ExplainLanguage = 'en'
  ): Promise<ApiResponse<FindingExplanationDto>> => {
    const res = await client.get<ApiResponse<FindingExplanationDto>>(
      `/organizations/${orgId}/findings/${findingId}/explanation`,
      { params: { language } }
    )
    return res.data
  },

  generateExplanation: async (
    orgId: string,
    findingId: string,
    body: {
      language?: ExplainLanguage
      force_regenerate?: boolean
      use_optional_llm?: boolean
    }
  ): Promise<ApiResponse<FindingExplanationDto>> => {
    const res = await client.post<ApiResponse<FindingExplanationDto>>(
      `/organizations/${orgId}/findings/${findingId}/explanation`,
      body
    )
    return res.data
  },

  listVersions: async (
    orgId: string,
    findingId: string
  ): Promise<ApiResponse<ExplanationVersionMetaDto[]>> => {
    const res = await client.get<ApiResponse<ExplanationVersionMetaDto[]>>(
      `/organizations/${orgId}/findings/${findingId}/explanation/versions`
    )
    return res.data
  },

  explainValidation: async (
    orgId: string,
    body: {
      error_code: string
      message: string
      field_name?: string | null
      source_row_number?: number | null
    }
  ): Promise<ApiResponse<InvalidInputExplanationDto>> => {
    const res = await client.post<ApiResponse<InvalidInputExplanationDto>>(
      `/organizations/${orgId}/inputs/explain-validation`,
      body
    )
    return res.data
  },
}

export type AskLanguage = 'en' | 'hi' | 'mr'

export interface PublicOrganizationChoiceDto {
  organization_id: string
  public_name: string
  public_state: string
  public_district: string
  public_sector: string
  reporting_period_start: string | null
  reporting_period_end: string | null
  published_at: string
  snapshot_version: number
}

export interface FinancialFactItemDto {
  citation_id: string
  fact_type: string
  label: string
  amount_inr: string | null
  text_value: string | null
  currency: string | null
  reporting_period: string
  source_name: string
  source_status: string
  source_date: string
}

export interface PublicCitationDto {
  citation_id: string
  organization_id: string
  snapshot_id: string
  snapshot_version: number
  source_name: string
  source_status: string
  source_date: string
  reporting_period: string
  source_url: string | null
  profile_path: string
  chunk_type: string
}

export interface AskAnswerDto {
  status: 'answered' | 'insufficient_evidence' | 'unsupported_question'
  answerability_status: 'answered' | 'ambiguous' | 'unavailable' | 'unsupported' | 'temporarily_unavailable'
  answer: string
  organization_id: string | null
  resolved_public_organization: PublicOrganizationChoiceDto | null
  clarification_choices: PublicOrganizationChoiceDto[]
  snapshot_version: number | null
  reporting_period: {
    start_date: string | null
    end_date: string | null
    label: string
  } | null
  published_at: string | null
  publication_timestamp: string | null
  sources: PublicCitationDto[]
  citations: PublicCitationDto[]
  financial_facts: FinancialFactItemDto[]
  intent: string
  language: string
  generation_method: string
  provider_name: string
  model_version: string | null
  prompt_version: string | null
  limitations: string[]
  suggested_follow_up_questions: string[]
  disclaimer: string
  conversation_id: string | null
}

export const askjanvishwasApi = {
  askNgo: async (
    organizationId: string,
    body: {
      question: string
      reporting_period?: string
      conversation_id?: string
      language?: AskLanguage
      use_optional_llm?: boolean
    }
  ): Promise<ApiResponse<AskAnswerDto>> => {
    const res = await client.post<ApiResponse<AskAnswerDto>>(
      `/public/ngos/${organizationId}/questions`,
      body
    )
    return res.data
  },

  askPublic: async (body: {
    question: string
    organization_id?: string
    reporting_period?: string
    conversation_id?: string
    language?: AskLanguage
    use_optional_llm?: boolean
  }): Promise<ApiResponse<AskAnswerDto>> => {
    const res = await client.post<ApiResponse<AskAnswerDto>>('/public/questions', body)
    return res.data
  },

  clearConversation: async (
    conversationId: string
  ): Promise<ApiResponse<{ conversation_id: string; cleared: boolean }>> => {
    const res = await client.delete<ApiResponse<{ conversation_id: string; cleared: boolean }>>(
      `/public/conversations/${conversationId}`
    )
    return res.data
  },
}

// ---------------------------------------------------------------------------
// Phase 15.7 AI Operations & Governance Workspace (PLATFORM_ADMIN only)
// ---------------------------------------------------------------------------
export interface AiCapabilityPolicyDto {
  capability: string
  allowed: boolean
  environment: string
  mode: string
  reason: string
  pending_decisions: string[]
  required_roles: string[]
  artifact_integrity_ok: boolean | null
}

export interface RegisteredModelDto {
  model_id: string
  version: string
  capability: string
  framework: string
  manifest_path: string
  feature_schema_version: string
  rollback_target: string
  lifecycle_state: string
  governance_decisions_required: string[]
  production_deployment_allowed: boolean
  is_synthetic_research_only: boolean
  persistence?: string
  last_integrity_check?: {
    present?: boolean
    valid?: boolean
    verified?: number
    total?: number
    reason?: string
  }
}

export interface AiOpsProviderReadinessDto {
  provider: string
  status: string
  ready: boolean
  privacy_classification: string
  missing_fields: string[]
  reason: string
}

export interface AiOpsOverviewDto {
  environment: string
  production_ai_verdict: string
  safety_posture: {
    ai_provider: string
    ai_model_id?: string | null
    ai_provider_privacy_approved?: boolean
    auto_retrain_enabled: boolean
    auto_promote_enabled: boolean
    proofextract_enabled: boolean
    explainmyalert_enabled: boolean
    explainmyalert_llm_enabled: boolean
    askjanvishwas_enabled: boolean
    askjanvishwas_llm_enabled: boolean
  }
  provider_readiness?: {
    explainmyalert: AiOpsProviderReadinessDto
    askjanvishwas: AiOpsProviderReadinessDto
    ollama_local?: AiOpsProviderReadinessDto & { installed_models?: string[] }
  }
  anomalylab_evaluation?: {
    experiment_id: string
    mode: string
    feature_count: number | null
    feature_schema_version: string | null
    test_metrics?: Record<string, unknown> | null
    time_forward_metrics?: Record<string, unknown> | null
    step07_comparison?: Array<{
      name: string | null
      precision: number | null
      recall: number | null
      f1: number | null
      pr_auc: number | null
      roc_auc: number | null
      legit_fpr: number | null
    }>
  } | null
  pending_governance_decisions: Array<{
    id: string
    description: string
    status: string
  }>
  registry_persistence: string
  storage_healthy: boolean
  capabilities: AiCapabilityPolicyDto[]
  models: RegisteredModelDto[]
  recent_lifecycle_events: Array<{
    id: string
    sequence_number: number
    model_id: string
    version: string
    event: Record<string, unknown>
    created_at: string
  }>
  telemetry: {
    prometheus_enabled: boolean
    request_counts: Record<string, number>
    fallback_counts: Record<string, number>
    abstention_counts: Record<string, number>
    validation_failure_counts: Record<string, number>
    checksum_failure_counts: Record<string, number>
    latency_summary_ms: Record<
      string,
      { count: number; p50_ms: number; p95_ms: number; max_ms: number }
    >
  }
}

export const aiOpsApi = {
  getOverview: async (): Promise<ApiResponse<AiOpsOverviewDto>> => {
    const res = await client.get<ApiResponse<AiOpsOverviewDto>>('/admin/ai-ops/overview')
    return res.data
  },

  verifyModel: async (
    modelId: string,
    version: string
  ): Promise<ApiResponse<Record<string, unknown>>> => {
    const res = await client.post<ApiResponse<Record<string, unknown>>>(
      `/admin/ai-ops/models/${modelId}/verify`,
      { version }
    )
    return res.data
  },

  rollbackModel: async (
    modelId: string,
    body: {
      from_version: string
      to_version: string
      reason: string
      revoke_from_version?: boolean
    }
  ): Promise<ApiResponse<Record<string, unknown>>> => {
    const res = await client.post<ApiResponse<Record<string, unknown>>>(
      `/admin/ai-ops/models/${modelId}/rollback`,
      body
    )
    return res.data
  },
}

export interface ProjectMilestoneDto {
  id: string
  organization_id: string
  project_id: string
  title: string
  description: string | null
  planned_date: string
  actual_date: string | null
  status: 'planned' | 'in_progress' | 'completed' | 'delayed' | 'cancelled'
  progress_percent: number
  progress_source_status: 'NGO_SUBMITTED' | 'REVIEWED_FOR_CONSISTENCY' | 'NOT_ASSESSED'
  evidence_document_version_id: string | null
  responsible_actor_id: string | null
  created_at: string
  updated_at: string
}

export const milestonesApi = {
  list: async (orgId: string, projectId: string): Promise<ApiResponse<ProjectMilestoneDto[]>> => {
    const res = await client.get<ApiResponse<ProjectMilestoneDto[]>>(
      `/organizations/${orgId}/projects/${projectId}/milestones`
    )
    return res.data
  },

  create: async (
    orgId: string,
    projectId: string,
    body: {
      title: string
      description?: string | null
      planned_date: string
      actual_date?: string | null
      status?: string
      progress_percent?: number
      progress_source_status?: 'NGO_SUBMITTED' | 'NOT_ASSESSED'
      evidence_document_version_id?: string | null
    }
  ): Promise<ApiResponse<ProjectMilestoneDto>> => {
    const res = await client.post<ApiResponse<ProjectMilestoneDto>>(
      `/organizations/${orgId}/projects/${projectId}/milestones`,
      body
    )
    return res.data
  },

  update: async (
    orgId: string,
    projectId: string,
    milestoneId: string,
    body: {
      title?: string
      description?: string | null
      planned_date?: string
      actual_date?: string | null
      status?: string
      progress_percent?: number
    }
  ): Promise<ApiResponse<ProjectMilestoneDto>> => {
    const res = await client.patch<ApiResponse<ProjectMilestoneDto>>(
      `/organizations/${orgId}/projects/${projectId}/milestones/${milestoneId}`,
      body
    )
    return res.data
  },
}

export const reportsApi = {
  downloadCsv: async (urlPath: string, filename: string): Promise<void> => {
    const res = await client.get(urlPath, { params: { format: 'csv' }, responseType: 'blob' })
    const blob = new Blob([res.data], { type: 'text/csv;charset=utf-8' })
    const href = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = href
    a.download = filename
    document.body.appendChild(a)
    a.click()
    a.remove()
    URL.revokeObjectURL(href)
  },

  downloadJson: async (urlPath: string, filename: string): Promise<void> => {
    const res = await client.get(urlPath, { params: { format: 'json' }, responseType: 'blob' })
    const blob = new Blob([res.data], { type: 'application/json;charset=utf-8' })
    const href = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = href
    a.download = filename
    document.body.appendChild(a)
    a.click()
    a.remove()
    URL.revokeObjectURL(href)
  },
}

// ===========================================================================
// Phase 16 — External Integrations, Provenance & Governance
// ===========================================================================

export interface IntegrationProviderDto {
  id: string
  provider_key: string
  display_name: string
  category: string
  official_portal_url: string
  discovery_classification: string
  integration_mode: string
  auth_type: string
  has_secret_ref: boolean
  secret_ref_name: string | null
  allowed_hosts: string[]
  base_url: string | null
  is_enabled: boolean
  allow_in_production: boolean
  is_synthetic: boolean
  timeout_ms: number
  max_retries: number
  rate_limit_per_min: number
  terms_approved: boolean
  privacy_approved: boolean
  decision_ref: string | null
  circuit_state: 'closed' | 'open' | 'half_open'
  consecutive_failures: number
  circuit_opened_at: string | null
  last_health_status: string | null
  last_health_checked_at: string | null
  notes: string | null
}

export interface OrgExternalReferenceDto {
  id: string
  organization_id: string
  provider_key: string
  external_identifier: string
  external_entity_name: string | null
  registration_type: string | null
  consent_status: string
  consent_granted_at: string | null
  authorization_status: string
  match_confidence_status: string
  linked_source_record_id: string | null
  last_synced_at: string | null
  format_advisory: string | null
  notes: string | null
  created_at: string
  updated_at: string
}

export interface IntegrationSyncRunDto {
  id: string
  organization_id: string | null
  provider_key: string
  operation: string
  idempotency_key: string
  trigger_type: string
  status: string
  request_endpoint_masked: string | null
  http_status: number | null
  records_received: number
  records_persisted: number
  discrepancies_detected: number
  cursor_token: string | null
  response_sha256: string | null
  error_code: string | null
  safe_error_message: string | null
  latency_ms: number | null
  started_at: string
  finished_at: string | null
}

export interface ExternalObservationDto {
  id: string
  organization_id: string
  provider_key: string
  sync_run_id: string
  source_record_id: string
  grant_id: string | null
  document_version_id: string | null
  external_record_id: string
  record_kind: string
  source_status: SourceStatus
  is_synthetic: boolean
  observed_amount_inr: string | null
  internal_amount_inr: string | null
  variance_amount_inr: string | null
  reconciliation_status: string
  external_entity_name: string | null
  external_period_start: string | null
  external_period_end: string | null
  external_observed_at: string
  payload_sha256: string
  safe_summary: Record<string, unknown>
  human_review_status: string
  reviewed_at: string | null
  review_notes: string | null
  superseded_by_id: string | null
  created_at: string
}

export interface NotificationOutboxDto {
  id: string
  organization_id: string | null
  channel: string
  recipient_masked: string
  subject: string
  event_type: string
  idempotency_key: string
  payload_summary: string
  status: string
  attempts: number
  error_message: string | null
  created_at: string
  dispatched_at: string | null
  read_at?: string | null
  acknowledged_by?: string | null
}

export interface AdminIntegrationsOverviewDto {
  environment: string
  governance_posture: {
    d16_real_integrations_status: string
    external_integrations_enabled: boolean
    synthetic_integrations_enabled: boolean
    notification_email_mode: string
    notification_sms_enabled: boolean
    production_government_integrations_go: boolean
  }
  providers: IntegrationProviderDto[]
  recent_sync_runs: IntegrationSyncRunDto[]
  recent_webhook_events: Array<{
    id: string
    provider_key: string
    delivery_id: string
    direction: string
    event_type: string
    signature_verified: boolean
    processing_status: string
    received_at: string
  }>
  recent_notifications: NotificationOutboxDto[]
  telemetry: Record<string, unknown>
}

export const integrationsApi = {
  getAdminOverview: async (): Promise<ApiResponse<AdminIntegrationsOverviewDto>> => {
    const res = await client.get<ApiResponse<AdminIntegrationsOverviewDto>>('/admin/integrations/overview')
    return res.data
  },
  updateAdminProvider: async (
    providerKey: string,
    body: {
      is_enabled?: boolean
      reset_circuit?: boolean
      timeout_ms?: number
      rate_limit_per_min?: number
      notes?: string
    }
  ): Promise<ApiResponse<IntegrationProviderDto>> => {
    const res = await client.patch<ApiResponse<IntegrationProviderDto>>(
      `/admin/integrations/providers/${providerKey}`,
      body
    )
    return res.data
  },
  checkAdminProviderHealth: async (
    providerKey: string
  ): Promise<ApiResponse<{ provider: IntegrationProviderDto; healthy: boolean; latency_ms: number; detail: string }>> => {
    const res = await client.post<
      ApiResponse<{ provider: IntegrationProviderDto; healthy: boolean; latency_ms: number; detail: string }>
    >(`/admin/integrations/providers/${providerKey}/health-check`)
    return res.data
  },
  dispatchAdminNotification: async (body: {
    channel_type: 'email' | 'sms'
    recipient: string
    subject: string
    event_type: string
    payload_summary: string
    idempotency_key: string
  }): Promise<ApiResponse<NotificationOutboxDto>> => {
    const res = await client.post<ApiResponse<NotificationOutboxDto>>(
      '/admin/integrations/notifications/dispatch',
      body
    )
    return res.data
  },
  listAdminNotifications: async (params?: {
    status_filter?: string
    unread_only?: boolean
    page?: number
    page_size?: number
  }): Promise<ApiResponse<NotificationOutboxDto[]>> => {
    const res = await client.get<ApiResponse<NotificationOutboxDto[]>>('/admin/notifications', { params })
    return res.data
  },
  retryAdminNotification: async (notificationId: string): Promise<ApiResponse<NotificationOutboxDto>> => {
    const res = await client.post<ApiResponse<NotificationOutboxDto>>(
      `/admin/integrations/notifications/${notificationId}/retry`,
      {}
    )
    return res.data
  },
  listOrgNotifications: async (
    orgId: string,
    params?: { status_filter?: string; unread_only?: boolean; page?: number; page_size?: number }
  ): Promise<ApiResponse<NotificationOutboxDto[]>> => {
    const res = await client.get<ApiResponse<NotificationOutboxDto[]>>(
      `/organizations/${orgId}/notifications`,
      { params }
    )
    return res.data
  },
  markOrgNotificationRead: async (
    orgId: string,
    notificationId: string
  ): Promise<ApiResponse<NotificationOutboxDto>> => {
    const res = await client.post<ApiResponse<NotificationOutboxDto>>(
      `/organizations/${orgId}/notifications/${notificationId}/read`,
      {}
    )
    return res.data
  },
  listOrgProviders: async (orgId: string): Promise<ApiResponse<IntegrationProviderDto[]>> => {
    const res = await client.get<ApiResponse<IntegrationProviderDto[]>>(
      `/organizations/${orgId}/integrations/providers`
    )
    return res.data
  },
  listOrgReferences: async (orgId: string): Promise<ApiResponse<OrgExternalReferenceDto[]>> => {
    const res = await client.get<ApiResponse<OrgExternalReferenceDto[]>>(
      `/organizations/${orgId}/integrations/references`
    )
    return res.data
  },
  createOrgReference: async (
    orgId: string,
    body: {
      provider_key: string
      external_identifier: string
      external_entity_name?: string
      registration_type?: string
      grant_consent: boolean
      notes?: string
    }
  ): Promise<ApiResponse<OrgExternalReferenceDto>> => {
    const res = await client.post<ApiResponse<OrgExternalReferenceDto>>(
      `/organizations/${orgId}/integrations/references`,
      body
    )
    return res.data
  },
  updateOrgConsent: async (
    orgId: string,
    refId: string,
    consentStatus: 'consented' | 'revoked'
  ): Promise<ApiResponse<OrgExternalReferenceDto>> => {
    const res = await client.patch<ApiResponse<OrgExternalReferenceDto>>(
      `/organizations/${orgId}/integrations/references/${refId}/consent`,
      { consent_status: consentStatus }
    )
    return res.data
  },
  triggerOrgSync: async (
    orgId: string,
    body: {
      provider_key: string
      operation: 'verify_org' | 'fetch_grants' | 'fetch_financial_observations' | 'fetch_document'
      idempotency_key: string
    }
  ): Promise<ApiResponse<IntegrationSyncRunDto>> => {
    const res = await client.post<ApiResponse<IntegrationSyncRunDto>>(
      `/organizations/${orgId}/integrations/sync`,
      body
    )
    return res.data
  },
  listOrgSyncRuns: async (
    orgId: string,
    params?: { page?: number; page_size?: number }
  ): Promise<ApiResponse<IntegrationSyncRunDto[]>> => {
    const res = await client.get<ApiResponse<IntegrationSyncRunDto[]>>(
      `/organizations/${orgId}/integrations/sync-runs`,
      { params }
    )
    return res.data
  },
  listOrgObservations: async (
    orgId: string,
    params?: { provider_key?: string; reconciliation_status?: string; page?: number; page_size?: number }
  ): Promise<ApiResponse<ExternalObservationDto[]>> => {
    const res = await client.get<ApiResponse<ExternalObservationDto[]>>(
      `/organizations/${orgId}/integrations/observations`,
      { params }
    )
    return res.data
  },
  reviewObservation: async (
    orgId: string,
    observationId: string,
    body: { human_review_status: 'acknowledged' | 'disputed' | 'reconciled'; review_notes: string }
  ): Promise<ApiResponse<ExternalObservationDto>> => {
    const res = await client.post<ApiResponse<ExternalObservationDto>>(
      `/organizations/${orgId}/integrations/observations/${observationId}/review`,
      body
    )
    return res.data
  },
}

// ---------------------------------------------------------------------------
// Data Sources Registry & Universal Multi-Format Ingestion API (Phase 17)
// ---------------------------------------------------------------------------

export interface DataSourceDto {
  id: string
  source_key: string
  display_name: string
  category: string
  official_url: string
  status: string
  license_name: string | null
  auth_requirement: string | null
  data_origin: string
  supported_formats: string[]
  rate_limit_notes: string | null
  notes: string | null
  last_checked_at: string | null
}

export interface UniversalIngestionBatchDto {
  id: string | null
  organization_id: string | null
  source_key: string
  ingest_format: string
  target_entity: string
  environment_scope: 'real_world' | 'synthetic_demo'
  data_origin: string
  status: string
  total_records: number
  valid_records: number
  duplicate_records: number
  failed_records: number
  committed_records: number
  failed_report: Array<{ record_index: number; external_record_id?: string | null; error: string }>
  preview_rows: Array<Record<string, unknown>>
  original_filename: string | null
  source_url: string | null
  file_sha256: string | null
  reused?: boolean
  created_at: string
  committed_at: string | null
  rolled_back_at: string | null
}

export const dataSourcesApi = {
  list: async (): Promise<ApiResponse<DataSourceDto[]>> => {
    const res = await client.get<ApiResponse<DataSourceDto[]>>('/data-sources')
    return res.data
  },

  searchOgdCatalog: async (keyword = 'NGO', limit = 10): Promise<ApiResponse<Array<Record<string, unknown>>>> => {
    const res = await client.get<ApiResponse<Array<Record<string, unknown>>>>('/data-sources/ogd-catalog', {
      params: { keyword, limit },
    })
    return res.data
  },
}

export const ingestionApi = {
  syncAdminPublicSource: async (
    sourceKey: 'world_bank_india' | 'iati_public_xml' | 'un_sdg_india',
    limit = 100
  ): Promise<ApiResponse<UniversalIngestionBatchDto>> => {
    const res = await client.post<ApiResponse<UniversalIngestionBatchDto>>(
      '/admin/ingestion/sync-public-source',
      { source_key: sourceKey, limit }
    )
    return res.data
  },

  listAdminBatches: async (limit = 25): Promise<ApiResponse<UniversalIngestionBatchDto[]>> => {
    const res = await client.get<ApiResponse<UniversalIngestionBatchDto[]>>('/admin/ingestion/batches', {
      params: { limit },
    })
    return res.data
  },

  listOrgBatches: async (orgId: string): Promise<ApiResponse<UniversalIngestionBatchDto[]>> => {
    const res = await client.get<ApiResponse<UniversalIngestionBatchDto[]>>(
      `/organizations/${orgId}/ingestion/batches`
    )
    return res.data
  },

  uploadOrgFile: async (
    orgId: string,
    params: {
      file: File
      ingest_format: 'csv' | 'xlsx' | 'json' | 'xml' | 'pdf'
      target_entity: 'expenditure' | 'grant' | 'organization' | 'mixed_activity'
      source_key?: string
      data_origin?: string
      idempotency_key?: string
      preview_only?: boolean
      auto_commit?: boolean
    }
  ): Promise<ApiResponse<UniversalIngestionBatchDto>> => {
    const form = new FormData()
    form.append('file', params.file)
    form.append('ingest_format', params.ingest_format)
    form.append('target_entity', params.target_entity)
    if (params.source_key) form.append('source_key', params.source_key)
    if (params.data_origin) form.append('data_origin', params.data_origin)
    if (params.idempotency_key) form.append('idempotency_key', params.idempotency_key)
    form.append('preview_only', String(params.preview_only ?? false))
    form.append('auto_commit', String(params.auto_commit ?? false))
    const res = await client.post<ApiResponse<UniversalIngestionBatchDto>>(
      `/organizations/${orgId}/ingestion/upload`,
      form
    )
    return res.data
  },

  submitManual: async (
    orgId: string,
    body: {
      source_key?: string
      target_entity: 'expenditure' | 'grant' | 'organization' | 'mixed_activity'
      data_origin?: string
      records: Array<Record<string, unknown>>
      idempotency_key?: string
      preview_only?: boolean
      auto_commit?: boolean
    }
  ): Promise<ApiResponse<UniversalIngestionBatchDto>> => {
    const res = await client.post<ApiResponse<UniversalIngestionBatchDto>>(
      `/organizations/${orgId}/ingestion/manual`,
      body
    )
    return res.data
  },

  commitBatch: async (orgId: string, batchId: string): Promise<ApiResponse<UniversalIngestionBatchDto>> => {
    const res = await client.post<ApiResponse<UniversalIngestionBatchDto>>(
      `/organizations/${orgId}/ingestion/batches/${batchId}/commit`,
      {}
    )
    return res.data
  },

  rollbackBatch: async (
    orgId: string,
    batchId: string,
    reason: string
  ): Promise<ApiResponse<UniversalIngestionBatchDto>> => {
    const res = await client.post<ApiResponse<UniversalIngestionBatchDto>>(
      `/organizations/${orgId}/ingestion/batches/${batchId}/rollback`,
      { reason }
    )
    return res.data
  },

  downloadErrorsCsv: async (orgId: string, batchId: string): Promise<Blob> => {
    const res = await client.get<Blob>(`/organizations/${orgId}/ingestion/batches/${batchId}/errors`, {
      responseType: 'blob',
    })
    return res.data
  },
}

export default client
