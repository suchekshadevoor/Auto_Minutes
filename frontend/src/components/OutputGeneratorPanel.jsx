import { useEffect, useState } from 'react'
import { Download, Eye, FileOutput, Film, Music, Trash2, Upload } from 'lucide-react'
import { extractErrorMessage, getTokenQueryUrl, outputsApi } from '../api/client'
import { Badge, Button, Card, Modal } from './UI'
import { useToast } from '../context/ToastContext'

const REPORT_TYPES = [
  { value: 'quick_summary', label: 'Quick Summary' },
  { value: 'detailed_summary', label: 'Detailed Summary' },
  { value: 'formal_mom', label: 'Formal Minutes of Meeting' },
  { value: 'action_items', label: 'Action-Item Report' },
  { value: 'executive_summary', label: 'Executive Summary' },
  { value: 'presentation', label: 'Presentation Deck' },
  { value: 'audio_summary', label: 'Audio Summary' },
  { value: 'video_recap', label: 'Video Recap' },
]

const FORMAT_OPTIONS = [
  { value: 'pdf', label: 'PDF Report' },
  { value: 'docx', label: 'Word (DOCX)' },
  { value: 'pptx', label: 'PowerPoint (PPTX)' },
  { value: 'txt', label: 'Plain Text (TXT)' },
  { value: 'wav', label: 'Audio (WAV)' },
  { value: 'mp3', label: 'Audio (MP3)' },
  { value: 'mp4', label: 'Video Recap (MP4)' },
]

const ALL_SECTIONS = [
  { id: 'overview', label: 'Overview' },
  { id: 'summary', label: 'Summary' },
  { id: 'topics', label: 'Key Topics' },
  { id: 'discussions', label: 'Important Discussions' },
  { id: 'decisions', label: 'Decisions' },
  { id: 'action_items', label: 'Action Items' },
  { id: 'unresolved_issues', label: 'Unresolved Issues' },
  { id: 'recommendations', label: 'Recommendations' },
]

export default function OutputGeneratorPanel({ meeting }) {
  const { toast } = useToast()

  const [reportType, setReportType] = useState('formal_mom')
  const [outputFormat, setOutputFormat] = useState('pdf')
  const [title, setTitle] = useState(meeting?.title || '')
  const [organizationName, setOrganizationName] = useState(meeting?.organization || '')
  const [logoDataUrl, setLogoDataUrl] = useState(null)
  const [summaryLength, setSummaryLength] = useState('standard')
  const [language, setLanguage] = useState(meeting?.language || 'English')
  const [template, setTemplate] = useState('executive')
  const [theme, setTheme] = useState('navy-indigo')
  const [sections, setSections] = useState(ALL_SECTIONS.map((s) => s.id))

  const [outputs, setOutputs] = useState([])
  const [generating, setGenerating] = useState(false)
  const [previewOpen, setPreviewOpen] = useState(false)
  const [previewData, setPreviewData] = useState(null)
  const [previewLoading, setPreviewLoading] = useState(false)
  const [mediaPlayerItem, setMediaPlayerItem] = useState(null)

  const meetingId = meeting?.id
  const meetingTitle = meeting?.title || ''
  const meetingOrg = meeting?.organization || ''
  const meetingLang = meeting?.language || 'English'

  useEffect(() => {
    if (!meetingId) return
    let active = true
    Promise.resolve().then(() => {
      if (!active) return
      setTitle(meetingTitle)
      setOrganizationName(meetingOrg)
      setLanguage(meetingLang)
    })
    outputsApi
      .listByMeeting(meetingId)
      .then((rows) => {
        if (active) setOutputs(rows)
      })
      .catch(() => {})
    return () => {
      active = false
    }
  }, [meetingId, meetingTitle, meetingOrg, meetingLang])

  const handleReportTypeChange = (nextType) => {
    setReportType(nextType)
    if (nextType === 'presentation') setOutputFormat('pptx')
    else if (nextType === 'audio_summary') setOutputFormat('wav')
    else if (nextType === 'video_recap') setOutputFormat('mp4')
  }

  const handleLogoUpload = (file) => {
    if (!file) return
    const reader = new FileReader()
    reader.onload = () => setLogoDataUrl(reader.result)
    reader.readAsDataURL(file)
  }

  const toggleSection = (secId) => {
    setSections((prev) =>
      prev.includes(secId) ? prev.filter((s) => s !== secId) : [...prev, secId],
    )
  }

  const payload = {
    report_type: reportType,
    output_format: outputFormat,
    title: title.trim() || meeting?.title,
    organization_name: organizationName.trim(),
    logo_data_url: logoDataUrl,
    summary_length: summaryLength,
    language,
    template,
    theme,
    sections,
  }

  const handlePreview = async () => {
    setPreviewLoading(true)
    try {
      const data = await outputsApi.preview(meeting.id, payload)
      setPreviewData(data)
      setPreviewOpen(true)
    } catch (err) {
      toast({ title: 'Preview failed', description: extractErrorMessage(err), type: 'error' })
    } finally {
      setPreviewLoading(false)
    }
  }

  const handleGenerate = async () => {
    setGenerating(true)
    try {
      const created = await outputsApi.generate(meeting.id, payload)
      setOutputs((prev) => [created, ...prev])
      toast({
        title: `${created.output_format.toUpperCase()} ready`,
        description: created.filename,
        type: 'success',
      })
    } catch (err) {
      toast({ title: 'Generation failed', description: extractErrorMessage(err), type: 'error' })
    } finally {
      setGenerating(false)
    }
  }

  const handleDownload = async (item) => {
    try {
      const blob = await outputsApi.downloadBlob(item.id)
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = item.filename
      document.body.appendChild(a)
      a.click()
      a.remove()
      URL.revokeObjectURL(url)
    } catch (err) {
      toast({ title: 'Download failed', description: extractErrorMessage(err), type: 'error' })
    }
  }

  const handleDelete = async (id) => {
    try {
      await outputsApi.remove(id)
      setOutputs((prev) => prev.filter((o) => o.id !== id))
      if (mediaPlayerItem?.id === id) setMediaPlayerItem(null)
    } catch (err) {
      toast({ title: 'Delete failed', description: extractErrorMessage(err), type: 'error' })
    }
  }

  return (
    <div className="grid gap-6 lg:grid-cols-5">
      {/* Configuration */}
      <Card className="space-y-4 p-5 lg:col-span-3">
        <div className="flex items-center gap-2 border-b border-slate-200 dark:border-slate-800 pb-3">
          <FileOutput className="h-5 w-5 text-indigo-500" />
          <h3 className="font-display text-base font-semibold">Generate Deliverable</h3>
        </div>

        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <label className="mb-1 block text-xs font-semibold uppercase tracking-wider text-slate-500">Report Type</label>
            <select
              value={reportType}
              onChange={(e) => handleReportTypeChange(e.target.value)}
              className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
            >
              {REPORT_TYPES.map((r) => (
                <option key={r.value} value={r.value}>{r.label}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold uppercase tracking-wider text-slate-500">Output Format</label>
            <select
              value={outputFormat}
              onChange={(e) => setOutputFormat(e.target.value)}
              className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
            >
              {FORMAT_OPTIONS.map((f) => (
                <option key={f.value} value={f.value}>{f.label}</option>
              ))}
            </select>
          </div>
        </div>

        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <label className="mb-1 block text-xs font-semibold uppercase tracking-wider text-slate-500">Report Title</label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold uppercase tracking-wider text-slate-500">Organization Name</label>
            <input
              type="text"
              value={organizationName}
              onChange={(e) => setOrganizationName(e.target.value)}
              placeholder="Acme Corp"
              className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
            />
          </div>
        </div>

        <div className="grid gap-3 sm:grid-cols-3">
          <div>
            <label className="mb-1 block text-xs font-semibold uppercase tracking-wider text-slate-500">Summary Length</label>
            <select
              value={summaryLength}
              onChange={(e) => setSummaryLength(e.target.value)}
              className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
            >
              <option value="concise">Concise</option>
              <option value="standard">Standard</option>
              <option value="detailed">Detailed</option>
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold uppercase tracking-wider text-slate-500">Theme</label>
            <select
              value={theme}
              onChange={(e) => setTheme(e.target.value)}
              className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
            >
              <option value="navy-indigo">Navy & Indigo</option>
              <option value="slate-emerald">Slate & Emerald</option>
              <option value="charcoal-violet">Charcoal & Violet</option>
              <option value="clean-light">Clean Light</option>
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold uppercase tracking-wider text-slate-500">Template</label>
            <select
              value={template}
              onChange={(e) => setTemplate(e.target.value)}
              className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
            >
              <option value="executive">Executive</option>
              <option value="formal">Formal Minutes</option>
              <option value="sprint">Sprint Brief</option>
              <option value="academic">Academic Notes</option>
            </select>
          </div>
        </div>

        <div>
          <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-500">
            Sections to Include
          </label>
          <div className="flex flex-wrap gap-2">
            {ALL_SECTIONS.map((sec) => {
              const active = sections.includes(sec.id)
              return (
                <button
                  key={sec.id}
                  type="button"
                  onClick={() => toggleSection(sec.id)}
                  className={`rounded-lg border px-2.5 py-1 text-xs font-medium transition-colors ${
                    active
                      ? 'border-indigo-500 bg-indigo-500/15 text-indigo-600 dark:text-indigo-300'
                      : 'border-slate-200 dark:border-slate-700 text-slate-500'
                  }`}
                >
                  {sec.label}
                </button>
              )
            })}
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
          <label className="inline-flex cursor-pointer items-center gap-2 rounded-xl border border-slate-200 dark:border-slate-700 px-3 py-1.5 text-xs font-medium hover:bg-slate-50 dark:hover:bg-slate-800">
            <Upload className="h-3.5 w-3.5 text-indigo-500" />
            {logoDataUrl ? 'Logo attached ✓' : 'Attach Org Logo (Optional)'}
            <input
              type="file"
              accept="image/png,image/jpeg"
              onChange={(e) => handleLogoUpload(e.target.files?.[0])}
              className="hidden"
            />
          </label>

          <div className="flex gap-2.5">
            <Button variant="secondary" onClick={handlePreview} loading={previewLoading}>
              <Eye className="h-4 w-4" />
              Preview
            </Button>
            <Button onClick={handleGenerate} loading={generating}>
              <Download className="h-4 w-4" />
              Generate {outputFormat.toUpperCase()}
            </Button>
          </div>
        </div>
      </Card>

      {/* Generated Files History */}
      <Card className="flex flex-col space-y-4 p-5 lg:col-span-2">
        <h3 className="font-display text-base font-semibold">Generated Files ({outputs.length})</h3>

        {mediaPlayerItem && (
          <div className="rounded-xl border border-indigo-500/30 bg-indigo-500/5 p-3">
            <p className="mb-2 truncate text-xs font-semibold text-indigo-500">{mediaPlayerItem.filename}</p>
            {mediaPlayerItem.output_format === 'mp4' ? (
              <video
                controls
                className="w-full rounded-lg bg-black"
                src={getTokenQueryUrl(`/api/outputs/${mediaPlayerItem.id}/download?inline=true`)}
              />
            ) : (
              <audio
                controls
                className="w-full"
                src={getTokenQueryUrl(`/api/outputs/${mediaPlayerItem.id}/download?inline=true`)}
              />
            )}
          </div>
        )}

        <div className="max-h-96 space-y-2.5 overflow-y-auto pr-1">
          {outputs.length === 0 ? (
            <p className="py-10 text-center text-xs text-slate-500">
              No outputs generated for this meeting yet. Select a format and click Generate.
            </p>
          ) : (
            outputs.map((item) => {
              const isMedia = ['wav', 'mp3', 'mp4'].includes(item.output_format)
              return (
                <div
                  key={item.id}
                  className="flex items-center justify-between gap-2 rounded-xl border border-slate-200 dark:border-slate-800 p-3"
                >
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium">{item.filename}</p>
                    <div className="mt-1 flex items-center gap-2">
                      <Badge variant="indigo">{item.output_format.toUpperCase()}</Badge>
                      <span className="text-[11px] text-slate-500">
                        {Math.max(1, Math.round(item.size_bytes / 1024))} KB
                      </span>
                    </div>
                  </div>
                  <div className="flex items-center gap-1">
                    {isMedia && (
                      <Button variant="ghost" size="sm" onClick={() => setMediaPlayerItem(item)} title="Play media">
                        {item.output_format === 'mp4' ? <Film className="h-4 w-4" /> : <Music className="h-4 w-4" />}
                      </Button>
                    )}
                    <Button variant="secondary" size="sm" onClick={() => handleDownload(item)} title="Download">
                      <Download className="h-4 w-4" />
                    </Button>
                    <Button variant="ghost" size="sm" onClick={() => handleDelete(item.id)} title="Delete">
                      <Trash2 className="h-4 w-4 text-rose-500" />
                    </Button>
                  </div>
                </div>
              )
            })
          )}
        </div>
      </Card>

      <Modal
        open={previewOpen}
        onClose={() => setPreviewOpen(false)}
        title={previewData?.title || 'Output Preview'}
        subtitle={`${previewData?.organization || ''} • ${previewData?.decisions_count || 0} decisions • ${previewData?.action_items_count || 0} action items`}
        maxWidth="max-w-2xl"
      >
        <pre className="max-h-[60vh] overflow-y-auto whitespace-pre-wrap rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 p-4 font-mono text-xs text-slate-800 dark:text-slate-200">
          {previewData?.preview_text}
        </pre>
        <div className="mt-4 flex justify-end gap-2">
          <Button variant="secondary" onClick={() => setPreviewOpen(false)}>Close</Button>
          <Button
            onClick={() => {
              setPreviewOpen(false)
              handleGenerate()
            }}
            loading={generating}
          >
            Generate {outputFormat.toUpperCase()}
          </Button>
        </div>
      </Modal>
    </div>
  )
}
