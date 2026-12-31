import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { Alert } from '@/components/Alert'
import { Button } from '@/components/Button'
import { DataTable } from '@/components/DataTable'
import { FinancialChart } from '@/components/FinancialChart'
import { FinancialMetricTile } from '@/components/FinancialMetricTile'
import { Input } from '@/components/FormField'
import { Modal } from '@/components/Modal'
import { Pagination } from '@/components/Pagination'

describe('Phase 4 & Phase 6 Shared UI Components', () => {
  it('FinancialMetricTile distinguishes missing (null) from explicit INR zero', () => {
    const { rerender } = render(
      <FinancialMetricTile label="Recognized Expenditure" amount={null} />
    )
    expect(screen.getByText('Not available')).toBeInTheDocument()

    rerender(<FinancialMetricTile label="Recognized Expenditure" amount="0.00" />)
    expect(screen.getByText('₹0.00')).toBeInTheDocument()

    rerender(<FinancialMetricTile label="Grant Award" amount="1200000.00" />)
    expect(screen.getByText('₹12,00,000.00')).toBeInTheDocument()
  })

  it('Input renders accessible labels, INR prefix, and inline error', () => {
    render(
      <Input
        id="award-input"
        label="Award Amount"
        required
        currencyPrefix
        error="Amount must be non-negative."
      />
    )
    const input = screen.getByLabelText(/Award Amount/i)
    expect(input).toHaveAttribute('aria-invalid', 'true')
    expect(screen.getByText('₹ INR')).toBeInTheDocument()
    expect(screen.getByRole('alert')).toHaveTextContent('Amount must be non-negative.')
  })

  it('Button disables when loading and displays loadingText', () => {
    render(
      <Button isLoading loadingText="Saving…">
        Save
      </Button>
    )
    const btn = screen.getByRole('button', { name: 'Saving…' })
    expect(btn).toBeDisabled()
  })

  it('Alert announces errors with alert role and dismisses cleanly', () => {
    const onDismiss = vi.fn()
    render(<Alert variant="danger" message="Validation failed" onDismiss={onDismiss} />)
    expect(screen.getByRole('alert')).toHaveTextContent('Validation failed')
    fireEvent.click(screen.getByRole('button', { name: 'Dismiss message' }))
    expect(onDismiss).toHaveBeenCalledTimes(1)
  })

  it('DataTable renders tabular caption, units, and empty message', () => {
    const { rerender } = render(
      <DataTable
        caption="Grants"
        unitLabel="INR (₹)"
        columns={[{ key: 'name', header: 'Name', render: (r: { id: string; name: string }) => r.name }]}
        rows={[{ id: '1', name: 'Water Grant' }]}
        keyExtractor={(r) => r.id}
      />
    )
    expect(screen.getByText('Water Grant')).toBeInTheDocument()
    expect(screen.getByText('Unit: INR (₹)')).toBeInTheDocument()

    rerender(
      <DataTable
        caption="Grants"
        columns={[{ key: 'name', header: 'Name', render: (r: { id: string; name: string }) => r.name }]}
        rows={[]}
        keyExtractor={(r) => r.id}
        emptyMessage="No grants added yet"
      />
    )
    expect(screen.getByText('No grants added yet')).toBeInTheDocument()
  })

  it('Pagination navigates between pages and disables boundaries', () => {
    const onPageChange = vi.fn()
    render(<Pagination page={1} pageSize={20} total={45} totalPages={3} onPageChange={onPageChange} />)
    expect(screen.getByRole('button', { name: 'Previous' })).toBeDisabled()
    fireEvent.click(screen.getByRole('button', { name: 'Next' }))
    expect(onPageChange).toHaveBeenCalledWith(2)
  })

  it('Modal closes on Escape key', () => {
    const onClose = vi.fn()
    render(
      <Modal isOpen title="Create Project" onClose={onClose}>
        <p>Body</p>
      </Modal>
    )
    expect(screen.getByRole('dialog')).toBeInTheDocument()
    fireEvent.keyDown(window, { key: 'Escape' })
    expect(onClose).toHaveBeenCalledTimes(1)
  })

  it('FinancialChart provides accessible equivalent data table toggle', () => {
    render(
      <FinancialChart
        title="Grant Funding"
        unitLabel="INR (₹)"
        data={[{ name: 'Water Grant', awarded: '1200000.00', received: '1000000.00' }]}
        series={[
          { key: 'awarded', label: 'Awarded', color: '#315F86' },
          { key: 'received', label: 'Received', color: '#16675B' },
        ]}
      />
    )
    const toggleBtn = screen.getByRole('button', { name: 'View data table' })
    fireEvent.click(toggleBtn)
    expect(screen.getByRole('button', { name: 'View chart' })).toBeInTheDocument()
    expect(screen.getByText('₹12,00,000.00')).toBeInTheDocument()
    expect(screen.getByText('₹10,00,000.00')).toBeInTheDocument()
  })
})


it('Modal keeps keyboard focus inside and restores its trigger', () => {
  const trigger = document.createElement('button')
  document.body.appendChild(trigger)
  trigger.focus()
  const { unmount } = render(
    <Modal isOpen title="Review changes" onClose={() => {}}>
      <button type="button">Confirm</button>
    </Modal>
  )
  const close = screen.getByRole('button', { name: 'Close modal' })
  const confirm = screen.getByRole('button', { name: 'Confirm' })
  confirm.focus()
  fireEvent.keyDown(confirm, { key: 'Tab' })
  expect(close).toHaveFocus()
  fireEvent.keyDown(close, { key: 'Tab', shiftKey: true })
  expect(confirm).toHaveFocus()
  unmount()
  expect(trigger).toHaveFocus()
  trigger.remove()
})
