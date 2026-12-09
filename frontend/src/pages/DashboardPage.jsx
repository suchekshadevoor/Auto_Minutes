import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import {
  Area,
  AreaChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import {
  ArrowRight,
  CalendarClock,
  CheckCircle2,
  Clock,
  FileStack,
  ListTodo,
  Plus,
  Sparkles,
  UploadCloud,
} from 'lucide-react'
import { analyticsApi, extractErrorMessage, meetingsApi, notificationsApi, tasksApi } from '../api/client'
import { Badge, Button, Card, EmptyState, ErrorState, SkeletonGrid, StatCard } from '../components/UI'
import { useAuth } from '../context/AuthContext'

const PIE_COLORS = ['#f59e0b', '#6366f1', '#10b981']

export default function DashboardPage() {
  const { user, activeWorkspace } = useAuth()
  const navigate = useNavigate()

  const [analytics, setAnalytics] = useState(null)
  const [recentMeetings, setRecentMeetings] = useState([])
  const [deadlines, setDeadlines] = useState([])
  const [activity, setActivity] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const loadDashboard = async () => {
    setLoading(true)
    setError('')
    try {
      const [ana, mtgs, tks, notifs] = await Promise.all([
        analyticsApi.overview(),
        meetingsApi.list({ archived: false, sort: 'newest' }),
        tasksApi.list({}),
        notificationsApi.list(),
      ])
      setAnalytics(ana)
      setRecentMeetings(mtgs.slice(0, 5))
      setDeadlines(
        tks
          .filter((t) => t.status !== 'done' && (t.deadline || t.due_date))
          .slice(0, 5),
      )
      setActivity(notifs.slice(0, 5))
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to load dashboard data'))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    let active = true
    Promise.all([
      analyticsApi.overview(),
      meetingsApi.list({ archived: false, sort: 'newest' }),
      tasksApi.list({}),
      notificationsApi.list(),
    ])
      .then(([ana, mtgs, tks, notifs]) => {
        if (!active) return
        setAnalytics(ana)
        setRecentMeetings(mtgs.slice(0, 5))
        setDeadlines(tks.filter((t) => t.status !== 'done' && (t.deadline || t.due_date)).slice(0, 5))
        setActivity(notifs.slice(0, 5))
      })
      .catch((err) => {
        if (active) setError(extractErrorMessage(err, 'Failed to load dashboard data'))
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [activeWorkspace?.id])

  if (loading) {
    return (
      <div className="space-y-6">
        <div className="h-24 animate-pulse rounded-2xl bg-slate-200/70 dark:bg-slate-800/40" />
        <SkeletonGrid count={5} className="grid-cols-1 sm:grid-cols-2 lg:grid-cols-5" />
      </div>
    )
  }

  if (error) {
    return <ErrorState title="Dashboard Error" message={error} onRetry={loadDashboard} />
  }

  const taskDist = [
    { name: 'Open', value: analytics?.pending_tasks || 0 },
    { name: 'In Progress', value: analytics?.in_progress_tasks || 0 },
    { name: 'Completed', value: analytics?.completed_tasks || 0 },
  ]
  const hasTasks = taskDist.some((d) => d.value > 0)

  return (
    <div className="space-y-6">
      {/* Welcome Banner */}
      <Card className="relative overflow-hidden border-indigo-500/20 bg-gradient-to-r from-indigo-600/10 via-violet-600/10 to-sky-500/10 p-6">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <p className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-indigo-600 dark:text-indigo-400">
              <Sparkles className="h-3.5 w-3.5" />
              {activeWorkspace?.name || 'Workspace Overview'}
            </p>
            <h1 className="mt-1 font-display text-2xl font-bold text-slate-900 dark:text-white">
              Welcome back, {user?.full_name?.split(' ')[0] || 'there'}
            </h1>
            <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">
              Upload recordings or supporting files to generate verified minutes, tasks, and multi-format deliverables.
            </p>
          </div>
          <div className="flex flex-wrap gap-2.5">
            <Button variant="secondary" onClick={() => navigate('/app/new-meeting')}>
              <UploadCloud className="h-4 w-4" />
              Quick Upload
            </Button>
            <Button onClick={() => navigate('/app/new-meeting')}>
              <Plus className="h-4 w-4" />
              Create Meeting
            </Button>
          </div>
        </div>
      </Card>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <StatCard
          title="Total Meetings"
          value={analytics?.total_meetings || 0}
          subtitle={`${analytics?.completed_meetings || 0} processed`}
          icon={FileStack}
          color="indigo"
        />
        <StatCard
          title="Hours Processed"
          value={analytics?.total_hours_processed || 0}
          subtitle="Audio & video duration"
          icon={Clock}
          color="sky"
        />
        <StatCard
          title="Action Items"
          value={analytics?.action_items_generated || 0}
          subtitle={`${analytics?.decisions_count || 0} decisions logged`}
          icon={Sparkles}
          color="violet"
        />
        <StatCard
          title="Pending Tasks"
          value={(analytics?.pending_tasks || 0) + (analytics?.in_progress_tasks || 0)}
          subtitle={`${analytics?.overdue_tasks || 0} overdue`}
          icon={ListTodo}
          color="amber"
        />
        <StatCard
          title="Completed Tasks"
          value={analytics?.completed_tasks || 0}
          subtitle="Verified completions"
          icon={CheckCircle2}
          color="emerald"
        />
      </div>

      {/* Charts */}
      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="p-5 lg:col-span-2">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="font-display text-base font-semibold">Meeting Activity & Action Output</h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">Monthly meetings and extracted tasks</p>
            </div>
            <Link to="/app/analytics" className="text-xs font-semibold text-indigo-500 hover:underline">
              Full Analytics →
            </Link>
          </div>
          {analytics?.meetings_over_time?.length > 0 ? (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={analytics.meetings_over_time}>
                  <defs>
                    <linearGradient id="dashIndigo" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#6366f1" stopOpacity={0.35} />
                      <stop offset="95%" stopColor="#6366f1" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.18)" />
                  <XAxis dataKey="label" tick={{ fontSize: 12 }} stroke="#94a3b8" />
                  <YAxis allowDecimals={false} tick={{ fontSize: 12 }} stroke="#94a3b8" />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#0f172a',
                      borderColor: '#334155',
                      borderRadius: '12px',
                      color: '#f8fafc',
                    }}
                  />
                  <Area type="monotone" dataKey="meetings" name="Meetings" stroke="#6366f1" strokeWidth={2.5} fill="url(#dashIndigo)" />
                  <Area type="monotone" dataKey="action_items" name="Action Items" stroke="#10b981" strokeWidth={2} fillOpacity={0} />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <EmptyState
              icon={FileStack}
              title="No meeting analytics yet"
              description="Create and process your first meeting to populate live activity charts."
              action={<Button onClick={() => navigate('/app/new-meeting')}>Create First Meeting</Button>}
            />
          )}
        </Card>

        <Card className="p-5">
          <h2 className="font-display text-base font-semibold">Task Breakdown</h2>
          <p className="text-xs text-slate-500 dark:text-slate-400">Open vs In Progress vs Completed</p>
          {hasTasks ? (
            <div className="mt-2 h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={taskDist} dataKey="value" nameKey="name" innerRadius={52} outerRadius={80} paddingAngle={4}>
                    {taskDist.map((entry, idx) => (
                      <Cell key={entry.name} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                </PieChart>
              </ResponsiveContainer>
              <div className="flex justify-center gap-4 text-xs">
                {taskDist.map((d, i) => (
                  <span key={d.name} className="inline-flex items-center gap-1.5">
                    <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: PIE_COLORS[i] }} />
                    {d.name} ({d.value})
                  </span>
                ))}
              </div>
            </div>
          ) : (
            <div className="flex h-56 items-center justify-center text-center text-xs text-slate-500">
              No extracted tasks yet.
            </div>
          )}
        </Card>
      </div>

      {/* Bottom Grid: Recent Meetings, Upcoming Deadlines, Recent Activity */}
      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="p-5">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="font-display text-base font-semibold">Recent Meetings</h3>
            <Link to="/app/history" className="text-xs font-medium text-indigo-500 hover:underline">
              View all
            </Link>
          </div>
          {recentMeetings.length === 0 ? (
            <p className="py-6 text-center text-xs text-slate-500">No meetings created yet.</p>
          ) : (
            <div className="space-y-2.5">
              {recentMeetings.map((m) => (
                <Link
                  key={m.id}
                  to={`/app/meetings/${m.id}`}
                  className="flex items-center justify-between gap-3 rounded-xl border border-slate-200/80 dark:border-slate-800 p-3 hover:border-indigo-500/40"
                >
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold text-slate-900 dark:text-slate-100">{m.title}</p>
                    <p className="mt-0.5 text-xs text-slate-500">
                      {m.meeting_date || 'No date'} • {m.meeting_type}
                    </p>
                  </div>
                  <Badge variant={m.status === 'completed' ? 'success' : m.status === 'failed' ? 'danger' : 'indigo'}>
                    {m.status}
                  </Badge>
                </Link>
              ))}
            </div>
          )}
        </Card>

        <Card className="p-5">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="font-display text-base font-semibold">Upcoming Deadlines</h3>
            <Link to="/app/tasks" className="text-xs font-medium text-indigo-500 hover:underline">
              Task board
            </Link>
          </div>
          {deadlines.length === 0 ? (
            <p className="py-6 text-center text-xs text-slate-500">No pending tasks with deadlines.</p>
          ) : (
            <div className="space-y-2.5">
              {deadlines.map((t) => (
                <Link
                  key={t.id}
                  to={`/app/meetings/${t.meeting_id}`}
                  className="block rounded-xl border border-slate-200/80 dark:border-slate-800 p-3 hover:border-indigo-500/40"
                >
                  <div className="flex items-center justify-between gap-2">
                    <p className="truncate text-sm font-medium">{t.task}</p>
                    {t.is_overdue && <Badge variant="danger">Overdue</Badge>}
                  </div>
                  <p className="mt-1 flex items-center gap-1.5 text-xs text-slate-500">
                    <CalendarClock className="h-3.5 w-3.5" />
                    {t.deadline || t.due_date} • {t.owner}
                  </p>
                </Link>
              ))}
            </div>
          )}
        </Card>

        <Card className="p-5">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="font-display text-base font-semibold">Recent Activity</h3>
            <ArrowRight className="h-4 w-4 text-slate-400" />
          </div>
          {activity.length === 0 ? (
            <p className="py-6 text-center text-xs text-slate-500">Activity will appear here as meetings process.</p>
          ) : (
            <div className="space-y-2.5">
              {activity.map((n) => (
                <div
                  key={n.id}
                  className="rounded-xl border border-slate-200/80 dark:border-slate-800 p-3"
                >
                  <p className="text-xs font-semibold text-slate-900 dark:text-slate-100">{n.title}</p>
                  <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">{n.message}</p>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>
    </div>
  )
}
