import { fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { expect, it } from 'vitest'
import DemoWorkspace from '@/features/demo/DemoWorkspace'
import { ThemeToggle } from '@/components/ThemeToggle'
import { FinancialChart } from '@/components/FinancialChart'

it('creates a session record and links it to the activity history', () => {
  render(
    <MemoryRouter initialEntries={['/demo/dashboard/requests/new']}>
      <Routes>
        <Route path="/demo/*" element={<DemoWorkspace />} />
      </Routes>
    </MemoryRouter>
  )
  fireEvent.change(screen.getByLabelText(/Record name/), { target: { value: 'Sample request' } })
  fireEvent.click(screen.getByRole('button', { name: 'Save request' }))
  expect(screen.getByRole('heading', { name: 'Sample request' })).toBeVisible()
  fireEvent.click(screen.getByRole('link', { name: 'Activity' }))
  expect(screen.getByText(/Saved REQ-002 · Sample request/)).toBeVisible()
})

it('synchronizes both navigation theme controls', () => {
  document.documentElement.dataset.theme = 'light'
  render(
    <>
      <ThemeToggle />
      <ThemeToggle />
    </>
  )
  const controls = screen.getAllByRole('button', { name: 'Dark theme' })
  fireEvent.click(controls[0])
  expect(controls[1]).toHaveAttribute('aria-pressed', 'true')
  fireEvent.click(controls[1])
  expect(document.documentElement.dataset.theme).toBe('light')
})

it('distinguishes an unknown expenditure from a reported zero in the chart table', () => {
  render(
    <FinancialChart
      title="Expenditure"
      series={[{ key: 'spent', label: 'Spend', color: '#0d9488' }]}
      data={[
        { name: 'Unknown', spent: null },
        { name: 'Reported', spent: '0.00' },
      ]}
    />
  )
  fireEvent.click(screen.getByRole('button', { name: 'View data table' }))
  const table = screen.getByRole('table')
  expect(within(table).getByText('Not available')).toBeVisible()
  expect(within(table).getByText('₹0.00')).toBeVisible()
})
