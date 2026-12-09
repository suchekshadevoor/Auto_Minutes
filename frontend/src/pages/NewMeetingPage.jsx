import { useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  FileAudio,
  FileText,
  FileVideo,
  Image as ImageIcon,
  Plus,
  Presentation,
  Sparkles,
  Trash2,
  UploadCloud,
  X,
} from 'lucide-react'
import { extractErrorMessage, meetingsApi } from '../api/client'
import { Badge, Button, Card } from '../components/UI'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'

const ALLOWED_EXTENSIONS = [
  '.mp3', '.wav', '.m4a', '.ogg', '.flac', '.aac',
  '.mp4', '.mov', '.mkv', '.avi', '.webm',
  '.pdf', '.docx', '.pptx',
  '.jpg', '.jpeg', '.png', '.webp',
  '.txt', '.md', '.srt', '.vtt',
]

const MAX_MB = 200

const MEETING_TYPES = [
  'General',
  'Sprint Planning',
  'Board Meeting',
  'Client Call',
  'Academic Lecture',
  'Research Review',
  'Product Design',
]

const LANGUAGES = ['English', 'Spanish', 'French', 'German', 'Hindi', 'Japanese', 'Portuguese']

function formatBytes(bytes) {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

function getFileIcon(name) {
  const ext = name.slice(name.lastIndexOf('.')).toLowerCase()
  if (['.mp3', '.wav', '.m4a', '.ogg', '.flac', '.aac'].includes(ext)) return FileAudio
  if (['.mp4', '.mov', '.mkv', '.avi', '.webm'].includes(ext)) return FileVideo
  if (['.jpg', '.jpeg', '.png', '.webp'].includes(ext)) return ImageIcon
  if (ext === '.pptx') return Presentation
  return FileText
}

export default function NewMeetingPage() {
  const { activeWorkspace } = useAuth()
  const { toast } = useToast()
  const navigate = useNavigate()
  const fileInputRef = useRef(null)

  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  const [meetingType, setMeetingType] = useState('General')
  const [meetingDate, setMeetingDate] = useState(() => new Date().toISOString().slice(0, 10))
  const [organization, setOrganization] = useState(activeWorkspace?.organization || '')
  const [agenda, setAgenda] = useState('')
  const [language, setLanguage] = useState('English')
  const [participantInput, setParticipantInput] = useState('')
  const [participants, setParticipants] = useState([])
  const [transcriptText, setTranscriptText] = useState('')

  const [selectedFiles, setSelectedFiles] = useState([])
  const [dragActive, setDragActive] = useState(false)
  const [uploadProgress, setUploadProgress] = useState(0)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')

  const addParticipant = () => {
    const clean = participantInput.trim()
    if (clean && !participants.includes(clean)) {
      setParticipants((prev) => [...prev, clean])
    }
    setParticipantInput('')
  }

  const validateAndAddFiles = (fileList) => {
    setError('')
    const incoming = Array.from(fileList || [])
    const valid = []
    for (const file of incoming) {
      const ext = file.name.includes('.') ? file.name.slice(file.name.lastIndexOf('.')).toLowerCase() : ''
      if (!ALLOWED_EXTENSIONS.includes(ext)) {
        setError(`Unsupported file format: ${file.name}`)
        continue
      }
      if (file.size > MAX_MB * 1024 * 1024) {
        setError(`${file.name} exceeds ${MAX_MB} MB limit.`)
        continue
      }
      const previewUrl = file.type.startsWith('image/') ? URL.createObjectURL(file) : null
      valid.push({ id: `${file.name}_${file.size}_${Date.now()}_${Math.random()}`, file, previewUrl, status: 'ready' })
    }
    if (valid.length > 0) {
      setSelectedFiles((prev) => [...prev, ...valid])
    }
  }

  const removeFile = (id) => {
    setSelectedFiles((prev) => {
      const target = prev.find((f) => f.id === id)
      if (target?.previewUrl) URL.revokeObjectURL(target.previewUrl)
      return prev.filter((f) => f.id !== id)
    })
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')

    if (!title.trim()) {
      setError('Please enter a meeting title.')
      return
    }
    if (selectedFiles.length === 0 && !transcriptText.trim()) {
      setError('Please attach at least one file or paste meeting transcript/notes.')
      return
    }

    setSubmitting(true)
    setUploadProgress(0)

    try {
      const meeting = await meetingsApi.create({
        workspace_id: activeWorkspace?.id,
        title: title.trim(),
        description: description.trim(),
        meeting_type: meetingType,
        meeting_date: meetingDate,
        organization: organization.trim(),
        agenda: agenda.trim(),
        language,
        participants,
        transcript_text: transcriptText.trim() || null,
      })

      if (selectedFiles.length > 0) {
        setSelectedFiles((prev) => prev.map((f) => ({ ...f, status: 'uploading' })))
        await meetingsApi.uploadFiles(
          meeting.id,
          selectedFiles.map((item) => item.file),
          (evt) => {
            if (evt.total) {
              setUploadProgress(Math.round((evt.loaded / evt.total) * 100))
            }
          },
        )
        setSelectedFiles((prev) => prev.map((f) => ({ ...f, status: 'uploaded' })))
      }

      await meetingsApi.process(meeting.id)
      toast({
        title: 'Meeting processing started',
        description: 'Live 8-stage pipeline is now analyzing your files.',
        type: 'success',
      })
      navigate(`/app/meetings/${meeting.id}`)
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to create and process meeting'))
      setSelectedFiles((prev) => prev.map((f) => ({ ...f, status: 'error' })))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-2xl font-bold text-slate-900 dark:text-white">
          Create Meeting & Multimodal Upload Center
        </h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Attach recordings, decks, documents, images, or transcripts—all processed together into one unified meeting record.
        </p>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-700 dark:text-rose-300">
          {error}
        </div>
      )}

      <form onSubmit={handleSubmit} className="grid gap-6 lg:grid-cols-5">
        {/* Meeting Metadata Form */}
        <Card className="space-y-4 p-6 lg:col-span-2">
          <h2 className="font-display text-base font-semibold">Meeting Details</h2>

          <div>
            <label className="mb-1 block text-xs font-semibold uppercase tracking-wider text-slate-500">
              Meeting Title *
            </label>
            <input
              type="text"
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Q4 Product Roadmap & Launch Sync"
              className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3.5 py-2 text-sm focus:border-indigo-500 focus:outline-none"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-semibold uppercase tracking-wider text-slate-500">Type</label>
              <select
                value={meetingType}
                onChange={(e) => setMeetingType(e.target.value)}
                className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
              >
                {MEETING_TYPES.map((t) => (
                  <option key={t} value={t}>{t}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold uppercase tracking-wider text-slate-500">Date</label>
              <input
                type="date"
                value={meetingDate}
                onChange={(e) => setMeetingDate(e.target.value)}
                className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-semibold uppercase tracking-wider text-slate-500">
                Organization / Project
              </label>
              <input
                type="text"
                value={organization}
                onChange={(e) => setOrganization(e.target.value)}
                placeholder="Engineering"
                className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold uppercase tracking-wider text-slate-500">
                Language
              </label>
              <select
                value={language}
                onChange={(e) => setLanguage(e.target.value)}
                className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
              >
                {LANGUAGES.map((l) => (
                  <option key={l} value={l}>{l}</option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold uppercase tracking-wider text-slate-500">
              Participants
            </label>
            <div className="flex gap-2">
              <input
                type="text"
                value={participantInput}
                onChange={(e) => setParticipantInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') {
                    e.preventDefault()
                    addParticipant()
                  }
                }}
                placeholder="Add name & press Enter"
                className="flex-1 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
              />
              <Button type="button" variant="secondary" onClick={addParticipant}>
                <Plus className="h-4 w-4" />
              </Button>
            </div>
            {participants.length > 0 && (
              <div className="mt-2 flex flex-wrap gap-1.5">
                {participants.map((p) => (
                  <span
                    key={p}
                    className="inline-flex items-center gap-1 rounded-full bg-indigo-500/10 px-2.5 py-0.5 text-xs font-medium text-indigo-600 dark:text-indigo-300"
                  >
                    {p}
                    <button
                      type="button"
                      onClick={() => setParticipants((prev) => prev.filter((x) => x !== p))}
                      aria-label={`Remove ${p}`}
                    >
                      <X className="h-3 w-3" />
                    </button>
                  </span>
                ))}
              </div>
            )}
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold uppercase tracking-wider text-slate-500">
              Description
            </label>
            <textarea
              rows={2}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Purpose or context for this meeting..."
              className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold uppercase tracking-wider text-slate-500">
              Agenda (Optional)
            </label>
            <textarea
              rows={3}
              value={agenda}
              onChange={(e) => setAgenda(e.target.value)}
              placeholder="1. Launch timeline&#10;2. QA readiness&#10;3. Pricing review"
              className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
            />
          </div>
        </Card>

        {/* Multimodal Upload Center */}
        <Card className="flex flex-col justify-between space-y-5 p-6 lg:col-span-3">
          <div className="space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="font-display text-base font-semibold">Multimodal Inputs</h2>
              <span className="text-xs text-slate-500">Max {MAX_MB} MB per file</span>
            </div>

            <div
              onDragOver={(e) => {
                e.preventDefault()
                setDragActive(true)
              }}
              onDragLeave={() => setDragActive(false)}
              onDrop={(e) => {
                e.preventDefault()
                setDragActive(false)
                validateAndAddFiles(e.dataTransfer.files)
              }}
              onClick={() => fileInputRef.current?.click()}
              className={`cursor-pointer rounded-2xl border-2 border-dashed p-8 text-center transition-all ${
                dragActive
                  ? 'border-indigo-500 bg-indigo-500/10'
                  : 'border-slate-300 dark:border-slate-700 hover:border-indigo-500/60 hover:bg-slate-50 dark:hover:bg-slate-900/60'
              }`}
            >
              <input
                ref={fileInputRef}
                type="file"
                multiple
                accept={ALLOWED_EXTENSIONS.join(',')}
                onChange={(e) => validateAndAddFiles(e.target.files)}
                className="hidden"
              />
              <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-500/10 text-indigo-500">
                <UploadCloud className="h-6 w-6" />
              </div>
              <p className="mt-3 text-sm font-semibold text-slate-900 dark:text-white">
                Drag and drop meeting files here, or click to browse
              </p>
              <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                Audio (MP3, WAV, M4A) • Video (MP4, MOV) • Docs (PDF, DOCX, PPTX, TXT) • Images (JPG, PNG)
              </p>
            </div>

            {selectedFiles.length > 0 && (
              <div className="space-y-2">
                <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  Attached Files ({selectedFiles.length})
                </p>
                <div className="max-h-56 space-y-2 overflow-y-auto pr-1">
                  {selectedFiles.map((item) => {
                    const Icon = getFileIcon(item.file.name)
                    return (
                      <div
                        key={item.id}
                        className="flex items-center justify-between gap-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/60 p-2.5"
                      >
                        <div className="flex min-w-0 items-center gap-3">
                          {item.previewUrl ? (
                            <img src={item.previewUrl} alt={item.file.name} className="h-10 w-10 rounded-lg object-cover" />
                          ) : (
                            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-indigo-500/10 text-indigo-500">
                              <Icon className="h-5 w-5" />
                            </div>
                          )}
                          <div className="min-w-0">
                            <p className="truncate text-sm font-medium">{item.file.name}</p>
                            <p className="text-xs text-slate-500">{formatBytes(item.file.size)}</p>
                          </div>
                        </div>
                        <div className="flex items-center gap-2">
                          <Badge
                            variant={
                              item.status === 'uploaded'
                                ? 'success'
                                : item.status === 'error'
                                  ? 'danger'
                                  : item.status === 'uploading'
                                    ? 'indigo'
                                    : 'neutral'
                            }
                          >
                            {item.status}
                          </Badge>
                          {!submitting && (
                            <button
                              type="button"
                              onClick={() => removeFile(item.id)}
                              className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-500/10 hover:text-rose-500"
                              aria-label={`Remove ${item.file.name}`}
                            >
                              <Trash2 className="h-4 w-4" />
                            </button>
                          )}
                        </div>
                      </div>
                    )
                  })}
                </div>
              </div>
            )}

            <div>
              <label className="mb-1 block text-xs font-semibold uppercase tracking-wider text-slate-500">
                Or Paste Transcript / Meeting Notes (Optional)
              </label>
              <textarea
                rows={5}
                value={transcriptText}
                onChange={(e) => setTranscriptText(e.target.value)}
                placeholder="Sarah: Let's finalize the March 15th launch date...&#10;Tom: Agreed, I'll prepare the onboarding checklist by Friday."
                className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3.5 py-2.5 text-sm focus:border-indigo-500 focus:outline-none"
              />
            </div>

            {submitting && selectedFiles.length > 0 && (
              <div>
                <div className="mb-1 flex justify-between text-xs text-slate-500">
                  <span>Uploading files to secure workspace...</span>
                  <span>{uploadProgress}%</span>
                </div>
                <div className="h-2 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
                  <div
                    className="h-full bg-indigo-600 transition-all duration-300"
                    style={{ width: `${uploadProgress}%` }}
                  />
                </div>
              </div>
            )}
          </div>

          <div className="flex flex-wrap items-center justify-end gap-3 border-t border-slate-200 dark:border-slate-800 pt-4">
            <Button type="button" variant="secondary" onClick={() => navigate('/app/dashboard')} disabled={submitting}>
              Cancel
            </Button>
            <Button type="submit" loading={submitting} size="lg">
              <Sparkles className="h-4 w-4" />
              Upload & Start AI Processing
            </Button>
          </div>
        </Card>
      </form>
    </div>
  )
}
