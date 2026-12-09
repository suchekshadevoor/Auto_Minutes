import { useCallback, useEffect, useMemo, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import {
  AlertTriangle,
  ArrowLeft,
  Bot,
  CalendarClock,
  CheckCircle2,
  Clock,
  Edit3,
  FileOutput,
  FileText,
  HelpCircle,
  Layers,
  Lightbulb,
  ListChecks,
  MessageSquare,
  Plus,
  RefreshCw,
  Search,
  ShieldCheck,
  Sparkles,
  Trash2,
  Users,
} from 'lucide-react'
import { extractErrorMessage, meetingsApi } from '../api/client'
import AssistantPanel from '../components/AssistantPanel'
import OutputGeneratorPanel from '../components/OutputGeneratorPanel'
import ProcessingMonitor from '../components/ProcessingMonitor'
import { Badge, Button, Card, CopyButton, ErrorState, Modal } from '../components/UI'
import { useToast } from '../context/ToastContext'

const WORKSPACE_TABS = [
  { id: 'overview', label: '1. Overview', icon: Layers },
  { id: 'summary', label: '2. Meeting Summary', icon: FileText },
  { id: 'transcript', label: '3. Full Transcript', icon: MessageSquare },
  { id: 'speakers', label: '4. Speaker Info', icon: Users },
  { id: 'topics', label: '5. Key Topics', icon: Sparkles },
  { id: 'discussions', label: '6. Discussions', icon: MessageSquare },
  { id: 'decisions', label: '7. Decisions', icon: ShieldCheck },
  { id: 'actions', label: '8. Action Items', icon: ListChecks },
  { id: 'deadlines', label: '9. Deadlines', icon: CalendarClock },
  { id: 'unresolved', label: '10. Unresolved Issues', icon: HelpCircle },
  { id: 'recommendations', label: '11. Recommendations', icon: Lightbulb },
  { id: 'assistant', label: '12. AI Assistant', icon: Bot },
  { id: 'outputs', label: '13. Generated Outputs', icon: FileOutput },
]

export default function MeetingWorkspacePage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const { toast } = useToast()

  const [meeting, setMeeting] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [activeTab, setActiveTab] = useState('overview')

  // Transcript filters
  const [transcriptSearch, setTranscriptSearch] = useState('')
  const [speakerFilter, setSpeakerFilter] = useState('all')

  // Modals
  const [editDetailsOpen, setEditDetailsOpen] = useState(false)
  const [detailsForm, setDetailsForm] = useState({
    title: '',
    meeting_date: '',
    meeting_type: '',
    organization: '',
    summary: '',
    detailed_summary: '',
  })
  const [savingDetails, setSavingDetails] = useState(false)

  const [regenOpen, setRegenOpen] = useState(false)
  const [regenInstructions, setRegenInstructions] = useState('')
  const [regenLanguage, setRegenLanguage] = useState('English')
  const [regenerating, setRegenerating] = useState(false)

  // Quick add states
  const [newDecision, setNewDecision] = useState('')
  const [newTask, setNewTask] = useState({ task: '', owner: 'unassigned', deadline: '', priority: 'medium' })
  const [newQuestion, setNewQuestion] = useState('')
  const [newRisk, setNewRisk] = useState('')

  const loadMeeting = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const data = await meetingsApi.get(id)
      setMeeting(data)
      setRegenLanguage(data.language || 'English')
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to load meeting workspace'))
    } finally {
      setLoading(false)
    }
  }, [id])

  useEffect(() => {
    let active = true
    meetingsApi
      .get(id)
      .then((data) => {
        if (!active) return
        setMeeting(data)
        setRegenLanguage(data.language || 'English')
      })
      .catch((err) => {
        if (active) setError(extractErrorMessage(err, 'Failed to load meeting workspace'))
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [id])

  const speakersList = useMemo(() => {
    const set = new Set(meeting?.participants || [])
    ;(meeting?.segments || []).forEach((s) => {
      if (s.speaker) set.add(s.speaker)
    })
    return Array.from(set)
  }, [meeting])

  const filteredSegments = useMemo(() => {
    const segs = meeting?.segments || []
    return segs.filter((s) => {
      if (speakerFilter !== 'all' && (s.speaker || '') !== speakerFilter) return false
      if (transcriptSearch.trim()) {
        const q = transcriptSearch.trim().toLowerCase()
        return (
          s.extracted_text.toLowerCase().includes(q) ||
          (s.speaker || '').toLowerCase().includes(q) ||
          (s.source_location || '').toLowerCase().includes(q)
        )
      }
      return true
    })
  }, [meeting, speakerFilter, transcriptSearch])

  const jumpToTranscriptRef = (refText) => {
    setActiveTab('transcript')
    if (refText) {
      setTranscriptSearch(refText.slice(0, 32))
    }
  }

  const openEditDetails = () => {
    setDetailsForm({
      title: meeting.title || '',
      meeting_date: meeting.meeting_date || '',
      meeting_type: meeting.meeting_type || 'General',
      organization: meeting.organization || '',
      summary: meeting.summary || '',
      detailed_summary: meeting.detailed_summary || '',
    })
    setEditDetailsOpen(true)
  }

  const handleSaveDetails = async (e) => {
    e.preventDefault()
    setSavingDetails(true)
    try {
      const updated = await meetingsApi.update(meeting.id, detailsForm)
      setMeeting(updated)
      setEditDetailsOpen(false)
      toast({ title: 'Meeting updated', type: 'success' })
    } catch (err) {
      toast({ title: 'Update failed', description: extractErrorMessage(err), type: 'error' })
    } finally {
      setSavingDetails(false)
    }
  }

  const handleRegenerate = async (e) => {
    e.preventDefault()
    setRegenerating(true)
    try {
      const updated = await meetingsApi.regenerate(meeting.id, {
        instructions: regenInstructions,
        language: regenLanguage,
      })
      setMeeting(updated)
      setRegenOpen(false)
      toast({ title: 'Meeting summary regenerated', type: 'success' })
    } catch (err) {
      toast({ title: 'Regeneration failed', description: extractErrorMessage(err), type: 'error' })
    } finally {
      setRegenerating(false)
    }
  }

  const handleToggleActionStatus = async (item) => {
    const nextStatus = item.status === 'done' ? 'open' : 'done'
    try {
      const updated = await meetingsApi.updateActionItem(meeting.id, item.id, { status: nextStatus })
      setMeeting((prev) => ({
        ...prev,
        action_items: prev.action_items.map((a) => (a.id === item.id ? updated : a)),
      }))
    } catch (err) {
      toast({ title: 'Update failed', description: extractErrorMessage(err), type: 'error' })
    }
  }

  const handleConfirmActionItem = async (item) => {
    try {
      const updated = await meetingsApi.updateActionItem(meeting.id, item.id, { confirmed: !item.confirmed })
      setMeeting((prev) => ({
        ...prev,
        action_items: prev.action_items.map((a) => (a.id === item.id ? updated : a)),
      }))
    } catch (err) {
      toast({ title: 'Update failed', description: extractErrorMessage(err), type: 'error' })
    }
  }

  const handleAddDecision = async (e) => {
    e.preventDefault()
    if (!newDecision.trim()) return
    try {
      const created = await meetingsApi.addDecision(meeting.id, { text: newDecision.trim() })
      setMeeting((prev) => ({ ...prev, decisions: [...prev.decisions, created] }))
      setNewDecision('')
    } catch (err) {
      toast({ title: 'Failed to add decision', description: extractErrorMessage(err), type: 'error' })
    }
  }

  const handleDeleteDecision = async (decId) => {
    try {
      await meetingsApi.deleteDecision(meeting.id, decId)
      setMeeting((prev) => ({ ...prev, decisions: prev.decisions.filter((d) => d.id !== decId) }))
    } catch (err) {
      toast({ title: 'Delete failed', description: extractErrorMessage(err), type: 'error' })
    }
  }

  const handleAddActionItem = async (e) => {
    e.preventDefault()
    if (!newTask.task.trim()) return
    try {
      const created = await meetingsApi.addActionItem(meeting.id, {
        task: newTask.task.trim(),
        owner: newTask.owner.trim() || 'unassigned',
        deadline: newTask.deadline.trim() || null,
        priority: newTask.priority,
        confirmed: true,
      })
      setMeeting((prev) => ({ ...prev, action_items: [...prev.action_items, created] }))
      setNewTask({ task: '', owner: 'unassigned', deadline: '', priority: 'medium' })
    } catch (err) {
      toast({ title: 'Failed to add task', description: extractErrorMessage(err), type: 'error' })
    }
  }

  const handleAddQuestion = async (e) => {
    e.preventDefault()
    if (!newQuestion.trim()) return
    try {
      const created = await meetingsApi.addQuestion(meeting.id, { text: newQuestion.trim() })
      setMeeting((prev) => ({ ...prev, open_questions: [...prev.open_questions, created] }))
      setNewQuestion('')
    } catch (err) {
      toast({ title: 'Failed to add question', description: extractErrorMessage(err), type: 'error' })
    }
  }

  const handleToggleQuestion = async (q) => {
    try {
      const updated = await meetingsApi.updateQuestion(meeting.id, q.id, { resolved: !q.resolved })
      setMeeting((prev) => ({
        ...prev,
        open_questions: prev.open_questions.map((x) => (x.id === q.id ? updated : x)),
      }))
    } catch (err) {
      toast({ title: 'Update failed', description: extractErrorMessage(err), type: 'error' })
    }
  }

  const handleAddRisk = async (e) => {
    e.preventDefault()
    if (!newRisk.trim()) return
    try {
      const created = await meetingsApi.addRisk(meeting.id, { text: newRisk.trim() })
      setMeeting((prev) => ({ ...prev, risks: [...prev.risks, created] }))
      setNewRisk('')
    } catch (err) {
      toast({ title: 'Failed to add risk', description: extractErrorMessage(err), type: 'error' })
    }
  }

  const handleToggleRisk = async (r) => {
    try {
      const updated = await meetingsApi.updateRisk(meeting.id, r.id, { mitigated: !r.mitigated })
      setMeeting((prev) => ({
        ...prev,
        risks: prev.risks.map((x) => (x.id === r.id ? updated : x)),
      }))
    } catch (err) {
      toast({ title: 'Update failed', description: extractErrorMessage(err), type: 'error' })
    }
  }

  if (loading) {
    return (
      <div className="space-y-4">
        <div className="h-24 animate-pulse rounded-2xl bg-slate-200 dark:bg-slate-800/50" />
        <div className="h-96 animate-pulse rounded-2xl bg-slate-200 dark:bg-slate-800/40" />
      </div>
    )
  }

  if (error || !meeting) {
    return <ErrorState title="Workspace Error" message={error || 'Meeting not found'} onRetry={loadMeeting} />
  }

  const isProcessing = ['queued', 'running', 'processing'].includes(meeting.status) || meeting.status === 'failed'

  return (
    <div className="space-y-6">
      {/* Header */}
      <Card className="p-5">
        <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-center">
          <div>
            <button
              onClick={() => navigate('/app/history')}
              className="mb-2 inline-flex items-center gap-1.5 text-xs font-medium text-slate-500 hover:text-indigo-500"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Back to Meetings
            </button>
            <div className="flex flex-wrap items-center gap-2.5">
              <h1 className="font-display text-2xl font-bold text-slate-900 dark:text-white">{meeting.title}</h1>
              <Badge
                variant={
                  meeting.status === 'completed'
                    ? 'success'
                    : meeting.status === 'failed'
                      ? 'danger'
                      : 'indigo'
                }
              >
                {meeting.status}
              </Badge>
              <Badge variant="neutral">{meeting.meeting_type}</Badge>
            </div>
            <div className="mt-1.5 flex flex-wrap items-center gap-4 text-xs text-slate-500 dark:text-slate-400">
              <span>Date: {meeting.meeting_date || 'N/A'}</span>
              {meeting.organization && <span>Org: {meeting.organization}</span>}
              <span className="inline-flex items-center gap-1">
                <Clock className="h-3.5 w-3.5" />
                {Math.round((meeting.duration_seconds || 0) / 60)} min
              </span>
              <span>{meeting.files?.length || 0} file(s)</span>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Button variant="secondary" size="sm" onClick={openEditDetails}>
              <Edit3 className="h-3.5 w-3.5" />
              Edit Details
            </Button>
            <Button variant="secondary" size="sm" onClick={() => setRegenOpen(true)}>
              <RefreshCw className="h-3.5 w-3.5" />
              Regenerate Summary
            </Button>
            <Button size="sm" onClick={() => setActiveTab('outputs')}>
              <FileOutput className="h-3.5 w-3.5" />
              Export Reports
            </Button>
          </div>
        </div>
      </Card>

      {/* Live Processing Monitor when queued / processing / failed */}
      {isProcessing && (
        <ProcessingMonitor
          meetingId={meeting.id}
          initialJob={meeting.latest_job}
          onComplete={() => {
            toast({ title: 'Processing complete!', description: 'Meeting intelligence is ready.', type: 'success' })
            loadMeeting()
          }}
        />
      )}

      {/* 13-Section Navigation Bar */}
      <div className="flex gap-1.5 overflow-x-auto pb-2">
        {WORKSPACE_TABS.map((tab) => {
          const Icon = tab.icon
          const active = activeTab === tab.id
          return (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`inline-flex shrink-0 items-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-semibold transition-all ${
                active
                  ? 'border-indigo-500 bg-indigo-600 text-white shadow-sm'
                  : 'border-slate-200 dark:border-slate-800 bg-white dark:bg-[#0e1424] text-slate-600 dark:text-slate-300 hover:border-indigo-500/40'
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
              {tab.label}
            </button>
          )
        })}
      </div>

      {/* 1. Overview */}
      {activeTab === 'overview' && (
        <div className="grid gap-6 lg:grid-cols-3">
          <Card className="space-y-4 p-5 lg:col-span-2">
            <div className="flex items-center justify-between">
              <h2 className="font-display text-base font-semibold">Executive Overview</h2>
              <CopyButton text={meeting.summary} />
            </div>
            <p className="text-sm leading-relaxed text-slate-700 dark:text-slate-200">
              {meeting.summary || 'Summary will appear once processing completes.'}
            </p>
            {meeting.description && (
              <div className="rounded-xl bg-slate-50 dark:bg-slate-900/60 p-3.5 text-xs text-slate-600 dark:text-slate-300">
                <span className="font-semibold">Meeting Context: </span>
                {meeting.description}
              </div>
            )}
            {meeting.agenda && (
              <div className="rounded-xl bg-slate-50 dark:bg-slate-900/60 p-3.5 text-xs text-slate-600 dark:text-slate-300">
                <p className="font-semibold">Agenda</p>
                <p className="mt-1 whitespace-pre-wrap">{meeting.agenda}</p>
              </div>
            )}
          </Card>

          <div className="space-y-4">
            <Card className="p-5">
              <h3 className="font-display text-sm font-semibold">Participants ({speakersList.length})</h3>
              <div className="mt-3 flex flex-wrap gap-1.5">
                {speakersList.length === 0 ? (
                  <p className="text-xs text-slate-500">None identified</p>
                ) : (
                  speakersList.map((p) => (
                    <Badge key={p} variant="indigo">{p}</Badge>
                  ))
                )}
              </div>
            </Card>
            <Card className="p-5">
              <h3 className="font-display text-sm font-semibold">Attached Files ({meeting.files?.length || 0})</h3>
              <div className="mt-3 space-y-2">
                {(meeting.files || []).length === 0 ? (
                  <p className="text-xs text-slate-500">Text transcript input</p>
                ) : (
                  meeting.files.map((f) => (
                    <div key={f.id} className="flex items-center justify-between text-xs">
                      <span className="truncate font-medium">{f.original_filename}</span>
                      <Badge variant="neutral">{f.file_category}</Badge>
                    </div>
                  ))
                )}
              </div>
            </Card>
          </div>
        </div>
      )}

      {/* 2. Meeting Summary */}
      {activeTab === 'summary' && (
        <div className="grid gap-6">
          <Card className="p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="font-display text-lg font-semibold">Quick Summary</h2>
              <CopyButton text={meeting.summary} />
            </div>
            <p className="text-sm leading-relaxed text-slate-700 dark:text-slate-200">{meeting.summary || 'Not available'}</p>
          </Card>
          <Card className="p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="font-display text-lg font-semibold">Executive Briefing</h2>
              <CopyButton text={meeting.executive_summary} />
            </div>
            <p className="whitespace-pre-wrap text-sm leading-relaxed text-slate-700 dark:text-slate-200">
              {meeting.executive_summary || meeting.summary || 'Not available'}
            </p>
          </Card>
          <Card className="p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="font-display text-lg font-semibold">Detailed Narrative Summary</h2>
              <CopyButton text={meeting.detailed_summary} />
            </div>
            <p className="whitespace-pre-wrap text-sm leading-relaxed text-slate-700 dark:text-slate-200">
              {meeting.detailed_summary || meeting.summary || 'Not available'}
            </p>
          </Card>
        </div>
      )}

      {/* 3. Full Transcript */}
      {activeTab === 'transcript' && (
        <Card className="p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="relative flex-1 min-w-[220px]">
              <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
              <input
                type="text"
                value={transcriptSearch}
                onChange={(e) => setTranscriptSearch(e.target.value)}
                placeholder="Search transcript, slide text, or OCR..."
                className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 py-2 pl-9 pr-3 text-sm focus:border-indigo-500 focus:outline-none"
              />
            </div>
            <select
              value={speakerFilter}
              onChange={(e) => setSpeakerFilter(e.target.value)}
              className="rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
            >
              <option value="all">All Speakers & Sources</option>
              {speakersList.map((s) => (
                <option key={s} value={s}>{s}</option>
              ))}
            </select>
            <CopyButton text={meeting.normalized_transcript || meeting.raw_transcript} label="Copy Transcript" />
          </div>

          <div className="max-h-[560px] space-y-2.5 overflow-y-auto pr-1">
            {filteredSegments.length > 0 ? (
              filteredSegments.map((seg) => (
                <div
                  key={seg.id}
                  className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-900/50 p-3.5"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      {seg.speaker && <Badge variant="indigo">{seg.speaker}</Badge>}
                      {seg.timestamp && <Badge variant="neutral">{seg.timestamp}</Badge>}
                      {seg.page_or_slide_number && <Badge variant="violet">Page/Slide {seg.page_or_slide_number}</Badge>}
                    </div>
                    <span className="text-[11px] text-slate-500">{seg.source_location || seg.content_type}</span>
                  </div>
                  <p className="mt-2 text-sm leading-relaxed text-slate-800 dark:text-slate-200">
                    {seg.extracted_text}
                  </p>
                </div>
              ))
            ) : (
              <pre className="whitespace-pre-wrap rounded-xl bg-slate-50 dark:bg-slate-900 p-4 text-xs text-slate-700 dark:text-slate-300">
                {meeting.normalized_transcript || meeting.raw_transcript || 'No transcript segments available.'}
              </pre>
            )}
          </div>
        </Card>
      )}

      {/* 4. Speaker Information */}
      {activeTab === 'speakers' && (
        <div className="grid gap-4 md:grid-cols-2">
          {(meeting.speaker_summaries || []).length === 0 ? (
            <Card className="p-8 text-center text-sm text-slate-500 md:col-span-2">
              No speaker-wise summaries extracted yet.
            </Card>
          ) : (
            meeting.speaker_summaries.map((sp, i) => (
              <Card key={i} className="p-5 space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="font-display text-base font-semibold text-indigo-600 dark:text-indigo-400">
                    {sp.speaker}
                  </h3>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => {
                      setSpeakerFilter(sp.speaker)
                      setActiveTab('transcript')
                    }}
                  >
                    Filter Transcript →
                  </Button>
                </div>
                <p className="text-sm text-slate-700 dark:text-slate-300">{sp.contribution_summary}</p>
                {sp.key_points?.length > 0 && (
                  <ul className="list-disc space-y-1 pl-5 text-xs text-slate-600 dark:text-slate-400">
                    {sp.key_points.map((pt, j) => (
                      <li key={j}>{pt}</li>
                    ))}
                  </ul>
                )}
              </Card>
            ))
          )}
        </div>
      )}

      {/* 5. Key Topics */}
      {activeTab === 'topics' && (
        <div className="grid gap-4 md:grid-cols-2">
          {(meeting.key_topics || []).length === 0 ? (
            <Card className="p-8 text-center text-sm text-slate-500 md:col-span-2">No topics extracted.</Card>
          ) : (
            meeting.key_topics.map((t, i) => (
              <Card key={i} className="p-5 space-y-2.5">
                <div className="flex items-start justify-between gap-2">
                  <h3 className="font-display text-base font-semibold">{t.topic}</h3>
                  {t.source_ref && <Badge variant="neutral">{t.source_ref}</Badge>}
                </div>
                <p className="text-sm text-slate-600 dark:text-slate-300">{t.summary}</p>
                <div className="flex flex-wrap gap-1.5">
                  {(t.keywords || []).map((k) => (
                    <Badge key={k} variant="violet">{k}</Badge>
                  ))}
                </div>
              </Card>
            ))
          )}
        </div>
      )}

      {/* 6. Important Discussions */}
      {activeTab === 'discussions' && (
        <div className="space-y-4">
          {(meeting.important_discussions || []).length === 0 ? (
            <Card className="p-8 text-center text-sm text-slate-500">No major discussions logged.</Card>
          ) : (
            meeting.important_discussions.map((d, i) => (
              <Card key={i} className="p-5 space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="font-display text-base font-semibold">{d.topic}</h3>
                  <div className="flex gap-1.5">
                    {(d.participants || []).map((p) => (
                      <Badge key={p} variant="indigo">{p}</Badge>
                    ))}
                    {d.source_ref && <Badge variant="neutral">{d.source_ref}</Badge>}
                  </div>
                </div>
                <p className="text-sm text-slate-700 dark:text-slate-300">{d.summary}</p>
              </Card>
            ))
          )}
        </div>
      )}

      {/* 7. Decisions */}
      {activeTab === 'decisions' && (
        <div className="space-y-4">
          <Card className="p-4">
            <form onSubmit={handleAddDecision} className="flex gap-2">
              <input
                type="text"
                value={newDecision}
                onChange={(e) => setNewDecision(e.target.value)}
                placeholder="Add a verified decision..."
                className="flex-1 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3.5 py-2 text-sm"
              />
              <Button type="submit">
                <Plus className="h-4 w-4" />
                Add Decision
              </Button>
            </form>
          </Card>

          {(meeting.decisions || []).map((d) => (
            <Card key={d.id} className="p-5">
              <div className="flex items-start justify-between gap-3">
                <div className="space-y-1.5">
                  <p className="text-sm font-semibold text-slate-900 dark:text-white">{d.text}</p>
                  {d.rationale && <p className="text-xs text-slate-600 dark:text-slate-400">{d.rationale}</p>}
                  <div className="flex flex-wrap items-center gap-2 pt-1">
                    <Badge variant={d.verified ? 'success' : 'warning'}>
                      {d.verified ? `Verified (${d.verification_method})` : 'Unverified quote'}
                    </Badge>
                    <Badge variant="neutral">Owner: {d.owner}</Badge>
                    <span className="text-xs text-slate-500">Confidence: {Math.round(d.confidence * 100)}%</span>
                  </div>
                  {d.source_snippet && (
                    <button
                      onClick={() => jumpToTranscriptRef(d.source_snippet)}
                      className="block text-left text-xs italic text-indigo-500 hover:underline"
                    >
                      Evidence: "{d.source_snippet}"
                    </button>
                  )}
                </div>
                <button
                  onClick={() => handleDeleteDecision(d.id)}
                  className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-500/10 hover:text-rose-500"
                  aria-label="Delete decision"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            </Card>
          ))}
        </div>
      )}

      {/* 8. Action Items */}
      {activeTab === 'actions' && (
        <div className="space-y-4">
          <Card className="p-4">
            <form onSubmit={handleAddActionItem} className="grid gap-2.5 sm:grid-cols-5">
              <input
                type="text"
                value={newTask.task}
                onChange={(e) => setNewTask((p) => ({ ...p, task: e.target.value }))}
                placeholder="New action item..."
                className="sm:col-span-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
              />
              <input
                type="text"
                value={newTask.owner}
                onChange={(e) => setNewTask((p) => ({ ...p, owner: e.target.value }))}
                placeholder="Owner"
                className="rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
              />
              <input
                type="text"
                value={newTask.deadline}
                onChange={(e) => setNewTask((p) => ({ ...p, deadline: e.target.value }))}
                placeholder="Deadline"
                className="rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
              />
              <Button type="submit">
                <Plus className="h-4 w-4" />
                Add Task
              </Button>
            </form>
          </Card>

          {(meeting.action_items || []).map((a) => (
            <Card key={a.id} className="p-5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="flex items-start gap-3">
                  <button
                    onClick={() => handleToggleActionStatus(a)}
                    className={`mt-0.5 rounded-lg p-1 ${
                      a.status === 'done' ? 'text-emerald-500' : 'text-slate-400 hover:text-indigo-500'
                    }`}
                    title="Toggle completion"
                  >
                    <CheckCircle2 className="h-5 w-5" />
                  </button>
                  <div className="space-y-1.5">
                    <p className={`text-sm font-semibold ${a.status === 'done' ? 'line-through text-slate-400' : ''}`}>
                      {a.task}
                    </p>
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge variant={a.priority === 'high' ? 'danger' : a.priority === 'medium' ? 'warning' : 'info'}>
                        {a.priority}
                      </Badge>
                      <Badge variant="neutral">Owner: {a.owner}</Badge>
                      <Badge variant="neutral">Deadline: {a.deadline || 'Unconfirmed'}</Badge>
                      <Badge variant={a.confirmed ? 'success' : 'warning'}>
                        {a.confirmed ? 'Confirmed' : 'AI Suggested'}
                      </Badge>
                    </div>
                    {a.source_snippet && (
                      <button
                        onClick={() => jumpToTranscriptRef(a.source_snippet)}
                        className="block text-left text-xs italic text-indigo-500 hover:underline"
                      >
                        "{a.source_snippet}"
                      </button>
                    )}
                  </div>
                </div>
                <Button variant="secondary" size="sm" onClick={() => handleConfirmActionItem(a)}>
                  {a.confirmed ? 'Unconfirm' : 'Confirm Assignment'}
                </Button>
              </div>
            </Card>
          ))}
        </div>
      )}

      {/* 9. Deadlines */}
      {activeTab === 'deadlines' && (
        <div className="space-y-3">
          {((meeting.deadlines || []).length === 0 && !(meeting.action_items || []).some((a) => a.deadline || a.due_date)) ? (
            <Card className="p-8 text-center text-sm text-slate-500">No explicit deadlines were stated in this meeting.</Card>
          ) : (
            <>
              {(meeting.deadlines || []).map((dl, i) => (
                <Card key={`dl-${i}`} className="flex items-center justify-between gap-4 p-4">
                  <div>
                    <p className="text-sm font-semibold">{dl.item}</p>
                    <p className="text-xs text-slate-500">Owner: {dl.owner} {dl.source_ref ? `• ${dl.source_ref}` : ''}</p>
                  </div>
                  <Badge variant={dl.confirmed ? 'success' : 'warning'}>{dl.deadline}</Badge>
                </Card>
              ))}
              {(meeting.action_items || [])
                .filter((a) => a.deadline || a.due_date)
                .map((a) => (
                  <Card key={a.id} className="flex items-center justify-between gap-4 p-4">
                    <div>
                      <p className="text-sm font-semibold">{a.task}</p>
                      <p className="text-xs text-slate-500">Owner: {a.owner} • Status: {a.status}</p>
                    </div>
                    <Badge variant="indigo">{a.deadline || a.due_date}</Badge>
                  </Card>
                ))}
            </>
          )}
        </div>
      )}

      {/* 10. Unresolved Issues */}
      {activeTab === 'unresolved' && (
        <div className="grid gap-6 md:grid-cols-2">
          <div className="space-y-3">
            <h3 className="font-display text-base font-semibold">Open Questions</h3>
            <form onSubmit={handleAddQuestion} className="flex gap-2">
              <input
                type="text"
                value={newQuestion}
                onChange={(e) => setNewQuestion(e.target.value)}
                placeholder="Add open question..."
                className="flex-1 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
              />
              <Button type="submit" size="sm">Add</Button>
            </form>
            {(meeting.open_questions || []).map((q) => (
              <Card key={q.id} className="flex items-start justify-between gap-3 p-4">
                <div>
                  <p className={`text-sm font-medium ${q.resolved ? 'line-through text-slate-400' : ''}`}>{q.text}</p>
                  {q.source_snippet && <p className="mt-1 text-xs italic text-slate-500">"{q.source_snippet}"</p>}
                </div>
                <Button variant="secondary" size="sm" onClick={() => handleToggleQuestion(q)}>
                  {q.resolved ? 'Reopen' : 'Resolve'}
                </Button>
              </Card>
            ))}
          </div>

          <div className="space-y-3">
            <h3 className="font-display text-base font-semibold">Risks & Blockers</h3>
            <form onSubmit={handleAddRisk} className="flex gap-2">
              <input
                type="text"
                value={newRisk}
                onChange={(e) => setNewRisk(e.target.value)}
                placeholder="Add risk or blocker..."
                className="flex-1 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
              />
              <Button type="submit" size="sm">Add</Button>
            </form>
            {(meeting.risks || []).map((r) => (
              <Card key={r.id} className="flex items-start justify-between gap-3 p-4">
                <div>
                  <div className="flex items-center gap-2">
                    <AlertTriangle className="h-4 w-4 text-amber-500" />
                    <Badge variant={r.severity === 'high' ? 'danger' : 'warning'}>{r.severity}</Badge>
                  </div>
                  <p className={`mt-1.5 text-sm font-medium ${r.mitigated ? 'line-through text-slate-400' : ''}`}>{r.text}</p>
                </div>
                <Button variant="secondary" size="sm" onClick={() => handleToggleRisk(r)}>
                  {r.mitigated ? 'Unmitigate' : 'Mitigate'}
                </Button>
              </Card>
            ))}
          </div>
        </div>
      )}

      {/* 11. Recommendations */}
      {activeTab === 'recommendations' && (
        <div className="grid gap-4 md:grid-cols-2">
          {(meeting.recommendations || []).length === 0 ? (
            <Card className="p-8 text-center text-sm text-slate-500 md:col-span-2">No follow-up recommendations generated.</Card>
          ) : (
            meeting.recommendations.map((rec, i) => (
              <Card key={i} className="p-5 space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <h3 className="font-display text-base font-semibold">{rec.title}</h3>
                  <Badge variant={rec.priority === 'high' ? 'danger' : 'indigo'}>{rec.priority}</Badge>
                </div>
                <p className="text-sm text-slate-600 dark:text-slate-300">{rec.rationale}</p>
              </Card>
            ))
          )}
        </div>
      )}

      {/* 12. AI Meeting Assistant */}
      {activeTab === 'assistant' && <AssistantPanel meetingId={meeting.id} meetingTitle={meeting.title} />}

      {/* 13. Generated Outputs */}
      {activeTab === 'outputs' && <OutputGeneratorPanel meeting={meeting} />}

      {/* Edit Details Modal */}
      <Modal open={editDetailsOpen} onClose={() => setEditDetailsOpen(false)} title="Edit Meeting Details" maxWidth="max-w-xl">
        <form onSubmit={handleSaveDetails} className="space-y-4">
          <div>
            <label className="mb-1 block text-xs font-semibold uppercase tracking-wider text-slate-500">Title</label>
            <input
              type="text"
              required
              value={detailsForm.title}
              onChange={(e) => setDetailsForm((p) => ({ ...p, title: e.target.value }))}
              className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-semibold uppercase tracking-wider text-slate-500">Date</label>
              <input
                type="date"
                value={detailsForm.meeting_date}
                onChange={(e) => setDetailsForm((p) => ({ ...p, meeting_date: e.target.value }))}
                className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold uppercase tracking-wider text-slate-500">Organization</label>
              <input
                type="text"
                value={detailsForm.organization}
                onChange={(e) => setDetailsForm((p) => ({ ...p, organization: e.target.value }))}
                className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
              />
            </div>
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold uppercase tracking-wider text-slate-500">Summary</label>
            <textarea
              rows={4}
              value={detailsForm.summary}
              onChange={(e) => setDetailsForm((p) => ({ ...p, summary: e.target.value }))}
              className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setEditDetailsOpen(false)}>Cancel</Button>
            <Button type="submit" loading={savingDetails}>Save Changes</Button>
          </div>
        </form>
      </Modal>

      {/* Regenerate Modal */}
      <Modal open={regenOpen} onClose={() => setRegenOpen(false)} title="Regenerate Meeting Summary">
        <form onSubmit={handleRegenerate} className="space-y-4">
          <div>
            <label className="mb-1 block text-xs font-semibold uppercase tracking-wider text-slate-500">Language</label>
            <input
              type="text"
              value={regenLanguage}
              onChange={(e) => setRegenLanguage(e.target.value)}
              className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold uppercase tracking-wider text-slate-500">
              Custom Instructions (Optional)
            </label>
            <textarea
              rows={3}
              value={regenInstructions}
              onChange={(e) => setRegenInstructions(e.target.value)}
              placeholder="e.g., Focus more on technical risks and engineering milestones."
              className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setRegenOpen(false)}>Cancel</Button>
            <Button type="submit" loading={regenerating}>Regenerate</Button>
          </div>
        </form>
      </Modal>
    </div>
  )
}
