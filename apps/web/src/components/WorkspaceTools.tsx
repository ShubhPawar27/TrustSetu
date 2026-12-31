import { useState } from 'react'
import { ThemeToggle } from './ThemeToggle'

export function WorkspaceTools({ sidebarId }: { sidebarId: string }) {
  const [collapsed, setCollapsed] = useState(false)
  return (
    <div className="workspace-tools">
      <button
        type="button"
        aria-controls={sidebarId}
        aria-expanded={!collapsed}
        onClick={() => setCollapsed(!collapsed)}
      >
        {collapsed ? 'Show navigation' : 'Hide navigation'}
      </button>
      <ThemeToggle />
    </div>
  )
}
