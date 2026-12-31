import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { DocumentViewerModal, getScanStatusMeta } from '@/components/DocumentViewerModal'
import { FileUpload } from '@/components/FileUpload'
import { documentsApi, sourcesApi, type DocumentVersionDto } from '@/lib/api'
import { DocumentsPage } from '@/pages/ngo/DocumentsPage'
import { SourcesPage } from '@/pages/ngo/SourcesPage'

vi.mock('@/features/auth/AuthContext', () => ({
  useAuth: () => ({
    user: {
      id: 'user-1',
      email: 'admin@communitywater.org',
      display_name: 'Demo NGO Admin',
      platform_roles: [],
      organization_memberships: [
        {
          organization_id: 'org-1',
          organization_name: 'Community Water',
          role: 'NGO_ADMIN',
        },
      ],
      reviewer_assignments: [],
    },
    logout: vi.fn(),
  }),
}))

describe('Phase 7 Document, Evidence, and Provenance UI', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
  })

  it('FileUpload validates allowed file extensions and displays progressbar', () => {
    const onFileSelect = vi.fn()
    const onValidationError = vi.fn()
    const { container, rerender } = render(
      <FileUpload
        file={null}
        onFileSelect={onFileSelect}
        onValidationError={onValidationError}
      />
    )
    const input = container.querySelector('input[type="file"]') as HTMLInputElement
    expect(input).toBeTruthy()

    const badFile = new File(['abc'], 'script.exe', { type: 'application/octet-stream' })
    fireEvent.change(input, { target: { files: [badFile] } })
    expect(onValidationError).toHaveBeenCalledWith(
      expect.stringContaining('Unsupported file extension')
    )
    expect(onFileSelect).toHaveBeenCalledWith(null)

    const goodFile = new File(['%PDF-1.4'], 'receipt.pdf', { type: 'application/pdf' })
    fireEvent.change(input, { target: { files: [goodFile] } })
    expect(onFileSelect).toHaveBeenCalledWith(goodFile)

    rerender(
      <FileUpload
        file={goodFile}
        onFileSelect={onFileSelect}
        isUploading={true}
        uploadProgress={65}
      />
    )
    expect(screen.getByRole('progressbar')).toHaveAttribute('aria-valuenow', '65')
  })

  it('getScanStatusMeta never claims unscanned files are clean', () => {
    expect(getScanStatusMeta('not_scanned').label).toBe('Not malware-scanned (local policy)')
    expect(getScanStatusMeta('infected').label).toContain('Quarantined')
    expect(getScanStatusMeta('clean').label).toBe('Malware scan: Clean')
  })

  it('DocumentViewerModal fetches authorized blob and revokes object URL on unmount', async () => {
    const createUrlMock = vi.fn(() => 'blob:mock-pdf-1')
    const revokeUrlMock = vi.fn()
    Object.defineProperty(URL, 'createObjectURL', {
      configurable: true,
      writable: true,
      value: createUrlMock,
    })
    Object.defineProperty(URL, 'revokeObjectURL', {
      configurable: true,
      writable: true,
      value: revokeUrlMock,
    })
    const fetchSpy = vi.spyOn(documentsApi, 'fetchBlob').mockResolvedValue({
      blob: new Blob(['%PDF-1.4'], { type: 'application/pdf' }),
      contentType: 'application/pdf',
      sha256: 'a'.repeat(64),
    })

    const version: DocumentVersionDto = {
      id: 'ver-1',
      organization_id: 'org-1',
      document_id: 'doc-1',
      version_number: 1,
      original_filename: 'certificate.pdf',
      mime_type: 'application/pdf',
      size_bytes: 2048,
      sha256_checksum: 'a'.repeat(64),
      processing_status: 'ready',
      scan_status: 'not_scanned',
      scanned_at: null,
      uploaded_by: 'user-1',
      uploaded_at: '2026-11-25T10:00:00Z',
    }

    const { unmount } = render(
      <DocumentViewerModal
        isOpen={true}
        onClose={vi.fn()}
        orgId="org-1"
        documentId="doc-1"
        documentTitle="Registration Certificate"
        version={version}
      />
    )

    await waitFor(() => {
      expect(fetchSpy).toHaveBeenCalledWith('org-1', 'doc-1', 'ver-1', 'inline')
      expect(createUrlMock).toHaveBeenCalledTimes(1)
    })
    expect(screen.getByText('Not malware-scanned (local policy)')).toBeInTheDocument()
    expect(screen.getByTitle('PDF preview of certificate.pdf')).toHaveAttribute(
      'src',
      'blob:mock-pdf-1'
    )

    unmount()
    expect(revokeUrlMock).toHaveBeenCalledWith('blob:mock-pdf-1')
  })

  it('DocumentsPage hides upload button on reviewer route and renders documents in NGO view', async () => {
    vi.spyOn(documentsApi, 'list').mockResolvedValue({
      data: [
        {
          id: 'doc-1',
          organization_id: 'org-1',
          title: 'NGO Registration',
          document_type: 'registration',
          created_by: 'user-1',
          created_at: '2026-11-25T10:00:00Z',
          version_count: 1,
          evidence_link_count: 1,
          latest_version: {
            id: 'ver-1',
            organization_id: 'org-1',
            document_id: 'doc-1',
            version_number: 1,
            original_filename: 'reg.pdf',
            mime_type: 'application/pdf',
            size_bytes: 4096,
            sha256_checksum: 'b'.repeat(64),
            processing_status: 'ready',
            scan_status: 'not_scanned',
            scanned_at: null,
            uploaded_by: 'user-1',
            uploaded_at: '2026-11-25T10:00:00Z',
          },
        },
      ],
      meta: { page: 1, page_size: 20, total: 1, total_pages: 1 },
      request_id: 'req-1',
    })

    const { unmount } = render(
      <MemoryRouter initialEntries={['/dashboard/org-1/documents']}>
        <Routes>
          <Route path="/dashboard/:organizationId/documents" element={<DocumentsPage />} />
        </Routes>
      </MemoryRouter>
    )
    await waitFor(() => expect(screen.getByText('NGO Registration')).toBeInTheDocument())
    expect(screen.getByRole('button', { name: /\+ Upload Document/i })).toBeInTheDocument()
    unmount()

    render(
      <MemoryRouter initialEntries={['/review/organizations/org-1/documents']}>
        <Routes>
          <Route path="/review/organizations/:organizationId/documents" element={<DocumentsPage />} />
        </Routes>
      </MemoryRouter>
    )
    await waitFor(() => expect(screen.getByText('NGO Registration')).toBeInTheDocument())
    expect(screen.queryByRole('button', { name: /\+ Upload Document/i })).not.toBeInTheDocument()
  })

  it('SourcesPage renders source provenance badge and disclaimer', async () => {
    vi.spyOn(sourcesApi, 'list').mockResolvedValue({
      data: [
        {
          id: 'src-1',
          organization_id: 'org-1',
          source_type: 'NGO_ANNUAL_REPORT',
          source_name: 'Annual Transparency Report',
          source_url: 'https://communitywater.org/report',
          document_version_id: null,
          source_status: 'NGO_SUBMITTED',
          observed_at: '2026-11-25T10:00:00Z',
          reporting_period_start: null,
          reporting_period_end: null,
          notes: null,
          recorded_by: 'user-1',
          created_at: '2026-11-25T10:00:00Z',
        },
      ],
      meta: { page: 1, page_size: 20, total: 1, total_pages: 1 },
      request_id: 'req-2',
    })

    render(
      <MemoryRouter initialEntries={['/dashboard/org-1/sources']}>
        <Routes>
          <Route path="/dashboard/:organizationId/sources" element={<SourcesPage />} />
        </Routes>
      </MemoryRouter>
    )
    await waitFor(() => expect(screen.getByText('Annual Transparency Report')).toBeInTheDocument())
    expect(screen.getByTitle('Source verification status')).toHaveTextContent('NGO submitted')
    expect(screen.getByText(/not official government certification/i)).toBeInTheDocument()
  })
})
