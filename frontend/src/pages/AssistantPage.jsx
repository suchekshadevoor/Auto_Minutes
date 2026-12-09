import { useEffect, useState } from 'react'
import { meetingsApi } from '../api/client'
import AssistantPanel from '../components/AssistantPanel'
import { Card } from '../components/UI'

export default function AssistantPage() {
  const [meetings, setMeetings] = useState([])
  const [selectedMeetingId, setSelectedMeetingId] = useState('')

  useEffect(() => {
    meetingsApi
      .list({ archived: false, sort: 'newest' })
      .then((rows) => setMeetings(rows))
      .catch(() => {})
  }, [])

  const selectedMeeting = meetings.find((m) => m.id === selectedMeetingId)

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="font-display text-2xl font-bold">AI Meeting Assistant</h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Ask grounded questions across one meeting or your entire workspace history.
          </p>
        </div>

        <Card className="p-2">
          <select
            value={selectedMeetingId}
            onChange={(e) => setSelectedMeetingId(e.target.value)}
            className="rounded-lg bg-transparent px-3 py-1.5 text-sm font-medium focus:outline-none"
          >
            <option value="">All Workspace Meetings (Cross-Meeting RAG)</option>
            {meetings.map((m) => (
              <option key={m.id} value={m.id}>
                Focus: {m.title}
              </option>
            ))}
          </select>
        </Card>
      </div>

      <AssistantPanel
        meetingId={selectedMeetingId || null}
        meetingTitle={selectedMeeting?.title || ''}
      />
    </div>
  )
}
