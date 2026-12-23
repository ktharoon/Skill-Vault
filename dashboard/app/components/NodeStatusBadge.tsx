'use client'

export default function NodeStatusBadge({ status }: { status: string }) {
  const statusColors: Record<string, string> = {
    idle: 'bg-slate-600',
    queued: 'bg-blue-500',
    running: 'bg-emerald-500 animate-pulse',
    completed: 'bg-emerald-700',
    failed: 'bg-rose-500',
  }

  const statusLabels: Record<string, string> = {
    idle: 'Idle',
    queued: 'Queued',
    running: 'Running',
    completed: 'Completed',
    failed: 'Failed',
  }

  return (
    <span className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-xs font-medium ${statusColors[status] || statusColors.idle}`}>
      <span className="w-1.5 h-1.5 rounded-full bg-white opacity-50" />
      {statusLabels[status] || status}
    </span>
  )
}
