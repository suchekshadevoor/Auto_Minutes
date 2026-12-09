import { useEffect, useState } from 'react'
import { CheckCircle2, Circle, Loader2, RefreshCw, XCircle } from 'lucide-react'
import { getTokenQueryUrl, meetingsApi } from '../api/client'
import { Badge, Button, Card } from './UI'

const PIPELINE_STAGES = [
  { key: 'upload_validation', label: 'Upload validation' },
  { key: 'file_extraction', label: 'File extraction' },
  { key: 'speech_transcription', label: 'Speech transcription' },
  { key: 'document_image_processing', label: 'Document and image processing' },
  { key: 'speaker_organization', label: 'Speaker organization' },
  { key: 'ai_analysis', label: 'AI analysis' },
  { key: 'intelligence_generation', label: 'Meeting intelligence generation' },
  { key: 'output_preparation', label: 'Output preparation' },
]

export default function ProcessingMonitor({ meetingId, initialJob, onComplete, onRetry }) {
  const [liveJob, setLiveJob] = useState(null)
  const [retrying, setRetrying] = useState(false)
  const job = liveJob && liveJob.meeting_id === meetingId ? liveJob : initialJob

  useEffect(() => {
    if (!meetingId) return
    let closed = false
    let pollTimer = null

    const sseUrl = getTokenQueryUrl(`/api/meetings/${meetingId}/events`)
    const source = new EventSource(sseUrl)

    source.onmessage = (evt) => {
      if (closed) return
      try {
        const data = JSON.parse(evt.data)
        setLiveJob(data)
        if (data.status === 'completed') {
          source.close()
          onComplete?.(data)
        } else if (data.status === 'failed') {
          source.close()
        }
      } catch {
        // ignore parse errors on keepalive
      }
    }

    source.onerror = () => {
      source.close()
      pollTimer = setInterval(async () => {
        try {
          const latest = await meetingsApi.status(meetingId)
          if (latest && !closed) {
            setLiveJob(latest)
            if (latest.status === 'completed') {
              clearInterval(pollTimer)
              onComplete?.(latest)
            } else if (latest.status === 'failed') {
              clearInterval(pollTimer)
            }
          }
        } catch {
          // ignore transient poll errors
        }
      }, 2500)
    }

    return () => {
      closed = true
      source.close()
      if (pollTimer) clearInterval(pollTimer)
    }
  }, [meetingId, initialJob?.id, onComplete])

  const handleRetry = async () => {
    setRetrying(true)
    try {
      const nextJob = await meetingsApi.process(meetingId)
      setLiveJob(nextJob)
      onRetry?.(nextJob)
    } finally {
      setRetrying(false)
    }
  }

  const stageLogMap = {}
  ;(job?.stage_logs || []).forEach((log) => {
    stageLogMap[log.stage] = log
  })

  const status = job?.status || 'queued'
  const progress = job?.progress_percent ?? 0

  return (
    <Card className="p-6">
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-200 dark:border-slate-800 pb-4">
        <div>
          <div className="flex items-center gap-2.5">
            <h3 className="font-display text-lg font-semibold text-slate-900 dark:text-white">
              Multimodal AI Processing Pipeline
            </h3>
            <Badge
              variant={
                status === 'completed'
                  ? 'success'
                  : status === 'failed'
                    ? 'danger'
                    : 'indigo'
              }
            >
              {status.toUpperCase()}
            </Badge>
          </div>
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            You can safely navigate away and return later — progress is persisted automatically.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <span className="font-display text-xl font-bold text-indigo-600 dark:text-indigo-400">{progress}%</span>
          {status === 'failed' && (
            <Button size="sm" onClick={handleRetry} loading={retrying}>
              <RefreshCw className="h-3.5 w-3.5" />
              Retry Processing
            </Button>
          )}
        </div>
      </div>

      <div className="mt-4 h-2 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
        <div
          className={`h-full transition-all duration-500 ${
            status === 'failed' ? 'bg-rose-500' : 'bg-gradient-to-r from-indigo-600 to-violet-500'
          }`}
          style={{ width: `${Math.max(progress, status === 'running' ? 6 : 0)}%` }}
        />
      </div>

      {job?.error_message && (
        <div className="mt-4 rounded-xl border border-rose-500/30 bg-rose-500/10 p-3.5 text-sm text-rose-700 dark:text-rose-300">
          <p className="font-semibold">Pipeline Error</p>
          <p className="mt-1 text-xs">{job.error_message}</p>
        </div>
      )}

      <div className="mt-6 grid gap-3 sm:grid-cols-2">
        {PIPELINE_STAGES.map((stage, idx) => {
          const log = stageLogMap[stage.key]
          const stageNum = idx + 1
          const currentIdx = job?.stage_index || 0
          const isDone = log?.status === 'completed' || (status === 'completed' && stageNum <= 8)
          const isFailedHere = status === 'failed' && currentIdx === stageNum && !isDone
          const isRunning = !isDone && !isFailedHere && (log?.status === 'running' || (status === 'running' && currentIdx === stageNum))

          return (
            <div
              key={stage.key}
              className={`flex items-start gap-3 rounded-xl border p-3.5 transition-colors ${
                isDone
                  ? 'border-emerald-500/30 bg-emerald-500/5'
                  : isFailedHere
                    ? 'border-rose-500/30 bg-rose-500/5'
                    : isRunning
                      ? 'border-indigo-500/40 bg-indigo-500/10'
                      : 'border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-900/40'
              }`}
            >
              <div className="mt-0.5 shrink-0">
                {isDone ? (
                  <CheckCircle2 className="h-5 w-5 text-emerald-500" />
                ) : isFailedHere ? (
                  <XCircle className="h-5 w-5 text-rose-500" />
                ) : isRunning ? (
                  <Loader2 className="h-5 w-5 animate-spin text-indigo-500" />
                ) : (
                  <Circle className="h-5 w-5 text-slate-400" />
                )}
              </div>
              <div className="min-w-0 flex-1">
                <p className="text-sm font-medium text-slate-900 dark:text-slate-100">
                  {stageNum}. {stage.label}
                </p>
                <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                  {log?.message || (isRunning ? 'In progress...' : 'Waiting')}
                </p>
              </div>
            </div>
          )
        })}
      </div>
    </Card>
  )
}
