import { EmptyState } from "@/components/EmptyState"

export function CaseQueue() {
  return (
    <div className="p-6">
      <h1 className="text-h1 font-semibold text-text-primary">Assigned Cases</h1>
      <div className="mt-6">
        <EmptyState
          title="Reviewer case queue"
          description="Case management will be implemented in Phase 11. See TASKS.md."
        />
      </div>
    </div>
  )
}
