import { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { fetchPipelineStatus, pipelineStatusQueryKey, triggerPipelineRun } from '../../api/queries'

export default function PipelineTrigger() {
  const queryClient = useQueryClient()
  const [triggering, setTriggering] = useState(false)

  const { data: status } = useQuery({
    queryKey: pipelineStatusQueryKey(),
    queryFn: fetchPipelineStatus,
    // Poll every 3 s while running, otherwise only refresh on focus
    refetchInterval: (query) =>
      query.state.data?.status === 'running' ? 3000 : false,
    staleTime: 0,
  })

  const isRunning = triggering || status?.status === 'running'

  const handleClick = async () => {
    if (isRunning) return
    setTriggering(true)
    try {
      await triggerPipelineRun()
      // Immediately reflect "running" state from server response
      await queryClient.invalidateQueries({ queryKey: pipelineStatusQueryKey() })
    } finally {
      setTriggering(false)
    }
  }

  const label = (() => {
    if (isRunning) return 'RUNNING…'
    if (status?.status === 'done') return 'RUN PIPELINE ✓'
    if (status?.status === 'error') return 'RUN PIPELINE ✕'
    return 'RUN PIPELINE'
  })()

  const colorClass = (() => {
    if (isRunning) return 'text-accent border-accent animate-pulse cursor-not-allowed'
    if (status?.status === 'done') return 'text-accent border-accent'
    if (status?.status === 'error') return 'text-red-400 border-red-400 hover:text-text hover:border-border'
    return 'text-muted border-transparent hover:text-text hover:border-border'
  })()

  return (
    <button
      onClick={handleClick}
      disabled={isRunning}
      title={
        status?.status === 'error' && status.error
          ? `Error: ${status.error}`
          : status?.status === 'done' && status.finished_at
          ? `Last run: ${status.finished_at}`
          : undefined
      }
      className={`font-mono text-xs tracking-widest uppercase px-3 py-1 border transition-colors ${colorClass}`}
    >
      {label}
    </button>
  )
}
