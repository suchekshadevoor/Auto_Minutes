import { useEffect, useState } from 'react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { BarChart3 } from 'lucide-react'
import { analyticsApi, extractErrorMessage } from '../api/client'
import { Card, EmptyState, ErrorState, StatCard } from '../components/UI'

const COLORS = ['#6366f1', '#8b5cf6', '#0ea5e9', '#10b981', '#f59e0b', '#f43f5e']

export default function AnalyticsPage() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const load = async () => {
    setLoading(true)
    setError('')
    try {
      setData(await analyticsApi.overview())
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to load analytics'))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    let active = true
    analyticsApi
      .overview()
      .then((res) => {
        if (active) setData(res)
      })
      .catch((err) => {
        if (active) setError(extractErrorMessage(err, 'Failed to load analytics'))
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  if (loading) return <div className="h-80 animate-pulse rounded-2xl bg-slate-200 dark:bg-slate-800/40" />
  if (error) return <ErrorState message={error} onRetry={load} />

  const taskComparison = [
    { label: 'Completed', count: data?.completed_tasks || 0 },
    { label: 'In Progress', count: data?.in_progress_tasks || 0 },
    { label: 'Pending', count: data?.pending_tasks || 0 },
    { label: 'Overdue', count: data?.overdue_tasks || 0 },
  ]

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-2xl font-bold">Meeting Intelligence Analytics</h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Real-time metrics computed directly from your persisted workspace meetings, tasks, and topics.
        </p>
      </div>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard title="Meetings" value={data?.total_meetings || 0} color="indigo" />
        <StatCard title="Total Hours" value={data?.total_hours_processed || 0} color="sky" />
        <StatCard title="Decisions Logged" value={data?.decisions_count || 0} color="violet" />
        <StatCard title="Unresolved Issues" value={data?.unresolved_issues_count || 0} color="amber" />
      </div>

      {data?.total_meetings === 0 ? (
        <EmptyState
          icon={BarChart3}
          title="No analytics data yet"
          description="Process one or more meetings to unlock live timeline, duration, topic, and task completion charts."
        />
      ) : (
        <div className="grid gap-6 lg:grid-cols-2">
          <Card className="p-5">
            <h2 className="font-display text-base font-semibold">Meetings & Action Items Over Time</h2>
            <div className="mt-4 h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.meetings_over_time}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.18)" />
                  <XAxis dataKey="label" tick={{ fontSize: 12 }} stroke="#94a3b8" />
                  <YAxis allowDecimals={false} tick={{ fontSize: 12 }} stroke="#94a3b8" />
                  <Tooltip />
                  <Bar dataKey="meetings" name="Meetings" fill="#6366f1" radius={[6, 6, 0, 0]} />
                  <Bar dataKey="action_items" name="Action Items" fill="#10b981" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Card>

          <Card className="p-5">
            <h2 className="font-display text-base font-semibold">Meeting Duration Processed (Hours)</h2>
            <div className="mt-4 h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={data.meetings_over_time}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.18)" />
                  <XAxis dataKey="label" tick={{ fontSize: 12 }} stroke="#94a3b8" />
                  <YAxis tick={{ fontSize: 12 }} stroke="#94a3b8" />
                  <Tooltip />
                  <Line type="monotone" dataKey="hours" name="Hours" stroke="#0ea5e9" strokeWidth={2.5} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </Card>

          <Card className="p-5">
            <h2 className="font-display text-base font-semibold">Completed vs Pending vs Overdue Tasks</h2>
            <div className="mt-4 h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={taskComparison}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.18)" />
                  <XAxis dataKey="label" tick={{ fontSize: 12 }} stroke="#94a3b8" />
                  <YAxis allowDecimals={false} tick={{ fontSize: 12 }} stroke="#94a3b8" />
                  <Tooltip />
                  <Bar dataKey="count" name="Tasks" radius={[6, 6, 0, 0]}>
                    {taskComparison.map((entry, idx) => (
                      <Cell key={entry.label} fill={['#10b981', '#6366f1', '#f59e0b', '#f43f5e'][idx]} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Card>

          <Card className="p-5">
            <h2 className="font-display text-base font-semibold">Meeting Categories Breakdown</h2>
            <div className="mt-4 h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={data.meeting_types_breakdown} dataKey="count" nameKey="topic" outerRadius={88} label>
                    {data.meeting_types_breakdown.map((entry, idx) => (
                      <Cell key={entry.topic} fill={COLORS[idx % COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                </PieChart>
              </ResponsiveContainer>
            </div>
          </Card>

          <Card className="p-5">
            <h2 className="font-display text-base font-semibold">Frequently Discussed Topics</h2>
            <div className="mt-4 space-y-2.5">
              {data.top_topics.length === 0 ? (
                <p className="text-xs text-slate-500">No topics extracted yet.</p>
              ) : (
                data.top_topics.map((t) => (
                  <div key={t.topic} className="flex items-center justify-between rounded-xl border border-slate-200 dark:border-slate-800 px-3.5 py-2 text-sm">
                    <span className="font-medium">{t.topic}</span>
                    <span className="font-semibold text-indigo-500">{t.count}</span>
                  </div>
                ))
              )}
            </div>
          </Card>

          <Card className="p-5">
            <h2 className="font-display text-base font-semibold">Recurring Unresolved Issues</h2>
            <div className="mt-4 space-y-2.5">
              {data.recurring_issues.length === 0 ? (
                <p className="text-xs text-slate-500">No unresolved issues open right now.</p>
              ) : (
                data.recurring_issues.map((issue) => (
                  <div key={issue.topic} className="flex items-center justify-between rounded-xl border border-slate-200 dark:border-slate-800 px-3.5 py-2 text-sm">
                    <span className="truncate pr-3 font-medium">{issue.topic}</span>
                    <span className="font-semibold text-amber-500">{issue.count}</span>
                  </div>
                ))
              )}
            </div>
          </Card>
        </div>
      )}
    </div>
  )
}
