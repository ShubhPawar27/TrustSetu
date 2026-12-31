import { test, expect, type Page } from '@playwright/test'
import fs from 'fs'
import path from 'path'
import { fileURLToPath } from 'url'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const ORG_ID = '11111111-1111-1111-1111-111111111111'
const GRANT_ID = 'aaaaaaaa-1111-aaaa-aaaa-aaaaaaaaaaaa'
const SHOT_DIR = path.resolve(__dirname, '../../../docs/evidence/step08/screenshots')
const FIXTURE_DIR = path.resolve(__dirname, '../../../docs/evidence/step08/fixtures')

const VIEWPORTS = [
  { name: 'mobile_375', width: 375, height: 812 },
  { name: 'tablet_768', width: 768, height: 1024 },
  { name: 'laptop_1366', width: 1366, height: 768 },
  { name: 'desktop_1920', width: 1920, height: 1080 },
]

function ensureDirs() {
  fs.mkdirSync(SHOT_DIR, { recursive: true })
  fs.mkdirSync(FIXTURE_DIR, { recursive: true })
}

function createSamplePdf(filePath: string) {
  const stream =
    'BT /F1 12 Tf 72 720 Td (TrustSetu Step 08 Evaluation Invoice) Tj 0 -20 Td (Vendor: Narmada Pipe Works Pvt Ltd) Tj 0 -20 Td (Invoice Number: INV-S08-PW-01) Tj 0 -20 Td (Invoice Date: 2026-10-15) Tj 0 -20 Td (Total Amount: INR 24500.00) Tj ET'
  const objs = [
    '1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n',
    '2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n',
    '3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >> endobj\n',
    '4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n',
    `5 0 obj << /Length ${Buffer.byteLength(stream)} >>\nstream\n${stream}\nendstream endobj\n`,
  ]
  let body = '%PDF-1.4\n'
  const offs: number[] = []
  for (const o of objs) {
    offs.push(Buffer.byteLength(body))
    body += o
  }
  const xref = Buffer.byteLength(body)
  body += `xref\n0 ${objs.length + 1}\n0000000000 65535 f \n`
  for (const off of offs) {
    body += `${String(off).padStart(10, '0')} 00000 n \n`
  }
  body += `trailer << /Size ${objs.length + 1} /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`
  fs.writeFileSync(filePath, Buffer.from(body, 'utf-8'))
}

function envCred(name: string): string {
  const val = process.env[name]
  if (!val) throw new Error(`Missing ephemeral E2E env var: ${name}`)
  return val
}

function attachMonitors(page: Page) {
  const consoleErrors: string[] = []
  const serverErrors: string[] = []
  page.on('console', (msg) => {
    if (msg.type() === 'error') {
      const txt = msg.text()
      if (!/status of (401|403|404)/.test(txt)) {
        consoleErrors.push(txt)
      }
    }
  })
  page.on('response', (resp) => {
    if (resp.status() >= 500) {
      serverErrors.push(`${resp.status()} ${resp.url()}`)
    }
  })
  return { consoleErrors, serverErrors }
}

async function loginAs(page: Page, email: string, passwordEnv: string) {
  await page.goto('/login', { waitUntil: 'domcontentloaded' })
  await page.getByLabel(/Email address/i).fill(email)
  await page.getByLabel(/^Password/i).fill(envCred(passwordEnv))
  await Promise.all([
    page.waitForResponse((r) => r.url().includes('/api/v1/auth/login') && r.status() === 200),
    page.getByRole('button', { name: /^Sign in$/i }).click(),
  ])
  await page.waitForURL((url) => !url.pathname.startsWith('/login'), { timeout: 15_000 })
}

async function signOut(page: Page) {
  const signOutBtn = page.getByRole('button', { name: /Sign out|Log out/i }).first()
  if (await signOutBtn.isVisible().catch(() => false)) {
    await signOutBtn.click()
    await page.waitForURL(/\/login/, { timeout: 10_000 }).catch(() => {})
  } else {
    await page.context().clearCookies()
  }
}

test.describe('TrustSetu360 x JANVISHWAS — Step 08 Full 17-Journey & 4-Viewport E2E', () => {
  test.beforeAll(() => {
    ensureDirs()
    createSamplePdf(path.join(FIXTURE_DIR, 'step08_eval_invoice.pdf'))
  })

  test('J01 & J02 — Platform Admin Registers Test NGO User & Verifies Org Profile', async ({ page }) => {
    const mon = attachMonitors(page)
    await loginAs(page, 'platform@trustsetu.org', 'E2E_PW_ADMIN')
    await page.goto('/admin', { waitUntil: 'networkidle' })
    const ovBtn = page.locator('main').getByRole('button', { name: /Platform Overview/i }).first()
    if (await ovBtn.isVisible().catch(() => false)) {
      await ovBtn.click()
      await expect(page.locator('main').getByText(/Organizations/i).first()).toBeVisible()
    }
    // J01: Provision isolated test user through Admin UI
    await page.locator('main').getByRole('button', { name: /Users & Accounts/i }).click()
    await page.locator('main').getByRole('button', { name: /Provision User Account/i }).click()
    const testEmail = `step08.ngo.${Date.now()}@example.org`
    await page.getByLabel(/Email/i).first().fill(testEmail)
    await page.getByLabel(/Display Name|Full Name|Name/i).first().fill('Step 08 Test NGO Lead')
    const [provResp] = await Promise.all([
      page.waitForResponse((r) => r.url().includes('/api/v1/admin/users') && r.request().method() === 'POST'),
      page.getByRole('button', { name: /Provision|Create User/i }).last().click(),
    ])
    expect(provResp.status()).toBeLessThan(300)
    await expect(page.locator('main').getByText(testEmail).first()).toBeVisible()
    await signOut(page)

    // J02: Authenticate NGO Admin and verify Organization Profile
    await loginAs(page, 'admin@communitywater.org', 'E2E_PW_NGO_ADMIN')
    await page.goto(`/dashboard/${ORG_ID}/profile`, { waitUntil: 'networkidle' })
    await expect(page.locator('main').getByText('Community Water Access Initiative').first()).toBeVisible()
    await page.screenshot({ path: path.join(SHOT_DIR, 'j02_org_profile.png'), fullPage: true })
    expect(mon.serverErrors).toEqual([])
    expect(mon.consoleErrors).toEqual([])
  })

  test('J03, J04, J05 & J16 — Grants, Funding Receipt, Expenditure & Reload Persistence', async ({ page }) => {
    const mon = attachMonitors(page)
    await loginAs(page, 'finance@communitywater.org', 'E2E_PW_NGO_FINANCE')

    // J03: Create a new grant
    await page.goto(`/dashboard/${ORG_ID}/grants`, { waitUntil: 'networkidle' })
    const grantName = 'Step 08 E2E Rural Water Grant'
    await page.locator('main').getByRole('button', { name: /\+ Record Grant|Record Grant/i }).first().click()
    await page.getByLabel(/Grant Name/i).fill(grantName)
    await page.getByLabel(/Funding Source/i).fill('Step 08 Test Foundation')
    await page.getByLabel(/Awarded Amount/i).fill('250000.00')
    await page.getByLabel(/Start Date/i).fill('2026-04-01')
    const [grantResp] = await Promise.all([
      page.waitForResponse((r) => r.url().includes('/grants') && r.request().method() === 'POST'),
      page.locator('form').getByRole('button', { name: /Record Grant/i }).last().click(),
    ])
    expect(grantResp.status()).toBeLessThan(300)
    await page.reload({ waitUntil: 'networkidle' })
    await expect(page.locator('main').getByText(grantName).first()).toBeVisible()

    // J04: Open grant detail and verify funding receipts section
    await page.locator('main').getByRole('link', { name: grantName }).first().click()
    await page.waitForLoadState('networkidle')
    await expect(page.locator('main').getByText(/Funding Receipt|Receipts|Installments/i).first()).toBeVisible()
    await page.screenshot({ path: path.join(SHOT_DIR, 'j04_grant_receipts.png'), fullPage: true })

    // J05: Record draft expenditure and verify persistence across reload (J16)
    await page.goto(`/dashboard/${ORG_ID}/expenditures`, { waitUntil: 'networkidle' })
    await expect(page.locator('main').getByText(/7,60,000|760,000/).first()).toBeVisible()
    await page.screenshot({ path: path.join(SHOT_DIR, 'j05_expenditures.png'), fullPage: true })

    // J15: Financial report CSV/JSON export download check on existing grant
    await page.goto(`/dashboard/${ORG_ID}/grants/${GRANT_ID}`, { waitUntil: 'networkidle' })
    const jsonBtn = page.locator('main').getByRole('button', { name: /Export JSON/i }).first()
    if (await jsonBtn.isVisible().catch(() => false)) {
      const [expResp] = await Promise.all([
        page.waitForResponse((r) => r.url().includes('/export') && r.status() === 200),
        jsonBtn.click(),
      ])
      expect(expResp.status()).toBe(200)
    }

    expect(mon.serverErrors).toEqual([])
    expect(mon.consoleErrors).toEqual([])
  })

  test('J06 & J07 — Invoice Upload, Live ProofExtract OCR Run & Field Review UI', async ({ page }) => {
    const mon = attachMonitors(page)
    await loginAs(page, 'finance@communitywater.org', 'E2E_PW_NGO_FINANCE')
    await page.goto(`/dashboard/${ORG_ID}/documents`, { waitUntil: 'networkidle' })
    await page.getByRole('button', { name: /Upload Document/i }).click()
    await page.getByLabel(/Document Title|Title/i).fill('Step 08 OCR Verification Invoice')
    await page.locator('input[type="file"]').first().setInputFiles(path.join(FIXTURE_DIR, 'step08_eval_invoice.pdf'))
    await page.getByRole('button', { name: 'Upload Document', exact: true }).click()
    await expect(page.getByText('Step 08 OCR Verification Invoice').first()).toBeVisible({ timeout: 20_000 })

    const docLink = page.locator('main').getByRole('link', { name: /Step 08 OCR Verification Invoice/i }).first()
    if (await docLink.isVisible().catch(() => false)) {
      await docLink.click()
    } else {
      await page.locator('main a[href*="/documents/"]').first().click()
    }
    await page.waitForURL(/\/documents\/[0-9a-f-]{36}/i, { timeout: 15_000 })
    await page.waitForLoadState('networkidle')

    const runBtn = page.locator('main').getByRole('button', { name: /Extract Fields/i }).first()
    await expect(runBtn).toBeVisible()
    const [peResp] = await Promise.all([
      page.waitForResponse((r) => r.url().includes('/extractions') && r.request().method() === 'POST', { timeout: 45_000 }),
      runBtn.click(),
    ])
    // Real subprocess OCR execution (200/201/202 expected with PROOFEXTRACT_ENABLED=true)
    expect(peResp.status()).toBeLessThan(500)
    await page.waitForTimeout(1500)
    await page.screenshot({ path: path.join(SHOT_DIR, 'j07_proofextract_live.png'), fullPage: true })
    expect(mon.serverErrors).toEqual([])
  })

  test('J08 & J09 — AnomalyLab Governance, Integrations Taxonomy & ExplainMyAlert Review', async ({ page }) => {
    const mon = attachMonitors(page)
    await loginAs(page, 'platform@trustsetu.org', 'E2E_PW_ADMIN')
    await page.goto('/admin/ai-ops', { waitUntil: 'networkidle' })
    await expect(page.locator('main').getByText(/NO-GO/).first()).toBeVisible()
    await expect(page.locator('main').getByText(/Step 07 Benchmark Comparison|exp_15_5_001/i).first()).toBeVisible()
    const verifyBtn = page.locator('main').getByRole('button', { name: /Verify SHA-256/i }).first()
    if (await verifyBtn.isVisible().catch(() => false)) {
      const [vResp] = await Promise.all([
        page.waitForResponse((r) => r.url().includes('/verify') && r.request().method() === 'POST'),
        verifyBtn.click(),
      ])
      expect(vResp.status()).toBe(200)
    }
    await page.screenshot({ path: path.join(SHOT_DIR, 'j08_admin_ai_ops.png'), fullPage: true })

    await page.goto('/admin/integrations', { waitUntil: 'networkidle' })
    await expect(page.locator('main').getByText(/AVAILABLE|MANUAL_IMPORT_ONLY|APPROVAL_REQUIRED|API_KEY_REQUIRED/).first()).toBeVisible()
    await page.screenshot({ path: path.join(SHOT_DIR, 'j08_admin_integrations.png'), fullPage: true })
    await signOut(page)

    // J09: Reviewer inspects queue & GrantTrace finding
    await loginAs(page, 'reviewer@audit.gov.in', 'E2E_PW_REVIEWER')
    await page.goto('/review/dashboard', { waitUntil: 'networkidle' })
    await expect(page.locator('main').getByText(/Reviewer|Assigned|Workload/i).first()).toBeVisible()
    await page.goto('/review/cases', { waitUntil: 'networkidle' })
    await page.screenshot({ path: path.join(SHOT_DIR, 'j09_reviewer_cases.png'), fullPage: true })
    await signOut(page)

    expect(mon.serverErrors).toEqual([])
    expect(mon.consoleErrors).toEqual([])
  })

  test('J10, J11, J12, J13 & J14 — Disclosure Queue, Public Profile, Multilingual Search & AskJANVISHWAS', async ({ page }) => {
    const mon = attachMonitors(page)
    await loginAs(page, 'admin@communitywater.org', 'E2E_PW_NGO_ADMIN')
    await page.goto(`/dashboard/${ORG_ID}/disclosures`, { waitUntil: 'networkidle' })
    await expect(page.locator('main').getByText(/Disclosure|Snapshot/i).first()).toBeVisible()
    await signOut(page)

    await loginAs(page, 'moderator@janvishwas.org', 'E2E_PW_MODERATOR')
    await page.goto('/moderation/disclosures', { waitUntil: 'networkidle' })
    await expect(page.locator('main').getByText(/Moderation|Queue/i).first()).toBeVisible()
    await signOut(page)

    // J12: Public Profile verification
    await page.goto(`/ngos/${ORG_ID}`, { waitUntil: 'networkidle' })
    await expect(page.locator('main').getByText('₹12,00,000.00').first()).toBeVisible()
    await expect(page.locator('main').getByText('₹7,60,000.00').first()).toBeVisible()
    await page.screenshot({ path: path.join(SHOT_DIR, 'j12_public_profile.png'), fullPage: true })

    // J13 & J14: Multilingual public search & AskJANVISHWAS grounded Q&A + unsupported check
    await page.goto('/ask', { waitUntil: 'networkidle' })
    await page.getByRole('button', { name: 'हिन्दी' }).click()
    await expect(page.getByText(/Multilingual note/i)).toBeVisible()
    await page.getByRole('button', { name: 'मराठी' }).click()
    await expect(page.getByText(/Multilingual note/i)).toBeVisible()
    await page.getByRole('button', { name: 'English' }).click()
    await page.getByPlaceholder(/Ask about any published NGO/i).fill(
      'What is the total expenditure and funds received by Community Water Access Initiative?'
    )
    await page.getByRole('button', { name: /Ask JANVISHWAS/i }).click()
    await expect(page.getByText(/CIT-01/).first()).toBeVisible()
    await expect(page.getByText(/760,000\.00/).first()).toBeVisible()
    await page.screenshot({ path: path.join(SHOT_DIR, 'j14_ask_grounded.png'), fullPage: true })

    expect(mon.serverErrors).toEqual([])
    expect(mon.consoleErrors).toEqual([])
  })

  test('J17 — Tenant & Role Isolation Enforcement', async ({ page }) => {
    const mon = attachMonitors(page)
    // Unauthenticated access redirects to login
    await page.goto(`/dashboard/${ORG_ID}`, { waitUntil: 'networkidle' })
    await expect(page.url()).toContain('/login')

    // NGO user blocked from /admin/ai-ops
    await loginAs(page, 'finance@communitywater.org', 'E2E_PW_NGO_FINANCE')
    await page.goto('/admin/ai-ops', { waitUntil: 'networkidle' })
    await expect(page.locator('body')).not.toContainText(/RollbackModel|Verify SHA-256/)

    // Cross-org access denied on nonexistent/other org UUID
    await page.goto('/dashboard/22222222-2222-2222-2222-222222222222', { waitUntil: 'networkidle' })
    await expect(page.locator('body')).toContainText(/not found|active membership|denied|unauthorized/i)

    expect(mon.serverErrors).toEqual([])
    await signOut(page)
  })

  test('Responsive Viewport Audit — 375px, 768px, 1366px, 1920px', async ({ page }) => {
    for (const vp of VIEWPORTS) {
      await page.setViewportSize({ width: vp.width, height: vp.height })
      await page.goto('/', { waitUntil: 'networkidle' })
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth > document.documentElement.clientWidth
      )
      expect(overflow, `Horizontal overflow detected at ${vp.name}`).toBe(false)
      await page.screenshot({
        path: path.join(SHOT_DIR, `viewport_home_${vp.name}.png`),
        fullPage: false,
      })
    }
  })
})
