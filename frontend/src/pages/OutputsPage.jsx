import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { FileOutput } from 'lucide-react'
import { extractErrorMessage, meetingsApi } from '../api/client'
import OutputGeneratorPanel from '../components/OutputGeneratorPanel'
import { Button, Card, EmptyState, ErrorState } from '../components/UI'

export default function OutputsPage() {
  const navigate = useNavigate()
  const [meetings, setMeetings] = useState([])
  const [selectedId, setSelectedId] = useState('')
  const [selectedMeeting, setSelectedMeeting] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    const load = async () => {
      setLoading(true)
      try {
        const list = await meetingsApi.list({ archived: false, sort: 'newest' })
        const completed = list.filter((m) => m.status === 'completed')
        const pool = completed.length > 0 ? completed : list
        setMeetings(pool)
        if (pool[0]) {
          setSelectedId(pool[0].id)
          const detail = await meetingsApi.get(pool[0].id)
          setSelectedMeeting(detail)
        }
      } catch (err) {
        setError(extractErrorMessage(err, 'Failed to load meetings'))
      } finally {
        setLoading(false)
      }
    }
    load()
  }, [])

  const handleSelect = async (id) => {
    setSelectedId(id)
    if (!id) return
    try {
      const detail = await meetingsApi.get(id)
      setSelectedMeeting(detail)
    } catch {
      // ignore
    }
  }

  if (loading) {
    return <div className="h-72 animate-pulse rounded-2xl bg-slate-200 dark:bg-slate-800/40" />
  }
  if (error) return <ErrorState message={error} />

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="font-display text-2xl font-bold">Output Generation Center</h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Export consistent PDFs, DOCX minutes, PPTX decks, TXT reports, audio briefs, and MP4 video recaps.
          </p>
        </div>

        {meetings.length > 0 && (
          <Card className="p-2">
            <select
              value={selectedId}
              onChange={(e) => handleSelect(e.target.value)}
              className="rounded-lg bg-transparent px-3 py-1.5 text-sm font-medium focus:outline-none"
            >
              {meetings.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.title} ({m.status})
                </option>
              ))}
            </select>
          </Card>
        )}
      </div>

      {selectedMeeting ? (
        <OutputGeneratorPanel meeting={selectedMeeting} />
      ) : (
        <EmptyState
          icon={FileOutput}
          title="No meetings ready for export"
          description="Create and process a meeting first to generate PDF, DOCX, PPTX, Audio, and Video outputs."
          action={<Button onClick={() => navigate('/app/new-meeting')}>Create Meeting</Button>}
        />
      )}
    </div>
  )
}
