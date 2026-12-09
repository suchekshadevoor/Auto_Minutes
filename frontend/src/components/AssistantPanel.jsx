import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { Bot, BookOpen, Send, Sparkles, Trash2 } from 'lucide-react'
import { assistantApi, extractErrorMessage } from '../api/client'
import { Badge, Button, Card } from './UI'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'

const STARTER_PROMPTS = [
  'What was discussed in the meeting?',
  'What decisions were made?',
  'Who is responsible for each task?',
  'What deadlines were mentioned?',
  'What issues remain unresolved?',
  'What did we discuss in the previous meeting?',
  'What changed compared with the last meeting?',
]

export default function AssistantPanel({ meetingId = null, meetingTitle = '' }) {
  const { activeWorkspace } = useAuth()
  const { toast } = useToast()

  const [messages, setMessages] = useState([])
  const [question, setQuestion] = useState('')
  const [crossMeeting, setCrossMeeting] = useState(!meetingId)
  const [loading, setLoading] = useState(false)
  const [loadingHistory, setLoadingHistory] = useState(true)
  const bottomRef = useRef(null)

  useEffect(() => {
    let active = true
    assistantApi
      .history(meetingId)
      .then((rows) => {
        if (active) setMessages(rows)
      })
      .catch(() => {})
      .finally(() => {
        if (active) setLoadingHistory(false)
      })
    return () => {
      active = false
    }
  }, [meetingId])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const sendQuestion = async (textToAsk) => {
    const q = (textToAsk ?? question).trim()
    if (!q || loading) return

    setQuestion('')
    setLoading(true)
    try {
      const resp = await assistantApi.ask({
        question: q,
        meeting_id: meetingId,
        workspace_id: activeWorkspace?.id,
        include_cross_meeting: crossMeeting,
      })
      setMessages((prev) => [...prev, resp.user_message, resp.assistant_message])
    } catch (err) {
      toast({
        title: 'Assistant error',
        description: extractErrorMessage(err),
        type: 'error',
      })
    } finally {
      setLoading(false)
    }
  }

  const handleClear = async () => {
    try {
      await assistantApi.clearHistory(meetingId)
      setMessages([])
      toast({ title: 'Conversation cleared', type: 'info' })
    } catch (err) {
      toast({ title: 'Failed to clear', description: extractErrorMessage(err), type: 'error' })
    }
  }

  return (
    <Card className="flex flex-col overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 dark:border-slate-800 px-5 py-4">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-500/10 text-indigo-500">
            <Bot className="h-5 w-5" />
          </div>
          <div>
            <h3 className="font-display text-sm font-semibold">
              AI Meeting Assistant {meetingTitle ? `— ${meetingTitle}` : '(RAG Workspace)'}
            </h3>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Grounded answers with source meeting, timestamp, and page citations
            </p>
          </div>
        </div>

        <div className="flex items-center gap-3">
          {meetingId && (
            <label className="inline-flex cursor-pointer items-center gap-2 text-xs font-medium text-slate-600 dark:text-slate-300">
              <input
                type="checkbox"
                checked={crossMeeting}
                onChange={(e) => setCrossMeeting(e.target.checked)}
                className="rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
              />
              Include cross-meeting history
            </label>
          )}
          {messages.length > 0 && (
            <Button variant="ghost" size="sm" onClick={handleClear}>
              <Trash2 className="h-3.5 w-3.5" />
              Clear
            </Button>
          )}
        </div>
      </div>

      {/* Starter prompts */}
      <div className="flex flex-wrap gap-1.5 border-b border-slate-200/70 dark:border-slate-800/70 bg-slate-50/70 dark:bg-slate-900/40 px-5 py-3">
        {STARTER_PROMPTS.map((p) => (
          <button
            key={p}
            type="button"
            disabled={loading}
            onClick={() => sendQuestion(p)}
            className="rounded-full border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 px-3 py-1 text-xs font-medium text-slate-700 dark:text-slate-200 hover:border-indigo-500/50 hover:text-indigo-500 disabled:opacity-50"
          >
            {p}
          </button>
        ))}
      </div>

      {/* Chat Messages */}
      <div className="h-[420px] space-y-4 overflow-y-auto p-5">
        {loadingHistory ? (
          <p className="py-12 text-center text-xs text-slate-500">Loading conversation history...</p>
        ) : messages.length === 0 ? (
          <div className="flex h-full flex-col items-center justify-center text-center">
            <Sparkles className="h-8 w-8 text-indigo-500/70" />
            <p className="mt-3 text-sm font-semibold">Ask anything about your meetings</p>
            <p className="mt-1 max-w-md text-xs text-slate-500 dark:text-slate-400">
              Answers are strictly grounded in indexed transcripts, documents, decisions, and tasks.
            </p>
          </div>
        ) : (
          messages.map((msg) => (
            <div
              key={msg.id}
              className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
            >
              <div
                className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm ${
                  msg.role === 'user'
                    ? 'bg-indigo-600 text-white'
                    : 'border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/70 text-slate-900 dark:text-slate-100'
                }`}
              >
                <p className="whitespace-pre-wrap leading-relaxed">{msg.content}</p>
                {msg.role === 'assistant' && msg.citations?.length > 0 && (
                  <div className="mt-3 border-t border-slate-200 dark:border-slate-800 pt-2.5">
                    <p className="mb-1.5 flex items-center gap-1 text-[11px] font-semibold uppercase tracking-wider text-indigo-500">
                      <BookOpen className="h-3 w-3" />
                      Source Evidence ({msg.citations.length})
                    </p>
                    <div className="space-y-1.5">
                      {msg.citations.slice(0, 4).map((c, idx) => (
                        <Link
                          key={idx}
                          to={`/app/meetings/${c.meeting_id}`}
                          className="block rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#0b101d] p-2 text-xs hover:border-indigo-500/40"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-1">
                            <span className="font-semibold text-indigo-600 dark:text-indigo-400">
                              {c.meeting_title}
                            </span>
                            <Badge variant="neutral">
                              {c.timestamp || (c.page_or_slide_number ? `Page ${c.page_or_slide_number}` : c.source_location || 'Transcript')}
                            </Badge>
                          </div>
                          <p className="mt-1 line-clamp-2 text-[11px] text-slate-500 dark:text-slate-400">
                            {c.excerpt}
                          </p>
                        </Link>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </div>
          ))
        )}
        <div ref={bottomRef} />
      </div>

      {/* Input Form */}
      <form
        onSubmit={(e) => {
          e.preventDefault()
          sendQuestion()
        }}
        className="flex gap-2.5 border-t border-slate-200 dark:border-slate-800 p-4"
      >
        <input
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask about decisions, tasks, deadlines, or compare with previous meetings..."
          className="flex-1 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3.5 py-2.5 text-sm focus:border-indigo-500 focus:outline-none"
        />
        <Button type="submit" loading={loading} disabled={!question.trim()}>
          <Send className="h-4 w-4" />
          Ask
        </Button>
      </form>
    </Card>
  )
}
