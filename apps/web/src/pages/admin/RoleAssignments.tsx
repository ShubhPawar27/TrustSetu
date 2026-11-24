import { EmptyState } from "@/components/EmptyState"

export function RoleAssignments() {
  return (
    <div className="p-6">
      <h1 className="text-h1 font-semibold text-text-primary">Role Assignments</h1>
      <div className="mt-6">
        <EmptyState
          title="Platform administration"
          description="Admin interfaces will be implemented in Phase 14. See TASKS.md."
        />
      </div>
    </div>
  )
}
